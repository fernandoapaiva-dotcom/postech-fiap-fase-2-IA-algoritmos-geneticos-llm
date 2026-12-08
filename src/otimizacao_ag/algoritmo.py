"""Laço do algoritmo genético, com logging e histórico por geração.

Onde entra no TC: item 1 (o AG em si) e item 2 (monitoramento: o histórico por
geração alimenta o log, os CSVs de reports/experimentos/ e o MLflow).

Conceito da disciplina: o ciclo clássico do AG (Aulas 3 e 5), com elitismo e
parada por estagnação.

Fluxo (Aula 3/5): população inicial -> avaliação -> [parada?] -> elitismo + seleção
-> cruzamento -> mutação -> nova geração.

Monitoramento (requisito do TC): cada geração é registrada no log e num CSV com
melhor/médio fitness, diversidade, avaliações reais (treinos), acertos de cache e tempo.
"""

from __future__ import annotations

import json
import logging
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from otimizacao_ag.cromossomo import Individuo, individuo_aleatorio, individuo_fase1
from otimizacao_ag.fitness import AvaliadorFitness
from otimizacao_ag.operadores import cruzamento, mutacao, selecao_torneio

log = logging.getLogger(__name__)


@dataclass
class ConfigAG:
    """Todos os parâmetros de uma execução do AG.

    Fica num objeto só para ser registrado inteiro no MLflow (rastreamento.py) e no
    JSON do melhor indivíduo. Assim cada resultado diz com que configuração foi obtido.

    Principais campos:
        tamanho_populacao, n_geracoes: tamanho da busca.
        prob_mutacao_gene, intensidade_mutacao, prob_mutacao_bit: força da mutação.
        tamanho_torneio: pressão seletiva (ver selecao_torneio).
        elitismo: quantos melhores passam intactos para a próxima geração.
        hotstart_fase1: coloca o campeão da Fase 1 na população inicial.
        paciencia: para se o melhor não melhorar por N gerações (None = nunca para antes).
        penalidade_features: peso da penalidade por número de medidas no fitness.
        seed: semente; mesma semente + mesma config = mesmo resultado.
    """

    nome: str = "experimento"
    tamanho_populacao: int = 20
    n_geracoes: int = 15
    prob_cruzamento: float = 0.9
    prob_mutacao_gene: float = 0.2
    intensidade_mutacao: float = 0.15
    prob_mutacao_bit: float = 0.05
    tamanho_torneio: int = 3
    elitismo: int = 2
    hotstart_fase1: bool = True
    paciencia: int | None = 8
    penalidade_features: float = 0.02
    n_jobs_fitness: int = 1          # indivíduos treinados em paralelo por geração (-1 = todos os núcleos)
    seed: int = 42


@dataclass
class ResultadoAG:
    """O que uma execução do AG devolve.

    Atributos:
        melhor: melhor indivíduo de TODAS as gerações (não só o da última).
        historico: uma linha por geração (as mesmas colunas do CSV).
        config: a ConfigAG usada.
        avaliacoes: treinos reais feitos (sem contar acertos de cache).
        tempo_total: tempo de relógio da execução, em segundos.
    """

    melhor: Individuo
    historico: pd.DataFrame
    config: ConfigAG
    avaliacoes: int
    tempo_total: float


