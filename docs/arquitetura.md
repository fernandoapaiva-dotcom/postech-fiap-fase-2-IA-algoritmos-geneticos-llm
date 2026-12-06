# Arquitetura: Tech Challenge Fase 2 (Projeto 1)

> Rascunho para o relatório técnico. Os diagramas estão em Mermaid: o GitHub e o VS Code (com a extensão *Markdown Preview Mermaid*) desenham automaticamente.

## 1. Visão geral

```mermaid
flowchart LR
    subgraph Offline["Offline: otimização (item 1)"]
        D[(data.csv<br/>569 exames)] --> S[Split 70/15/15<br/>seed 42]
        S -->|treino| AG[Algoritmo genético<br/>população x gerações]
        AG -->|indivíduos da geração| FIT[[Fitness em paralelo<br/>F2 em CV 5 dobras<br/>joblib n_jobs]]
        FIT --> AG
        AG -->|parâmetros, métricas por geração,<br/>melhor indivíduo| ML[(MLflow<br/>tracking + artefatos)]
        AG -->|vencedor| VAL{Validação<br/>regra fixa}
        VAL -->|uma vez| TESTE[Teste final]
        VAL --> ART[modelo_triagem.joblib]
    end

    subgraph Online["Online: serviço (itens 2 e 3)"]
        LB[Balanceador] --> A1[API réplica 1]
        LB --> A2[API réplica 2]
        LB --> AN[API réplica N]
        A1 & A2 & AN -->|/explicar| LLM[(LLM via API<br/>Groq / OpenAI / Gemini<br/>ou Ollama local)]
        A1 & A2 & AN --> LOG[(Logs JSON<br/>/metricas)]
    end

    ART --> A1 & A2 & AN
    MED[Médico / sistema do hospital] --> LB
```

## 2. Componentes

| Componente | Código | Responsabilidade |
|---|---|---|
| Dados e pipelines da Fase 1 | `src/triagem_mama/` | carga, split estratificado, `ColumnTransformer` + classificador, métricas |
| Algoritmo genético | `src/otimizacao_ag/` | cromossomo híbrido, operadores, fitness com cache e em paralelo, laço com elitismo e parada por estagnação |
| Rastreamento | `src/otimizacao_ag/rastreamento.py` | cada execução vira um run no MLflow (parâmetros, métricas por geração e artefatos: histórico CSV e melhor indivíduo JSON; sem registro de modelo) |
| Explicação por LLM | `src/interpretacao_llm/` | fatos calculados em Python → prompt engenheirado → JSON → 8 checagens de qualidade |
| API | `src/api_triagem/app.py` | `/prever`, `/explicar`, `/metricas`, `/saude`; *stateless* |
| Empacotamento | `Dockerfile`, `docker-compose.yml`, `deploy/nginx.conf` | imagem mínima da API; demo de 3 réplicas com balanceador |

## 3. Monitoramento e logging (item 2)

| O quê | Onde | Para quê |
|---|---|---|
| Cada geração do AG: melhor/médio fitness, desvio, diversidade, treinos reais, tempo | log + CSV + **MLflow** (métricas com `step` = geração) | convergência, comparação dos experimentos, custo |
| Cada execução do AG: configuração completa, histórico por geração, melhor indivíduo | **MLflow** (params + artefatos CSV/JSON; sem Model Registry) | reprodutibilidade; o modelo final servido fica em `models/modelo_triagem.joblib` |
| Cada chamada da API: rota, classe prevista, latência, tokens da LLM | log JSON (stdout) | observabilidade; na nuvem, vai para Azure Monitor, CloudWatch ou Cloud Logging |
| Agregados por réplica: requisições, distribuição das classes, latência média e p95, tokens | `GET /metricas` | detectar *drift* (mudou a proporção de malignos?) e degradação |
| Qualidade das explicações | `interpretacao_llm/avaliacao.py` | nota por resposta; alertar se a nota média cair |

## 4. Escalabilidade (item 2)

**Duas cargas diferentes, duas estratégias:**

