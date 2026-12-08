"""Cliente único para LLMs com API compatível com a da OpenAI.

Onde entra no TC: item 3 (integrar uma LLM pré-treinada). É a "tomada" onde
qualquer provedor se encaixa; explicador.py e avaliacao.py só falam com ela.

Conceito: desacoplamento do provedor (ADR 003). Quase todos os provedores
aceitam o formato de chat da OpenAI. Por isso um cliente só serve para todos,
e trocar de provedor é editar o .env. Para dados reais de pacientes, isso permite
usar o Ollama local, e nada sai do hospital (LGPD).

As aulas usam a OpenAI (gpt-3.5-turbo, que já foi descontinuado). Este módulo deixa você trocar
de provedor só mudando o arquivo .env, sem mexer no código dos notebooks:

| Provedor        | Custo                  | LLM_BASE_URL                                               | Exemplo de LLM_MODELO     |
|-----------------|------------------------|------------------------------------------------------------|---------------------------|
| OpenAI          | pago                   | (deixe vazio)                                              | gpt-4o-mini               |
| Groq            | tem plano gratuito     | https://api.groq.com/openai/v1                             | openai/gpt-oss-120b       |
| Google Gemini   | tem plano gratuito     | https://generativelanguage.googleapis.com/v1beta/openai/   | gemini-2.5-flash          |
| Ollama (local)  | grátis, roda no seu PC | http://localhost:11434/v1                                  | llama3.2                  |
| Falso (testes)  | grátis, sem internet   | LLM_PROVEDOR=falso                                         | -                         |

Exemplo de .env (NUNCA suba esse arquivo para o GitHub; ele já está no .gitignore):

    LLM_API_KEY=sua-chave-aqui
    LLM_BASE_URL=https://api.groq.com/openai/v1
    LLM_MODELO=openai/gpt-oss-120b

Os nomes de modelo mudam com frequência: confira na página do provedor.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

try:
    from dotenv import load_dotenv
    # procura o .env subindo a partir da pasta atual (funciona na raiz e em subpastas, como notebooks/)
    for pasta in [Path.cwd(), *Path.cwd().parents]:
        if (pasta / ".env").exists():
            load_dotenv(pasta / ".env")
            break
except ImportError:  # python-dotenv é opcional
    pass


@dataclass
class ConfigLLM:
    """Configuração da LLM lida do ambiente (.env) no momento em que é criada.

    Atributos:
        provedor: "openai_compat" (qualquer API no formato da OpenAI) ou "falso" (testes).
        api_key: LLM_API_KEY (ou OPENAI_API_KEY, por compatibilidade com as aulas).
        base_url: endereço do provedor; vazio = OpenAI.
        modelo: nome do modelo no provedor.
        temperatura: 0,2 = respostas estáveis. Queremos explicação consistente,
            não criatividade.
    """

    # default_factory (e não um valor fixo): lê o ambiente a cada ConfigLLM(),
    # e não só uma vez quando o módulo é importado. O teste da API depende disso:
    # ele liga LLM_PROVEDOR=falso depois do import.
    provedor: str = field(default_factory=lambda: os.getenv("LLM_PROVEDOR", "openai_compat"))
    api_key: str | None = field(default_factory=lambda: os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY"))
    base_url: str | None = field(default_factory=lambda: os.getenv("LLM_BASE_URL") or None)
    modelo: str = field(default_factory=lambda: os.getenv("LLM_MODELO", "gpt-4o-mini"))
    temperatura: float = 0.2


def criar_cliente(config: ConfigLLM | None = None):
    """Devolve um cliente com a interface `client.chat.completions.create(...)` da OpenAI.

    Parâmetros:
        config: configuração; se omitida, lê do .env.
    Retorna: ClienteFalso (se provedor = "falso") ou um cliente openai.OpenAI.
    Erro: RuntimeError se não houver chave e o endereço não for local (Ollama).
    """
    config = config or ConfigLLM()
    if config.provedor == "falso":
        return ClienteFalso()
    # import tardio: quem só usa o modo falso (testes) não precisa do pacote openai
    from openai import OpenAI
    # Ollama local não pede chave; qualquer outro endereço pede
    if not config.api_key and not (config.base_url or "").startswith("http://localhost"):
        raise RuntimeError(
            "Nenhuma chave encontrada. Crie um arquivo .env com LLM_API_KEY (veja o topo de llm_cliente.py) "
            "ou use LLM_PROVEDOR=falso para testar sem internet."
        )
    return OpenAI(api_key=config.api_key or "ollama", base_url=config.base_url)


def conversar(mensagens: list[dict], config: ConfigLLM | None = None, cliente=None, **kwargs) -> str:
    """Atalho: manda a lista de mensagens e devolve só o texto da resposta.

    Exemplo:
        conversar([{"role": "user", "content": "Olá"}])  # -> "Olá! Como posso ajudar?"
    """
    config = config or ConfigLLM()
    cliente = cliente or criar_cliente(config)
    resposta = cliente.chat.completions.create(
        model=config.modelo, messages=mensagens, temperature=kwargs.pop("temperature", config.temperatura), **kwargs
    )
    return resposta.choices[0].message.content


# ---------------------------------------------------------------------------
# Embeddings (para o RAG da Aula 5)
# ---------------------------------------------------------------------------
def criar_embeddings():
    """Devolve um objeto de embeddings do LangChain, escolhido pelo .env (EMB_PROVEDOR).

    - openai_compat (padrão): usa LLM_API_KEY/LLM_BASE_URL e EMB_MODELO.
        OpenAI: text-embedding-3-small | Gemini: gemini-embedding-001 | Ollama: nomic-embed-text
        (o Groq NÃO tem embeddings: com Groq, use EMB_PROVEDOR=local)
    - local: modelo ONNX pequeno do Chroma (all-MiniLM-L6-v2), roda na CPU, baixa ~80 MB na 1ª vez.
        Funciona sem chave, mas é treinado em inglês: em português a busca fica mais fraca.
    - falso: vetores determinísticos sem significado. Só para testar o código.
    """
    provedor = os.getenv("EMB_PROVEDOR", "openai_compat")
    if provedor == "falso" or os.getenv("LLM_PROVEDOR") == "falso":
        from langchain_core.embeddings import DeterministicFakeEmbedding
        return DeterministicFakeEmbedding(size=256)
    if provedor == "local":
        return _EmbeddingsChromaLocal()
    from langchain_openai import OpenAIEmbeddings
    config = ConfigLLM()
    return OpenAIEmbeddings(
        model=os.getenv("EMB_MODELO", "text-embedding-3-small"),
        api_key=config.api_key or "ollama",
        base_url=config.base_url,
        check_embedding_ctx_length=False,  # necessário para provedores que não são a OpenAI
    )


class _EmbeddingsChromaLocal:
    """Adapta o embedding padrão do Chroma para a interface do LangChain."""

    def __init__(self):
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
        self._fn = DefaultEmbeddingFunction()

    def embed_documents(self, textos):
        return [list(map(float, v)) for v in self._fn(list(textos))]

    def embed_query(self, texto):
        return self.embed_documents([texto])[0]


# ---------------------------------------------------------------------------
# Cliente falso: permite rodar e testar os notebooks sem chave e sem internet.
# Ele NÃO é uma LLM: só devolve respostas previsíveis no mesmo formato da API.
# ---------------------------------------------------------------------------
class ClienteFalso:
    """Imita o cliente da OpenAI, sem rede e sem chave (usado nos testes).

    Guarda cada chamada em `self.chamadas`, e um teste pode conferir o que foi
    enviado à "LLM" (ex.: se o prompt levou o bloco <dados>).
    Com response_format JSON, devolve um JSON válido, mas sem os campos esperados:
    é de propósito, para as checagens de qualidade reprovarem respostas falsas.
    """

    def __init__(self):
        # mesmo "caminho" da biblioteca oficial: cliente.chat.completions.create(...)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        self.chamadas: list[dict] = []

    def _create(self, model=None, messages=None, tools=None, **kwargs):
        self.chamadas.append({"model": model, "messages": messages, "tools": tools, **kwargs})
        ultima = messages[-1]
        ultima_conteudo = ultima["content"] if isinstance(ultima, dict) else ultima.content
        # se há ferramentas e a última mensagem é do usuário, simula uma chamada de função
        if tools and (ultima.get("role") if isinstance(ultima, dict) else ultima.role) == "user":
            funcao = tools[0]["function"]
            args = {nome: "VALOR_DE_TESTE" for nome in funcao["parameters"].get("required", [])}
            chamada = SimpleNamespace(
                id="call_teste", type="function",
                function=SimpleNamespace(name=funcao["name"], arguments=json.dumps(args)),
            )
            mensagem = SimpleNamespace(role="assistant", content=None, tool_calls=[chamada])
        else:
            texto = f"[resposta falsa] Recebi {len(messages)} mensagem(ns). Início da última: {str(ultima_conteudo)[:80]!r}"
            if kwargs.get("response_format", {}).get("type") == "json_object":
                texto = json.dumps({"resposta_falsa": True})
            mensagem = SimpleNamespace(role="assistant", content=texto, tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=mensagem, finish_reason="stop")],
                               usage=SimpleNamespace(prompt_tokens=0, completion_tokens=0, total_tokens=0))
