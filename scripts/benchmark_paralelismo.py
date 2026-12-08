"""Mede o ganho do fitness paralelo (seção 5.2 do relatório técnico).

Roda a configuração E1 (população 10), seed 1, 5 gerações, com n_jobs_fitness=1 e com -1,
3 vezes cada (alternando a ordem), e imprime os tempos, a mediana e o speedup.
Usa SÓ os dados de treino. Não usa MLflow, não toca no conjunto de teste nem na trava
reports/TESTE_JA_AVALIADO.json.

Uso (na pasta tech-challenge/):
    python scripts/benchmark_paralelismo.py

Onde entra no TC: item 2 (escalabilidade). É a evidência numérica de que o
fitness em paralelo acelera o AG. O relatório registra speedup entre 2,74x e
2,85x (docs/relatorio_tecnico.md, seção 5.2).

Por que mediana de 3 repetições alternadas? A 1ª execução paralela paga a criação
do pool de processos, e o PC pode ter "ruído" de outros programas. Alternar a
ordem e usar a mediana reduz esses efeitos. Os dois modos devem chegar ao MESMO
melhor fitness: paralelizar muda o tempo, não a busca.
"""
import os, sys, time, statistics, json
from dataclasses import replace
from pathlib import Path

RAIZ = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[1])
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
from executar_tc import carregar_split, EXPERIMENTOS_AG  # noqa: E402
from otimizacao_ag.algoritmo import ConfigAG, executar_ag  # noqa: E402

# 1) Dados e configuração fixa (só o n_jobs muda entre os modos)
d = carregar_split()
X, y = d.X_treino, d.y_treino  # só treino
base = ConfigAG(nome="bench_E1_s1", n_geracoes=5, seed=1, **EXPERIMENTOS_AG["E1_pop10_mut_fraca"])

# 2) Mede: 1 = sequencial, -1 = todos os núcleos. Nas repetições pares o sequencial
#    vai primeiro; nas ímpares, o paralelo. Assim nenhum modo leva sempre a vantagem.
tempos = {1: [], -1: []}
melhores = {}
for rep in range(3):
    for nj in ((1, -1) if rep % 2 == 0 else (-1, 1)):
        t0 = time.perf_counter()
        res = executar_ag(X, y, replace(base, n_jobs_fitness=nj))
        tempos[nj].append(time.perf_counter() - t0)
        melhores[nj] = (round(res.melhor.fitness, 6), res.avaliacoes)
# 3) Resume: speedup = mediana sequencial / mediana paralela
med = {k: statistics.median(v) for k, v in tempos.items()}
print(json.dumps({"nucleos_logicos": os.cpu_count(), "linhas_treino": len(X),
                  "tempos_s": {str(k): [round(t, 2) for t in v] for k, v in tempos.items()},
                  "mediana_s": {str(k): round(v, 2) for k, v in med.items()},
                  "speedup": round(med[1] / med[-1], 2),
                  "melhor_fitness_e_avaliacoes": {str(k): v for k, v in melhores.items()}}, indent=1))
