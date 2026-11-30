"""Os operadores genéticos precisam SEMPRE gerar indivíduos válidos (Aula 3)."""

import random

import pytest

from otimizacao_ag.cromossomo import ESPACO, MODELOS, individuo_aleatorio, individuo_fase1
from otimizacao_ag.operadores import cruzamento, mutacao, selecao_torneio

N_FEATURES = 30


def assert_valido(ind):
    assert ind.modelo in MODELOS
    assert len(ind.mascara) == N_FEATURES
    assert any(ind.mascara), "precisa usar pelo menos 1 feature"
    for nome, (tipo, dominio) in ESPACO.items():
        valor = ind.genes[nome]
        if tipo == "cat":
            assert valor in dominio, nome
        else:
            minimo, maximo = dominio
            assert minimo <= valor <= maximo, f"{nome}={valor} fora de {dominio}"
            if tipo == "int":
                assert isinstance(valor, int), nome


@pytest.mark.parametrize("seed", range(20))
def test_cruzamento_e_mutacao_geram_individuos_validos(seed):
    rng = random.Random(seed)
    p1, p2 = individuo_aleatorio(N_FEATURES, rng), individuo_aleatorio(N_FEATURES, rng)
    filho = cruzamento(p1, p2, rng)
    assert_valido(filho)
    mutante = mutacao(filho, rng, prob_gene=1.0, intensidade=2.0, prob_bit=1.0, prob_modelo=1.0)
    assert_valido(mutante)


def test_mascara_vazia_e_corrigida():
    rng = random.Random(0)
    ind = individuo_aleatorio(N_FEATURES, rng)
    ind.mascara = (True,) + (False,) * (N_FEATURES - 1)
    # bit flip em tudo desligaria a única feature ligada
    mutante = mutacao(ind, rng, prob_gene=0, prob_bit=1.0, prob_modelo=0)
    assert sum(mutante.mascara) >= 1


def test_cruzamento_de_clones_gera_clone():
    rng = random.Random(1)
    pai = individuo_aleatorio(N_FEATURES, rng)
    filho = cruzamento(pai, pai, rng)
    assert filho.chave() == pai.chave()


def test_torneio_escolhe_o_melhor_quando_k_e_a_populacao_toda():
    rng = random.Random(2)
    pop = [individuo_aleatorio(N_FEATURES, rng) for _ in range(5)]
    for i, ind in enumerate(pop):
        ind.fitness = i
    assert selecao_torneio(pop, rng, k=5) is pop[-1]


def test_individuo_fase1_reproduz_o_campeao():
    colunas = [f"{m}_{s}" for s in ("mean", "se", "worst") for m in
               ("radius", "texture", "perimeter", "area", "smoothness", "compactness",
                "concavity", "concave points", "symmetry", "fractal_dimension")]
    ind = individuo_fase1(colunas, random.Random(0))
    assert ind.modelo == "lr"
    assert ind.n_features == 24
    assert ind.hiperparametros() == {"C": 1.0, "class_weight": "balanced"}
    assert ind.genes["limiar"] == pytest.approx(0.33)
