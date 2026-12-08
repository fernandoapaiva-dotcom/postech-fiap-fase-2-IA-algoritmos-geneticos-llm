"""Item 3 do Projeto 1: uma LLM explica para o médico o resultado do modelo de triagem.

Princípio de segurança: a LLM NUNCA calcula nada. Todos os números (probabilidade, limiar,
fatores) são calculados aqui, em Python, e entregues prontos no prompt. A LLM só traduz
números em linguagem clínica. Isso reduz alucinação e torna a resposta verificável.

Fluxo:
    pipeline treinado + 1 exame -> fatos(): probabilidade, classe, faixa, fatores que mais pesaram
    fatos -> montar_mensagens(): system prompt (regras) + few-shot + <dados>
    LLM (JSON) -> explicar() devolve o dict + métricas de uso (tokens, latência)

Conceito da disciplina: prompt engineering. Usamos persona (system prompt), regras
explícitas, delimitadores (<dados>), um exemplo (few-shot) e saída estruturada (JSON).
O JSON permite checar a resposta automaticamente (avaliacao.py).
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from interpretacao_llm.cliente import ConfigLLM, criar_cliente
from triagem_mama.config import CLASSE_POSITIVA

log = logging.getLogger(__name__)

# Faixa de atenção proposta na Fase 1: probabilidades intermediárias pedem revisão cuidadosa
FAIXA_ATENCAO = (0.20, 0.50)

# Tradução dos nomes das colunas do dataset. Mandar "raio (pior valor)" em vez de
# "radius_worst" evita que a LLM tenha de adivinhar o significado da coluna.
NOMES_PT = {
    "radius": "raio", "texture": "textura", "perimeter": "perímetro", "area": "área",
    "smoothness": "suavidade", "compactness": "compacidade", "concavity": "concavidade",
    "concave points": "pontos côncavos", "symmetry": "simetria", "fractal_dimension": "dimensão fractal",
}
SUFIXOS_PT = {"mean": "média", "se": "variação (erro padrão)", "worst": "pior valor"}


def nome_legivel(coluna: str) -> str:
    """Nome da coluna em português.

    Exemplo: nome_legivel("concave points_worst") -> "pontos côncavos (pior valor)".
    """
    # rpartition: corta no ÚLTIMO "_", porque "fractal_dimension" já tem um "_" no nome
    medida, _, estat = coluna.rpartition("_")
    return f"{NOMES_PT.get(medida, medida)} ({SUFIXOS_PT.get(estat, estat)})"


@dataclass
class Fatos:
    """Tudo o que a LLM pode dizer sobre um exame, já calculado em Python.

    Atributos:
        id_exame: identificador do exame.
        probabilidade_maligno: saída do modelo, de 0 a 1.
        limiar: limiar de decisão do modelo (ex.: 0,38 no vencedor do AG).
        classe_prevista: "maligno" ou "benigno".
        faixa: "baixa suspeita", "atenção (...)" ou "alta suspeita".
        fatores: medidas que mais pesaram, cada uma como dict
            (medida, coluna, desvios, posicao, direcao).
    """

    id_exame: str
    probabilidade_maligno: float
    limiar: float
    classe_prevista: str
    faixa: str
    fatores: list[dict] = field(default_factory=list)

    def probabilidade_texto(self) -> str:
        """Evita mostrar 0.00 ou 1.00: um modelo estatístico não tem certeza absoluta."""
        if self.probabilidade_maligno > 0.99:
            return "> 0.99"
        if self.probabilidade_maligno < 0.01:
            return "< 0.01"
        return f"{self.probabilidade_maligno:.2f}"

    def bloco_dados(self) -> str:
        """Dados entre delimitadores: a LLM só pode usar o que está aqui."""
        linhas = [
            f"id_exame: {self.id_exame}",
            f"probabilidade_maligno: {self.probabilidade_texto()}",
            f"limiar_de_decisao: {self.limiar:.2f}",
            f"classe_prevista: {self.classe_prevista}",
            f"faixa: {self.faixa}",
            "fatores_que_mais_pesaram:",
        ]
        for f in self.fatores:
            linhas.append(f"  - {f['medida']}: {f['posicao']} da média ({f['desvios']:+.1f} desvios-padrão), "
                          f"empurra para {f['direcao']}")
        return "<dados>\n" + "\n".join(linhas) + "\n</dados>"


def fatos(pipeline, exame: pd.DataFrame, limiar: float, id_exame: str = "exame", n_fatores: int = 4) -> Fatos:
    """Extrai do modelo os fatos que a LLM vai explicar.

    Contribuição de cada medida:
    - Regressão Logística: coeficiente x valor padronizado (exato para esse modelo);
    - outros modelos: valor padronizado (quão fora da média está), sem direção do modelo.

    Parâmetros:
        pipeline: pipeline treinado (preprocessador + classificador).
        exame: DataFrame com UMA linha e as 30 medidas.
        limiar: limiar de decisão do modelo.
        id_exame: rótulo que aparece na explicação.
        n_fatores: quantas medidas listar (as de maior peso).
    Retorna: Fatos, pronto para virar o bloco <dados> do prompt.
    """
    # 1) Probabilidade de maligno (o índice da classe "M" vem do próprio modelo)
    idx = list(pipeline.classes_).index(CLASSE_POSITIVA)
    prob = float(pipeline.predict_proba(exame)[0, idx])

    # 2) Valores padronizados (z): quantos desvios-padrão cada medida está da média
    #    do treino. Só aparecem as medidas que o modelo usa (as da máscara).
    prepro = pipeline.named_steps["preprocessador"]
    colunas = list(prepro.get_feature_names_out())
    z = prepro.transform(exame)[0]
    clf = pipeline.named_steps["classificador"]

    # 3) Contribuição de cada medida. Na LR, coef x z é exatamente quanto cada medida
    #    soma ao log-odds de maligno. O sinal corrige a ordem das classes no modelo.
    if hasattr(clf, "coef_"):
        sinal = 1 if clf.classes_[1] == CLASSE_POSITIVA else -1
        contrib = sinal * clf.coef_[0] * z
    else:
        contrib = z
    # 4) As n_fatores de maior peso, em valor absoluto (empurrar para B também conta)
    ordem = np.argsort(-np.abs(contrib))[:n_fatores]

    fatores = [{
        "medida": nome_legivel(colunas[i]),
        "coluna": colunas[i],
        "desvios": float(z[i]),
        "posicao": "acima" if z[i] > 0 else "abaixo",
        "direcao": "maligno" if contrib[i] > 0 else "benigno",
    } for i in ordem]

    # 5) Faixa e classe. A classe usa o LIMIAR do modelo (não 0,5): é aqui que a
    #    escolha "melhor um alarme falso do que um câncer perdido" vira decisão.
    if FAIXA_ATENCAO[0] <= prob <= FAIXA_ATENCAO[1]:
        faixa = "atenção (resultado intermediário, revisar com cuidado)"
    elif prob > FAIXA_ATENCAO[1]:
        faixa = "alta suspeita"
    else:
        faixa = "baixa suspeita"
    return Fatos(id_exame, prob, limiar, "maligno" if prob >= limiar else "benigno", faixa, fatores)


# Persona + regras. Cada regra fecha uma porta para alucinação: a 2 e a 3 proíbem
# inventar números e fontes; a 1 e a 4 garantem cautela clínica; a 5 limita o tamanho.
SYSTEM_PROMPT = """Você é um assistente que explica, para MÉDICOS, o resultado de um modelo de machine learning \
de apoio à triagem de nódulos de mama (exame citológico por punção aspirativa com agulha fina, PAAF).

