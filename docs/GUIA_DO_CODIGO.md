# Guia do código: mapa para o grupo estudar

> Para quem é: todos os integrantes, antes de gravar o vídeo.
> Objetivo: cada pessoa saber **o que** cada arquivo faz, **por que** ele existe e
> **quais arquivos estudar** para o trecho do vídeo que vai apresentar.
>
> Todo arquivo `.py` de `src/` e `scripts/` começa com um cabeçalho que diz onde
> ele entra no TC e qual conceito da disciplina aplica. Os comentários `# 1) ...`
> dentro das funções seguem a ordem do algoritmo.

---

## 1. A história em 30 segundos

1. **Fase 1:** uma Regressão Logística (24 medidas, limiar 0,33) faz a triagem de câncer de mama.
2. **Item 1 do TC (AG):** um algoritmo genético procura uma configuração melhor (tipo de
   modelo, hiperparâmetros, quais medidas usar e o limiar). O vencedor usa **12 medidas** e,
   no teste, teve **recall 1,000 e 0 falsos negativos**, contra recall 0,969 e 1 falso negativo
   da Fase 1 (`reports/comparativo_teste.csv`).
3. **Item 2 do TC (escalabilidade e monitoramento):** o fitness roda em paralelo, o AG é
   registrado no MLflow, e o modelo é servido por uma API *stateless* que escala em réplicas
   (Docker + nginx, Kubernetes + HPA, Terraform na OCI).
4. **Item 3 do TC (LLM):** o Python calcula os números, e a LLM só redige a explicação para o
   médico. A qualidade é medida com 8 checagens automáticas + LLM como juiz.

Três ideias que aparecem em todo o código (vale decorar):

| Ideia | Por quê | Onde está |
|---|---|---|
| **F2, não accuracy** | Errar um câncer custa mais que um alarme falso; o F2 pesa o recall 2× | `fitness.py`, `modelagem.py`, ADR 002 |
| **Teste usado uma vez só** | Se o grupo reavaliar depois de olhar, passa a "escolher pelo teste" | `executar_tc.py` (trava `reports/TESTE_JA_AVALIADO.json`) |
| **LLM não calcula** | Os números vêm do Python; a LLM só traduz. Menos alucinação, tudo conferível | `explicador.py`, `avaliacao.py`, ADR 003 |

---

## 2. Mapa das pastas e arquivos

### `src/triagem_mama/`: a base herdada da Fase 1

| Arquivo | O que faz |
|---|---|
| `config.py` | Constantes únicas: caminhos, `SEED = 42`, classe positiva (`M`), proporções do split |
| `dados.py` | Carrega o CSV, remove colunas inúteis e divide em treino/validação/teste (70/15/15, estratificado) |
| `modelagem.py` | `criar_pipeline` (padronização + classificador), `criar_cv` (as 5 dobras fixas), `calcular_metricas`, grade do GridSearch da Fase 1 |

### `src/otimizacao_ag/`: o algoritmo genético (item 1) + MLflow (item 2)

| Arquivo | O que faz | Conceito da disciplina |
|---|---|---|
| `cromossomo.py` | Define o indivíduo: tipo de modelo + hiperparâmetros + máscara de medidas + limiar. Inclui o hotstart (Fase 1 como indivíduo) | Codificação híbrida |
| `operadores.py` | Seleção por torneio, cruzamento (uniforme e aritmético), mutação (gaussiana com limite, sorteio, bit flip) | Operadores genéticos |
| `fitness.py` | `fitness = F2 em CV − 0,02 × fração de medidas`, com cache e avaliação em paralelo (joblib) | Função de aptidão; paralelismo |
| `algoritmo.py` | O laço: avaliar → elitismo → seleção → cruzamento → mutação; parada por estagnação; histórico por geração | Ciclo do AG, elitismo |
| `rastreamento.py` | O mesmo AG, registrado no MLflow (parâmetros, métricas por geração, artefatos) | Experiment tracking |

### `src/interpretacao_llm/`: explicações para o médico (item 3)

