"""Executa o Tech Challenge Fase 2 (Projeto 1) de ponta a ponta e gera o material do relatório.

Uso (na pasta tech-challenge/, com o .venv ativado):

    python scripts/executar_tc.py tudo                 # todas as etapas, na ordem (~10–25 min)
    python scripts/executar_tc.py tudo --rapido        # versão curta só para conferir se está tudo OK (~1–2 min)

    python scripts/executar_tc.py ambiente             # 0. confere Python, pacotes, dados e .env
    python scripts/executar_tc.py testes               # 1. roda os testes automatizados (pytest)
    python scripts/executar_tc.py experimentos         # 2. 3 configurações do AG x 3 sementes (MLflow)
    python scripts/executar_tc.py selecionar           # 3. escolhe o vencedor NA VALIDAÇÃO (regra fixa)
    python scripts/executar_tc.py teste-final          # 4. avalia vencedor e Fase 1 no TESTE (uma única vez)
    python scripts/executar_tc.py modelo-final         # 5. salva models/modelo_triagem.joblib para a API
    python scripts/executar_tc.py llm                  # 6. explicações da LLM + avaliação de qualidade
    python scripts/executar_tc.py relatorio            # 7. junta tudo em reports/resultados.md + figuras

Tudo que é gerado vai para reports/ (tabelas CSV, figuras PNG, JSON) e para o MLflow (mlflow.db).
O texto do relatório técnico fica em docs/relatorio_tecnico.md (modelo para o grupo completar).
"""
# Para estudar (fora do --help de propósito):
# - Onde entra no TC: é o "maestro" dos itens 1, 2 e 3. Cada etapa chama o código de src/.
# - Conceito central: protocolo treino / validação / teste.
#     treino     -> o AG busca (fitness em CV);
#     validação  -> escolhe o vencedor com uma regra fixada ANTES (etapa 3);
#     teste      -> usado UMA vez (etapa 4), protegido por uma trava em arquivo.
#   O AG testa centenas de configurações nas mesmas dobras, então o fitness dele é
#   otimista. Só dados que ele nunca viu dão uma comparação honesta com a Fase 1.
# - Cada etapa devolve True/False: o main() para na primeira que falhar.

from __future__ import annotations

import argparse
import importlib
import json
import logging
import os
import random
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

RAIZ = Path(__file__).resolve().parents[1]
REPORTS = RAIZ / "reports"
FIGURAS = REPORTS / "figuras"
EXPERIMENTOS = REPORTS / "experimentos"
# Se este arquivo existe, o teste já foi usado e a etapa 4 se recusa a rodar de novo
TRAVA_TESTE = REPORTS / "TESTE_JA_AVALIADO.json"

log = logging.getLogger("executar_tc")

# ---------------------------------------------------------------------------
# Configurações dos experimentos (o TC pede pelo menos 3, variando população, mutação etc.)
# ---------------------------------------------------------------------------
# Variamos população e mutação JUNTAS, do "pequeno e conservador" (E1) ao "grande e
# exploratório" (E3). O nome de cada experimento já diz o que ele testa.
EXPERIMENTOS_AG = {
    "E1_pop10_mut_fraca": dict(tamanho_populacao=10, prob_mutacao_gene=0.10, intensidade_mutacao=0.05),
    "E2_pop20_mut_media": dict(tamanho_populacao=20, prob_mutacao_gene=0.20, intensidade_mutacao=0.15),
    "E3_pop30_mut_forte": dict(tamanho_populacao=30, prob_mutacao_gene=0.40, intensidade_mutacao=0.30),
}
# 3 sementes por configuração: o AG é estocástico, e uma execução só poderia ser sorte.
SEMENTES = (1, 2, 3)
N_GERACOES = 15

# Fase 1: GridSearchCV com 5 dobras (LR 10 + LR sem redundância 10 + RF 18 + KNN 12 = 50 combinações)
TREINOS_GRIDSEARCH_FASE1 = 50 * 5


def titulo(texto: str) -> None:
    """Imprime o cabeçalho de uma etapa entre linhas de "="."""
    print(f"\n{'=' * 78}\n{texto}\n{'=' * 78}", flush=True)


