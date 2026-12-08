# Imagem da API de triagem (item 2 do TC). Stateless: pode ter N réplicas atrás de um balanceador.
# A mesma imagem roda no docker-compose (3 réplicas + nginx), no Kubernetes (HPA) e na OCI.

# "slim": imagem Debian enxuta, só com o Python. Menor = build e deploy mais rápidos.
FROM python:3.13-slim

WORKDIR /app
# Dependências ANTES do código: o Docker guarda esta camada em cache. Mudar um .py
# não reinstala os pacotes; só uma mudança no requirements-api.txt reinstala.
# requirements-api.txt é a lista enxuta da API (sem MLflow, matplotlib, notebooks).
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

COPY pyproject.toml .
COPY src/ src/
# Só o modelo final entra na imagem; dados, relatórios e o .env ficam de fora.
COPY models/modelo_triagem.joblib models/modelo_triagem.joblib
# Instala os pacotes de src/ (api_triagem, triagem_mama...). --no-deps: as dependências
# já vieram acima. Editável (-e): config.py acha a raiz do projeto (e a pasta models/)
# subindo a partir de src/.
RUN pip install --no-cache-dir --no-deps -e .

# a chave da LLM vem do ambiente em tempo de execução (nunca dentro da imagem)
ENV LOG_LEVEL=INFO
EXPOSE 8000
# O Docker chama /saude a cada 30 s. Se falhar, o contêiner fica "unhealthy". O
# docker-compose espera esse "healthy" antes de ligar o nginx (depends_on).
# Usa o urllib do próprio Python porque a imagem slim não tem curl.
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/saude')"
# 0.0.0.0: aceita conexões de fora do contêiner (127.0.0.1 só aceitaria de dentro).
# --workers 2: dois processos por contêiner. Cada um carrega o modelo e tem os
# seus contadores de /metricas (a API não compartilha estado nem entre processos).
CMD ["uvicorn", "api_triagem.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
