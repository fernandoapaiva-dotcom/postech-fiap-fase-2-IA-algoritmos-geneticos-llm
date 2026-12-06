# 🗺️ ROADMAP (Backlog) do Projeto: Tech Challenge Fase 2, reta final

> 📋 **Convenções**
> - **Escopo desta fase:** o projeto já está implementado e executado (AG, MLflow, API, LLM e relatório técnico preenchido). Este roadmap cobre **só a reta final de entrega**. Não há redesenho nem código novo. Por isso os itens são tarefas operacionais ou documentais e **não pedem spec** (`docs/specs/`).
> - **IDs imutáveis:** o prefixo é `TC`. O número não muda ao reordenar, e a ordem vale pela posição na seção.
> - **Responsável:** o grupo divide as tarefas e preenche os campos `[PREENCHER]`.
> - **Prazo oficial:** **19/01/2027 (terça)**. **Meta interna de entrega:** **12/01/2027 (terça)**, o que deixa **1 semana de folga** (13/01 a 19/01) para imprevistos como a plataforma fora do ar, regravação ou ajustes no PDF.
> - Criado em 29/11/2026.

---

## 🎯 Objetivo desta fase

Entregar o Tech Challenge Fase 2 (Projeto 1) completo na plataforma da FIAP até 12/01/2027 com: repositório público no GitHub, relatório técnico em PDF com nomes, RMs e links, vídeo de até 15 min (não listado) e checklist de entrega todo em ✅.

---

## 📅 Cronograma por fases

| Fase | Período | ID | Tarefa | Depende de | Bloqueia | Responsável |
|---|---|---|---|---|---|---|
| **1. Fechamento técnico** | ~~30/11 a 06/12/2026~~ | ~~TC-001~~ | ✅ **Concluído em 29/11/2026**: Docker com 3 réplicas + nginx testado (ver ✅ Concluídos) | — | — | [PREENCHER] |
| | 30/11 a 06/12/2026 | TC-002 | Postmortem do incidente do Groq | — | TC-003 | [PREENCHER] |
| **2. Documentação** | 07/12 a 16/12/2026 | TC-003 | Revisar o relatório técnico e preencher nomes e RMs | TC-002 | TC-004, TC-005, TC-006 | [PREENCHER] |
| **3. Publicação do código** | 17/12 a 22/12/2026 | TC-004 | Criar o repositório no GitHub e enviar o projeto | TC-003 | TC-006 | [PREENCHER] |
| **4. Vídeo** | 17/12/2026 a 05/01/2027 | TC-005 | Gravar, editar e publicar o vídeo (até 15 min) | TC-003 | TC-006 | [PREENCHER] |
| **5. Fechamento** | 06/01 a 09/01/2027 | TC-006 | Preencher os links, exportar o relatório em PDF e conferir o checklist | TC-003, TC-004, TC-005 | TC-007 | [PREENCHER] |
| | **12/01/2027** | TC-007 | Entregar na plataforma da FIAP | TC-006 | — | [PREENCHER] |
| *Extra (opcional)* | 07/12/2026 a 05/01/2027 | TC-008 | Implantação na OCI (pontuação extra) · *Could* | TC-001 ✅ | — | [PREENCHER] |
| **Folga** | 13/01 a 19/01/2027 | — | Reserva para imprevistos (não planejar nada aqui) | — | — | — |

**Caminho crítico:** TC-002 → TC-003 → TC-005 (vídeo, a tarefa mais longa) → TC-006 → TC-007.
TC-004 roda em paralelo com o vídeo. TC-001 (Docker) já foi concluído em 29/11/2026, e o resultado já está no relatório (seções 5.3 e 6).

**Decisões registradas (29/11/2026):**
- **A raiz do repositório é `tech-challenge/`.** A pasta de estudos (que fica fora dela, na pasta-mãe) **não** vai para o GitHub da FIAP, e nenhum arquivo que sobe aponta para ela.
- **`docs/ROADMAP.md` e o postmortem sobem junto**, porque fazem parte da entrega.
- **`PROMPT-RELATORIO.md` foi apagado** (era um prompt para agente de IA, não um entregável).
- **TC-001 passou de Must para Should.** Se o teste falhar ou ninguém do grupo tiver Docker, o grupo registra isso como limitação no relatório.
- **TC-002 não bloqueia TC-004.** O postmortem pode subir num commit posterior.