def carregar_split():
    """Carrega o dataset e devolve a mesma Divisao treino/validação/teste da Fase 1."""
    # imports dentro das funções: o --help e cada etapa só carregam o que usam
    from triagem_mama.dados import carregar_dados, dividir_dados, separar_X_y
    X, y = separar_X_y(carregar_dados())
    return dividir_dados(X, y)


def metricas_no_conjunto(ind, d, conjunto: str) -> dict:
    """Treina o indivíduo no TREINO e mede no conjunto pedido ('val' ou 'teste').

    Parâmetros:
        ind: indivíduo (vencedor do AG ou o da Fase 1).
        d: Divisao dos dados.
        conjunto: "val" ou "teste".
    Retorna: dict de calcular_metricas() + "AUC-ROC" e "AP".
    """
    from otimizacao_ag.fitness import montar_pipeline, prever_com_limiar
    from triagem_mama.config import CLASSE_POSITIVA
    from triagem_mama.modelagem import calcular_metricas

    X_av, y_av = (d.X_val, d.y_val) if conjunto == "val" else (d.X_teste, d.y_teste)
    pipe = montar_pipeline(ind, list(d.X_treino.columns)).fit(d.X_treino, d.y_treino)
    idx = list(pipe.classes_).index(CLASSE_POSITIVA)
    prob = pipe.predict_proba(X_av)[:, idx]
    m = calcular_metricas(y_av, prever_com_limiar(prob, ind.genes["limiar"]))
    # AUC e AP usam a probabilidade, não a classe: medem o ranking, sem depender do limiar
    from sklearn.metrics import average_precision_score, roc_auc_score
    m["AUC-ROC"] = roc_auc_score((y_av == CLASSE_POSITIVA).astype(int), prob)
    m["AP"] = average_precision_score((y_av == CLASSE_POSITIVA).astype(int), prob)
    return m


def individuo_fase1(d):
    """O campeão da Fase 1 como Individuo (a linha de base da comparação)."""
    # Random(0) só preenche genes dormentes: o resultado é sempre o mesmo LR
    from otimizacao_ag.cromossomo import individuo_fase1 as fase1
    return fase1(list(d.X_treino.columns), random.Random(0))


# ---------------------------------------------------------------------------
# 0. Ambiente
# ---------------------------------------------------------------------------
def etapa_ambiente(args) -> bool:
    """Etapa 0: confere Python, pacotes, dados, LLM e CPU. Não altera nada."""
    titulo("0. Conferindo o ambiente")
    ok = True
    v = sys.version_info
    print(f"Python {v.major}.{v.minor}.{v.micro} {'✅' if v >= (3, 12) else '❌ (precisa 3.12 ou mais novo)'}")
    ok &= v >= (3, 12)
    no_venv = sys.prefix != sys.base_prefix
    print(f"Ambiente virtual ativo: {'✅' if no_venv else '⚠️ não (ative o .venv antes)'}")

    for pacote in ["numpy", "pandas", "sklearn", "joblib", "matplotlib", "mlflow", "fastapi", "openai",
                   "dotenv", "pytest", "triagem_mama", "otimizacao_ag", "interpretacao_llm", "api_triagem"]:
        try:
            m = importlib.import_module(pacote)
            print(f"  {pacote:<18} ✅ {getattr(m, '__version__', '')}")
        except Exception as erro:  # noqa: BLE001
            print(f"  {pacote:<18} ❌ {type(erro).__name__}: {str(erro)[:80]}")
            ok = False

    dados = RAIZ / "data" / "raw" / "data.csv"
    print(f"Dados ({dados.relative_to(RAIZ)}): {'✅' if dados.exists() else '❌ não encontrado'}")
    ok &= dados.exists()

    from interpretacao_llm.cliente import ConfigLLM
    cfg = ConfigLLM()
    if cfg.provedor == "falso":
        print("LLM: ⚠️ LLM_PROVEDOR=falso (a etapa 6 roda, mas com respostas de mentira)")
    elif cfg.api_key or (cfg.base_url or "").startswith("http://localhost"):
        print(f"LLM: ✅ modelo {cfg.modelo} em {cfg.base_url or 'OpenAI'}")
    else:
        print("LLM: ⚠️ sem chave no .env (a etapa 6 será pulada). Veja .env.exemplo")
    print(f"Núcleos de CPU: {os.cpu_count()}")
    print("\nResultado:", "✅ tudo certo" if ok else "❌ corrija os itens acima antes de seguir")
    return ok


