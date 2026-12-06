# Checklist de entrega: Tech Challenge Fase 2 (Projeto 1)

Cada linha é um requisito do enunciado (`IADT - Fase 2 - Tech challenge.pdf`), com o arquivo que comprova e o status.

## 1. Otimização via algoritmos genéticos
| Requisito | Onde está | Status |
|---|---|---|
| AG para otimizar os hiperparâmetros dos modelos do Módulo 1 | `src/otimizacao_ag/` | ✅ |
| Codificação adequada (genes) | `cromossomo.py` + relatório 2.1 | ✅ |
| Operadores de seleção, cruzamento e mutação | `operadores.py` + relatório 2.2 | ✅ |
| Fitness baseada em métricas (accuracy, recall, F1...) | `fitness.py` (F2 em CV) + relatório 2.3 | ✅ |
| Comparar os otimizados com os originais | `executar_tc.py selecionar` e `teste-final` → `reports/` | ⏳ rodar |
| Pelo menos 3 experimentos com configurações diferentes | `executar_tc.py experimentos` (3 × 3 sementes) | ⏳ rodar |

## 2. Escalabilidade e monitoramento
| Requisito | Onde está | Status |
|---|---|---|
| Recursos de escalabilidade automática para variações de demanda | API stateless + `docker-compose.yml` (réplicas) + `docs/arquitetura.md` §4 + fitness paralelo + Docker testado (3 réplicas + nginx, prints 7–9 no relatório 5.3) + **autoscaling com Kubernetes e HPA** (`k8s/`, de 1 a 4 réplicas pela CPU, testado com carga: prints 10–13 no relatório 5.3) | ✅ |
| Monitoramento e logging para tracking de desempenho | MLflow (`rastreamento.py`), logs JSON e `/metricas` da API | ✅ |
| Documentar arquitetura e decisões | `docs/arquitetura.md`, `docs/adr/001–004` | ✅ |
| (Opcional, extra) Implantação em nuvem | preparada na OCI (Oracle Cloud): Load Balancer + pool de VMs ARM Always Free com autoscaling por CPU (1 a 2 VMs), em `infra/oci/` + relatório 5.4 + TC-008 do `docs/ROADMAP.md`. Pendente: a criação das VMs falhou com "Out of host capacity" (sem capacidade ARM gratuita) | ➖ opcional |

## 3. Integração com LLMs
| Requisito | Onde está | Status |
|---|---|---|
| LLM pré-treinada gerando explicações dos diagnósticos | `src/interpretacao_llm/explicador.py` + `POST /explicar` | ✅ |
| Transformar dados numéricos em insights para médicos | fatos (probabilidade, faixa, fatores) → JSON com resumo, fatores, recomendação e aviso | ✅ |
| Preparar a base para dados textuais (Módulo 3) | `<dados>` separado das instruções + relatório 4.4 (base para o Módulo 3) | ✅ |
| Técnicas de prompt engineering para o contexto médico | `SYSTEM_PROMPT` + few-shot + JSON + delimitadores | ✅ |
| Avaliar a qualidade das interpretações | `avaliacao.py` + `executar_tc.py llm` | ⏳ rodar com a chave |

## 4. Código e organização
| Requisito | Onde está | Status |
|---|---|---|
| Projeto Python estruturado com ambiente virtual (venv) | `pyproject.toml`, `requirements.txt`, `src/` | ✅ |
| Documentação detalhada com diagramas de arquitetura | `README.md`, `docs/` | ✅ |
| Testes automatizados | `tests/` (36 testes, `pytest`) | ✅ |
| (Se nuvem) Infraestrutura como código | Terraform (provedor OCI) em `infra/oci/`, validado pelo `Plan`. Passa a ✅ quando a implantação for concluída (TC-008 do `docs/ROADMAP.md`) | ➖ opcional |

## Entregáveis
| Entregável | Onde | Status |
|---|---|---|
| Repositório Git: código-fonte completo | GitHub do grupo | ⏳ subir |
| Documentação da API | automática em `/docs` (Swagger) + `README.md` | ✅ |
| Scripts ou notebooks de demonstração | `scripts/executar_tc.py`, `notebooks/01–03` | ✅ |
| Relatório técnico (AG, LLM, comparativo, desafios, arquitetura) | `docs/relatorio_tecnico.md` (modelo) → exportar PDF | ⏳ completar |
| Vídeo de até 15 min (YouTube/Vimeo, público ou não listado) | `docs/roteiro_video.md` | ⏳ gravar |
| Entrega na plataforma até **19/01/2027** | on.fiap.com.br → Fase 2 → Entregue seu Tech Challenge | ⏳ |