**Feriados no caminho:** 24 e 25/12 e 31/12 a 01/01. A fase do vídeo tem 3 semanas justamente para acomodar esses dias. Se o grupo já souber quem estará fora, ajuste as datas agora.

```mermaid
flowchart LR
  T2[TC-002 Postmortem] --> T3[TC-003 Relatório]
  T1[TC-001 Docker<br/>✅ concluído] -.->|prints 7–9 no relatório| T3
  T1 --> T8[TC-008 OCI<br/>Could]
  T8 -.->|se concluído| T6
  T3 --> T4[TC-004 GitHub]
  T3 --> T5[TC-005 Vídeo]
  T3 --> T6[TC-006 PDF + checklist]
  T4 --> T6
  T5 --> T6
  T6 --> T7[TC-007 Entrega FIAP<br/>12/01/2027]
```

---

## 🟢 Em Andamento (máx 2-3 itens simultâneos)

*(Vazio. O grupo move os itens de "Próximos" para cá ao começar.)*

---

## 🟡 Próximos (Ordem importa: pegar de cima pra baixo)

- [ ] **TC-002** Postmortem do incidente do Groq
  - **Responsável:** [PREENCHER]
  - **Datas:** 30/11 a 06/12/2026
  - **Dependências:** —
  - **Bloqueia:** TC-003 *(não bloqueia TC-004: o postmortem pode subir num commit posterior)*
  - **Valor:** Médio · **Esforço:** Baixo · **MoSCoW:** Should
  - **Notas:**
    - Salvar em `tech-challenge/docs/postmortem_groq.md`. Esse caminho é sugestão; o arquivo sobe para o repositório junto com a entrega.
    - Fatos já registrados no relatório (seção 6) e no `.env.exemplo`: o `llama-3.3-70b-versatile` foi desligado pela Groq em 16/08/2026, as chamadas passaram a dar **erro 404** e a correção foi trocar `LLM_MODELO` para `openai/gpt-oss-120b` no `.env`, **sem mudar código**, conforme o ADR 003.
    - Estrutura sugerida: resumo, linha do tempo, impacto, causa raiz, como foi detectado, correção, o que funcionou (ADR 003: provedor configurável), ações de prevenção.
    - **Ação de prevenção já feita (29/11/2026):** a docstring de `src/interpretacao_llm/cliente.py` e o `.env.exemplo` agora usam `openai/gpt-oss-120b` como exemplo do Groq. Vale citar isso no postmortem.
    - Linkar o postmortem a partir da seção 6 do relatório (em TC-003).
  - **Pronto quando:** o arquivo existe em `docs/` e está linkado no relatório.

- [ ] **TC-003** Revisar o relatório técnico e preencher nomes e RMs
  - **Responsável:** [PREENCHER] (sugestão: 1 redator + 1 revisor diferente)
  - **Datas:** 07/12 a 16/12/2026
  - **Dependências:** TC-002 (link do postmortem). O resultado de TC-001 ✅ já está no relatório.
  - **Bloqueia:** TC-004, TC-005, TC-006
  - **Valor:** Alto · **Esforço:** Médio · **MoSCoW:** Must
  - **Notas:**
    - Arquivo: `docs/relatorio_tecnico.md`. Campo a preencher: **Grupo: nomes e RMs** (linha 4). A seção de nuvem (5.4) já diz que a implantação é opcional e planejada na OCI (TC-008).
    - Os **links do repositório e do vídeo** (linhas 5 e 6) só existem depois de TC-004 e TC-005, por isso ficam para TC-006.
    - Conferir que todo número do relatório bate com `reports/resultados.md` e os CSVs (fonte única).
    - O resultado do Docker (TC-001) já está na seção 5.3 (prints 7–9) e na seção 6. A escala automática (Kubernetes + HPA) já está na seção 5.3 (prints 10–13), na 6 e na 7 *(resolvido em 06/12/2026; a ressalva antiga sobre a seção 7 não vale mais)*.
  - **Pronto quando:** o revisor aprovou e não sobra nenhum `[PREENCHER]` além dos dois links.

