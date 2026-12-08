"""Otimização dos modelos de triagem da Fase 1 com algoritmo genético (Tech Challenge Fase 2, Projeto 1).

Onde entra no TC: item 1 (AG) e parte do item 2 (fitness em paralelo + MLflow).

Módulos, na ordem de leitura recomendada:
- cromossomo:   codificação híbrida (tipo de modelo + hiperparâmetros + máscara de features + limiar)
- operadores:   seleção por torneio, cruzamento e mutação
- fitness:      F2 em validação cruzada no treino, com cache e avaliação em paralelo
- algoritmo:    laço do AG com logging e histórico por geração
- rastreamento: o mesmo laço registrado no MLflow (monitoramento)
"""