| Arquivo | O que faz | Conceito da disciplina |
|---|---|---|
| `cliente.py` | Cliente único para qualquer LLM no formato da OpenAI (Groq, Gemini, Ollama...) + cliente falso para testes | Desacoplamento do provedor |
| `explicador.py` | `fatos()` calcula probabilidade, classe, faixa e fatores; `montar_mensagens()` monta o prompt; `explicar()` chama a LLM e lê o JSON | Prompt engineering (persona, regras, delimitadores, few-shot, JSON) |
| `avaliacao.py` | 8 checagens automáticas (ex.: números fiéis aos dados) + LLM como juiz (notas de 1 a 5) | Avaliação de LLM |

### `src/api_triagem/`: a API (item 2, com o item 3 no `/explicar`)

| Arquivo | O que faz |
|---|---|
| `app.py` | FastAPI com `/prever`, `/explicar`, `/metricas` e `/saude`. Carrega o modelo uma vez; não guarda estado da requisição (por isso escala em réplicas) |

### `scripts/`: o que se roda na linha de comando

| Arquivo | O que faz |
|---|---|
| `executar_tc.py` | O "maestro": etapas 0 a 7 (ambiente, testes, experimentos, seleção, teste final, modelo final, LLM, relatório) |
| `treinar_modelo_final.py` | Transforma o `*_melhor.json` do AG em `models/modelo_triagem.joblib`, que a API carrega |
| `benchmark_paralelismo.py` | Mede o ganho do fitness paralelo (speedup de 2,74× a 2,85×, `docs/relatorio_tecnico.md` seção 5.2) |
| `teste_carga.py` | Gera carga no `/prever` para o autoscaler criar réplicas |

### Infraestrutura (item 2)

| Arquivo / pasta | O que faz |
|---|---|
| `Dockerfile` | Imagem da API (Python slim + modelo + healthcheck em `/saude`) |
| `docker-compose.yml` | 3 réplicas **fixas** da API + nginx na porta 8080 |
| `deploy/nginx.conf` | Balanceador: reveza entre as réplicas e mostra qual atendeu (`X-Replica`) |
| `k8s/` | Kubernetes local: Deployment + Service (porta 8081) + **HPA** (1 a 4 réplicas por CPU). Guia em `k8s/README.md` |
| `infra/oci/` | Terraform para a Oracle Cloud: rede, Load Balancer, pool de VMs com autoscaling. Status em `infra/oci/README.md` |

### Notebooks, testes, resultados e documentos

| Pasta | O que tem |
|---|---|
| `notebooks/01-...` | AG passo a passo: linha de base da Fase 1, uma execução, comparação na validação, 3 experimentos |
| `notebooks/02-...` | LLM: prompt ingênuo × engenheirado, checagens e juiz |
| `notebooks/03-...` | Paralelismo, MLflow e API com `TestClient` |
| `tests/` | 17 funções de teste (36 casos com a parametrização) com LLM falsa: operadores válidos, cache, elitismo, paralelo = sequencial, MLflow, API, checagens da LLM |
| `reports/` | Tudo que foi gerado: `resultados.md` (resumo), `experimentos/`, `comparativo_teste.csv`, `llm_avaliacao.csv`, `figuras/`, `prints/` |
| `docs/` | `relatorio_tecnico.md`, `arquitetura.md`, `adr/` (4 decisões), `roteiro_video.md`, este guia |

---

## 3. Ordem de leitura recomendada

Leia nesta ordem; cada arquivo usa o anterior.

1. `README.md` e `docs/arquitetura.md`: visão geral.
2. `src/triagem_mama/config.py` → `dados.py` → `modelagem.py`: a base da Fase 1.
3. `src/otimizacao_ag/cromossomo.py`: o que é um indivíduo.
4. `src/otimizacao_ag/operadores.py`: como indivíduos geram filhos.
5. `src/otimizacao_ag/fitness.py`: como um indivíduo recebe nota.
6. `src/otimizacao_ag/algoritmo.py`: o laço que junta tudo.
7. `notebooks/01-ag-otimizacao-hiperparametros.ipynb`: o AG rodando.
8. `scripts/executar_tc.py`, etapas 2 a 4: experimentos, seleção e a trava do teste.
9. `src/otimizacao_ag/rastreamento.py` + `notebooks/03-...`: MLflow e paralelismo.
10. `src/interpretacao_llm/cliente.py` → `explicador.py` → `avaliacao.py` + `notebooks/02-...`.
11. `src/api_triagem/app.py` → `Dockerfile` → `docker-compose.yml` → `deploy/nginx.conf`.
12. `k8s/README.md` e `infra/oci/README.md`: escala automática.
13. `docs/adr/001` a `004`: o "porquê" de cada decisão, para responder perguntas.

