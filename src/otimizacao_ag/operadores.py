"""Operadores genéticos para o cromossomo híbrido (Aulas 3 e 5).

Cada tipo de gene usa o operador adequado:
- categórico / inteiro: cruzamento uniforme (herda de um dos pais);
- real / log: cruzamento aritmético (combinação linear com alpha aleatório);
- máscara binária: cruzamento uniforme gene a gene;
- mutação: gaussiana com limite (reais/inteiros), sorteio (categóricos) e bit flip (máscara).

Todos os operadores devolvem indivíduos VÁLIDOS: valores dentro dos limites e pelo menos 1 feature.
"""

from __future__ import annotations

import random
from typing import Sequence

from otimizacao_ag.cromossomo import ESPACO, MODELOS, Individuo


def _limitar(valor, minimo, maximo):
    return max(minimo, min(maximo, valor))


def _garantir_feature(mascara: list[bool], rng: random.Random) -> tuple[bool, ...]:
    if not any(mascara):
        mascara[rng.randrange(len(mascara))] = True
    return tuple(mascara)


# ---------------------------------------------------------------------------
# Seleção
# ---------------------------------------------------------------------------
def selecao_torneio(populacao: Sequence[Individuo], rng: random.Random, k: int = 3) -> Individuo:
    """Sorteia k indivíduos e devolve o de MAIOR fitness (aqui o fitness é maximizado)."""
    return max(rng.sample(list(populacao), k), key=lambda ind: ind.fitness)


# ---------------------------------------------------------------------------
# Cruzamento
# ---------------------------------------------------------------------------
def cruzamento(pai1: Individuo, pai2: Individuo, rng: random.Random) -> Individuo:
    genes = {}
    for nome, (tipo, _) in ESPACO.items():
        a, b = pai1.genes[nome], pai2.genes[nome]
        if tipo in ("real", "log"):
            alpha = rng.random()
            genes[nome] = alpha * a + (1 - alpha) * b  # aritmético
        else:
            genes[nome] = a if rng.random() < 0.5 else b  # uniforme
    mascara = [m1 if rng.random() < 0.5 else m2 for m1, m2 in zip(pai1.mascara, pai2.mascara)]
    return Individuo(
        modelo=pai1.modelo if rng.random() < 0.5 else pai2.modelo,
        genes=genes,
        mascara=_garantir_feature(mascara, rng),
    )


# ---------------------------------------------------------------------------
# Mutação
# ---------------------------------------------------------------------------
def mutacao(ind: Individuo, rng: random.Random, prob_gene: float = 0.2, intensidade: float = 0.15,
            prob_bit: float = 0.05, prob_modelo: float = 0.1) -> Individuo:
    """Muta cada gene com probabilidade `prob_gene`.

    `intensidade` = desvio padrão da mutação gaussiana, como fração do intervalo do gene.
    `prob_bit`    = chance de cada feature da máscara ser ligada/desligada.
    `prob_modelo` = chance de trocar o tipo de modelo (mudança grande, então é mais rara).
    """
    genes = dict(ind.genes)
    for nome, (tipo, dominio) in ESPACO.items():
        if rng.random() >= prob_gene:
            continue
        if tipo == "cat":
            genes[nome] = rng.choice(dominio)
        else:
            minimo, maximo = dominio
            novo = genes[nome] + rng.gauss(0, intensidade * (maximo - minimo))
            novo = _limitar(novo, minimo, maximo)
            genes[nome] = int(round(novo)) if tipo == "int" else novo

    mascara = [(not m) if rng.random() < prob_bit else m for m in ind.mascara]
    modelo = rng.choice(MODELOS) if rng.random() < prob_modelo else ind.modelo
    return Individuo(modelo=modelo, genes=genes, mascara=_garantir_feature(mascara, rng))
