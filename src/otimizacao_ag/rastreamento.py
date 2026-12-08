"""Monitoramento e tracking do AG com MLflow (item 2 do TC).

Onde entra no TC: item 2 ("monitoramento e logging para tracking de desempenho").
Envolve executar_ag() sem mudar o algoritmo: só registra o que acontece.

Conceito da disciplina: experiment tracking (MLOps). Cada experimento fica
registrado com parâmetros, métricas e artefatos, e dá para comparar depois.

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

# Desliga uma dica que o MLflow imprime no console. Precisa vir ANTES do import do mlflow.
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow
import mlflow.sklearn

from otimizacao_ag.algoritmo import ConfigAG, ResultadoAG, executar_ag, salvar_resultado
from otimizacao_ag.fitness import montar_pipeline
from triagem_mama.config import RAIZ_PROJETO

# SQLite local: um arquivo só (mlflow.db), sem precisar de servidor
URI_PADRAO = f"sqlite:///{(RAIZ_PROJETO / 'mlflow.db').as_posix()}"
METRICAS_GERACAO = ("melhor_fitness", "media_fitness", "desvio_fitness", "f2_cv_melhor", "recall_cv_melhor",
                    "n_features_melhor", "individuos_unicos", "treinos_na_geracao", "tempo_geracao_s")


def configurar(experimento: str = "tc-fase2-ag", uri: str | None = None) -> None:
    """Aponta o MLflow para o banco certo e escolhe (ou cria) o experimento.

    Parâmetros:
        experimento: nome do experimento no MLflow.
        uri: tracking URI. Se omitido, usa a variável MLFLOW_TRACKING_URI ou o SQLite local.
    """
    uri = uri or os.getenv("MLFLOW_TRACKING_URI", URI_PADRAO)
    mlflow.set_tracking_uri(uri)
    # artefatos sempre em tech-challenge/mlruns, de qualquer pasta que o código seja chamado
    if uri == URI_PADRAO and mlflow.get_experiment_by_name(experimento) is None:
        mlflow.create_experiment(experimento, artifact_location=(RAIZ_PROJETO / "mlruns").as_uri())
    mlflow.set_experiment(experimento)


def executar_ag_rastreado(X_treino, y_treino, config: ConfigAG, registrar_modelo: str | None = None,
                          experimento: str = "tc-fase2-ag") -> ResultadoAG:
    """Mesmo executar_ag(), mas registrando tudo no MLflow.

    Parâmetros:
        X_treino, y_treino: só o treino (igual a executar_ag).
        config: parâmetros do AG (vão inteiros para os "params" do run).
        registrar_modelo: se informado, treina o melhor e o registra com esse nome
            no Model Registry. O fluxo do TC não usa; só o notebook 03 demonstra.
        experimento: nome do experimento no MLflow.
    Retorna: o mesmo ResultadoAG de executar_ag().
    """
    configurar(experimento)
    with mlflow.start_run(run_name=config.nome):
        # 1) parâmetros do run = a configuração inteira
        mlflow.log_params(asdict(config))
        mlflow.set_tag("fase", "2")

        # 2) métricas por geração: o AG chama esta função ao fim de cada geração.
        #    step = geração, e o MLflow desenha a curva de convergência sozinho.
        def registrar_geracao(linha: dict) -> None:
            mlflow.log_metrics({k: float(linha[k]) for k in METRICAS_GERACAO}, step=int(linha["geracao"]))

        res = executar_ag(X_treino, y_treino, config, ao_fim_da_geracao=registrar_geracao)

        # 3) métricas finais e uma tag legível com o melhor indivíduo
        melhor = res.melhor
        mlflow.log_metrics({"final_fitness": melhor.fitness, "final_f2_cv": melhor.detalhes["f2_cv"],
                            "final_recall_cv": melhor.detalhes["recall_cv"], "final_n_features": melhor.n_features,
                            "treinos_totais": res.avaliacoes, "tempo_total_s": res.tempo_total})
        mlflow.set_tag("melhor_individuo", melhor.descricao())

        # 4) artefatos: grava CSV/JSON numa pasta temporária e sobe para o MLflow
        with tempfile.TemporaryDirectory() as pasta:
            salvar_resultado(res, list(X_treino.columns), Path(pasta))
            mlflow.log_artifacts(pasta, artifact_path="resultado")

        # 5) opcional: registrar o modelo treinado no Model Registry
        if registrar_modelo:
            pipe = montar_pipeline(melhor, list(X_treino.columns)).fit(X_treino, y_treino)
            mlflow.sklearn.log_model(
                pipe, name="modelo", registered_model_name=registrar_modelo,
                input_example=X_treino.head(2),
                # skops (formato seguro) precisa saber que a árvore da RF é confiável
                skops_trusted_types=["sklearn.tree._tree.Tree"] if melhor.modelo == "rf" else None,
                metadata={"limiar": melhor.genes["limiar"], "descricao": melhor.descricao()},
            )
            # o limiar não faz parte do pipeline do scikit-learn: vai num JSON à parte
            mlflow.log_dict({"limiar": melhor.genes["limiar"], "modelo": melhor.modelo,
                             "hiperparametros": melhor.hiperparametros()}, "resultado/limiar.json")
    return res