Para estudar rápido (cerca de 1 hora): itens 1, 3, 5, 6, 8, 10 (só `explicador.py`) e 11 (só `app.py`).

---

## 4. Quem estuda o quê, por trecho do vídeo

Baseado em `docs/roteiro_video.md`. Preencham o nome de cada pessoa no roteiro. **Todos**
devem conhecer a seção 1 deste guia (as três ideias), porque perguntas podem vir sobre qualquer parte.

| Tempo | Trecho | Arquivos que quem apresenta precisa dominar | Perguntas que deve saber responder |
|---|---|---|---|
| 0:00–1:00 | Problema, Fase 1 e objetivo | `README.md`, `docs/relatorio_tecnico.md` (seção 1) | O que é o dataset? Qual era o modelo da Fase 1? |
| 1:00–2:30 | Arquitetura e protocolo | `docs/arquitetura.md`, `src/triagem_mama/dados.py`, `scripts/executar_tc.py` (cabeçalho e etapas 3–4) | Por que três conjuntos? Por que o teste é usado uma vez só? |
| 2:30–5:00 | Cromossomo e operadores | `cromossomo.py`, `operadores.py`, `algoritmo.py` (passo 6), ADR 001 | Por que híbrido e não só o `C`? Por que torneio? O que o elitismo garante? Para que serve o hotstart? |
| 5:00–6:30 | Experimentos rodando | `fitness.py`, `algoritmo.py`, `scripts/executar_tc.py` (etapa 2), ADR 002 | Por que F2? Por que a penalidade de 0,02? Como o cache e o paralelismo economizam tempo? |
| 6:30–8:30 | MLflow, convergência e diversidade | `rastreamento.py`, `notebooks/03-...`, `reports/figuras/convergencia_diversidade.png`, `scripts/benchmark_paralelismo.py` | O que é registrado por geração? Por que o E3 avalia mais e não ganha na validação (sobreajuste à CV)? |
| 8:30–9:30 | Escolha e comparativo no teste | `scripts/executar_tc.py` (`REGRA_SELECAO`, etapa 4), `reports/resultados.md` (seções 2 e 3), `reports/comparativo_teste.csv` | Qual é a regra de escolha e por que foi fixada antes? O que muda com 12 medidas em vez de 24? Por que o teste pequeno pede cautela? |
| 9:30–12:30 | API + LLM ao vivo | `src/api_triagem/app.py`, `explicador.py` (`fatos`, `SYSTEM_PROMPT`), `cliente.py`, `Dockerfile`, `docker-compose.yml`, `deploy/nginx.conf`, `k8s/README.md`, ADR 003 e 004 | Por que a LLM não calcula? O que acontece se a LLM cair? Por que a API é stateless e como isso permite réplicas? |
| 12:30–13:45 | Qualidade das explicações | `avaliacao.py`, `notebooks/02-...`, `reports/llm_avaliacao.csv` | Quais são as 8 checagens? Como se detecta um número inventado? Quais os limites do LLM-juiz? |
| 13:45–15:00 | Decisões, limitações e próximos passos | `docs/adr/`, `infra/oci/README.md`, `docs/relatorio_tecnico.md` (seção 7) | Por que Ollama local é uma opção para a LGPD? O que ficou de fora na nuvem e por quê? |

---

## 5. Comandos para rodar durante o estudo

Na pasta `tech-challenge/`, com o `.venv` ativado:

```bash
python -m pytest -q                                   # os testes (LLM falsa, sem internet)
python scripts/executar_tc.py ambiente                # confere a instalação
python scripts/executar_tc.py experimentos --rapido   # vê o AG rodando em 1–2 min (números não valem)
mlflow ui --backend-store-uri sqlite:///mlflow.db     # abre o MLflow em http://127.0.0.1:5000
uvicorn api_triagem.app:app --port 8000               # API em http://127.0.0.1:8000/docs
```

**Não** rode `python scripts/executar_tc.py teste-final --forcar-teste`: isso reavalia o teste
e quebra o protocolo. A trava `reports/TESTE_JA_AVALIADO.json` existe para impedir isso.
