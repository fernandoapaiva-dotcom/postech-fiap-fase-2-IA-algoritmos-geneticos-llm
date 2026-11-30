"""Codificação do indivíduo (cromossomo híbrido) para otimizar os modelos da Fase 1.

Um indivíduo carrega, ao mesmo tempo:
- o TIPO de modelo (gene categórico): Regressão Logística, Random Forest ou KNN;
- os hiperparâmetros de TODOS os modelos (só os do tipo escolhido são usados).
  Assim o cruzamento entre pais de tipos diferentes continua simples e sempre válido;
- uma MÁSCARA binária com as medidas (features) usadas;
- o LIMIAR de decisão (gene real).

Aula 3: codificação híbrida = cada parte usa o tipo de gene e o operador adequados.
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
    "limiar": ("real", (0.10, 0.70)),
}


@dataclass
class Individuo:
    modelo: str
    genes: dict[str, object]
    mascara: tuple[bool, ...]
    fitness: float | None = field(default=None, compare=False)
    detalhes: dict = field(default_factory=dict, compare=False)

    def chave(self) -> tuple:
        """Identidade do indivíduo para o cache de fitness.

        Só entram os genes que mudam o resultado (os do modelo ativo + limiar + máscara).
        Valores reais são arredondados para o cache acertar mais.
        """
        ativos = {k: v for k, v in self.genes.items() if k.startswith(self.modelo + "_") or k == "limiar"}
        normalizados = tuple(sorted((k, round(v, 3) if isinstance(v, float) else v) for k, v in ativos.items()))
        return (self.modelo, normalizados, self.mascara)

    @property
    def n_features(self) -> int:
        return sum(self.mascara)

    def hiperparametros(self) -> dict:
        """Hiperparâmetros do modelo ativo, já no formato do scikit-learn."""
        g = self.genes
        if self.modelo == "lr":
            return {"C": 10 ** g["lr_log10_C"], "class_weight": g["lr_class_weight"]}
        if self.modelo == "rf":
            return {"n_estimators": g["rf_n_estimators"], "max_depth": g["rf_max_depth"],
                    "min_samples_leaf": g["rf_min_samples_leaf"], "class_weight": g["rf_class_weight"]}
        return {"n_neighbors": g["knn_n_neighbors"], "weights": g["knn_weights"]}

    def descricao(self) -> str:
        hp = ", ".join(f"{k}={v:.3g}" if isinstance(v, float) else f"{k}={v}" for k, v in self.hiperparametros().items())
        return f"{self.modelo.upper()}({hp}) | {self.n_features} features | limiar {self.genes['limiar']:.2f}"


def gene_aleatorio(nome: str, rng: random.Random):
    tipo, dominio = ESPACO[nome]
    if tipo == "cat":
        return rng.choice(dominio)
    if tipo == "int":
        return rng.randint(*dominio)
    return rng.uniform(*dominio)  # log e real


def individuo_aleatorio(n_features: int, rng: random.Random, prob_feature: float = 0.7) -> Individuo:
    mascara = tuple(rng.random() < prob_feature for _ in range(n_features))
    if not any(mascara):
        mascara = tuple(i == rng.randrange(n_features) for i in range(n_features))
    return Individuo(
        modelo=rng.choice(MODELOS),
        genes={nome: gene_aleatorio(nome, rng) for nome in ESPACO},
        mascara=mascara,
    )


def individuo_fase1(colunas: list[str], rng: random.Random) -> Individuo:
    """Hotstart: o modelo campeão da Fase 1 como indivíduo.

    Regressão Logística, C=1, class_weight='balanced', sem perímetro/área (24 medidas), limiar 0,33.
    """
    genes = {nome: gene_aleatorio(nome, rng) for nome in ESPACO}
    genes.update({"lr_log10_C": 0.0, "lr_class_weight": "balanced", "limiar": 0.33})
    mascara = tuple(not c.startswith(("perimeter_", "area_")) for c in colunas)
    return Individuo(modelo="lr", genes=genes, mascara=mascara)
