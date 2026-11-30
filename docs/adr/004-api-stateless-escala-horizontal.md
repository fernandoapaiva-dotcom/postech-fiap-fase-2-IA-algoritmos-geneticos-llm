# ADR 004: API stateless em contêiner com escala horizontal

**Status:** proposta

## Contexto
O TC pede "recursos de escalabilidade automática para lidar com variações de demanda". A implantação em nuvem é opcional (ponto extra).

## Decisão
- API FastAPI **sem estado**: modelo só leitura, carregado no início, e nenhuma sessão.
- Empacotada em Docker. A escala é **horizontal** (mais réplicas), não vertical (máquina maior).
- Demo local: `docker compose up --scale api=3` com nginx. Na nuvem: Azure Container Apps, Cloud Run ou ECS com regra de autoscaling.
- `/prever` não depende da LLM; uma falha da LLM em `/explicar` não derruba a previsão.

## Consequências
- ✅ Qualquer réplica atende qualquer requisição, e o orquestrador pode criar ou destruir réplicas livremente.
- ⚠️ As métricas de `/metricas` são por réplica; o agregado vem dos logs centralizados.
- ⚠️ O gargalo do `/explicar` é a LLM externa (latência e limite de requisições), não a CPU.
