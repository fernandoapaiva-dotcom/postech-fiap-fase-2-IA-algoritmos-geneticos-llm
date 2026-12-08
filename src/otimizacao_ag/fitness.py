"""Função fitness: quão bom é um indivíduo (configuração de modelo) para a triagem.

Onde entra no TC: item 1 ("fitness baseada em métricas") e item 2 (escalabilidade:
a avaliação de uma geração roda em paralelo).

Conceito da disciplina: função de aptidão do AG (Aulas 3 e 5). É ela que diz ao
AG o que é "melhor". Todo o resto do algoritmo só compara esses números.

fitness = F2 (validação cruzada no treino) - penalidade * (fração de features usadas)

- F2 dá o dobro de peso ao recall, como na Fase 1 (deixar passar um maligno é o erro grave).
  Por que não accuracy? Errar um câncer custa muito mais caro que um alarme falso.
  A accuracy trata os dois erros como iguais.
- A penalidade pequena desempata a favor de modelos com menos medidas (mais simples de explicar).
- Usa as MESMAS dobras (criar_cv, seed 42) da Fase 1, então a comparação é justa.
- Resultados ficam em cache: o AG reavalia muitos indivíduos repetidos, e treinar é caro.
- Escalabilidade (item 2 do TC): avaliar_lote() treina os indivíduos de uma geração EM PARALELO
  (joblib). Cada indivíduo é independente, então o ganho cresce com o número de núcleos/máquinas.

Decisão registrada em docs/adr/002-fitness-f2-penalidade.md.
"""

from __future__ import annotations

import logging
import time

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import fbeta_score, precision_score, recall_score
from sklearn.model_selection import cross_val_predict
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline

from otimizacao_ag.cromossomo import Individuo
from triagem_mama.config import CLASSE_POSITIVA, SEED
from triagem_mama.modelagem import criar_cv, criar_pipeline

log = logging.getLogger(__name__)


def criar_classificador(ind: Individuo, n_jobs_modelo: int = -1):
    """Instancia o classificador do scikit-learn que o indivíduo descreve.

    Parâmetros:
        ind: indivíduo (o tipo vem de ind.modelo, os valores de ind.hiperparametros()).
        n_jobs_modelo: núcleos usados pela Random Forest (os outros modelos ignoram).
    Retorna: LogisticRegression, RandomForestClassifier ou KNeighborsClassifier, sem treinar.
    """
    hp = ind.hiperparametros()
    if ind.modelo == "lr":
        # max_iter alto: com C grande o otimizador demora a convergir e só daria aviso
        return LogisticRegression(max_iter=5000, random_state=SEED, **hp)
    if ind.modelo == "rf":
        return RandomForestClassifier(random_state=SEED, n_jobs=n_jobs_modelo, **hp)
    return KNeighborsClassifier(**hp)


def montar_pipeline(ind: Individuo, colunas: list[str], n_jobs_modelo: int = -1) -> Pipeline:
    """Pipeline completo (padronização + classificador) só com as medidas da máscara.

    Reaproveita criar_pipeline() da Fase 1: o pré-processamento é idêntico, e a
    comparação Fase 1 x AG fica justa.

    Parâmetros:
        ind: indivíduo a transformar em modelo.
        colunas: nomes das 30 medidas, na mesma ordem da máscara.
        n_jobs_modelo: repassado à Random Forest.
    Retorna: Pipeline do scikit-learn, ainda sem fit().
    """
    usadas = [c for c, usar in zip(colunas, ind.mascara) if usar]
    return criar_pipeline(criar_classificador(ind, n_jobs_modelo), usadas)


def prever_com_limiar(probabilidade_maligno: np.ndarray, limiar: float) -> np.ndarray:
    """Transforma probabilidade em classe usando o limiar do indivíduo (não o 0,5 padrão).

    Exemplo: prever_com_limiar(np.array([0.2, 0.4]), 0.33) -> array(["B", "M"]).
    """
    return np.where(probabilidade_maligno >= limiar, CLASSE_POSITIVA, "B")


