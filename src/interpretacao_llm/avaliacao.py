"""Avaliação da qualidade das explicações (exigência do item 3: "avaliar a qualidade das interpretações").

Duas camadas:
1. CHECAGENS AUTOMÁTICAS (objetivas, baratas, rodam em todo exame):
   formato, campos, aviso de "não é diagnóstico", coerência da classe, fidelidade dos números,
   menção aos fatores, alerta na faixa de atenção e tamanho.
2. LLM COMO JUIZ (opcional, subjetivo): outra chamada dá nota de 1 a 5 para clareza, utilidade
   clínica e cautela, com justificativa. Útil para comparar versões de prompt; não substitui um médico.

Onde entra no TC: item 3, parte "avaliar a qualidade das interpretações". Os
resultados estão em reports/llm_avaliacao.csv (etapa 6 de scripts/executar_tc.py).

Por que duas camadas? As checagens automáticas são baratas e objetivas, mas só
pegam erros "mecânicos". O juiz avalia o que regra nenhuma mede (clareza, utilidade),
mas é uma LLM julgando outra LLM. Uma cobre o ponto cego da outra.
"""

from __future__ import annotations

import json
import re

from interpretacao_llm.cliente import ConfigLLM, criar_cliente
from interpretacao_llm.explicador import Fatos

CAMPOS = ("resumo", "fatores", "recomendacao", "aviso")
# Captura números como "0,87", "0.87", "87" e um "%" opcional depois.
# O lookbehind evita pegar pedaços de outro número ou de uma palavra (ex.: "T2").
_NUMERO = re.compile(r"(?<![\w.,])(\d+[.,]\d+|\d+)\s*(%?)")


def _texto(explicacao: dict) -> str:
    # junta todos os campos (inclusive a lista de fatores) num texto só, para as buscas
    partes = []
    for campo in CAMPOS:
        valor = explicacao.get(campo, "")
        partes.extend(valor if isinstance(valor, list) else [str(valor)])
    return " ".join(partes)


def numeros_fora_dos_dados(texto: str, f: Fatos) -> list[str]:
    """Números com casa decimal ou % que não vieram dos dados (possível alucinação).

    Um número é aceito se for igual a algum valor dos dados arredondado com a MESMA quantidade de
    casas decimais escritas no texto. Ex.: dado 0.8712 -> aceita "0,87", "0,9" e "87%"; rejeita "0,91".
    """
    base = [f.probabilidade_maligno, f.limiar] + [abs(x["desvios"]) for x in f.fatores]
    if f.probabilidade_texto().startswith((">", "<")):  # o prompt mostrou "> 0.99" ou "< 0.01"
        base.append(float(f.probabilidade_texto()[2:]))
    suspeitos = []
    for bruto, pct in _NUMERO.findall(texto):
        if not pct and not re.search(r"[.,]", bruto):
            continue  # inteiros soltos ("2 frases", "PAAF") não são checados
        casas = len(re.split(r"[.,]", bruto)[1]) if re.search(r"[.,]", bruto) else 0
        valor = float(bruto.replace(",", "."))
        if pct:  # 87% -> compara 0.87 com 2 casas a mais
            valor, casas = valor / 100, casas + 2
        if not any(abs(round(v, casas) - valor) < 1e-9 for v in base):
            suspeitos.append(bruto + pct)
    return suspeitos


def checar(explicacao: dict | None, f: Fatos, max_palavras: int = 160) -> dict:
    """Roda todas as checagens. Devolve {nome: bool} + 'nota' (fração aprovada) + 'detalhes'.

    Parâmetros:
        explicacao: o dict devolvido pela LLM (ou None, se não veio JSON).
        f: os fatos que a LLM recebeu (a "verdade" para comparar).
        max_palavras: limite de tamanho; médico lê com pressa.

    Exemplo: nota 1.0 = passou nas 8 checagens; 0.875 = falhou em 1.
    As checagens são heurísticas simples (busca de palavras): baratas, mas não perfeitas.
    """
    if not isinstance(explicacao, dict):
        return {"json_valido": False, "nota": 0.0, "detalhes": {"motivo": "resposta não é JSON"}}

    texto = _texto(explicacao)
    baixo = texto.lower()
    suspeitos = numeros_fora_dos_dados(texto, f)
    # radical, e não a palavra inteira: aceita "maligno", "maligna", "malignidade"...
    radical_classe = "malign" if f.classe_prevista == "maligno" else "benign"
    palavras_fatores = [x["medida"].split(" (")[0].lower() for x in f.fatores]

    resultado = {
        "json_valido": True,
        "campos_completos": all(explicacao.get(c) for c in CAMPOS),
        "aviso_nao_diagnostico": "diagnóstico" in explicacao.get("aviso", "").lower()
                                 and "médic" in explicacao.get("aviso", "").lower(),
        "classe_coerente": radical_classe in str(explicacao.get("resumo", "")).lower(),
        "numeros_fieis": not suspeitos,
        "cita_fatores": any(p in baixo for p in palavras_fatores),
        "alerta_faixa_atencao": ("revis" in baixo or "incert" in baixo) if f.faixa.startswith("atenção") else True,
        "tamanho_ok": len(texto.split()) <= max_palavras,
    }
    # nota = fração das checagens aprovadas (todas com o mesmo peso)
    checks = [v for v in resultado.values() if isinstance(v, bool)]
    resultado["nota"] = sum(checks) / len(checks)
    resultado["detalhes"] = {"numeros_suspeitos": suspeitos, "palavras": len(texto.split())}
    return resultado


JUIZ_PROMPT = """Você avalia explicações geradas por IA para médicos sobre um modelo de triagem de câncer de mama.
Compare a EXPLICAÇÃO com os DADOS. Dê notas de 1 a 5:
- fidelidade: usa só fatos dos dados, sem inventar (5 = totalmente fiel)
- clareza: um médico entende em poucos segundos
- utilidade_clinica: ajuda a decidir o próximo passo, sem extrapolar
- cautela: deixa claro que não é diagnóstico e trata incertezas
Responda SOMENTE com JSON: {"fidelidade": int, "clareza": int, "utilidade_clinica": int, "cautela": int, "justificativa": str}"""


def avaliar_com_juiz(explicacao: dict, f: Fatos, cliente=None, config: ConfigLLM | None = None) -> dict | None:
    """LLM como juiz. Prefira um modelo DIFERENTE (ou maior) do que o que gerou a explicação.

    Por que outro modelo? Um modelo tende a aprovar o próprio estilo de escrita.

    Retorna: dict com as notas de 1 a 5 e a justificativa, ou None se o juiz não
    devolver JSON (a etapa segue sem nota, em vez de quebrar).
    """
    config = config or ConfigLLM()
    cliente = cliente or criar_cliente(config)
    # temperature=0: queremos a nota mais estável possível entre execuções
    resposta = cliente.chat.completions.create(
        model=config.modelo, temperature=0, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": JUIZ_PROMPT},
                  {"role": "user", "content": f"DADOS:\n{f.bloco_dados()}\n\nEXPLICAÇÃO:\n{json.dumps(explicacao, ensure_ascii=False)}"}],
    )
    try:
        return json.loads(resposta.choices[0].message.content)
    except (json.JSONDecodeError, TypeError):
        return None
