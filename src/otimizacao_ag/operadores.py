"""Operadores genéticos: seleção, cruzamento e mutação do cromossomo híbrido.

Onde entra no TC: item 1. São os três operadores que o enunciado pede
("seleção, cruzamento e mutação"). O laço que os chama fica em algoritmo.py.

Conceitos da disciplina (Aulas 3 e 5 de AG):
- seleção por torneio;
- cruzamento uniforme e aritmético;
- mutação gaussiana com limite, sorteio de categoria e bit flip.

Cada tipo de gene usa o operador adequado:
- categórico / inteiro: cruzamento uniforme (herda de um dos pais);
- real / log: cruzamento aritmético (combinação linear com alpha aleatório);
- máscara binária: cruzamento uniforme gene a gene;
- mutação: gaussiana com limite (reais/inteiros), sorteio (categóricos) e bit flip (máscara).

Todos os operadores devolvem indivíduos VÁLIDOS: valores dentro dos limites e pelo menos 1 feature.
Isso evita gastar treino com um indivíduo que quebraria o scikit-learn.
"""

from __future__ import annotations

import random
from typing import Sequence

from otimizacao_ag.cromossomo import ESPACO, MODELOS, Individuo


def _limitar(valor, minimo, maximo):
    return max(minimo, min(maximo, valor))


def _garantir_feature(mascara: list[bool], rng: random.Random) -> tuple[bool, ...]:
    # cruzamento e mutação podem zerar a máscara; um modelo sem medidas não treina
    if not any(mascara):
        mascara[rng.randrange(len(mascara))] = True
    return tuple(mascara)


# ---------------------------------------------------------------------------
# Seleção
# ---------------------------------------------------------------------------
def selecao_torneio(populacao: Sequence[Individuo], rng: random.Random, k: int = 3) -> Individuo:
    """Sorteia k indivíduos e devolve o de MAIOR fitness (aqui o fitness é maximizado).

    Por que torneio e não roleta? O torneio só compara quem é melhor, sem usar o
    valor absoluto do fitness. Aqui os fitness são muito parecidos: o desvio na
    população fica entre 0,01 e 0,04 (reports/experimentos/*_historico.csv).
    Na roleta, todos teriam quase a mesma chance e a pressão seletiva sumiria.
    O `k` regula a pressão: k maior favorece mais os melhores.

    Parâmetros:
        populacao: indivíduos já avaliados (fitness preenchido).
        rng: gerador aleatório da execução.
        k: tamanho do torneio.
    Retorna: o vencedor do torneio (o próprio objeto, sem cópia).
    """
    return max(rng.sample(list(populacao), k), key=lambda ind: ind.fitness)


# ---------------------------------------------------------------------------
# Cruzamento
# ---------------------------------------------------------------------------
def cruzamento(pai1: Individuo, pai2: Individuo, rng: random.Random) -> Individuo:
    """Gera UM filho misturando os genes de dois pais.

    - Genes reais e log: cruzamento aritmético. O filho fica num ponto entre os
      dois pais, o que faz sentido para números contínuos (ex.: limiar 0,30 e
      0,40 -> algo entre os dois).
    - Categóricos e inteiros: uniforme (cara ou coroa para cada gene).
    - Máscara: uniforme, medida por medida.
    - Tipo de modelo: herdado de um dos pais ao acaso.

    Parâmetros:
        pai1, pai2: indivíduos escolhidos pela seleção.
        rng: gerador aleatório da execução.
    Retorna: um novo Individuo, ainda sem fitness.
    """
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

    A mutação é o que mantém a diversidade: sem ela, a população converge e para de
    explorar. Os 3 experimentos do TC variam justamente prob_gene e intensidade
    (scripts/executar_tc.py, EXPERIMENTOS_AG).

    Retorna: um NOVO Individuo (o original não é alterado, pois pode ser elite).
    """
    genes = dict(ind.genes)
    for nome, (tipo, dominio) in ESPACO.items():
        if rng.random() >= prob_gene:
            continue
        if tipo == "cat":
            genes[nome] = rng.choice(dominio)
        else:
            minimo, maximo = dominio
            # Passo gaussiano proporcional ao intervalo: a mesma `intensidade` vale
            # para o limiar (0,1 a 0,7) e para n_estimators (50 a 300).
            novo = genes[nome] + rng.gauss(0, intensidade * (maximo - minimo))
            # "com limite": se o passo sair do intervalo, encosta na borda
            novo = _limitar(novo, minimo, maximo)
            genes[nome] = int(round(novo)) if tipo == "int" else novo

    mascara = [(not m) if rng.random() < prob_bit else m for m in ind.mascara]
    modelo = rng.choice(MODELOS) if rng.random() < prob_modelo else ind.modelo
    return Individuo(modelo=modelo, genes=genes, mascara=_garantir_feature(mascara, rng))
