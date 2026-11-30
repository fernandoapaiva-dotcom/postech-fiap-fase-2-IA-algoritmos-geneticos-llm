"""Monitoramento e tracking do AG com MLflow (item 2 do TC).

Cada execução do AG vira um "run" no MLflow com:
- parâmetros: toda a ConfigAG;
- métricas POR GERAÇÃO (step = geração): melhor/médio fitness, diversidade, treinos, tempo;
- métricas finais: fitness, F2/recall em CV do melhor;
- artefatos: histórico CSV e melhor indivíduo JSON.

Ou seja: tracking + artefatos, sem registro de modelo. No TC, nenhum modelo vai para o Model
Registry: o parâmetro `registrar_modelo` existe, mas `scripts/executar_tc.py` não o usa. O modelo
final servido pela API é gerado à parte e fica em `models/modelo_triagem.joblib`.

Ver os resultados:
    mlflow ui --backend-store-uri sqlite:///mlflow.db      (na pasta tech-challenge/)

No Azure ML / Databricks, basta apontar MLFLOW_TRACKING_URI para o workspace: o código é o mesmo.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow
import mlflow.sklearn

from otimizacao_ag.algoritmo import ConfigAG, ResultadoAG, executar_ag, salvar_resultado
from otimizacao_ag.fitness import montar_pipeline
from triagem_mama.config import RAIZ_PROJETO

URI_PADRAO = f"sqlite:///{(RAIZ_PROJETO / 'mlflow.db').as_posix()}"
METRICAS_GERACAO = ("melhor_fitness", "media_fitness", "desvio_fitness", "f2_cv_melhor", "recall_cv_melhor",
                    "n_features_melhor", "individuos_unicos", "treinos_na_geracao", "tempo_geracao_s")


def configurar(experimento: str = "tc-fase2-ag", uri: str | None = None) -> None:
    uri = uri or os.getenv("MLFLOW_TRACKING_URI", URI_PADRAO)
    mlflow.set_tracking_uri(uri)
    # artefatos sempre em tech-challenge/mlruns, de qualquer pasta que o código seja chamado
    if uri == URI_PADRAO and mlflow.get_experiment_by_name(experimento) is None:
        mlflow.create_experiment(experimento, artifact_location=(RAIZ_PROJETO / "mlruns").as_uri())
    mlflow.set_experiment(experimento)


def executar_ag_rastreado(X_treino, y_treino, config: ConfigAG, registrar_modelo: str | None = None,
                          experimento: str = "tc-fase2-ag") -> ResultadoAG:
    """Mesmo executar_ag(), mas registrando tudo no MLflow."""
    configurar(experimento)
    with mlflow.start_run(run_name=config.nome):
        mlflow.log_params(asdict(config))
        mlflow.set_tag("fase", "2")

        def registrar_geracao(linha: dict) -> None:
            mlflow.log_metrics({k: float(linha[k]) for k in METRICAS_GERACAO}, step=int(linha["geracao"]))

        res = executar_ag(X_treino, y_treino, config, ao_fim_da_geracao=registrar_geracao)

        melhor = res.melhor
        mlflow.log_metrics({"final_fitness": melhor.fitness, "final_f2_cv": melhor.detalhes["f2_cv"],
                            "final_recall_cv": melhor.detalhes["recall_cv"], "final_n_features": melhor.n_features,
                            "treinos_totais": res.avaliacoes, "tempo_total_s": res.tempo_total})
        mlflow.set_tag("melhor_individuo", melhor.descricao())

        with tempfile.TemporaryDirectory() as pasta:
            salvar_resultado(res, list(X_treino.columns), Path(pasta))
            mlflow.log_artifacts(pasta, artifact_path="resultado")

        if registrar_modelo:
            pipe = montar_pipeline(melhor, list(X_treino.columns)).fit(X_treino, y_treino)
            mlflow.sklearn.log_model(
                pipe, name="modelo", registered_model_name=registrar_modelo,
                input_example=X_treino.head(2),
                skops_trusted_types=["sklearn.tree._tree.Tree"] if melhor.modelo == "rf" else None,
                metadata={"limiar": melhor.genes["limiar"], "descricao": melhor.descricao()},
            )
            mlflow.log_dict({"limiar": melhor.genes["limiar"], "modelo": melhor.modelo,
                             "hiperparametros": melhor.hiperparametros()}, "resultado/limiar.json")
    return res