def executar_ag(X_treino, y_treino, config: ConfigAG, pasta_saida: Path | None = None,
                ao_fim_da_geracao=None) -> ResultadoAG:
    """Roda o AG. `ao_fim_da_geracao(linha_do_historico)` é opcional (usado pelo rastreamento no MLflow).

    Parâmetros:
        X_treino, y_treino: SÓ o conjunto de treino. O AG nunca vê validação nem teste.
        config: parâmetros da execução.
        pasta_saida: se informada, grava o histórico (CSV) e o melhor (JSON) nela.
        ao_fim_da_geracao: função chamada com a linha do histórico de cada geração.
    Retorna: ResultadoAG com o melhor indivíduo e o histórico.

    Exemplo:
        res = executar_ag(d.X_treino, d.y_treino, ConfigAG(nome="demo", seed=1))
        print(res.melhor.descricao())
    """
    # Um único gerador com semente: a execução inteira é reprodutível
    rng = random.Random(config.seed)
    avaliar = AvaliadorFitness(X_treino, y_treino, config.penalidade_features, n_jobs=config.n_jobs_fitness)
    colunas = list(X_treino.columns)
    inicio = time.perf_counter()

    # 1) População inicial: aleatória, com o campeão da Fase 1 na posição 0 (hotstart)
    populacao = [individuo_aleatorio(len(colunas), rng) for _ in range(config.tamanho_populacao)]
    if config.hotstart_fase1:
        populacao[0] = individuo_fase1(colunas, rng)

    linhas, melhor_global, sem_melhora = [], None, 0
    log.info("Início '%s': %s", config.nome, asdict(config))

    for geracao in range(config.n_geracoes):
        t_geracao = time.perf_counter()
        avaliacoes_antes = avaliar.avaliacoes

        # 2) Avaliação: o fitness de cada indivíduo (cache + paralelo)
        avaliar.avaliar_lote(populacao)  # em paralelo se n_jobs_fitness != 1
        populacao.sort(key=lambda ind: ind.fitness, reverse=True)

        # 3) Guarda o melhor de todas as gerações e conta a estagnação.
        #    O 1e-9 evita contar como "melhora" uma diferença de arredondamento.
        melhor = populacao[0]
        if melhor_global is None or melhor.fitness > melhor_global.fitness + 1e-9:
            melhor_global, sem_melhora = melhor, 0
        else:
            sem_melhora += 1

        # 4) Monitoramento: uma linha por geração (log, CSV e MLflow).
        #    "individuos_unicos" mede a diversidade. Quando cai muito, a população
        #    convergiu e o AG passa a reavaliar cópias (por isso o cache ajuda).
        fitness = np.array([ind.fitness for ind in populacao])
        linha = {
            "geracao": geracao,
            "melhor_fitness": melhor.fitness,
            "media_fitness": fitness.mean(),
            "desvio_fitness": fitness.std(),
            "f2_cv_melhor": melhor.detalhes["f2_cv"],
            "recall_cv_melhor": melhor.detalhes["recall_cv"],
            "n_features_melhor": melhor.n_features,
            "modelo_melhor": melhor.modelo,
            "individuos_unicos": len({ind.chave() for ind in populacao}),
            "modelos_na_populacao": json.dumps({m: sum(i.modelo == m for i in populacao) for m in ("lr", "rf", "knn")}),
            "treinos_na_geracao": avaliar.avaliacoes - avaliacoes_antes,
            "tempo_geracao_s": time.perf_counter() - t_geracao,
        }
        linhas.append(linha)
        if ao_fim_da_geracao:
            ao_fim_da_geracao(linha)
        log.info("[%s] geração %02d | melhor %.4f | média %.4f | únicos %d | treinos %d | %.1fs | %s",
                 config.nome, geracao, linha["melhor_fitness"], linha["media_fitness"],
                 linha["individuos_unicos"], linha["treinos_na_geracao"], linha["tempo_geracao_s"],
                 melhor.descricao())

        # 5) Critérios de parada: estagnação (economiza treino quando não há
        #    progresso) ou última geração (não cria uma geração que não seria avaliada).
        if config.paciencia and sem_melhora >= config.paciencia:
            log.info("Parada por estagnação: %d gerações sem melhora", sem_melhora)
            break
        if geracao == config.n_geracoes - 1:
            break

        # 6) Nova geração.
        #    Elitismo: os melhores passam sem alteração, e o melhor fitness da
        #    população nunca piora de uma geração para a outra.
        nova = populacao[:config.elitismo]
        while len(nova) < config.tamanho_populacao:
            # 6a) seleção: dois torneios independentes escolhem os pais
            pai1 = selecao_torneio(populacao, rng, config.tamanho_torneio)
            pai2 = selecao_torneio(populacao, rng, config.tamanho_torneio)
            # 6b) cruzamento com probabilidade prob_cruzamento; senão o filho é cópia do pai1
            filho = cruzamento(pai1, pai2, rng) if rng.random() < config.prob_cruzamento else pai1
            # 6c) mutação sempre aplicada (cada gene decide se muta)
            filho = mutacao(filho, rng, config.prob_mutacao_gene, config.intensidade_mutacao,
                            config.prob_mutacao_bit)
            nova.append(filho)
        populacao = nova

    historico = pd.DataFrame(linhas)
    resultado = ResultadoAG(melhor_global, historico, config, avaliar.avaliacoes, time.perf_counter() - inicio)
    log.info("Fim '%s': %s | fitness %.4f | %d treinos em %.0fs", config.nome, melhor_global.descricao(),
             melhor_global.fitness, avaliar.avaliacoes, resultado.tempo_total)

    if pasta_saida:
        salvar_resultado(resultado, colunas, Path(pasta_saida))
    return resultado


def salvar_resultado(res: ResultadoAG, colunas: list[str], pasta: Path) -> None:
    """Grava o histórico (CSV) e o melhor indivíduo (JSON) para o relatório.

    Arquivos: <nome>_historico.csv e <nome>_melhor.json. O JSON é lido depois por
    scripts/treinar_modelo_final.py para reconstruir o modelo vencedor.
    """
    pasta.mkdir(parents=True, exist_ok=True)
    res.historico.to_csv(pasta / f"{res.config.nome}_historico.csv", index=False)
    melhor = res.melhor
    (pasta / f"{res.config.nome}_melhor.json").write_text(json.dumps({
        "config": asdict(res.config),
        "modelo": melhor.modelo,
        "hiperparametros": melhor.hiperparametros(),
        "limiar": melhor.genes["limiar"],
        "features": [c for c, usar in zip(colunas, melhor.mascara) if usar],
        "fitness": melhor.fitness,
        "metricas_cv": melhor.detalhes,
        "treinos": res.avaliacoes,
        "tempo_s": res.tempo_total,
    }, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