def _avaliar(ind: Individuo, X: pd.DataFrame, y: pd.Series, penalidade: float, n_jobs_modelo: int):
    """Treina e avalia UM indivíduo. Função "pura" (sem estado), para poder rodar em outro processo."""
    inicio = time.perf_counter()
    colunas = list(X.columns)
    pipeline = montar_pipeline(ind, colunas, n_jobs_modelo)

    # 1) Probabilidades "fora da dobra": cada amostra do treino é prevista por um
    #    modelo que não a viu. Pedimos probabilidade (e não classe) porque o limiar
    #    faz parte do indivíduo e é aplicado depois.
    proba = cross_val_predict(pipeline, X, y, cv=criar_cv(), method="predict_proba")
    idx_maligno = list(sorted(y.unique())).index(CLASSE_POSITIVA)

    # 2) Probabilidade -> classe, com o limiar do próprio indivíduo
    y_prev = prever_com_limiar(proba[:, idx_maligno], ind.genes["limiar"])

    # 3) Nota = F2 - penalidade proporcional à fração de medidas usadas.
    #    Com penalidade 0,02, usar as 30 medidas custa só 0,02 de F2: o suficiente
    #    para desempatar a favor do modelo mais simples, sem trocar recall por simplicidade.
    f2 = fbeta_score(y, y_prev, beta=2, pos_label=CLASSE_POSITIVA)
    fitness = f2 - penalidade * ind.n_features / len(colunas)

    # 4) Métricas extras: não entram na nota, mas vão para o log, o CSV e o MLflow
    detalhes = {
        "f2_cv": f2,
        "recall_cv": recall_score(y, y_prev, pos_label=CLASSE_POSITIVA),
        "precisao_cv": precision_score(y, y_prev, pos_label=CLASSE_POSITIVA, zero_division=0),
        "n_features": ind.n_features,
    }
    return fitness, detalhes, time.perf_counter() - inicio


class AvaliadorFitness:
    """Avalia indivíduos com cache. Guarda quantas avaliações reais (treinos) foram feitas.

    n_jobs: quantos indivíduos treinar ao mesmo tempo em avaliar_lote() (1 = sequencial, -1 = todos os núcleos).
    Com n_jobs != 1, a Random Forest de cada indivíduo usa 1 núcleo, para não disputar CPU (oversubscription).

    Exemplo:
        avaliar = AvaliadorFitness(d.X_treino, d.y_treino)
        avaliar(individuo)          # preenche individuo.fitness e individuo.detalhes

    Recebe SÓ o treino: validação e teste nunca passam por aqui, então o AG não
    tem como "espiar" os dados usados na escolha final.
    """

    def __init__(self, X_treino: pd.DataFrame, y_treino: pd.Series, penalidade_features: float = 0.02,
                 n_jobs: int = 1):
        self.X = X_treino
        self.y = y_treino
        self.colunas = list(X_treino.columns)
        self.penalidade = penalidade_features
        self.n_jobs = n_jobs
        self.cache: dict[tuple, tuple[float, dict]] = {}
        self.avaliacoes = 0
        self.tempo_total = 0.0  # soma do tempo de treino de cada indivíduo (CPU), não o tempo de relógio

    def __call__(self, ind: Individuo) -> float:
        """Avalia um indivíduo só (atalho para avaliar_lote([ind])) e devolve o fitness."""
        self.avaliar_lote([ind])
        return ind.fitness

    def avaliar_lote(self, individuos: list[Individuo]) -> None:
        """Avalia todos os indivíduos; os que não estão no cache são treinados (em paralelo se n_jobs != 1)."""
        # 1) Separa o que precisa treinar: fora do cache e sem repetição no lote
        #    (elites e filhos iguais aos pais aparecem várias vezes).
        pendentes = {}
        for ind in individuos:
            chave = ind.chave()
            if chave not in self.cache and chave not in pendentes:
                pendentes[chave] = ind

        # 2) Treina os pendentes. Dá para paralelizar porque _avaliar não tem estado:
        #    cada indivíduo é independente dos outros.
        if pendentes:
            n_jobs_modelo = -1 if self.n_jobs == 1 else 1
            tarefas = (delayed(_avaliar)(ind, self.X, self.y, self.penalidade, n_jobs_modelo)
                       for ind in pendentes.values())
            if self.n_jobs == 1 or len(pendentes) == 1:
                # sequencial: executa cada tarefa direto, sem pagar o custo de abrir processos
                resultados = [t[0](*t[1], **t[2]) for t in tarefas]
            else:
                resultados = Parallel(n_jobs=self.n_jobs)(tarefas)
            # 3) Guarda no cache e atualiza os contadores de monitoramento
            for (chave, ind), (fitness, detalhes, duracao) in zip(pendentes.items(), resultados):
                self.cache[chave] = (fitness, detalhes)
                self.avaliacoes += 1
                self.tempo_total += duracao
                log.debug("avaliado %s -> fitness %.4f (%.2fs)", ind.descricao(), fitness, duracao)

        # 4) Todos (novos e repetidos) recebem a nota a partir do cache
        for ind in individuos:
            ind.fitness, ind.detalhes = self.cache[ind.chave()]
