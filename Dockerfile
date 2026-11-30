# Imagem da API de triagem (item 2 do TC). Stateless: pode ter N réplicas atrás de um balanceador.
FROM python:3.13-slim

WORKDIR /app
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

COPY pyproject.toml .
COPY src/ src/
COPY models/modelo_triagem.joblib models/modelo_triagem.joblib
RUN pip install --no-cache-dir --no-deps -e .

# a chave da LLM vem do ambiente em tempo de execução (nunca dentro da imagem)
ENV LOG_LEVEL=INFO
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/saude')"
CMD ["uvicorn", "api_triagem.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
