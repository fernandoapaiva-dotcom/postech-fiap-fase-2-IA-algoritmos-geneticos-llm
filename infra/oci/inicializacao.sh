#!/bin/bash
# =============================================================================
# Roda UMA vez, no primeiro boot de cada VM do pool (cloud-init).
# Instala o Docker, clona o repositório, cria o .env e sobe a API na porta 8000.
# Obs.: sem "set -x" de propósito, para a chave da LLM não aparecer nos logs.
# =============================================================================
set -eu

# 1) Docker e Git
apt-get update -y
apt-get install -y docker.io git
systemctl enable --now docker

# 2) Firewall interno do Ubuntu da OCI: por padrão só libera a porta 22.
#    Abrimos a 8000 para o Load Balancer conseguir falar com a API.
iptables -I INPUT 1 -p tcp --dport 8000 -j ACCEPT
netfilter-persistent save || true

# 3) Código do projeto
git clone --depth 1 "${repo_url}" /opt/tc

# 4) Configuração da LLM (fica só dentro da VM, nunca no Git)
cat > /opt/tc/.env <<ENV
LLM_API_KEY=${llm_api_key}
LLM_BASE_URL=${llm_base_url}
LLM_MODELO=${llm_modelo}
ENV
chmod 600 /opt/tc/.env

# 5) Build da imagem (o mesmo Dockerfile do projeto) e API no ar.
#    --network host: a API escuta direto na porta 8000 da VM.
cd /opt/tc
docker build -t tc-api .
docker run -d --name api --restart unless-stopped --network host --env-file .env tc-api
