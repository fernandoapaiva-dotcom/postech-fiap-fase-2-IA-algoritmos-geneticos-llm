"""API de triagem (item 2 do TC: implantação, monitoramento e base para escalabilidade).

Onde entra no TC: item 2 (servir o modelo, monitorar, escalar) e item 3 (o
/explicar chama a LLM). É o que roda no Docker, no Kubernetes e na OCI.

Endpoints:
    POST /prever    -> probabilidade, classe e fatores (sem LLM, rápido)
    POST /explicar  -> o mesmo + explicação em linguagem natural (LLM, item 3)
    GET  /metricas  -> contadores de uso, latências e distribuição das classes (monitoramento)
    GET  /saude     -> verificação de vida (usada pelo orquestrador para reiniciar/escalar)

Rodar:
    python scripts/treinar_modelo_final.py
    uvicorn api_triagem.app:app --port 8000          # abra http://127.0.0.1:8000/docs

A API é STATELESS: o modelo é só leitura e nada da requisição fica guardado entre chamadas
(as métricas em memória são por réplica, só para observação). Por isso ela pode ser replicada
horizontalmente atrás de um balanceador, que é a base da escala automática (docs/arquitetura.md).
Exemplo: com 3 réplicas atrás do nginx, a 2ª chamada de um mesmo médico pode cair em
outra réplica, e o resultado é o mesmo (ADR 004).

Atenção: as docstrings dos endpoints aparecem no /docs (o FastAPI as usa como descrição).
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from collections import Counter

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from interpretacao_llm.explicador import explicar, fatos
from triagem_mama.config import PASTA_MODELOS

# Log em formato JSON (uma linha por evento): um coletor de logs (Loki, CloudWatch,
# OCI Logging) junta as linhas de todas as réplicas e consegue filtrar por campo.
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format='{"t":"%(asctime)s","nivel":"%(levelname)s","msg":%(message)s}')
log = logging.getLogger("api_triagem")

# O modelo é carregado UMA vez, ao subir o processo, e depois só é lido.
# Carregar por requisição seria lento; alterar em memória quebraria o "stateless".
# MODELO_PATH permite trocar o modelo sem mudar código (só a variável de ambiente).
CAMINHO_MODELO = os.getenv("MODELO_PATH", str(PASTA_MODELOS / "modelo_triagem.joblib"))
artefato = joblib.load(CAMINHO_MODELO)
PIPELINE, LIMIAR, COLUNAS = artefato["pipeline"], artefato["limiar"], artefato["colunas_entrada"]

app = FastAPI(title="Triagem de câncer de mama - apoio à decisão",
              description=f"Modelo: {artefato['descricao']}. **Não é diagnóstico: a decisão é do médico.**")
# Único estado em memória: contadores de observação. Não influenciam nenhuma resposta
# de /prever ou /explicar. Cada réplica tem os seus; o total vem dos logs.
estatisticas = {"requisicoes": Counter(), "classes": Counter(), "latencias_ms": [], "tokens_llm": 0}


class Exame(BaseModel):
    """Um exame enviado para triagem: identificador e as 30 medidas do núcleo celular."""

    id_exame: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    medidas: dict[str, float] = Field(description="As 30 medidas do núcleo celular (mesmos nomes do dataset)")


def _dataframe(exame: Exame) -> pd.DataFrame:
    # Recusa (422) se faltar medida, em vez de preencher com zero: um valor inventado
    # mudaria a probabilidade sem ninguém perceber.
    faltando = [c for c in COLUNAS if c not in exame.medidas]
    if faltando:
        raise HTTPException(422, f"Medidas ausentes: {faltando[:5]}{'...' if len(faltando) > 5 else ''}")
    # monta as colunas na MESMA ordem do treino; medidas extras são ignoradas
    return pd.DataFrame([{c: exame.medidas[c] for c in COLUNAS}])


def _registrar(rota: str, classe: str, inicio: float, extra: str = "") -> float:
    # Monitoramento: atualiza os contadores de /metricas e escreve a linha de log
    ms = (time.perf_counter() - inicio) * 1000
    estatisticas["requisicoes"][rota] += 1
    estatisticas["classes"][classe] += 1
    estatisticas["latencias_ms"].append(ms)
    log.info('"rota=%s classe=%s latencia_ms=%.1f %s"', rota, classe, ms, extra)
    return ms


@app.post("/prever")
def prever(exame: Exame):
    """Probabilidade de malignidade, classe prevista, faixa e fatores que mais pesaram.

    Não chama a LLM: responde em milissegundos. Apoio à triagem, não é diagnóstico.
    """
    inicio = time.perf_counter()
    f = fatos(PIPELINE, _dataframe(exame), LIMIAR, id_exame=exame.id_exame)
    ms = _registrar("prever", f.classe_prevista, inicio)
    return {"id_exame": f.id_exame, "probabilidade_maligno": round(f.probabilidade_maligno, 4),
            "limiar": LIMIAR, "classe_prevista": f.classe_prevista, "faixa": f.faixa,
            "fatores": f.fatores, "latencia_ms": round(ms, 1),
            "aviso": "Apoio à triagem. Não é diagnóstico; a decisão é do médico."}


@app.post("/explicar")
def explicar_exame(exame: Exame):
    """O mesmo resultado de /prever, mais uma explicação em linguagem natural gerada por LLM.

    Os números vêm do modelo; a LLM só redige. Se a LLM falhar, a previsão é
    devolvida com "explicacao" nula.
    """
    inicio = time.perf_counter()
    # 1) números calculados em Python, exatamente como no /prever
    f = fatos(PIPELINE, _dataframe(exame), LIMIAR, id_exame=exame.id_exame)
    # 2) a LLM só transforma os fatos em texto
    try:
        r = explicar(f)
    except Exception as erro:  # LLM fora do ar não pode derrubar a previsão
        log.warning('"falha LLM: %s"', str(erro)[:200])
        r = {"explicacao": None, "tokens": 0}
    # 3) monitoramento: tokens são o custo da LLM
    estatisticas["tokens_llm"] += r.get("tokens", 0)
    ms = _registrar("explicar", f.classe_prevista, inicio, f"tokens={r.get('tokens', 0)}")
    return {"id_exame": f.id_exame, "probabilidade_maligno": round(f.probabilidade_maligno, 4),
            "classe_prevista": f.classe_prevista, "faixa": f.faixa, "explicacao": r["explicacao"],
            "latencia_ms": round(ms, 1)}


@app.get("/metricas")
def metricas():
    """Uso desta réplica: requisições por rota, distribuição das classes, latência e tokens da LLM.

    Os valores são só da réplica que respondeu (cada réplica conta os seus).
    """
    lat = estatisticas["latencias_ms"]
    # "or 1" evita divisão por zero antes da primeira requisição
    total = sum(estatisticas["classes"].values()) or 1
    return {
        "requisicoes": dict(estatisticas["requisicoes"]),
        # Se a fração de "maligno" mudar muito por dias seguidos, pode ser drift
        # (outro equipamento ou outro perfil de pacientes): hora de reavaliar o modelo.
        "distribuicao_classes": {k: round(v / total, 3) for k, v in estatisticas["classes"].items()},
        # p95: 95% das requisições foram mais rápidas que isto (a média esconde os picos)
        "latencia_ms": {"media": round(float(np.mean(lat)), 1), "p95": round(float(np.percentile(lat, 95)), 1)} if lat else None,
        "tokens_llm": estatisticas["tokens_llm"],
    }


@app.get("/saude")
def saude():
    """Verificação de vida: responde "ok" e o modelo carregado.

    Usado pelo HEALTHCHECK do Docker, pelas probes do Kubernetes e pelo Load Balancer da OCI.
    """
    return {"status": "ok", "modelo": artefato["descricao"]}
