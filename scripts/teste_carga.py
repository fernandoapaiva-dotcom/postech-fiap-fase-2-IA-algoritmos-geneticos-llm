"""Gera carga na API para DEMONSTRAR a escalabilidade automática (só biblioteca padrão).

Uso (dentro da pasta do repositório):
    python scripts/teste_carga.py http://localhost:8081 --minutos 5

Chama o POST /prever sem parar, com várias conexões em paralelo. A CPU das
réplicas sobe e o autoscaler (HPA no Kubernetes, ou autoscaling da nuvem)
cria mais réplicas. Quando a carga para, as réplicas voltam ao mínimo.

Onde entra no TC: item 2 (escalabilidade automática). É o "gatilho" da
demonstração do HPA (prints 11 a 13 em reports/prints/).

Por que /prever e não /explicar? O /prever gasta CPU da própria réplica, que é
o que o autoscaler mede. O /explicar passa a maior parte do tempo esperando a
LLM externa (pouca CPU) e ainda gastaria tokens.
Por que threads (e não processos)? Cada thread passa quase todo o tempo
esperando a rede, e aí as threads do Python funcionam bem.
"""
import argparse
import json
import threading
import time
import urllib.request
from pathlib import Path

# exemplo_exame.json fica na raiz do repositório (um nível acima de scripts/)
EXAME = Path(__file__).resolve().parents[1] / "exemplo_exame.json"


def trabalhador(url: str, fim: float, corpo: bytes, contagem: dict, trava: threading.Lock) -> None:
    """Uma 'pessoa' mandando exames sem parar até o tempo acabar."""
    while time.time() < fim:
        req = urllib.request.Request(f"{url}/prever", data=corpo, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                ok = resp.status == 200
        except Exception:
            ok = False
        with trava:  # várias threads somam no mesmo contador
            contagem["ok" if ok else "erro"] += 1


def main() -> None:
    """Dispara `--conexoes` threads contra a API por `--minutos` e mostra o placar a cada 15 s."""
    p = argparse.ArgumentParser()
    p.add_argument("url", help="ex.: http://localhost:8081")
    p.add_argument("--minutos", type=float, default=5)
    p.add_argument("--conexoes", type=int, default=30)
    a = p.parse_args()

    corpo = EXAME.read_bytes()
    json.loads(corpo)  # confere se o JSON do exame é válido antes de começar
    fim = time.time() + a.minutos * 60
    contagem, trava = {"ok": 0, "erro": 0}, threading.Lock()
    threads = [threading.Thread(target=trabalhador, args=(a.url.rstrip("/"), fim, corpo, contagem, trava), daemon=True)
               for _ in range(a.conexoes)]
    for t in threads:
        t.start()
    print(f"Carga por {a.minutos} min com {a.conexoes} conexões em paralelo.")
    while time.time() < fim:
        time.sleep(15)
        print(time.strftime("%H:%M:%S"), contagem)
    print("Fim:", contagem)


if __name__ == "__main__":
    main()
