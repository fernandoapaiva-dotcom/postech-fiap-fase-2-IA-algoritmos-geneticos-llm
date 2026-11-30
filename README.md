# Tech Challenge Fase 2 — Projeto 1: otimização dos modelos de diagnóstico

> **Status: rascunho de estudo.** Os três itens técnicos têm código e testes (36 testes, sem internet):
> - **Item 1 (algoritmo genético):** funcionando, com 3 experimentos × 3 sementes.
> - **Item 2 (monitoramento e escalabilidade):** MLflow, fitness em paralelo, API stateless, Docker e documentação de arquitetura com ADRs.
> - **Item 3 (LLM):** pronto. Falta rodar com uma LLM de verdade e colocar a tabela de qualidade no relatório.
>
> Ainda faltam o **relatório técnico** e o **vídeo**.

Continuação do [projeto da Fase 1](https://github.com/whoame042/postech-fiap-fase-1-IA-foundations) (triagem de câncer de mama). Aqui, um **algoritmo genético** substitui o `GridSearchCV` e busca, ao mesmo tempo, o tipo de modelo, os hiperparâmetros, as medidas usadas e o limiar de decisão.

## Estrutura
| Caminho | Conteúdo |
|---|---|
| `src/triagem_mama/` | Pacote da Fase 1, copiado sem mudanças (dados, split, pipelines, métricas) |
| `src/otimizacao_ag/cromossomo.py` | Codificação híbrida: modelo (LR/RF/KNN) + hiperparâmetros + máscara de 30 features + limiar |
| `src/otimizacao_ag/operadores.py` | Torneio, cruzamento (uniforme + aritmético) e mutação (gaussiana com limite + bit flip) |
| `src/otimizacao_ag/fitness.py` | F2 em CV de 5 dobras no treino − penalidade por nº de features, com cache |
| `src/otimizacao_ag/algoritmo.py` | Laço do AG com elitismo, hotstart (campeão da Fase 1), parada por estagnação, log e CSV/JSON por geração |
| `src/interpretacao_llm/` | Item 3: cliente de LLM pelo `.env`, explicador (fatos em Python + prompt em JSON) e avaliação (8 checagens + LLM como juiz) |
| `notebooks/02-llm-explicacao-resultados.ipynb` | Prompt ingênuo × engenheirado em 5 casos da validação, com tabela de qualidade (precisa do `.env`) |
| `src/otimizacao_ag/rastreamento.py` | Item 2: cada execução do AG no MLflow (parâmetros, métricas por geração, artefatos, modelo registrado) |
| `src/api_triagem/app.py` | Item 2: API `/prever`, `/explicar`, `/metricas`, `/saude` (stateless, logs JSON) |
| `scripts/treinar_modelo_final.py` | gera `models/modelo_triagem.joblib` (campeão da Fase 1 ou vencedor do AG) |
| `Dockerfile`, `docker-compose.yml`, `deploy/nginx.conf` | Item 2: imagem da API + demo de 3 réplicas com balanceador |
| `docs/arquitetura.md`, `docs/adr/` | Item 2: diagrama (Mermaid), monitoramento, escalabilidade e 4 decisões |
| `notebooks/03-monitoramento-escalabilidade-api.ipynb` | fitness paralelo (ganho medido), runs no MLflow, API sob carga |
| `notebooks/01-ag-otimizacao-hiperparametros.ipynb` | Linha de base, execução, comparação na validação e 3 experimentos × 3 sementes (~7 min) |
| `tests/` | 36 testes: operadores do AG, cache, elitismo, AG ponta a ponta, fitness paralelo = sequencial, MLflow, API e item 3, todos sem internet |
| `reports/experimentos/` | Histórico (CSV) e melhor indivíduo (JSON) de cada execução |
| `data/raw/data.csv` | Mesmo dataset da Fase 1 |

## Como executar
```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt   # instala dependências + este pacote (src/) em modo editável
pytest                            # ~20 s, sem internet
mlflow ui --backend-store-uri sqlite:///mlflow.db   # depois de rodar os notebooks 01/03
uvicorn api_triagem.app:app --port 8000             # API em http://127.0.0.1:8000/docs
copy .env.exemplo .env            # e coloque a chave da LLM (item 3)
```
Abra o notebook no VS Code e selecione o kernel `.venv`.

## Rodar o Tech Challenge inteiro
```bash
python scripts/executar_tc.py tudo          # experimentos -> escolha -> teste -> modelo -> LLM -> reports/resultados.md
python scripts/executar_tc.py tudo --rapido # só para conferir o fluxo (~1 min)
```
No VS Code: **Ctrl + Shift + B** (task `TC ★ Rodar TUDO`). O passo a passo completo está em `../GUIA-PASSO-A-PASSO.md`, Parte 4.

### Resultados de referência (rodada completa, 2 núcleos, ~4 min)
| Modelo | Medidas | Recall (teste) | F2 (teste) | FN | FP |
|---|---|---|---|---|---|
| Fase 1 (GridSearch + limiar) | 24 | 0,969 | 0,969 | 1 | 1 |
| AG: E1, semente 2 (LR, C = 0,378, limiar 0,38) | **12** | **1,000** | **0,988** | **0** | 2 |

Com metade das medidas, o AG não deixou passar malignos no teste, ao custo de 1 falso positivo a mais. São 32 malignos, então a diferença é de 1 exame. Os detalhes, as 9 execuções e as figuras saem em `reports/resultados.md`.

## Pendências
- [ ] Item 2: testar `docker compose up` no PC de vocês (TC-001) e, se quiserem o extra, implantar na OCI (Oracle Cloud), conforme o TC-008 em `docs/ROADMAP.md`.
- [ ] Item 3: rodar o notebook 02 com uma LLM real e colocar a tabela de qualidade no relatório.
- [ ] Relatório técnico (`docs/relatorio_tecnico.md`) e vídeo (`docs/roteiro_video.md`); checklist em `docs/checklist_entrega.md`.
