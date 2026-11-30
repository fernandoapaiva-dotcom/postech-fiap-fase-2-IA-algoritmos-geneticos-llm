# ADR 003: LLM via API compatível com OpenAI, configurável pelo .env

**Status:** proposta

## Contexto
O TC pede uma LLM pré-treinada para explicar os resultados. Há opções pagas (OpenAI), com plano gratuito (Groq, Gemini) e locais (Ollama). Os dados são de pacientes.

## Decisão
- Um cliente único (`interpretacao_llm/cliente.py`) que fala o protocolo da OpenAI. O provedor e o modelo vêm do `.env`.
- **A LLM não calcula nada:** probabilidade, limiar e fatores são calculados em Python e enviados prontos.
- Saída obrigatoriamente em JSON, com checagem automática de qualidade.

## Consequências
- ✅ Trocar de provedor é mudar 3 linhas no `.env`. O modo `falso` permite testes sem internet.
- ✅ Para dados reais de pacientes, dá para usar **Ollama local**: nada sai do hospital.
- ⚠️ Com API externa, enviar dados clínicos exige anonimização e um contrato com o provedor (LGPD).
