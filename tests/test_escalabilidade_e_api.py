"""Item 2: fitness em paralelo dá o mesmo resultado, MLflow registra o AG e a API responde."""

import random
import subprocess
import sys

import pytest

from otimizacao_ag.algoritmo import ConfigAG
from otimizacao_ag.cromossomo import individuo_aleatorio, individuo_fase1
from otimizacao_ag.fitness import AvaliadorFitness
from triagem_mama.config import PASTA_MODELOS, RAIZ_PROJETO
from triagem_mama.dados import carregar_dados, dividir_dados, separar_X_y


@pytest.fixture(scope="module")
def dados():
    X, y = separar_X_y(carregar_dados())
    return X, y, dividir_dados(X, y)


def test_fitness_paralelo_igual_ao_sequencial(dados):
    _, _, d = dados
    rng = random.Random(3)
    pop = [individuo_aleatorio(30, rng) for _ in range(4)]
    seq = AvaliadorFitness(d.X_treino, d.y_treino, n_jobs=1)
    par = AvaliadorFitness(d.X_treino, d.y_treino, n_jobs=2)
    clones = [type(i)(i.modelo, dict(i.genes), i.mascara) for i in pop]
    seq.avaliar_lote(pop)
    par.avaliar_lote(clones)
    assert [round(i.fitness, 10) for i in pop] == [round(i.fitness, 10) for i in clones]
    assert par.avaliacoes == len({i.chave() for i in pop})


def test_ag_rastreado_no_mlflow(dados, tmp_path, monkeypatch):
    import mlflow
    from otimizacao_ag.rastreamento import executar_ag_rastreado

    _, _, d = dados
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}")
    cfg = ConfigAG(nome="teste_mlflow", tamanho_populacao=4, n_geracoes=2, paciencia=None, seed=1)
    executar_ag_rastreado(d.X_treino, d.y_treino, cfg, registrar_modelo="teste_modelo", experimento="teste")
    runs = mlflow.search_runs(experiment_names=["teste"])
    assert len(runs) == 1 and runs["params.tamanho_populacao"][0] == "4"
    historico = mlflow.MlflowClient().get_metric_history(runs["run_id"][0], "melhor_fitness")
    assert [m.step for m in historico] == [0, 1]
    modelo = mlflow.pyfunc.load_model("models:/teste_modelo/1")
    assert len(modelo.predict(d.X_val.head(3))) == 3


def test_api_prever_explicar_metricas(dados, monkeypatch):
    if not (PASTA_MODELOS / "modelo_triagem.joblib").exists():
        subprocess.run([sys.executable, str(RAIZ_PROJETO / "scripts" / "treinar_modelo_final.py")], check=True)
    monkeypatch.setenv("LLM_PROVEDOR", "falso")
    from fastapi.testclient import TestClient
    from api_triagem.app import app

    X, y, _ = dados
    c = TestClient(app)
    r = c.post("/prever", json={"id_exame": "T1", "medidas": X.iloc[0].to_dict()})
    assert r.status_code == 200 and r.json()["classe_prevista"] in ("maligno", "benigno")
    assert "não é diagnóstico" in r.json()["aviso"].lower()
    assert c.post("/explicar", json={"medidas": X.iloc[1].to_dict()}).status_code == 200
    assert c.post("/prever", json={"medidas": {"radius_mean": 10}}).status_code == 422
    m = c.get("/metricas").json()
    assert m["requisicoes"]["prever"] >= 1 and m["latencia_ms"]["p95"] >= 0
    assert c.get("/saude").json()["status"] == "ok"
