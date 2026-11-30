"""Testes de integração curtos: fitness com cache e o AG rodando de ponta a ponta."""

import random

import pytest

from otimizacao_ag.algoritmo import ConfigAG, executar_ag
from otimizacao_ag.cromossomo import individuo_fase1
from otimizacao_ag.fitness import AvaliadorFitness
from triagem_mama.dados import carregar_dados, dividir_dados, separar_X_y


@pytest.fixture(scope="module")
def treino():
    X, y = separar_X_y(carregar_dados())
    d = dividir_dados(X, y)
    return d.X_treino, d.y_treino


def test_fitness_usa_cache(treino):
    X, y = treino
    avaliar = AvaliadorFitness(X, y)
    ind = individuo_fase1(list(X.columns), random.Random(0))
    f1 = avaliar(ind)
    f2 = avaliar(ind)
    assert f1 == f2
    assert avaliar.avaliacoes == 1
    assert 0 < ind.detalhes["f2_cv"] <= 1


def test_ag_nunca_piora_o_melhor_e_salva_historico(treino, tmp_path):
    X, y = treino
    cfg = ConfigAG(nome="teste", tamanho_populacao=6, n_geracoes=3, paciencia=None, seed=0)
    res = executar_ag(X, y, cfg, pasta_saida=tmp_path)
    melhores = res.historico["melhor_fitness"].tolist()
    assert melhores == sorted(melhores), "com elitismo, o melhor nunca piora"
    assert (tmp_path / "teste_historico.csv").exists()
    assert (tmp_path / "teste_melhor.json").exists()
    # o hotstart garante que o AG começa pelo menos tão bom quanto a Fase 1
    fase1 = AvaliadorFitness(X, y)(individuo_fase1(list(X.columns), random.Random(0)))
    assert res.melhor.fitness >= fase1 - 1e-9