1. **Otimização (batch, CPU):** o fitness de cada indivíduo é independente, então a geração é *embarrassingly parallel*.
   - Local: `ConfigAG(n_jobs_fitness=-1)` usa todos os núcleos (medição em `scripts/benchmark_paralelismo.py`: entre 2,74× e 2,85× com 6 núcleos físicos / 12 lógicos, em duas rodadas de 3 repetições).
   - Nuvem (extra): cada geração vira um lote de *jobs* num cluster com mínimo de 0 nós (Azure ML `command` / *sweep*, Aula 3 de ML na Cloud). O cluster sobe com a demanda e desliga sozinho.
   - Limite: Lei de Amdahl. O laço do AG em si (seleção, cruzamento) é sequencial, mas leva milissegundos frente aos treinos.

2. **Serviço (online, HTTP):** a API é **stateless**, ou seja, o modelo é só leitura e não há sessão.
   - **Escala horizontal:** N réplicas idênticas atrás de um balanceador (demo: `docker compose up --build -d`, que sobe as 3 réplicas definidas em `deploy.replicas`). **Testado localmente:** 3 réplicas saudáveis, e as chamadas pelo nginx se distribuem entre elas, conforme o header `X-Replica` (relatório 5.3, prints 7–9). Para isso, o nginx precisa voltar a resolver o nome `api` no DNS do Docker (`resolver 127.0.0.11 valid=5s` + `proxy_pass` por variável). Sem isso, ele fixa uma única réplica ao ligar.
   - **Escala automática:** **demonstrada localmente com Kubernetes** (Docker Desktop, cluster kubeadm) e **HPA** (*Horizontal Pod Autoscaler*), com os manifestos em `k8s/`. O HPA mede a CPU a cada ~15 s e mantém de 1 a 4 réplicas, com alvo de 50% de CPU e janela de 2 min antes de reduzir. **Testado:** com 30 conexões por 5 min (`scripts/teste_carga.py`), a CPU foi de 2% para 399%, o HPA subiu de 1 para 4 réplicas (vazão de ~90 para ~260 requisições/s) e voltou para 1 depois da carga (relatório 5.3, prints 10–13). O máximo de 4 é limite do PC. Na nuvem, a mesma regra vira um Kubernetes gerenciado ou um serviço de contêineres com autoscaling (Azure Container Apps, Google Cloud Run, AWS ECS/Fargate).
   - **Ponto de atenção:** `/explicar` depende da LLM externa (latência de segundos e limite de requisições do provedor). Mitigações:
     - `/prever` não depende da LLM;
     - falha da LLM não derruba a previsão (já implementado);
     - cache de explicações por exame;
     - fila assíncrona, se o volume crescer.

## 5. Decisões (resumo dos ADRs em `docs/adr/`)

| ADR | Decisão | Motivo principal |
|---|---|---|
| 001 | Cromossomo híbrido (modelo + hiperparâmetros + máscara + limiar) | só o `C` da LR não deixaria espaço de ganho; a busca conjunta permite modelos mais simples |
| 002 | Fitness = F2 em CV − penalidade por número de features | mesma métrica da Fase 1 (falso negativo é o erro grave) + desempate por simplicidade |
| 003 | LLM via API compatível com OpenAI, configurável pelo `.env` | trocar de provedor sem mudar código; permite Ollama local se os dados não puderem sair do hospital |
| 004 | API stateless em contêiner + escala horizontal | caminho padrão para escala automática em qualquer nuvem |

## 6. Limitações conhecidas
- O fitness em CV fica **otimista** depois de centenas de avaliações nas mesmas dobras (visto no experimento E3). A escolha final é na validação, e o teste é usado uma vez.
- As métricas de `/metricas` são **por réplica e em memória**. Em produção, agregue pelos logs.
- As explicações foram avaliadas com checagens automáticas e uma LLM-juiz. **Não houve validação por médicos.**
- O Docker com 3 réplicas e a escala automática com Kubernetes + HPA foram testados **localmente** (máximo de 4 réplicas, limite do PC). A nuvem não foi testada: a OCI (Terraform em `infra/oci/`, TC-008 do `docs/ROADMAP.md`) ficou pendente por falta de capacidade ARM gratuita ("Out of host capacity").
