# ADR 002: Fitness = F2 em validação cruzada − penalidade por número de medidas

**Status:** proposta

## Contexto
Na triagem, um falso negativo (maligno classificado como benigno) atrasa o tratamento. Na Fase 1, o grupo escolheu **F2** (o recall pesa o dobro da precisão).

## Decisão
`fitness = F2(CV 5 dobras no treino, mesmas dobras da Fase 1) − 0,02 × (medidas usadas / 30)`.

## Consequências
- ✅ Comparação justa com a Fase 1 (mesma métrica e mesmas dobras).
- ✅ Entre modelos com F2 parecido, vence o mais simples (mais fácil de explicar ao médico e à LLM).
- ⚠️ Centenas de avaliações nas mesmas dobras tornam o fitness otimista. Por isso a escolha final é na **validação**, e o **teste** é usado uma única vez.