- [ ] **TC-004** Criar o repositório no GitHub e enviar o projeto
  - **Responsável:** [PREENCHER]
  - **Datas:** 17/12 a 22/12/2026
  - **Dependências:** TC-003 *(não espera TC-002; o postmortem pode ir num commit posterior)*
  - **Bloqueia:** TC-006
  - **Valor:** Alto · **Esforço:** Baixo · **MoSCoW:** Must
  - **Notas:**
    - **A raiz do repositório é `tech-challenge/`** (decisão de 29/11/2026). Rodar `git init` dentro de `tech-challenge/`, **não** na pasta-mãe. Assim a pasta de estudos, o `oria-orquestrador-ia/` e a `docs/` da raiz ficam de fora naturalmente.
    - `docs/ROADMAP.md` e o postmortem **sobem** (fazem parte da entrega). O `.gitignore` de `tech-challenge/` não os ignora, e é isso que se quer.
    - Visibilidade: **público**, ou privado com acesso para os avaliadores, conforme o enunciado.
    - **Antes do primeiro commit**, rodar `git status` e conferir que **não** aparecem: `.env`, `mlflow.db`, `mlruns/`, `.venv/`, `.pytest_cache/`, `__pycache__/`, `*.egg-info/` e arquivos do ORIA (`.agent/`, `.claude/`, `.gemini/`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`). Depois do push, conferir na página do GitHub.
    - O `.gitignore` já protege os arquivos do Terraform (`*.tfstate`, `*.tfstate.*`, `*.tfvars`, `.terraform/`) desde 29/11/2026, antes de o TC-008 começar.
    - `models/modelo_triagem.joblib` **precisa** subir, porque o `Dockerfile` copia esse arquivo.
    - Testar o clone em outra pasta: `pip install -r requirements.txt`, `pytest` e `docker compose up --build`.
  - **Pronto quando:** o repositório está acessível, o clone limpo funciona e não há segredo nem arquivo do ORIA no histórico.

- [ ] **TC-005** Gravar o vídeo (até 15 min) seguindo `docs/roteiro_video.md`
  - **Responsável:** [PREENCHER] (o roteiro já tem uma coluna "Quem" por trecho; preencher lá também)
  - **Datas:** 17/12/2026 a 05/01/2027. Sugestão: gravar os trechos até 23/12, editar de 26/12 a 03/01 e publicar até 05/01.
  - **Dependências:** TC-003 (narrativa igual à do relatório). Como TC-001 foi concluído, vale mostrar as 3 réplicas: `docker compose ps` e a sequência de `X-Replica` (prints 7–9).
  - **Bloqueia:** TC-006
  - **Valor:** Alto · **Esforço:** Alto · **MoSCoW:** Must
  - **Notas:**
    - Seguir o checklist "Antes de gravar" do roteiro (MLflow aberto, API no ar, fonte grande).
    - Gravar por partes; os feriados ficam para a edição.
    - Conferir a **duração final ≤ 15:00**.
    - Publicar no YouTube ou Vimeo como **não listado** e testar o link **numa aba anônima**.
  - **Pronto quando:** o link abre sem login e o vídeo tem no máximo 15 min.

- [ ] **TC-006** Preencher os links, exportar o relatório em PDF e conferir o checklist
  - **Responsável:** [PREENCHER]
  - **Datas:** 06/01 a 09/01/2027
  - **Dependências:** TC-003, TC-004 (link do repositório), TC-005 (link do vídeo)
  - **Bloqueia:** TC-007
  - **Valor:** Alto · **Esforço:** Baixo · **MoSCoW:** Must
  - **Notas:**
    - Preencher as linhas 5 e 6 do relatório com os links e fazer push da versão final para o repositório.
    - Exportar o PDF e conferir se o **diagrama Mermaid e as figuras renderizaram** (o Mermaid costuma sair como texto; se acontecer, exportar o diagrama como imagem).
    - Se TC-008 foi concluído, atualizar a seção 5.4 do relatório e as linhas de nuvem e IaC do checklist (de ➖ para ✅).
    - Atualizar `docs/checklist_entrega.md`: vários itens ainda estão "⏳ rodar" (experimentos, comparativo, avaliação da LLM), mas `reports/resultados.md` mostra que já foram executados. Todas as linhas precisam ficar ✅ ou ➖ (opcional).
  - **Pronto quando:** o PDF está revisado por 2 pessoas e o checklist não tem nenhum ⏳.

- [ ] **TC-007** Entregar na plataforma da FIAP
  - **Responsável:** [PREENCHER] (+ 1 pessoa conferindo junto)
  - **Data-meta:** **12/01/2027**. O prazo oficial é 19/01/2027.
  - **Dependências:** TC-006
  - **Bloqueia:** —
  - **Valor:** Alto · **Esforço:** Baixo · **MoSCoW:** Must
  - **Notas:** on.fiap.com.br → Fase 2 → "Entregue seu Tech Challenge". Anexar o PDF e os links do repositório e do vídeo. Tirar um print do comprovante de envio.
  - **Pronto quando:** o comprovante está salvo e foi compartilhado com o grupo.

---

## 🔵 Backlog (Priorizado mas flexível)

- [ ] **TC-008** Implantação na OCI (pontuação extra)
  - **Responsável:** [PREENCHER]
  - **Datas:** janela de 07/12/2026 a 05/01/2027 (pode começar já: TC-001 foi concluído). Se não ficar pronto até 05/01, fica de fora da entrega sem prejuízo.
  - **Dependências:** TC-001 ✅ *(concluído em 29/11/2026: o `docker compose` funciona localmente, sem dependência pendente)*
  - **Bloqueia:** — *(não bloqueia nenhum item; se concluído, o resultado entra no relatório em TC-006)*
  - **Valor:** Médio · **Esforço:** Alto · **MoSCoW:** Could
  - **Notas:**
    - **Situação em 06/12/2026: bloqueado pela OCI.** O Terraform (em `infra/oci/`) já foi corrigido e validado pelo `Plan`, e o `Apply` criou a rede, o Load Balancer e o pool. A criação das VMs ARM gratuitas, e por consequência a do autoscaling, falhou com **"Out of host capacity"** (a OCI não tinha capacidade Always Free ARM disponível). Quando houver capacidade, basta rodar o `Apply` de novo. Enquanto isso, a escalabilidade automática foi demonstrada localmente com Kubernetes e HPA (ver ✅ Concluídos).
    - **Servidor:** **Load Balancer** Always Free (porta 80, *health check* em `/saude`, no papel do nginx) na frente de um **pool de VMs ARM/Ampere A1** (1 OCPU e 6 GB cada), cada uma rodando a mesma imagem da API em Docker. **Autoscaling por CPU** de 1 a 2 VMs (sobe acima de 60%, desce abaixo de 20%), dentro da cota Always Free. O build ARM64 da imagem `python:3.13-slim` ainda precisa ser confirmado na própria VM.
    - **IaC:** **Terraform com o provedor OCI** (`oracle/oci`) em `infra/oci/`, cobrindo VCN, sub-rede, regras de segurança, Load Balancer, pool de VMs e autoscaling. Passo a passo em `infra/oci/README.md`.
    - **Segredos:** o `.env` existe **só no servidor**. Ele nunca entra no Terraform, no repositório nem na imagem; o envio é manual (ex.: `scp`).
    - **Rede:** a **única porta aberta** para a internet é a **do Load Balancer** (80). A porta 8000 da API só aceita tráfego de dentro da rede. O SSH é opcional e só fica aberto se for informada uma chave pública.
    - **Relatório:** a seção 5.4 já descreve a arquitetura do `infra/oci/` e o bloqueio por "Out of host capacity". Se a implantação for concluída, registrar lá o resultado do autoscaling na nuvem.
    - **Restrição:** nada de código novo na aplicação. Os arquivos Terraform são infraestrutura e entram no repositório (sem `*.tfstate` nem `*.tfvars` com credenciais).
  - **Pronto quando:** a API responde pelo IP público da VM, o Terraform está no repositório e a seção 5.4 do relatório foi atualizada com o resultado.

---

## 💡 Ideias (Sem priorização)

*(Sem ideias no momento. A ideia "Implantação em nuvem (Azure ML)" foi substituída pelo TC-008 na OCI em 29/11/2026, e o `azure_referencia.md` não vai para o repositório.)*

---

## ⏸️ Bloqueados (Aguardando externo)

*(Sem itens bloqueados no momento.)*

---

## ✅ Concluídos

- [x] **Autoscaling com Kubernetes (HPA)** *(sem ID)* · concluído 06/12/2026
  - **O quê:** escalabilidade **automática** do requisito 2, demonstrada localmente no Kubernetes do Docker Desktop (cluster kubeadm), com os manifestos em `k8s/` (`deployment.yaml`, `service.yaml`, `hpa.yaml`). O HPA vai de 1 a 4 réplicas, com alvo de 50% de CPU. Sem mudança na lógica de `src/`.
  - **Resultado** (`scripts/teste_carga.py`, 30 conexões, 5 min): a CPU foi de 2% para 399% (alvo de 50%); o HPA escalou de 1 para 4 réplicas, o máximo configurado; a vazão subiu de ~90 para ~260 requisições/s; depois da carga, voltou para 1 réplica (prints 10–13).
  - **Problema encontrado:** ~1.000 erros (~2%) no teste de carga, com 0 reinícios das réplicas. Causa provável: esgotamento de portas do gerador de carga no Windows (uma conexão nova por requisição). Mitigação: menos conexões no teste.
  - **Documentado em:** relatório 5.3 (texto + prints 10–13), 6 (nova linha de desafio) e 7 (limitação); `README.md` (requisito 2 ✅ e seção 7.8); `docs/arquitetura.md` §4; `docs/checklist_entrega.md`.
  - **Limite:** o máximo de 4 réplicas é limite do PC. A versão na nuvem ficou pendente (ver TC-008).

- [x] **TC-001** Testar o deploy com Docker (API com 3 réplicas + nginx) · concluído 29/11/2026
  - **MoSCoW:** Should · **Valor:** Alto · **Esforço:** Médio · **Responsável:** [PREENCHER]
  - **Resultado:** 3 réplicas `healthy` (Print 7). 9 chamadas ao `/saude` pela porta 8080 se distribuíram entre as 3 réplicas (172.19.0.2, .3 e .4), comprovado pelo header `X-Replica` (Print 9). O `/explicar` respondeu pelo nginx (`server: nginx/1.27.5`) com ~2 s (2.043 ms), parecido com a API local (Print 8).
  - **Problema encontrado:** o nginx mandava **todas** as requisições para uma única réplica (6 de 6 para a `api-3`), porque resolvia o nome `api` uma vez só, ao ligar. A configuração parecia correta: o problema só apareceu porque o teste foi feito de fato.
  - **Correção (só configuração, sem código):** `resolver 127.0.0.11 valid=5s` + `proxy_pass` por variável em `deploy/nginx.conf`, header `X-Replica` para comprovar a distribuição e `depends_on` com `condition: service_healthy` no `docker-compose.yml`.
  - **Documentado em:** relatório 5.3 (texto + prints 7–9) e 6 (nova linha de desafio), `docs/arquitetura.md` e `docs/checklist_entrega.md` (escalabilidade ✅).
  - **Desbloqueou:** TC-008 (OCI).

- [x] **Ajustes pré-entrega** *(tweaks documentais, sem ID)* · concluído 29/11/2026
  - [x] **Relatório, seção 5.3 (linha 285):** "foi demonstrada" passou temporariamente a "está configurada [...] previsto no TC-001". Voltou a "demonstrada" no mesmo dia, com a conclusão do TC-001. *(Pendência que estava no TC-003.)*
  - [x] **Referências à pasta de estudos removidas** dos arquivos que sobem, deixando a informação necessária no próprio arquivo:
    - `.env.exemplo`: a lista de provedores agora fica nele mesmo;
    - `README.md`: a menção à Azure virou TC-008 (OCI);
    - `checklist_entrega.md`, linha 28: passou a apontar para o relatório 4.4;
    - comentário do `cliente.py`, linha 33;
    - célula markdown do `notebooks/03-monitoramento-escalabilidade-api.ipynb`: a menção à Azure virou TC-008.

    Uma busca recursiva (`grep -rn`) pelo caminho da pasta de estudos em `tech-challenge/` não encontra mais nada. *(Pendências que estavam no TC-004 e no TC-006.)*
  - [x] **`cliente.py`:** o exemplo do Groq na docstring passou de `llama-3.3-70b-versatile` para `openai/gpt-oss-120b`. São só comentários, sem mudança de lógica.
  - [x] **`.gitignore`:** ganhou a seção Terraform (`*.tfstate`, `*.tfstate.*`, `*.tfvars`, `.terraform/`) antes do TC-008.
  - [x] **`pytest`:** 36 testes passando depois dos ajustes (36 passed, 1 warning de depreciação do MLflow/SQLAlchemy).

- [x] **TC-000** Implementação e execução do projeto · concluído até 29/11/2026
  - [x] **Algoritmo genético** (`src/otimizacao_ag/`): cromossomo híbrido (modelo + hiperparâmetros + seleção de medidas + limiar), seleção por torneio, cruzamento uniforme/aritmético, mutação gaussiana, elitismo e hotstart. Fitness = F2 em CV de 5 dobras − penalidade por número de medidas, com cache e avaliação em paralelo.
  - [x] **3 experimentos × 3 sementes** (E1 pop10/mutação fraca, E2 pop20/média, E3 pop30/forte) → `reports/experimentos_resumo.csv` e `reports/experimentos/*_historico.csv`.
  - [x] **Seleção na validação** com regra definida antes de ver os resultados → vencedor E1, semente 2: `LR(C=0.378, balanced)`, 12 medidas, limiar 0.38 (`reports/selecao.json`).
  - [x] **Comparativo final no teste** (avaliado uma única vez, trava em `reports/TESTE_JA_AVALIADO.json`): AG com 12 medidas, recall 1.000 e 0 FN × Fase 1 com 24 medidas, recall 0.969 e 1 FN (`reports/comparativo_teste.csv`).
  - [x] **Rastreamento no MLflow** (`rastreamento.py`, experimento `tc-fase2-ag`) + figuras `convergencia_diversidade.png` e `comparativo_teste.png`.
  - [x] **Modelo final treinado** (`scripts/treinar_modelo_final.py` → `models/modelo_triagem.joblib`).
  - [x] **API de triagem** (`src/api_triagem/app.py`): `/prever`, `/explicar`, `/metricas`, `/saude`, logs JSON, Swagger em `/docs`. `Dockerfile` + `docker-compose.yml` com 3 réplicas + nginx *(testados em TC-001)*.
  - [x] **Integração com LLM** (`src/interpretacao_llm/`): fatos calculados em Python, `SYSTEM_PROMPT` + few-shot + saída JSON + delimitadores; provedor configurável pelo `.env` (Groq, `openai/gpt-oss-120b`).
  - [x] **Avaliação da LLM**: 8 checagens automáticas + LLM-juiz, comparando com e sem few-shot → `reports/llm_avaliacao.csv` e `reports/llm_exemplos.json` (nota 1.0 nas checagens nas duas variantes).
  - [x] **Incidente do Groq resolvido**: `llama-3.3-70b-versatile` desligado em 16/08/2026 (erro 404) → troca para `openai/gpt-oss-120b` só no `.env` *(o postmortem formal fica em TC-002)*.
  - [x] **Testes automatizados**: 36 testes `pytest` em `tests/` (operadores, algoritmo, LLM, API e escalabilidade).
  - [x] **Notebooks de demonstração** `notebooks/01–03` (AG, LLM, monitoramento/escalabilidade) e `scripts/executar_tc.py` (orquestra tudo e gera `reports/resultados.md`).
  - [x] **Documentação**: `docs/arquitetura.md`, ADRs 001–004 (cromossomo híbrido, fitness F2, LLM desacoplada, API stateless), `docs/roteiro_video.md`, `docs/checklist_entrega.md`.
  - [x] **Prints de evidência** em `reports/prints/` (9 runs no MLflow, melhor fitness, artefato vencedor, API `/prever`, `/explicar`, `/metricas`).
  - [x] **Relatório técnico preenchido** (`docs/relatorio_tecnico.md`, seções 1–8). *A revisão e os nomes e RMs ficam em TC-003.*

---

## ❌ Cancelados

*(Sem itens cancelados.)*

---

## 📊 Legenda de Seções

| Seção | Significado | Quem move |
|---|---|---|
| 🟢 Em Andamento | Trabalho ativo agora (máx 2-3) | Responsável ao iniciar |
| 🟡 Próximos | Ordem definida, próximos na fila | Grupo prioriza |
| 🔵 Backlog | Conhecidos, prioridade flexível | Grupo |
| 💡 Ideias | Brutas, não avaliadas | Qualquer um adiciona |
| ⏸️ Bloqueados | Esperando externo | Responsável |
| ✅ Concluídos | Histórico (mais recentes no topo) | Responsável ao concluir |
| ❌ Cancelados | Descartados | Grupo decide |
