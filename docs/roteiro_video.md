# Roteiro do vídeo (até 15 minutos)

O TC pede: **demonstração do sistema em execução**, **explicação dos componentes**, **resultados da otimização via AG** e **demonstração da integração com LLM**. Upload no YouTube ou Vimeo, **público ou não listado**.

## Antes de gravar (checklist)
- [ ] `python scripts/executar_tc.py tudo` já rodado (com a chave da LLM real), e `reports/resultados.md` gerado.
- [ ] `mlflow ui` aberto numa aba (http://127.0.0.1:5000) com o experimento `tc-fase2-ag`.
- [ ] API rodando (`uvicorn api_triagem.app:app --port 8000`) e http://127.0.0.1:8000/docs aberto.
- [ ] VS Code com fonte grande (Ctrl + `+`), tema claro, notificações desligadas.
- [ ] Gravador: OBS Studio (grátis) ou a Barra de Jogos do Windows (Win + Alt + R). Microfone testado.

## Roteiro
| Tempo | Quem | O que mostrar | O que falar (resumo) |
|---|---|---|---|
| 0:00–1:00 | [nome] | Slide ou README | Problema do hospital, o que foi feito na Fase 1 e o objetivo da Fase 2 (Projeto 1) |
| 1:00–2:30 | [nome] | `docs/arquitetura.md` (diagrama) | Os 3 blocos: otimização offline (AG + MLflow), API e LLM. Protocolo treino/validação/teste |
| 2:30–5:00 | [nome] | `src/otimizacao_ag/cromossomo.py` e `operadores.py` | Cromossomo híbrido (por que não só o `C`), torneio, cruzamento uniforme/aritmético, mutação gaussiana com limite, elitismo, hotstart |
| 5:00–6:30 | [nome] | Terminal: `python scripts/executar_tc.py experimentos --rapido` rodando (ou um trecho acelerado da execução completa) | Fitness = F2 em CV − penalidade; cache; paralelismo |
| 6:30–8:30 | [nome] | `mlflow ui` (comparar os runs, gráfico de melhor fitness por geração) + `figuras/convergencia_diversidade.png` | Os 3 experimentos: convergência, diversidade, custo. Sobreajuste ao CV (E3) |
| 8:30–9:30 | [nome] | `reports/resultados.md`, seções 2 e 3 | Regra de escolha na validação; comparativo Fase 1 × AG no teste (uma vez); honestidade sobre o tamanho da amostra |
| 9:30–12:30 | [nome] | `/docs` da API → `POST /explicar` com um exame → JSON com a explicação | Fatos calculados em Python, prompt engenheirado (mostrar o `SYSTEM_PROMPT`), JSON. Mostrar `/metricas` |
| 12:30–13:45 | [nome] | `reports/llm_avaliacao.csv` / seção 4 | 8 checagens + LLM-juiz; com × sem few-shot; números fiéis |
| 13:45–15:00 | [nome] | `docs/adr/` + slide final | Decisões (LGPD, Ollama local), limitações e próximos passos (RAG no Módulo 3) |

## Dicas
- Grave **por partes** e junte depois (Clipchamp, que vem no Windows, ou DaVinci Resolve). É mais fácil regravar um trecho.
- Para não esperar o AG ao vivo, mostre o comando rodando por alguns segundos e corte para os resultados.
- Fale **por que** cada decisão foi tomada. Os critérios de avaliação valorizam a justificativa.
- Confira o link **em uma aba anônima** antes de entregar (vídeo não listado precisa abrir sem login).
