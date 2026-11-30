"""API de triagem (item 2 do TC: implantação, monitoramento e base para escalabilidade).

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

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format='{"t":"%(asctime)s","nivel":"%(levelname)s","msg":%(message)s}')
log = logging.getLogger("api_triagem")

CAMINHO_MODELO = os.getenv("MODELO_PATH", str(PASTA_MODELOS / "modelo_triagem.joblib"))
artefato = joblib.load(CAMINHO_MODELO)
PIPELINE, LIMIAR, COLUNAS = artefato["pipeline"], artefato["limiar"], artefato["colunas_entrada"]

app = FastAPI(title="Triagem de câncer de mama - apoio à decisão",
              description=f"Modelo: {artefato['descricao']}. **Não é diagnóstico: a decisão é do médico.**")
estatisticas = {"requisicoes": Counter(), "classes": Counter(), "latencias_ms": [], "tokens_llm": 0}


class Exame(BaseModel):
    id_exame: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    medidas: dict[str, float] = Field(description="As 30 medidas do núcleo celular (mesmos nomes do dataset)")


def _dataframe(exame: Exame) -> pd.DataFrame:
    faltando = [c for c in COLUNAS if c not in exame.medidas]
    if faltando:
        raise HTTPException(422, f"Medidas ausentes: {faltando[:5]}{'...' if len(faltando) > 5 else ''}")
    return pd.DataFrame([{c: exame.medidas[c] for c in COLUNAS}])


def _registrar(rota: str, classe: str, inicio: float, extra: str = "") -> float:
    ms = (time.perf_counter() - inicio) * 1000
    estatisticas["requisicoes"][rota] += 1
    estatisticas["classes"][classe] += 1
    estatisticas["latencias_ms"].append(ms)
    log.info('"rota=%s classe=%s latencia_ms=%.1f %s"', rota, classe, ms, extra)
    return ms


@app.post("/prever")
def prever(exame: Exame):
    inicio = time.perf_counter()
    f = fatos(PIPELINE, _dataframe(exame), LIMIAR, id_exame=exame.id_exame)
    ms = _registrar("prever", f.classe_prevista, inicio)
    return {"id_exame": f.id_exame, "probabilidade_maligno": round(f.probabilidade_maligno, 4),
            "limiar": LIMIAR, "classe_prevista": f.classe_prevista, "faixa": f.faixa,
            "fatores": f.fatores, "latencia_ms": round(ms, 1),
            "aviso": "Apoio à triagem. Não é diagnóstico; a decisão é do médico."}


@app.post("/explicar")
def explicar_exame(exame: Exame):
    inicio = time.perf_counter()
    f = fatos(PIPELINE, _dataframe(exame), LIMIAR, id_exame=exame.id_exame)
    try:
        r = explicar(f)
    except Exception as erro:  # LLM fora do ar não pode derrubar a previsão
        log.warning('"falha LLM: %s"', str(erro)[:200])
        r = {"explicacao": None, "tokens": 0}
    estatisticas["tokens_llm"] += r.get("tokens", 0)
    ms = _registrar("explicar", f.classe_prevista, inicio, f"tokens={r.get('tokens', 0)}")
    return {"id_exame": f.id_exame, "probabilidade_maligno": round(f.probabilidade_maligno, 4),
            "classe_prevista": f.classe_prevista, "faixa": f.faixa, "explicacao": r["explicacao"],
            "latencia_ms": round(ms, 1)}


@app.get("/metricas")
def metricas():
    lat = estatisticas["latencias_ms"]
    total = sum(estatisticas["classes"].values()) or 1
    return {
        "requisicoes": dict(estatisticas["requisicoes"]),
        "distribuicao_classes": {k: round(v / total, 3) for k, v in estatisticas["classes"].items()},
        "latencia_ms": {"media": round(float(np.mean(lat)), 1), "p95": round(float(np.percentile(lat, 95)), 1)} if lat else None,
        "tokens_llm": estatisticas["tokens_llm"],
    }


@app.get("/saude")
def saude():
    return {"status": "ok", "modelo": artefato["descricao"]}