# ---------------------------------------------------------------------------
# 1. Testes
# ---------------------------------------------------------------------------
def etapa_testes(args) -> bool:
    """Etapa 1: roda o pytest com a LLM falsa (sem gastar tokens nem depender de internet)."""
    titulo("1. Testes automatizados (pytest)")
    r = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=RAIZ,
                       env={**os.environ, "LLM_PROVEDOR": "falso"})
    print("✅ testes passaram" if r.returncode == 0 else "❌ há testes falhando")
    return r.returncode == 0


# ---------------------------------------------------------------------------
# 2. Experimentos do AG
# ---------------------------------------------------------------------------
def etapa_experimentos(args) -> bool:
    """Etapa 2: roda as 3 configurações do AG x 3 sementes, registrando tudo no MLflow.

    Para cada execução, mede também o melhor indivíduo na VALIDAÇÃO. É isso que a
    etapa 3 usa para escolher. Saída: reports/experimentos_resumo.csv.
    """
    import pandas as pd
    from otimizacao_ag.algoritmo import ConfigAG, salvar_resultado
    from otimizacao_ag.rastreamento import executar_ag_rastreado

    titulo("2. Experimentos do algoritmo genético (3 configurações x sementes)")
    d = carregar_split()
    EXPERIMENTOS.mkdir(parents=True, exist_ok=True)
    sementes = (1,) if args.rapido else SEMENTES
    linhas = []
    for nome, params in EXPERIMENTOS_AG.items():
        for seed in sementes:
            params_exec = dict(params)
            if args.rapido:
                params_exec["tamanho_populacao"] = min(6, params["tamanho_populacao"])
            cfg = ConfigAG(nome=f"{nome}_s{seed}", n_geracoes=3 if args.rapido else N_GERACOES,
                           n_jobs_fitness=args.n_jobs, seed=seed, **params_exec)
            print(f"-> {cfg.nome}: população {cfg.tamanho_populacao}, mutação {cfg.prob_mutacao_gene}/"
                  f"{cfg.intensidade_mutacao}, {cfg.n_geracoes} gerações ...", flush=True)
            res = executar_ag_rastreado(d.X_treino, d.y_treino, cfg, experimento="tc-fase2-ag")
            salvar_resultado(res, list(d.X_treino.columns), EXPERIMENTOS)
            val = metricas_no_conjunto(res.melhor, d, "val")
            linha = {"experimento": nome, "seed": seed, "fitness_cv": res.melhor.fitness,
                     "f2_cv": res.melhor.detalhes["f2_cv"], "recall_cv": res.melhor.detalhes["recall_cv"],
                     "recall_val": val["Recall (M)"], "f2_val": val["F2 (M)"], "precisao_val": val["Precisão (M)"],
                     "fn_val": val["Falsos negativos"], "fp_val": val["Falsos positivos"],
                     "n_features": res.melhor.n_features, "modelo": res.melhor.modelo,
                     "descricao": res.melhor.descricao(), "treinos": res.avaliacoes,
                     "geracoes": len(res.historico), "tempo_s": round(res.tempo_total, 1),
                     "arquivo_melhor": f"experimentos/{cfg.nome}_melhor.json"}
            linhas.append(linha)
            print(f"   melhor: {linha['descricao']} | fitness CV {linha['fitness_cv']:.4f} | "
                  f"recall val {linha['recall_val']:.3f} | {linha['treinos']} treinos em {linha['tempo_s']}s")
    tabela = pd.DataFrame(linhas)
    tabela.to_csv(REPORTS / "experimentos_resumo.csv", index=False)
    print(f"\nResumo salvo em reports/experimentos_resumo.csv ({len(tabela)} execuções)")
    return True


