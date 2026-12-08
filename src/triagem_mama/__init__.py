"""Código compartilhado entre os notebooks.
Os notebooks contam a história da análise; aqui fica somente
o que se repete entre eles (caminhos, carga e divisão dos dados, montagem dos modelos).

Onde entra no TC: é a base herdada da Fase 1. Os itens 1, 2 e 3 da Fase 2 usam
este pacote para carregar os dados, dividir treino/validação/teste e montar os
pipelines, do mesmo jeito que a Fase 1. Isso garante uma comparação justa.

Módulos: config (constantes), dados (carga e split), modelagem (pipelines e métricas).
"""
