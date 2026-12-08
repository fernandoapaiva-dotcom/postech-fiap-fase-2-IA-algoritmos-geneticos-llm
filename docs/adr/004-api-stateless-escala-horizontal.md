# ADR 004: API stateless em contêiner com escala horizontal

**Status:** aceita (07/12/2026). Implementada em `src/api_triagem/app.py`, `Dockerfile`, `docker-compose.yml`,
`deploy/nginx.conf` e `k8s/`. Evidências: `reports/prints/print_7_docker_replicas.jpg` a
`print_9_docker_balanceamento.jpg` (3 réplicas e balanceamento pelo `X-Replica`) e `print_10_k8s_explicar.jpg` a
`print_13_k8s_hpa_reduzindo.jpg` (HPA escalando e reduzindo). A parte de nuvem (OCI) segue pendente; veja a Decisão.

## Contexto
O TC pede "recursos de escalabilidade automática para lidar com variações de demanda". A implantação em nuvem é opcional (ponto extra).

## Decisão
- API FastAPI **sem estado**: modelo só leitura, carregado no início, e nenhuma sessão.
- Empacotada em Docker. A escala é **horizontal** (mais réplicas), não vertical (máquina maior).
- Demo local: `docker compose up --build`, com 3 réplicas fixas (`deploy.replicas: 3` no `docker-compose.yml`) atrás do nginx.
- Escala automática: Kubernetes local com HPA, de 1 a 4 réplicas conforme a CPU (`k8s/`). Na nuvem: Azure Container Apps, Cloud Run e ECS foram consideradas como alternativas.
- Nuvem escolhida: **OCI**, pelo nível Always Free, com IaC em Terraform (`infra/oci/`): Load Balancer + pool de VMs
  com autoscaling por CPU. Status (06/12/2026, `infra/oci/README.md`): a rede, o Load Balancer e o pool foram criados,
  mas a implantação das VMs está bloqueada por "Out of host capacity" (falta temporária de máquinas gratuitas na região).
- `/prever` não depende da LLM; uma falha da LLM em `/explicar` não derruba a previsão.

## Consequências
- ✅ Qualquer réplica atende qualquer requisição, e o orquestrador pode criar ou destruir réplicas livremente.
- ⚠️ As métricas de `/metricas` são por réplica; o agregado vem dos logs centralizados.
- ⚠️ O gargalo do `/explicar` é a LLM externa (latência e limite de requisições), não a CPU.
