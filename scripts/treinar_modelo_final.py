"""Treina o modelo que a API vai servir e salva em models/modelo_triagem.joblib.

Uso:
    python scripts/treinar_modelo_final.py                                   # campeão da Fase 1
    python scripts/treinar_modelo_final.py --melhor-json reports/experimentos/demo_melhor.json   # vencedor do AG

O artefato guarda o pipeline treinado, o limiar e a descrição (lido pela API em src/api_triagem/app.py).
Treina só com o TREINO: a validação e o teste continuam intocados para a avaliação final.

Onde entra no TC: liga o item 1 ao item 2. O vencedor do AG (um JSON) vira o
arquivo que a API carrega. A API não conhece o AG: só lê este .joblib.
"""

import argparse
import json
import random

import joblib

from otimizacao_ag.cromossomo import ESPACO, Individuo, gene_aleatorio, individuo_fase1
from otimizacao_ag.fitness import montar_pipeline
from triagem_mama.config import PASTA_MODELOS
from triagem_mama.dados import carregar_dados, dividir_dados, separar_X_y

CAMINHO = PASTA_MODELOS / "modelo_triagem.joblib"


def individuo_do_json(caminho: str, colunas: list[str]) -> Individuo:
    """Reconstrói o indivíduo a partir do *_melhor.json salvo pelo AG.

    O JSON guarda os hiperparâmetros no formato do scikit-learn (ex.: C=0.378).
    Aqui fazemos o caminho inverso, de volta para os genes (ex.: lr_log10_C).

    Parâmetros:
        caminho: arquivo *_melhor.json (ex.: reports/experimentos/E1_pop10_mut_fraca_s2_melhor.json).
        colunas: nomes das 30 medidas, para refazer a máscara na ordem certa.
    """
    dados = json.loads(open(caminho, encoding="utf-8").read())
    rng = random.Random(0)
    genes = {nome: gene_aleatorio(nome, rng) for nome in ESPACO}  # genes inativos: qualquer valor
    hp, modelo = dados["hiperparametros"], dados["modelo"]
    if modelo == "lr":
        import math
        genes.update({"lr_log10_C": math.log10(hp["C"]), "lr_class_weight": hp["class_weight"]})
    elif modelo == "rf":
        genes.update({f"rf_{k}": v for k, v in hp.items()})
    else:
        genes.update({f"knn_{k}": v for k, v in hp.items()})
    genes["limiar"] = dados["limiar"]
    mascara = tuple(c in set(dados["features"]) for c in colunas)
    return Individuo(modelo=modelo, genes=genes, mascara=mascara)


def main():
    """Treina o modelo escolhido no conjunto de treino e salva o artefato da API."""
    p = argparse.ArgumentParser()
    p.add_argument("--melhor-json", help="arquivo *_melhor.json gerado pelo AG (padrão: campeão da Fase 1)")
    args = p.parse_args()

    X, y = separar_X_y(carregar_dados())
    d = dividir_dados(X, y)
    colunas = list(X.columns)
    ind = individuo_do_json(args.melhor_json, colunas) if args.melhor_json else individuo_fase1(colunas, random.Random(0))
    pipeline = montar_pipeline(ind, colunas).fit(d.X_treino, d.y_treino)

    PASTA_MODELOS.mkdir(parents=True, exist_ok=True)
    # O limiar vai junto com o pipeline: sem ele, a API usaria o 0,5 padrão do
    # predict() e perderia o ajuste que favorece o recall.
    joblib.dump({"pipeline": pipeline, "limiar": ind.genes["limiar"], "descricao": ind.descricao(),
                 "colunas_entrada": colunas}, CAMINHO)
    print(f"Salvo em {CAMINHO}: {ind.descricao()}")


if __name__ == "__main__":
    main()
