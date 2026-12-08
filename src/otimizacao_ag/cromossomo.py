"""Cromossomo do AG: como uma "configuração de modelo" vira um indivíduo.

Onde entra no TC: item 1 (otimizar os modelos da Fase 1 com algoritmo genético).
É a primeira peça do AG: antes de selecionar, cruzar ou mutar, é preciso decidir
o que é um indivíduo. Este arquivo define isso.

Um indivíduo carrega, ao mesmo tempo:
- o TIPO de modelo (gene categórico): Regressão Logística, Random Forest ou KNN;
- os hiperparâmetros de TODOS os modelos (só os do tipo escolhido são usados).
  Assim o cruzamento entre pais de tipos diferentes continua simples e sempre válido;
- uma MÁSCARA binária com as medidas (features) usadas;
- o LIMIAR de decisão (gene real).

Conceito da disciplina: codificação híbrida (Aula 3 de AG). Cada parte do
cromossomo usa o tipo de gene e o operador adequados (ver operadores.py).

Por que híbrido e não só o `C` da Regressão Logística? O modelo da Fase 1 já
estava quase no teto (recall 0,969 no teste). Mexer só no `C` deixaria pouco
espaço para ganho. Com máscara e limiar, o AG pode achar modelos mais simples
com o mesmo desempenho (decisão registrada em docs/adr/001-cromossomo-hibrido.md).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Espaço de busca. Cada gene: (tipo, opções ou limites)
#   "cat"   -> lista de opções
#   "int"   -> (mínimo, máximo)
#   "log"   -> (mínimo, máximo) do expoente em base 10 (ex.: C = 10**x)
#   "real"  -> (mínimo, máximo)
# ---------------------------------------------------------------------------
MODELOS = ["lr", "rf", "knn"]

ESPACO: dict[str, tuple[str, object]] = {
    # Regressão Logística
    # C varia de 0,001 a 100. Em escala log, a busca gasta o mesmo esforço em
    # cada ordem de grandeza (0,01 -> 0,1 pesa tanto quanto 10 -> 100).
    "lr_log10_C": ("log", (-3.0, 2.0)),
    "lr_class_weight": ("cat", [None, "balanced"]),
    # Random Forest
    "rf_n_estimators": ("int", (50, 300)),
    "rf_max_depth": ("int", (2, 20)),
    "rf_min_samples_leaf": ("int", (1, 10)),
    "rf_class_weight": ("cat", [None, "balanced"]),
    # KNN
    "knn_n_neighbors": ("int", (3, 25)),
    "knn_weights": ("cat", ["uniform", "distance"]),
    # Comum
    # Limiar abaixo de 0,5 de propósito: para não deixar passar maligno, aceitamos
    # mais alarmes falsos (o limiar da Fase 1 foi 0,33).
    "limiar": ("real", (0.10, 0.70)),
}


@dataclass
class Individuo:
    """Uma configuração candidata de modelo (um ponto do espaço de busca).

    Atributos:
        modelo: tipo ativo, "lr", "rf" ou "knn".
        genes: valor de TODOS os genes de ESPACO (os de outros modelos ficam "dormentes").
        mascara: uma posição por medida; True = a medida entra no modelo.
        fitness: nota dada pelo AvaliadorFitness (None até ser avaliado).
        detalhes: métricas extras da avaliação (F2, recall, precisão em CV).

    fitness e detalhes ficam fora da comparação (compare=False): dois indivíduos
    com os mesmos genes são "iguais", tenham ou não sido avaliados.
    """

    modelo: str
    genes: dict[str, object]
    mascara: tuple[bool, ...]
    fitness: float | None = field(default=None, compare=False)
    detalhes: dict = field(default_factory=dict, compare=False)

    def chave(self) -> tuple:
        """Identidade do indivíduo para o cache de fitness.

        Só entram os genes que mudam o resultado (os do modelo ativo + limiar + máscara).
        Valores reais são arredondados para o cache acertar mais.

        Exemplo: dois indivíduos "lr" iguais, mas com rf_n_estimators diferentes,
        têm a mesma chave. O gene da RF está dormente e não muda o treino.
        """
        ativos = {k: v for k, v in self.genes.items() if k.startswith(self.modelo + "_") or k == "limiar"}
        normalizados = tuple(sorted((k, round(v, 3) if isinstance(v, float) else v) for k, v in ativos.items()))
        return (self.modelo, normalizados, self.mascara)

    @property
    def n_features(self) -> int:
        """Quantas medidas o indivíduo usa (quantos True na máscara)."""
        return sum(self.mascara)

    def hiperparametros(self) -> dict:
        """Hiperparâmetros do modelo ativo, já no formato do scikit-learn.

        Exemplo: modelo "lr" com lr_log10_C = 0.0 -> {"C": 1.0, "class_weight": ...}.
        """
        g = self.genes
        if self.modelo == "lr":
            # o gene guarda o expoente; o scikit-learn quer o C de verdade
            return {"C": 10 ** g["lr_log10_C"], "class_weight": g["lr_class_weight"]}
        if self.modelo == "rf":
            return {"n_estimators": g["rf_n_estimators"], "max_depth": g["rf_max_depth"],
                    "min_samples_leaf": g["rf_min_samples_leaf"], "class_weight": g["rf_class_weight"]}
        return {"n_neighbors": g["knn_n_neighbors"], "weights": g["knn_weights"]}

    def descricao(self) -> str:
        """Resumo legível para logs e relatórios.

        Exemplo: "LR(C=0.378, class_weight=balanced) | 12 features | limiar 0.38".
        """
        hp = ", ".join(f"{k}={v:.3g}" if isinstance(v, float) else f"{k}={v}" for k, v in self.hiperparametros().items())
        return f"{self.modelo.upper()}({hp}) | {self.n_features} features | limiar {self.genes['limiar']:.2f}"


def gene_aleatorio(nome: str, rng: random.Random):
    """Sorteia um valor válido para o gene `nome`, respeitando o tipo dele em ESPACO.

    Parâmetros:
        nome: chave de ESPACO (ex.: "rf_max_depth").
        rng: gerador de números aleatórios. Recebido de fora para a execução ser
            reprodutível pela semente.
    Retorna: o valor sorteado (str/None, int ou float).
    """
    tipo, dominio = ESPACO[nome]
    if tipo == "cat":
        return rng.choice(dominio)
    if tipo == "int":
        return rng.randint(*dominio)
    return rng.uniform(*dominio)  # log e real


def individuo_aleatorio(n_features: int, rng: random.Random, prob_feature: float = 0.7) -> Individuo:
    """Cria um indivíduo totalmente aleatório para a população inicial.

    Parâmetros:
        n_features: tamanho da máscara (30 medidas no dataset).
        rng: gerador aleatório (reprodutível pela semente).
        prob_feature: chance de cada medida começar ligada.
    Retorna: um Individuo válido, com pelo menos 1 medida.
    """
    # 0,7: começa com ~21 de 30 medidas. É um meio-termo: nem tudo ligado
    # (sem chance de simplificar), nem pouco demais (modelos fracos no início).
    mascara = tuple(rng.random() < prob_feature for _ in range(n_features))
    if not any(mascara):
        # modelo sem nenhuma medida não treina: liga uma ao acaso
        mascara = tuple(i == rng.randrange(n_features) for i in range(n_features))
    return Individuo(
        modelo=rng.choice(MODELOS),
        genes={nome: gene_aleatorio(nome, rng) for nome in ESPACO},
        mascara=mascara,
    )


def individuo_fase1(colunas: list[str], rng: random.Random) -> Individuo:
    """Hotstart: o modelo campeão da Fase 1 como indivíduo.

    Regressão Logística, C=1, class_weight='balanced', sem perímetro/área (24 medidas), limiar 0,33.

    Por que colocar a Fase 1 na população inicial? Assim o AG parte de uma solução
    que já é boa. Com elitismo, o melhor nunca piora: no pior caso o AG empata com
    a Fase 1. Também serve de linha de base nos notebooks e no relatório.

    Parâmetros:
        colunas: nomes das 30 medidas, na ordem de X.
        rng: só preenche os genes dormentes (RF, KNN), que não afetam este LR.
    """
    genes = {nome: gene_aleatorio(nome, rng) for nome in ESPACO}
    # log10(C) = 0.0 equivale a C = 1
    genes.update({"lr_log10_C": 0.0, "lr_class_weight": "balanced", "limiar": 0.33})
    mascara = tuple(not c.startswith(("perimeter_", "area_")) for c in colunas)
    return Individuo(modelo="lr", genes=genes, mascara=mascara)