REGRAS OBRIGATÓRIAS:
1. O modelo NÃO faz diagnóstico. A decisão é sempre do médico. Diga isso no campo "aviso".
2. Use SOMENTE os números e fatos dentro de <dados>. Não calcule, não arredonde de outro jeito, não invente valores.
3. Não cite estudos, diretrizes ou estatísticas que não estejam em <dados>.
4. Se a faixa for "atenção", destaque a incerteza e recomende revisão cuidadosa.
5. Português técnico e objetivo. No máximo 2 frases por campo.

Responda SOMENTE com um JSON neste formato:
{"resumo": str, "fatores": [str, ...], "recomendacao": str, "aviso": str}"""

# Few-shot: um exemplo de entrada -> saída ideal (padroniza tom, formato e cautela)
EXEMPLO_DADOS = """<dados>
id_exame: EXEMPLO
probabilidade_maligno: 0.07
limiar_de_decisao: 0.33
classe_prevista: benigno
faixa: baixa suspeita
fatores_que_mais_pesaram:
  - raio (pior valor): abaixo da média (-1.2 desvios-padrão), empurra para benigno
  - pontos côncavos (média): abaixo da média (-0.9 desvios-padrão), empurra para benigno
</dados>"""
EXEMPLO_RESPOSTA = json.dumps({
    "resumo": "O modelo estimou probabilidade de malignidade de 0,07, abaixo do limiar de 0,33, classificando o exame como benigno (baixa suspeita).",
    "fatores": ["Raio (pior valor) abaixo da média, padrão associado a benignidade.",
                "Pontos côncavos (média) abaixo da média, indicando contorno nuclear mais regular."],
    "recomendacao": "Resultado compatível com baixa suspeita; seguir a conduta clínica habitual conforme avaliação médica.",
    "aviso": "Este é um apoio à triagem e não um diagnóstico; a decisão final é do médico.",
}, ensure_ascii=False)


def montar_mensagens(f: Fatos, usar_few_shot: bool = True) -> list[dict]:
    """Monta a conversa enviada à LLM: system prompt, exemplo (opcional) e os dados do exame.

    O few-shot entra como um diálogo de exemplo (user -> assistant). A LLM imita o
    formato e o tom da resposta. Desligar (usar_few_shot=False) serve para medir o
    efeito do exemplo: é a comparação "sem few-shot x completo" da etapa 6.
    """
    mensagens = [{"role": "system", "content": SYSTEM_PROMPT}]
    if usar_few_shot:
        mensagens += [{"role": "user", "content": EXEMPLO_DADOS}, {"role": "assistant", "content": EXEMPLO_RESPOSTA}]
    mensagens.append({"role": "user", "content": f.bloco_dados()})
    return mensagens


def explicar(f: Fatos, cliente=None, config: ConfigLLM | None = None, usar_few_shot: bool = True) -> dict:
    """Chama a LLM e devolve {"explicacao": dict | None, "bruto": str, "tokens": int, "latencia_s": float}.

    Parâmetros:
        f: fatos do exame (saída de fatos()).
        cliente: cliente já criado (reaproveitar evita reabrir conexão); se None, cria um.
        config: modelo e temperatura; se None, lê do .env.
        usar_few_shot: inclui ou não o exemplo de resposta.

    Exemplo:
        r = explicar(fatos(pipe, exame, 0.38))
        r["explicacao"]["resumo"]
    """
    config = config or ConfigLLM()
    cliente = cliente or criar_cliente(config)
    inicio = time.perf_counter()
    # response_format json_object: o provedor força a saída a ser um JSON válido
    resposta = cliente.chat.completions.create(
        model=config.modelo, messages=montar_mensagens(f, usar_few_shot),
        temperature=config.temperatura, response_format={"type": "json_object"},
    )
    bruto = resposta.choices[0].message.content or ""
    latencia = time.perf_counter() - inicio
    try:
        explicacao = json.loads(bruto)
    except json.JSONDecodeError:
        # não levanta erro: "explicacao" None reprova nas checagens, e a API segue
        explicacao = None
    # tokens e latência vão para o log e para /metricas (custo e tempo da LLM)
    uso = getattr(resposta, "usage", None)
    tokens = getattr(uso, "total_tokens", 0) if uso else 0
    log.info("LLM %s | exame %s | %d tokens | %.2fs | json_ok=%s",
             config.modelo, f.id_exame, tokens, latencia, explicacao is not None)
    return {"explicacao": explicacao, "bruto": bruto, "tokens": tokens, "latencia_s": latencia}
