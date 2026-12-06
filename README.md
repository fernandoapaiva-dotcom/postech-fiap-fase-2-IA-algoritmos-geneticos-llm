# Tech Challenge Fase 2: otimização de modelos de diagnóstico com algoritmos genéticos e LLM

**FIAP Pós Tech · IA para Devs · Fase 2 · Projeto 1 (Otimização de Modelos de Diagnóstico)**

| | |
|---|---|
| 📄 **Relatório técnico** | [`docs/relatorio_tecnico.md`](docs/relatorio_tecnico.md) (o PDF entregue é gerado a partir dele) |
| 🎬 **Vídeo de demonstração** | [PREENCHER: link do YouTube/Vimeo, não listado] |
| 🗺️ **Tarefas e prazos do grupo** | [`docs/ROADMAP.md`](docs/ROADMAP.md) |
| 🔙 **Fase 1 (projeto de origem)** | [postech-fiap-fase-1-IA-foundations](https://github.com/whoame042/postech-fiap-fase-1-IA-foundations) |

> ⚕️ **Aviso:** este sistema é um **apoio à triagem** feito para fins acadêmicos. Ele **não faz diagnóstico**: a decisão é sempre do médico.

---

## 👥 Integrantes

| Nome | RM | GitHub |
|---|---|---|
| Fernando Machado Aragão | [PREENCHER] | [@fernandoapaiva-dotcom](https://github.com/fernandoapaiva-dotcom) |
| Juliano Sebastião Dutra | [PREENCHER] | [@JulianoDutra](https://github.com/JulianoDutra) |
| Mikael Maia | [PREENCHER] | [@mikael717](https://github.com/mikael717) |
| [PREENCHER] | [PREENCHER] | [@almeidadevops042](https://github.com/almeidadevops042) |
| [PREENCHER] | [PREENCHER] | [@MrMondragon](https://github.com/MrMondragon) |

---

## Sumário

1. [O desafio, em uma página](#1-o-desafio-em-uma-página)
2. [Resultados principais](#2-resultados-principais)
3. [Como atendemos cada requisito do Tech Challenge](#3-como-atendemos-cada-requisito-do-tech-challenge)
4. [Glossário (leia antes do código)](#4-glossário-leia-antes-do-código)
5. [Como a solução funciona](#5-como-a-solução-funciona)
6. [Estrutura do repositório](#6-estrutura-do-repositório)
7. [Como executar, passo a passo](#7-como-executar-passo-a-passo)
8. [Desafios enfrentados e soluções](#8-desafios-enfrentados-e-soluções)
9. [Limitações (com honestidade)](#9-limitações-com-honestidade)
10. [Como o grupo trabalha neste repositório](#10-como-o-grupo-trabalha-neste-repositório)
11. [Referências](#11-referências)

---

## 1. O desafio, em uma página

**O cenário do enunciado:** na Fase 1, o grupo criou um modelo de machine learning que apoia a **triagem de câncer de mama** num hospital universitário. Ele usa o dataset *Breast Cancer Wisconsin (Diagnostic)*: 569 exames, cada um com 30 medidas do núcleo celular. O campeão foi uma **Regressão Logística com 24 medidas**, escolhida por um `GridSearchCV`.

**O que a Fase 2 pede (Projeto 1):**
1. **Otimizar** esse modelo com um **algoritmo genético**.
2. Garantir **escalabilidade, monitoramento e documentação** da solução.
3. Usar uma **LLM** para transformar o resultado numérico em uma **explicação útil para o médico**.

**O que construímos:**
- Um algoritmo genético (AG) que busca **ao mesmo tempo** o tipo de modelo, os hiperparâmetros, **quais medidas usar** e o **limiar de decisão**.
- Cada execução do AG registrada no **MLflow**.
- O modelo vencedor servido por uma **API (FastAPI)**, que roda em **3 réplicas atrás de um balanceador nginx** com Docker.
- Uma LLM (via Groq) que **explica o resultado em português** para o médico, com avaliação automática da qualidade dessas explicações.

---

## 2. Resultados principais

**Comparativo no conjunto de teste** (avaliado **uma única vez**; veja a seção 5):

| Modelo | Medidas usadas | Recall (maligno) | F2 | Falsos negativos | Falsos positivos |
|---|---|---|---|---|---|
| Fase 1 (GridSearch + limiar) | 24 | 0,969 | 0,969 | 1 | 1 |
| **AG (Fase 2): E1, semente 2** | **12** | **1,000** | **0,988** | **0** | 2 |

**Como ler esse resultado:**
- O modelo otimizado **não deixou passar nenhum câncer** no teste e usa **metade das medidas**, o que deixa o modelo mais simples de explicar.
- O custo foi **1 falso positivo a mais**. Na triagem, trocar um câncer não detectado por um exame extra é a escolha certa.
- **Cuidado com a conclusão:** o teste tem 32 casos malignos, e a diferença é de **1 exame**. É uma melhora pequena, **não estatisticamente conclusiva**.

**Outros números:**
- **Paralelismo:** a avaliação da população ficou **2,74× a 2,85× mais rápida** com todos os núcleos (6 físicos, 12 lógicos), medido com `scripts/benchmark_paralelismo.py`.
- **LLM:** 100% de acerto nas 8 checagens automáticas, nas duas variantes de prompt. O LLM-juiz deu notas de 4,9 a 5 (de 5).
- **API:** o `/prever` responde em cerca de 10 ms. O `/explicar` leva de 2 a 3 s, porque espera a LLM.

Todas as tabelas, os gráficos e as 9 execuções estão em [`reports/resultados.md`](reports/resultados.md).

---

## 3. Como atendemos cada requisito do Tech Challenge

Cada linha é um requisito do enunciado oficial e diz **onde ele está atendido**.

Legenda: ✅ atendido · ⚠️ atendido com ressalva (explicada) · ➖ opcional, não feito.

### Requisito 1: otimização via algoritmos genéticos

| Requisito do enunciado | Como atendemos | Onde está |
|---|---|---|
| Implementar AG para otimizar hiperparâmetros dos modelos do Módulo 1 | O AG parte do campeão da Fase 1 (*hotstart*) e otimiza LR, Random Forest e KNN | `src/otimizacao_ag/algoritmo.py` → `executar_ag` |
| Definir codificação (genes) dos hiperparâmetros | **Cromossomo híbrido:** tipo de modelo + hiperparâmetros + máscara de 30 bits (quais medidas usar) + limiar | `src/otimizacao_ag/cromossomo.py` → `Individuo` · [ADR 001](docs/adr/001-cromossomo-hibrido.md) |
| Operadores de seleção, cruzamento e mutação | Seleção por **torneio**, cruzamento **uniforme/aritmético**, mutação **gaussiana** e troca de bits, mais **elitismo** | `src/otimizacao_ag/operadores.py` |
| Fitness baseada em métricas (accuracy, recall, F1...) | **F2** em validação cruzada de 5 dobras − penalidade de 0,02 × (medidas/30) | `src/otimizacao_ag/fitness.py` → `_avaliar` · [ADR 002](docs/adr/002-fitness-f2-penalidade.md) |
| Comparar otimizado × original | Fase 1 × AG na validação (para escolher) e no teste (uma vez só) | `reports/resultados.md`, seções 2 e 3 |
| Ao menos 3 experimentos com configurações diferentes | **E1** (pop. 10, mutação fraca), **E2** (pop. 20, média), **E3** (pop. 30, forte), cada um com **3 sementes** e 15 gerações | `scripts/executar_tc.py` → `EXPERIMENTOS_AG` · `reports/figuras/` |

### Requisito 2: escalabilidade, monitoramento e documentação

| Requisito do enunciado | Como atendemos | Onde está |
|---|---|---|
| Escalabilidade para variações de demanda ✅ | API **sem estado** (*stateless*) com **3 réplicas atrás do nginx**, *healthcheck* e balanceamento **testados**. **Escala automática** com Kubernetes: o **HPA** (*Horizontal Pod Autoscaler*) cria e remove réplicas pela CPU (de 1 a 4, alvo de 50%). No teste de carga, subiu **sozinho** de 1 para 4 réplicas e voltou para 1 depois (seção 7.8). Fitness em paralelo (`joblib`) | `docker-compose.yml`, `deploy/nginx.conf`, [`k8s/`](k8s/README.md) · [ADR 004](docs/adr/004-api-stateless-escala-horizontal.md) |
| Monitoramento e logging para *tracking* | **MLflow:** parâmetros, métricas **por geração** e artefatos de cada execução. **API:** logs por requisição e rota `/metricas` (contagem, latência média e p95, classes, tokens) | `src/otimizacao_ag/rastreamento.py`, `src/api_triagem/app.py` |
| Documentar arquitetura e decisões | Diagrama de arquitetura (Mermaid), 4 ADRs e relatório técnico | `docs/arquitetura.md`, `docs/adr/`, `docs/relatorio_tecnico.md` |
| Nuvem (opcional, pontuação extra) ➖ | Preparada na **OCI (Oracle Cloud)**: Load Balancer + pool de VMs ARM com autoscaling por CPU (1 a 2 VMs). O `Plan` foi validado, mas a criação das VMs ficou bloqueada por "Out of host capacity" (item TC-008 do roadmap) | [`infra/oci/`](infra/oci/README.md) · [`docs/ROADMAP.md`](docs/ROADMAP.md) |

### Requisito 3: integração com LLM

| Requisito do enunciado | Como atendemos | Onde está |
|---|---|---|
| Integrar uma LLM pré-treinada | Groq com o modelo `openai/gpt-oss-120b`. O provedor é **trocável pelo `.env`** (OpenAI, Gemini, Ollama local...) sem mudar código | `src/interpretacao_llm/cliente.py` · [ADR 003](docs/adr/003-llm-desacoplada.md) |
| Explicações em linguagem natural dos diagnósticos | Resposta em JSON com **resumo, fatores, recomendação e aviso**, em português | `src/interpretacao_llm/explicador.py` → `explicar` · rota `/explicar` |
| Transformar números em *insights* acionáveis | Python calcula a probabilidade, a faixa de suspeita e as medidas que mais pesaram ("2,4 desvios-padrão acima da média, empurra para maligno"); a LLM traduz isso em recomendação | `explicador.py` → `fatos` |
| Preparar a base para dados textuais (Módulo 3) | Cliente de LLM e de *embeddings* desacoplado e saída estruturada, prontos para RAG | `cliente.py`, relatório seção 4.4 |
| Técnicas de prompt engineering | Persona, regras explícitas, delimitadores `<dados>`, **few-shot** e saída em JSON, com comparação com e sem few-shot | `explicador.py` → `SYSTEM_PROMPT`, `EXEMPLO_RESPOSTA` |
| Avaliar a qualidade das interpretações | **8 checagens automáticas**, incluindo a detecção de número inventado, mais **LLM-juiz** (fidelidade, clareza, utilidade clínica e cautela) | `src/interpretacao_llm/avaliacao.py` · `reports/llm_avaliacao.csv` |

### Requisito 4: código e organização

| Requisito do enunciado | Como atendemos | Onde está |
|---|---|---|
| Projeto Python estruturado com ambiente virtual | `venv`, `requirements.txt` com versões fixas e pacote instalável (`pyproject.toml`) | raiz do repositório |
| Documentação detalhada com diagramas | Este README, arquitetura com diagrama, ADRs, relatório e roteiro do vídeo | `docs/` |
| Testes automatizados | **36 testes** `pytest`, todos rodando **sem internet** (a LLM é simulada nos testes) | `tests/` |
| IaC, se houver nuvem ➖ | **Terraform** com o provedor OCI (rede, Load Balancer, pool de VMs e autoscaling), validado pelo `Plan`. Fica ➖ enquanto a implantação não for concluída (TC-008) | [`infra/oci/`](infra/oci/README.md) |

### Entregáveis

| Entregável | Status |
|---|---|
| Repositório Git: código-fonte, documentação da API e scripts/notebooks de demonstração | ✅ este repositório · Swagger em `/docs` · `scripts/` e `notebooks/` |
| Relatório técnico: AG, LLM, comparativo e desafios | ✅ [`docs/relatorio_tecnico.md`](docs/relatorio_tecnico.md) (em revisão pelo grupo) |
| Vídeo de até 15 min: sistema rodando, componentes, resultados do AG e LLM | ⏳ roteiro em [`docs/roteiro_video.md`](docs/roteiro_video.md) |

---

## 4. Glossário (leia antes do código)

| Termo | O que significa aqui |
|---|---|
| **AG (algoritmo genético)** | Técnica de busca inspirada na evolução. Cria uma **população** de configurações, dá uma nota a cada uma, faz as melhores "se reproduzirem" (cruzamento), aplica pequenas mudanças aleatórias (mutação) e repete por várias **gerações** |
| **Indivíduo / cromossomo** | Uma configuração candidata do modelo: tipo, hiperparâmetros, medidas usadas e limiar |
| **Fitness** | A nota de cada indivíduo. Aqui é o F2 em validação cruzada menos uma pequena penalidade por número de medidas |
| **FN (falso negativo)** | O modelo diz "benigno", mas era **maligno**. É o **pior erro** na triagem |
| **FP (falso positivo)** | O modelo diz "maligno", mas era benigno. O custo é um exame a mais |
| **Recall** | Dos malignos, quantos o modelo encontrou. Recall 1,000 significa que encontrou todos |
| **Precisão** | Dos exames chamados de malignos, quantos eram mesmo |
| **F2** | Nota que combina recall e precisão, dando **mais peso ao recall**: castiga mais o FN que o FP |
| **Limiar** | A partir de qual probabilidade o modelo diz "maligno" (o vencedor usa 0,38). Limiar menor pega mais câncer, à custa de mais alarmes falsos |
| **Semente (seed)** | O número que inicia os sorteios do AG. Com a mesma semente, o resultado se repete (**reprodutibilidade**). Rodamos 3 sementes para ver se o resultado não foi sorte |
| **Validação cruzada (CV)** | Dividir o treino em 5 partes e treinar e avaliar 5 vezes, trocando a parte de avaliação. A nota fica mais confiável |
| **Treino / validação / teste** | **Treino:** o AG aprende. **Validação:** escolhemos o vencedor. **Teste:** a "prova final", usada **uma única vez** |
| **Sobreajuste (overfitting)** | Quando o modelo vai muito bem nos dados que viu e mal nos novos. Aconteceu com o E3 |
| **Elitismo** | Os melhores indivíduos passam intactos para a próxima geração, para não perder a melhor solução |
| **Hotstart** | Começar a população já com o campeão da Fase 1, para o AG só poder igualar ou melhorar |
| **MLflow** | Ferramenta que registra cada execução (parâmetros, métricas e arquivos) para comparar depois |
| **Stateless** | A API não guarda nada entre requisições. Por isso dá para rodar várias cópias (réplicas) em paralelo |
| **Few-shot** | Dar à LLM um exemplo de entrada e da resposta esperada dentro do prompt |
| **LLM-juiz** | Usar uma LLM para dar notas às explicações geradas |

---

## 5. Como a solução funciona

```mermaid
flowchart LR
  D[(data.csv<br/>569 exames)] --> S[Divisão 70/15/15<br/>treino · validação · teste]
  S --> AG[Algoritmo genético<br/>3 experimentos × 3 sementes]
  AG -->|métricas por geração| ML[(MLflow)]
  AG --> V[Escolha do vencedor<br/>na VALIDAÇÃO]
  V --> T[Avaliação no TESTE<br/>uma única vez 🔒]
  V --> M[models/modelo_triagem.joblib]
  M --> API[API FastAPI<br/>3 réplicas]
  NG[nginx<br/>balanceador :8080] --> API
  API -->|/explicar| LLM[LLM via Groq]
  API -->|/metricas| MON[Monitoramento]
```

**O fluxo, em 6 passos:**

1. **Divisão dos dados (70/15/15, semente 42):** a mesma da Fase 1, para a comparação ser justa.
2. **Busca com o AG:** cada indivíduo é avaliado por **F2 em validação cruzada de 5 dobras, só no treino**. Rodamos 3 configurações (E1, E2 e E3) × 3 sementes, com 15 gerações cada, parando antes se ficar 8 gerações sem melhorar.
3. **Escolha na validação, com uma regra definida antes de ver os resultados:** maior recall → maior F2 → menos medidas → maior fitness em CV. O vencedor foi o **E1, semente 2**: Regressão Logística (C ≈ 0,378, `class_weight=balanced`), 12 medidas e limiar ≈ 0,38.
4. **Teste uma única vez:** a avaliação no teste cria a trava `reports/TESTE_JA_AVALIADO.json`. Assim ninguém "escolhe pelo teste" sem querer, o que invalidaria a comparação.
5. **Modelo final na API:** o vencedor é salvo em `models/modelo_triagem.joblib` e servido pela API.
6. **Explicação pela LLM:** o **Python calcula** os fatos (probabilidade, faixa e medidas que mais pesaram) e a **LLM só redige**. É a principal defesa contra a LLM inventar números.

**Achado importante dos experimentos:** o **E3** (população 30, mutação forte) teve o **maior fitness em CV** e o **pior recall na validação**. Ele sobreajustou à validação cruzada. É por isso que o vencedor é escolhido na validação, e não pela nota do próprio AG.

---

## 6. Estrutura do repositório

```
├── src/
│   ├── triagem_mama/          # Pacote da Fase 1 (dados, divisão, pipelines), reaproveitado
│   ├── otimizacao_ag/         # REQUISITO 1: o algoritmo genético
│   │   ├── cromossomo.py      #   genes: modelo, hiperparâmetros, medidas, limiar
│   │   ├── operadores.py      #   torneio, cruzamento, mutação
│   │   ├── fitness.py         #   F2 em CV − penalidade, com cache e paralelismo
│   │   ├── algoritmo.py       #   laço das gerações, elitismo, parada por estagnação
│   │   └── rastreamento.py    #   REQUISITO 2: registro no MLflow
│   ├── interpretacao_llm/     # REQUISITO 3: a LLM
│   │   ├── cliente.py         #   conexão com o provedor (configurado pelo .env)
│   │   ├── explicador.py      #   fatos em Python + prompt + chamada
│   │   └── avaliacao.py       #   8 checagens + LLM-juiz
│   └── api_triagem/app.py     # REQUISITO 2: API (/prever, /explicar, /metricas, /saude)
├── scripts/
│   ├── executar_tc.py         # Roda o Tech Challenge inteiro, etapa por etapa
│   ├── treinar_modelo_final.py
│   └── benchmark_paralelismo.py
├── notebooks/                 # Demonstrações: 01 AG · 02 LLM · 03 monitoramento/API
├── tests/                     # 36 testes automatizados (pytest)
├── docs/
│   ├── relatorio_tecnico.md   # Relatório técnico (vira o PDF da entrega)
│   ├── arquitetura.md         # Diagrama e explicação da arquitetura
│   ├── adr/                   # 4 decisões de arquitetura (ADRs)
│   ├── ROADMAP.md             # Tarefas, responsáveis e prazos do grupo
│   ├── roteiro_video.md       # Roteiro do vídeo de até 15 min
│   └── checklist_entrega.md   # Conferência final antes de entregar
├── reports/                   # Resultados gerados (tabelas, gráficos, prints, CSVs)
├── models/modelo_triagem.joblib  # Modelo vencedor usado pela API
├── data/raw/data.csv          # Dataset (Breast Cancer Wisconsin Diagnostic)
├── Dockerfile · docker-compose.yml · deploy/nginx.conf   # 3 réplicas + balanceador
├── k8s/                       # Kubernetes + HPA: escalabilidade automática (1 a 4 réplicas)
├── infra/oci/                 # Terraform da nuvem (OCI): Load Balancer + VMs com autoscaling
├── requirements.txt           # Dependências com versões fixas
└── .env.exemplo               # Modelo de configuração da LLM (copie para .env)
```

**Ordem de leitura recomendada para estudar o código:**
1. `cromossomo.py`
2. `operadores.py`
3. `fitness.py`
4. `algoritmo.py`
5. `scripts/executar_tc.py`
6. `explicador.py`
7. `avaliacao.py`
8. `api_triagem/app.py`

---

## 7. Como executar, passo a passo

> Comandos para **Windows (PowerShell)**. No Linux/macOS, troque `.venv\Scripts\Activate.ps1` por `source .venv/bin/activate`.

### 7.1 Pré-requisitos

- **Python 3.12 ou superior.** Se `python --version` responder com a Microsoft Store, o Python não está instalado. Instale com:
  ```powershell
  winget install -e --id Python.Python.3.12
  ```
  Depois, desligue em *Configurações → Aplicativos → Aliases de execução* os atalhos `python.exe` e `python3.exe`, e reabra o terminal.
- **Git.**
- **VS Code** com as extensões **Python** e **Jupyter** (da Microsoft).
- **Chave gratuita do Groq**, criada em [console.groq.com](https://console.groq.com) → *API Keys*.
- *(Opcional)* **Docker Desktop**, para a demonstração com 3 réplicas.

### 7.2 Instalação

```powershell
git clone https://github.com/fernandoapaiva-dotcom/postech-fiap-fase-2-IA-algoritmos-geneticos-llm.git
cd postech-fiap-fase-2-IA-algoritmos-geneticos-llm
python -m venv .venv
.venv\Scripts\Activate.ps1          # se der erro de "execução de scripts": Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
python -m pip install --upgrade pip
pip install -r requirements.txt      # leva alguns minutos
copy .env.exemplo .env               # e cole sua chave do Groq no .env
```

> 🔒 **O `.env` guarda a sua chave e nunca vai para o GitHub**, porque já está no `.gitignore`. Nunca envie o `.env` nem tire print dele.

No VS Code, selecione o interpretador do projeto: **Ctrl+Shift+P → Python: Select Interpreter → `.venv`**.

### 7.3 Conferir se está tudo certo

```powershell
pytest                                          # 36 testes, cerca de 30 s, sem internet
python scripts/executar_tc.py tudo --rapido     # o fluxo inteiro em versão curta (~1 min)
```

O modo `--rapido` só confere se o fluxo funciona. **Os números dele não valem** para o relatório.

### 7.4 Rodar o Tech Challenge completo

```powershell
python scripts/executar_tc.py tudo
```

São 8 etapas: `ambiente → testes → experimentos → selecionar → teste-final → modelo-final → llm → relatorio`. Também dá para rodar uma etapa só, por exemplo `python scripts/executar_tc.py llm`.

> 🔒 **Sobre a trava do teste:** este repositório já tem o `reports/TESTE_JA_AVALIADO.json`, porque o teste oficial já foi avaliado. Por isso, a etapa `teste-final` **não reavalia o teste**. Para reproduzir os números do zero numa cópia sua, use `--forcar-teste`. Como as sementes são fixas, os resultados batem com os deste README.

### 7.5 Ver o monitoramento no MLflow

```powershell
mlflow ui --backend-store-uri sqlite:///mlflow.db
```

Abra http://127.0.0.1:5000 → **Model training** → experimento **`tc-fase2-ag`**.

O `mlflow.db` é gerado localmente pela etapa `experimentos` e não fica no repositório.

### 7.6 Subir a API localmente

```powershell
uvicorn api_triagem.app:app --port 8000
```

Abra http://127.0.0.1:8000/docs (Swagger) → **POST /explicar** → **Try it out**, cole o conteúdo de [`exemplo_exame.json`](exemplo_exame.json) e clique em **Execute**.

| Rota | Para que serve |
|---|---|
| `POST /prever` | Probabilidade, classe e fatores (rápido, sem LLM) |
| `POST /explicar` | O mesmo + explicação da LLM para o médico |
| `GET /metricas` | Monitoramento: requisições, latência média/p95, classes, tokens |
| `GET /saude` | Verificação de vida (usada pelo Docker) |

Se o corpo da requisição não tiver as 30 medidas, a API responde **422** com a lista das que faltam. Isso é a validação funcionando.

### 7.7 Demonstração de escalabilidade com Docker (3 réplicas + nginx)

Com o Docker Desktop aberto ("Engine running"):

```powershell
docker compose up --build -d
docker compose ps        # 3 réplicas "healthy" + o balanceador na porta 8080
1..9 | ForEach-Object { (Invoke-WebRequest http://localhost:8080/saude -UseBasicParsing).Headers["X-Replica"] }
docker compose down
```

O header `X-Replica` mostra **qual réplica atendeu** cada chamada. Os IPs se alternam, o que prova o balanceamento. O Swagger pelo nginx fica em http://localhost:8080/docs.

### 7.8 Escalabilidade automática com Kubernetes

O `docker compose` roda **réplicas fixas**. Para mostrar a **escala automática**, a mesma imagem roda no **Kubernetes do Docker Desktop**, com um **HPA (Horizontal Pod Autoscaler)** que cria e remove réplicas sozinho conforme a CPU: de **1 a 4 réplicas**, alvo de **50%**. Os manifestos estão em [`k8s/`](k8s/), e o passo a passo completo (ligar o Kubernetes, instalar o medidor de CPU, criar o Secret da LLM e rodar o teste de carga) está em [`k8s/README.md`](k8s/README.md).

Em resumo, depois da preparação:

```powershell
kubectl apply -f k8s\deployment.yaml -f k8s\service.yaml -f k8s\hpa.yaml
kubectl get hpa tc-api --watch                                   # terminal 1
python scripts\teste_carga.py http://localhost:8081 --minutos 5  # terminal 2
```

**Resultado do teste** (30 conexões, 5 min): a CPU foi de 2% para 399% (alvo de 50%), o HPA subiu de **1 para 4 réplicas**, a vazão foi de ~90 para ~260 requisições/s e, depois da carga, voltou para **1 réplica**. Detalhes e prints 10–13 no relatório técnico, seção 5.3.

### 7.9 Medir o ganho do paralelismo

```powershell
python scripts/benchmark_paralelismo.py
```

O script compara o AG sequencial com o paralelo, usando só dados de treino.

---

## 8. Desafios enfrentados e soluções

| Desafio | Solução |
|---|---|
| **Fitness caro:** cada avaliação treina 5 modelos | Cache de indivíduos repetidos e avaliação **em paralelo**, com ganho de 2,74× a 2,85× |
| **Risco de "escolher pelo teste"** | Regra de escolha definida antes e aplicada na **validação**, mais a trava que impede reavaliar o teste |
| **A LLM inventar números** | O Python calcula os fatos e a LLM só redige. Uma checagem automática detecta qualquer número fora dos dados |
| **Modelo do Groq descontinuado** (`llama-3.3-70b-versatile`, erro 404) | Troca para `openai/gpt-oss-120b` **só no `.env`**, sem mudar código: a decisão do ADR 003 funcionou na prática |
| **nginx mandando tudo para uma réplica só** (6 de 6 na api-3) | `resolver` do DNS do Docker, `proxy_pass` por variável e `depends_on` com `service_healthy`. O problema **só apareceu porque testamos**: a configuração parecia correta |
| **Python ausente no Windows** e tarefas do VS Code falhando | Instalação via `winget`, ajuste do PATH e extensão Python com o interpretador do `.venv` |

---

## 9. Limitações (com honestidade)

- **Amostra pequena:** são 32 malignos no teste, então a vantagem do AG (1 exame) não é estatisticamente conclusiva.
- **Dataset antigo e de um único centro** (EUA, anos 1990): não representa a população brasileira atual.
- **Escala automática só local:** o autoscaling foi demonstrado com Kubernetes e HPA no Docker Desktop, não em produção. O máximo de **4 réplicas** é um limite do PC. A nuvem (OCI, TC-008, Terraform em [`infra/oci/`](infra/oci/README.md)) ficou pendente por falta de capacidade ARM gratuita ("Out of host capacity").
- **O LLM-juiz usa o mesmo modelo** que gera as explicações, o que pode deixá-lo mais "benevolente". O ideal é um juiz diferente.
- **Dependência de um provedor externo de LLM:** o incidente do Groq mostrou isso. A mitigação é o provedor configurável, e dá até para usar um modelo local (Ollama).

---

## 10. Como o grupo trabalha neste repositório

1. **Pegue uma tarefa** no [`docs/ROADMAP.md`](docs/ROADMAP.md) e coloque o seu nome em "Responsável".
2. **Crie uma branch** a partir da `main`:
   ```powershell
   git checkout main
   git pull
   git checkout -b minha-tarefa
   ```
3. **Faça as mudanças, rode o `pytest`** e faça o commit.
4. **Envie a branch e abra um Pull Request** para a `main`:
   ```powershell
   git push -u origin minha-tarefa
   ```
5. **Outra pessoa do grupo revisa e aprova** antes do *merge*.

**Regras:**
- **Nunca** envie o `.env`.
- **Não** reavalie o teste (`--forcar-teste`) sem combinar com o grupo.
- Todo número do relatório tem que vir de `reports/`.

---

## 11. Referências

- Wolberg, W. et al. *Breast Cancer Wisconsin (Diagnostic)*. UCI Machine Learning Repository.
- Enunciado oficial: *IADT – Fase 2 – Tech Challenge*, FIAP Pós Tech IA para Devs.
- Documentação: [scikit-learn](https://scikit-learn.org), [MLflow](https://mlflow.org), [FastAPI](https://fastapi.tiangolo.com), [Groq](https://console.groq.com/docs), [nginx](https://nginx.org/en/docs/).
