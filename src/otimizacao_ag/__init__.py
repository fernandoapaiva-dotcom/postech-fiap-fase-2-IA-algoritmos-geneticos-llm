"""Otimização dos modelos de triagem da Fase 1 com algoritmo genético (Tech Challenge Fase 2, Projeto 1).

Módulos:
- cromossomo: codificação híbrida (tipo de modelo + hiperparâmetros + máscara de features + limiar)
- operadores: seleção por torneio, cruzamento e mutação
- fitness:    F2 em validação cruzada no treino, com cache
- algoritmo:  laço do AG com logging e histórico por geração
"""