# ---------------------------------------------------------------------------
# 3. Seleção na validação
# ---------------------------------------------------------------------------
# A regra fica escrita no código, e não só na cabeça do grupo: assim ninguém pode
# ajustá-la depois de ver quem ganhou. Recall vem primeiro pelo mesmo motivo do F2.
REGRA_SELECAO = ("maior recall (M) na validação -> maior F2 na validação -> menos medidas -> "
                 "maior fitness em CV (regra definida antes de ver os resultados, como na Fase 1)")


def etapa_selecionar(args) -> bool:
    """Etapa 3: aplica REGRA_SELECAO a todas as execuções e salva o vencedor em reports/selecao.json."""
    import pandas as pd

    titulo("3. Escolha do vencedor na VALIDAÇÃO")
    arq = REPORTS / "experimentos_resumo.csv"
    if not arq.exists():
        print("❌ rode antes: python scripts/executar_tc.py experimentos")
        return False
    tab = pd.read_csv(arq)
    print("Regra:", REGRA_SELECAO)
    # a ordenação É a regra: cada coluna seguinte só desempata a anterior
    ordenada = tab.sort_values(["recall_val", "f2_val", "n_features", "fitness_cv"],
                               ascending=[False, False, True, False])
    vencedor = ordenada.iloc[0].to_dict()

    d = carregar_split()
    fase1 = metricas_no_conjunto(individuo_fase1(d), d, "val")
    escolha = {"regra": REGRA_SELECAO, "vencedor": vencedor,
               "fase1_validacao": {k: float(v) for k, v in fase1.items()}}
    (REPORTS / "selecao.json").write_text(json.dumps(escolha, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"\nVencedor: {vencedor['experimento']} (seed {vencedor['seed']})")
    print(f"  {vencedor['descricao']}")
    print(f"  validação: recall {vencedor['recall_val']:.3f} | F2 {vencedor['f2_val']:.3f} | "
          f"FN {int(vencedor['fn_val'])} | FP {int(vencedor['fp_val'])}")
    print(f"Fase 1 na validação: recall {fase1['Recall (M)']:.3f} | F2 {fase1['F2 (M)']:.3f} | "
          f"FN {fase1['Falsos negativos']} | FP {fase1['Falsos positivos']}")
    print("Salvo em reports/selecao.json")
    return True


def individuo_vencedor(d):
    """Reconstrói o vencedor a partir de selecao.json. Devolve (Individuo, dict da seleção)."""
    # reaproveita o leitor de JSON de treinar_modelo_final.py (scripts/ entra no sys.path no main)
    from importlib import import_module
    sel = json.loads((REPORTS / "selecao.json").read_text(encoding="utf-8"))
    treinar = import_module("treinar_modelo_final")
    return treinar.individuo_do_json(str(REPORTS / sel["vencedor"]["arquivo_melhor"]), list(d.X_treino.columns)), sel


# ---------------------------------------------------------------------------
# 4. Teste final (uma única vez)
# ---------------------------------------------------------------------------
def etapa_teste_final(args) -> bool:
    """Etapa 4: avalia o vencedor e a Fase 1 no TESTE, uma única vez, e cria a trava.

    Por que só uma vez? Se o grupo olhar o teste, mudar algo e avaliar de novo, o
    teste passa a ser usado para escolher, e deixa de ser uma medida honesta.
    """
    import pandas as pd

    titulo("4. Avaliação final no TESTE (uma única vez)")
    if not (REPORTS / "selecao.json").exists():
        print("❌ rode antes: python scripts/executar_tc.py selecionar")
        return False
    # A trava: já avaliado -> não reavalia. Devolve True (e não False) para o "tudo"
    # seguir para as próximas etapas sem tocar no teste.
    # --rapido passa porque não grava a trava nem vale para o relatório.
    if TRAVA_TESTE.exists() and not args.forcar_teste and not args.rapido:
        print("⚠️ O teste JÁ foi avaliado (reports/TESTE_JA_AVALIADO.json).")
        print("   Reavaliar depois de olhar o resultado vira 'escolher pelo teste' e invalida a comparação.")
        print("   Se você mudou o protocolo de propósito, use --forcar-teste e explique no relatório.")
        return True
    d = carregar_split()
    vencedor, sel = individuo_vencedor(d)
    linhas = {
        "Fase 1 (GridSearch + limiar)": metricas_no_conjunto(individuo_fase1(d), d, "teste"),
        f"AG ({sel['vencedor']['experimento']}, seed {sel['vencedor']['seed']})": metricas_no_conjunto(vencedor, d, "teste"),
    }
    tabela = pd.DataFrame(linhas).T
    tabela.insert(0, "Medidas", [individuo_fase1(d).n_features, vencedor.n_features])
    tabela.to_csv(REPORTS / "comparativo_teste.csv")
    print(tabela.round(3).to_string())
    # fecha a trava: registra quando o teste foi usado e qual era o vencedor
    if not args.rapido:
        TRAVA_TESTE.write_text(json.dumps({"quando": time.strftime("%Y-%m-%d %H:%M"),
                                           "vencedor": sel["vencedor"]["descricao"]}, ensure_ascii=False), encoding="utf-8")
    print("\nSalvo em reports/comparativo_teste.csv")
    return True


# ---------------------------------------------------------------------------
# 5. Modelo final para a API
# ---------------------------------------------------------------------------
def etapa_modelo_final(args) -> bool:
    """Etapa 5: gera models/modelo_triagem.joblib (o vencedor, ou a Fase 1 se não houver seleção)."""
    # subprocesso: reaproveita o script como está, do mesmo jeito que o grupo roda à mão
    titulo("5. Modelo final para a API (models/modelo_triagem.joblib)")
    sel_arq = REPORTS / "selecao.json"
    cmd = [sys.executable, str(RAIZ / "scripts" / "treinar_modelo_final.py")]
    if sel_arq.exists():
        sel = json.loads(sel_arq.read_text(encoding="utf-8"))
        cmd += ["--melhor-json", str(REPORTS / sel["vencedor"]["arquivo_melhor"])]
    r = subprocess.run(cmd, cwd=RAIZ)
    return r.returncode == 0


# ---------------------------------------------------------------------------
# 6. LLM: explicações e avaliação
# ---------------------------------------------------------------------------
def etapa_llm(args) -> bool:
    """Etapa 6: gera explicações para exames da VALIDAÇÃO e mede a qualidade delas.

    Cada exame é explicado duas vezes (sem few-shot e completo), e o efeito do
    exemplo no prompt pode ser comparado. Saída: reports/llm_avaliacao.csv e
    reports/llm_exemplos.json. Sem chave de LLM, a etapa é pulada (não falha).
    """
    import pandas as pd
    from interpretacao_llm.avaliacao import avaliar_com_juiz, checar
    from interpretacao_llm.cliente import ConfigLLM, criar_cliente
    from interpretacao_llm.explicador import explicar, fatos
    from otimizacao_ag.fitness import montar_pipeline

    titulo("6. LLM: explicações para o médico + avaliação de qualidade")
    config = ConfigLLM()
    try:
        cliente = criar_cliente(config)
    except RuntimeError as erro:
        print(f"⚠️ Etapa pulada: {erro}")
        return True
    if config.provedor == "falso":
        print("⚠️ LLM_PROVEDOR=falso: as respostas são de mentira (só para testar o fluxo).")

    d = carregar_split()
    ind = individuo_vencedor(d)[0] if (REPORTS / "selecao.json").exists() else individuo_fase1(d)
    pipe = montar_pipeline(ind, list(d.X_treino.columns)).fit(d.X_treino, d.y_treino)
    prob = pd.Series(pipe.predict_proba(d.X_val)[:, list(pipe.classes_).index("M")], index=d.X_val.index)
    n = 3 if args.rapido else 10
    # casos variados: mais suspeitos, menos suspeitos e os mais próximos do limiar
    perto = (prob - ind.genes["limiar"]).abs().sort_values().index
    escolhidos = list(dict.fromkeys(list(prob.nlargest(n // 3 + 1).index) + list(prob.nsmallest(n // 3).index) + list(perto)))[:n]

    linhas, exemplos = [], []
    # para cada exame: 1) fatos em Python; 2) LLM redige; 3) checagens; 4) juiz (só no "completo")
    for i in escolhidos:
        f = fatos(pipe, d.X_val.loc[[i]], ind.genes["limiar"], id_exame=f"VAL-{i}")
        for variante, few in (("sem few-shot", False), ("completo", True)):
            r = explicar(f, cliente, config, usar_few_shot=few)
            c = checar(r["explicacao"], f)
            linha = {"exame": f.id_exame, "real": d.y_val[i], "classe_prevista": f.classe_prevista, "faixa": f.faixa,
                     "prompt": variante, "nota_checagens": c["nota"], "tokens": r["tokens"],
                     "latencia_s": round(r["latencia_s"], 2),
                     **{k: v for k, v in c.items() if isinstance(v, bool)}}
            if variante == "completo" and r["explicacao"] and not args.sem_juiz:
                juiz = avaliar_com_juiz(r["explicacao"], f, cliente, config) or {}
                linha.update({f"juiz_{k}": v for k, v in juiz.items() if k != "justificativa"})
                exemplos.append({"exame": f.id_exame, "dados": f.bloco_dados(), "explicacao": r["explicacao"],
                                 "juiz": juiz})
            linhas.append(linha)
        print(f"  {f.id_exame}: {f.classe_prevista:<8} ({f.faixa.split(' (')[0]}) ok")

    tab = pd.DataFrame(linhas)
    tab.to_csv(REPORTS / "llm_avaliacao.csv", index=False)
    (REPORTS / "llm_exemplos.json").write_text(json.dumps(exemplos, indent=2, ensure_ascii=False), encoding="utf-8")
    colunas = [c for c in tab.columns if c not in ("exame", "real", "classe_prevista", "faixa", "prompt")]
    print("\nMédia por variante de prompt:")
    print(tab.groupby("prompt")[colunas].mean(numeric_only=True).round(3).T.to_string())
    print("\nSalvo em reports/llm_avaliacao.csv e reports/llm_exemplos.json")
    return True


# ---------------------------------------------------------------------------
# 7. Relatório de resultados (tabelas + figuras)
# ---------------------------------------------------------------------------
def etapa_relatorio(args) -> bool:
    """Etapa 7: junta os resultados em reports/resultados.md e gera as figuras.

    Só lê o que as etapas anteriores salvaram (não treina nada). Cada seção só
    aparece se o arquivo dela existir.
    """
    import matplotlib
    # backend "Agg": desenha direto em arquivo, sem abrir janela (funciona em servidor)
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    titulo("7. Gerando reports/resultados.md e as figuras")
    FIGURAS.mkdir(parents=True, exist_ok=True)
    partes = ["# Resultados do Tech Challenge Fase 2 (gerado automaticamente)\n",
              f"_Gerado em {time.strftime('%d/%m/%Y %H:%M')} por `scripts/executar_tc.py relatorio`._\n"]

    resumo_arq = REPORTS / "experimentos_resumo.csv"
    if resumo_arq.exists():
        tab = pd.read_csv(resumo_arq)
        agg = tab.groupby("experimento").agg(
            fitness_cv=("fitness_cv", "mean"), fitness_cv_dp=("fitness_cv", "std"),
            recall_val=("recall_val", "mean"), f2_val=("f2_val", "mean"), fn_val=("fn_val", "mean"),
            medidas=("n_features", "mean"), treinos=("treinos", "mean"), tempo_s=("tempo_s", "mean")).round(3)
        partes += ["## 1. Experimentos do algoritmo genético\n",
                   "Cada configuração rodou com várias sementes; a tabela mostra a média (dp = desvio padrão).\n",
                   agg.to_markdown(), "\n",
                   "\n**Todas as execuções:**\n",
                   tab.assign(descricao=tab.descricao.str.replace(" | ", " · ", regex=False))[["experimento", "seed", "fitness_cv", "recall_val", "f2_val", "fn_val", "fp_val", "n_features",
                        "treinos", "tempo_s", "descricao"]].round(4).to_markdown(index=False), "\n",
                   f"\n**Custo:** cada execução do AG fez em média {tab.treinos.mean():.0f} avaliações de fitness "
                   f"(cada uma = CV de 5 dobras, ou seja, ~{tab.treinos.mean() * 5:.0f} treinos). "
                   f"O GridSearchCV da Fase 1 fez {TREINOS_GRIDSEARCH_FASE1} treinos, mas num espaço muito menor "
                   "(sem seleção de medidas e com o limiar ajustado à parte).\n"]

        hist = {p.stem.replace("_historico", ""): pd.read_csv(p) for p in sorted(EXPERIMENTOS.glob("*_historico.csv"))}
        if hist:
            fig, axes = plt.subplots(1, 2, figsize=(12, 4))
            cores = dict(zip(EXPERIMENTOS_AG, ["#999999", "#3B82A0", "#D66A54"]))
            for base, cor in cores.items():
                runs = [h.set_index("geracao") for nome, h in hist.items() if nome.startswith(base)]
                if not runs:
                    continue
                n_ger = max(len(r) for r in runs)
                # execuções que pararam cedo (estagnação) mantêm o último valor até o fim
                melhor = pd.concat([r["melhor_fitness"].reindex(range(n_ger)).ffill() for r in runs], axis=1)
                divers = pd.concat([(r["individuos_unicos"] / r["individuos_unicos"].iloc[0]).reindex(range(n_ger)).ffill()
                                    for r in runs], axis=1)
                for ax, dados in ((axes[0], melhor), (axes[1], divers)):
                    media, dp = dados.mean(axis=1), dados.std(axis=1).fillna(0)
                    ax.plot(media.index, media, color=cor, lw=2, label=f"{base} (média de {len(runs)})")
                    ax.fill_between(media.index, media - dp, media + dp, color=cor, alpha=0.15)
            axes[0].set(title="Convergência: melhor fitness por geração", xlabel="geração", ylabel="fitness (F2 CV − penalidade)")
            axes[1].set(title="Diversidade: indivíduos únicos (fração da população)", xlabel="geração")
            for ax in axes:
                ax.grid(alpha=0.3); ax.legend(fontsize=8)
            fig.tight_layout(); fig.savefig(FIGURAS / "convergencia_diversidade.png", dpi=120); plt.close(fig)
            partes.append("\n![Convergência e diversidade](figuras/convergencia_diversidade.png)\n")

    sel_arq = REPORTS / "selecao.json"
    if sel_arq.exists():
        sel = json.loads(sel_arq.read_text(encoding="utf-8"))
        v, f1 = sel["vencedor"], sel["fase1_validacao"]
        partes += ["\n## 2. Escolha do modelo (validação)\n", f"**Regra:** {sel['regra']}.\n",
                   f"\n**Vencedor:** {v['experimento']} (semente {v['seed']}): `{v['descricao']}`\n",
                   "\n| Modelo | Medidas | Recall (M) | F2 (M) | Precisão (M) | FN | FP |\n|---|---|---|---|---|---|---|\n"
                   f"| Fase 1 (GridSearch + limiar) | 24 | {f1['Recall (M)']:.3f} | {f1['F2 (M)']:.3f} | "
                   f"{f1['Precisão (M)']:.3f} | {int(f1['Falsos negativos'])} | {int(f1['Falsos positivos'])} |\n"
                   f"| AG (vencedor) | {int(v['n_features'])} | {v['recall_val']:.3f} | {v['f2_val']:.3f} | "
                   f"{v['precisao_val']:.3f} | {int(v['fn_val'])} | {int(v['fp_val'])} |\n"]

    teste_arq = REPORTS / "comparativo_teste.csv"
    if teste_arq.exists():
        t = pd.read_csv(teste_arq, index_col=0)
        partes += ["\n## 3. Comparativo final no teste (avaliado uma única vez)\n", t.round(3).to_markdown(), "\n"]
        fig, ax = plt.subplots(figsize=(7, 3.5))
        t[["Recall (M)", "Precisão (M)", "F2 (M)", "Accuracy"]].T.plot.bar(ax=ax, rot=0, color=["#999999", "#3B82A0"])
        ax.set_ylim(0.8, 1.01); ax.set_title("Fase 1 x AG no teste"); ax.grid(axis="y", alpha=0.3)
        fig.tight_layout(); fig.savefig(FIGURAS / "comparativo_teste.png", dpi=120); plt.close(fig)
        partes.append("\n![Comparativo no teste](figuras/comparativo_teste.png)\n")

    llm_arq = REPORTS / "llm_avaliacao.csv"
    if llm_arq.exists():
        l = pd.read_csv(llm_arq)
        cols = [c for c in l.columns if c not in ("exame", "real", "classe_prevista", "faixa", "prompt")]
        partes += ["\n## 4. Qualidade das explicações da LLM\n",
                   "Médias por variante de prompt (checagens automáticas de 0 a 1; juiz de 1 a 5):\n",
                   l.groupby("prompt")[cols].mean(numeric_only=True).round(3).T.to_markdown(), "\n"]
        ex = REPORTS / "llm_exemplos.json"
        if ex.exists():
            exemplos = json.loads(ex.read_text(encoding="utf-8"))
            if exemplos:
                partes += ["\n**Exemplo de explicação gerada:**\n\n```json\n",
                           json.dumps(exemplos[0]["explicacao"], indent=2, ensure_ascii=False), "\n```\n"]

    partes += ["\n## 5. Onde ver mais\n",
               "- MLflow: `mlflow ui --backend-store-uri sqlite:///mlflow.db` (pasta tech-challenge/)\n",
               "- Históricos por geração: `reports/experimentos/*_historico.csv`\n",
               "- Arquitetura e decisões: `docs/arquitetura.md`, `docs/adr/`\n"]
    (REPORTS / "resultados.md").write_text("\n".join(str(p) for p in partes), encoding="utf-8")
    print("✅ reports/resultados.md gerado (copie as tabelas e figuras para o relatório técnico)")
    return True


# Ordem das etapas = ordem do "tudo". Cada uma depende dos arquivos da anterior.
ETAPAS = {
    "ambiente": etapa_ambiente, "testes": etapa_testes, "experimentos": etapa_experimentos,
    "selecionar": etapa_selecionar, "teste-final": etapa_teste_final, "modelo-final": etapa_modelo_final,
    "llm": etapa_llm, "relatorio": etapa_relatorio,
}


def main():
    """Lê os argumentos da linha de comando e roda a etapa pedida (ou todas, com "tudo")."""
    # O console do Windows usa cp1252 e quebra nos emojis/acentos das mensagens: força UTF-8.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("etapa", choices=[*ETAPAS, "tudo"])
    p.add_argument("--rapido", action="store_true", help="versão curta para conferir o fluxo (resultados não valem)")
    p.add_argument("--n-jobs", type=int, default=-1, help="núcleos para o fitness em paralelo (padrão: todos)")
    p.add_argument("--forcar-teste", action="store_true", help="reavalia o teste mesmo já tendo avaliado")
    p.add_argument("--sem-juiz", action="store_true", help="não chama a LLM-juiz (economiza tokens)")
    args = p.parse_args()

    sys.path.insert(0, str(RAIZ / "scripts"))
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    REPORTS.mkdir(exist_ok=True)
    if args.rapido:
        print("⚡ MODO RÁPIDO: só confere se o fluxo funciona. Os números NÃO servem para o relatório.")

    inicio = time.perf_counter()
    etapas = list(ETAPAS) if args.etapa == "tudo" else [args.etapa]
    for nome in etapas:
        if not ETAPAS[nome](args):
            print(f"\n⛔ Parou na etapa '{nome}'. Corrija e rode de novo a partir dela.")
            sys.exit(1)
    print(f"\n🏁 Concluído em {(time.perf_counter() - inicio) / 60:.1f} min.")


if __name__ == "__main__":
    main()
