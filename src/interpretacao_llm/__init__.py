"""Item 3 do Projeto 1: explicações em linguagem natural dos resultados do modelo, geradas por LLM.

Ideia central: o Python calcula, a LLM só redige. Nenhum número da explicação nasce
na LLM. Isso reduz alucinação e deixa cada frase verificável (ver avaliacao.py).

Módulos, na ordem de leitura recomendada:
- cliente:    cliente OpenAI-compatível (OpenAI, Groq, Gemini, Ollama ou "falso" para testes), via .env
- explicador: calcula os fatos em Python e pede à LLM só a explicação (JSON)
- avaliacao:  checagens automáticas de qualidade + LLM como juiz (opcional)
"""
