# ADR 001: Cromossomo híbrido para o algoritmo genético

**Status:** aceita (07/12/2026). Implementada em `src/otimizacao_ag/cromossomo.py` e validada pelos
experimentos (`reports/experimentos_resumo.csv`).

## Contexto
O modelo da Fase 1 (Regressão Logística, 24 medidas, limiar 0,33) já tem recall de 0,969 e AUC de 0,999 no teste. Otimizar só os hiperparâmetros dele deixaria pouquíssimo espaço para ganho.

## Decisão
Cada indivíduo carrega **tipo de modelo** (LR, RF ou KNN) + **hiperparâmetros de todos os modelos** (só os do tipo ativo são usados) + **máscara binária das 30 medidas** + **limiar de decisão**. Cada parte usa o operador do seu tipo de gene (Aula 3 de AG):
- uniforme para categóricos, inteiros e a máscara;
- aritmético para reais;
- mutação gaussiana com limite e bit flip.

## Consequências
- ✅ O AG pode achar modelos **mais simples** com o mesmo desempenho (o vencedor, E1 seed 2, usa 12 medidas em vez de 24, com o mesmo recall na validação).
- ✅ O cruzamento entre pais de tipos diferentes é sempre válido, porque todos os genes existem em todos os indivíduos.
- ⚠️ O espaço de busca é enorme (2³⁰ máscaras), o que exige mais avaliações. Mitigado com cache, hotstart e paralelismo.
