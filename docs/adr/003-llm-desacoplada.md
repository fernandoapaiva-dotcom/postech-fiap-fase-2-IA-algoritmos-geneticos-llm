# ADR 003: LLM via API compatível com OpenAI, configurável pelo .env

**Status:** aceita (07/12/2026). Implementada em `src/interpretacao_llm/` (`cliente.py`, `explicador.py`,
`avaliacao.py`). Evidências: `reports/llm_avaliacao.csv` (nota 1,0 nas 8 checagens, com e sem few-shot) e o incidente
do Groq (`docs/ROADMAP.md`): o modelo `llama-3.3-70b-versatile` foi desligado em 16/08/2026 e a troca para
`openai/gpt-oss-120b` foi feita só no `.env`, sem mudar código.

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
