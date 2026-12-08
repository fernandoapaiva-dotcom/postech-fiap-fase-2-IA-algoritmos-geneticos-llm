# ADR 002: Fitness = F2 em validação cruzada − penalidade por número de medidas

**Status:** aceita (07/12/2026). Implementada em `src/otimizacao_ag/fitness.py` (`fbeta_score` com beta=2 e
`penalidade_features=0.02`). Evidência: `reports/comparativo_teste.csv`. No teste, o vencedor do AG teve recall 1,000
e 0 falsos negativos com 12 medidas, contra recall 0,969 e 1 falso negativo da Fase 1 com 24.

## Contexto
Na triagem, um falso negativo (maligno classificado como benigno) atrasa o tratamento. Na Fase 1, o grupo escolheu **F2** (o recall pesa o dobro da precisão).

## Decisão
`fitness = F2(CV 5 dobras no treino, mesmas dobras da Fase 1) − 0,02 × (medidas usadas / 30)`.

## Consequências
- ✅ Comparação justa com a Fase 1 (mesma métrica e mesmas dobras).
- ✅ Entre modelos com F2 parecido, vence o mais simples (mais fácil de explicar ao médico e à LLM).
- ⚠️ Centenas de avaliações nas mesmas dobras tornam o fitness otimista. Por isso a escolha final é na **validação**, e o **teste** é usado uma única vez.
