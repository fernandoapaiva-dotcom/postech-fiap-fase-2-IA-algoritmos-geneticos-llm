# Resultados do Tech Challenge Fase 2 (gerado automaticamente)

_Gerado em 29/11/2026 13:03 por `scripts/executar_tc.py relatorio`._

## 1. Experimentos do algoritmo genético

Cada configuração rodou com várias sementes; a tabela mostra a média (dp = desvio padrão).

| experimento        |   fitness_cv |   fitness_cv_dp |   recall_val |   f2_val |   fn_val |   medidas |   treinos |   tempo_s |
|:-------------------|-------------:|----------------:|-------------:|---------:|---------:|----------:|----------:|----------:|
| E1_pop10_mut_fraca |        0.962 |           0.001 |        0.979 |    0.973 |    0.667 |    13.667 |   113.667 |    14.767 |
| E2_pop20_mut_media |        0.963 |           0.004 |        0.969 |    0.951 |    1     |    12.667 |   257.667 |    18.467 |
| E3_pop30_mut_forte |        0.964 |           0.005 |        0.938 |    0.926 |    2     |    15.667 |   416.667 |    29.6   |



**Todas as execuções:**

| experimento        |   seed |   fitness_cv |   recall_val |   f2_val |   fn_val |   fp_val |   n_features |   treinos |   tempo_s | descricao                                                      |
|:-------------------|-------:|-------------:|-------------:|---------:|---------:|---------:|-------------:|----------:|----------:|:---------------------------------------------------------------|
| E1_pop10_mut_fraca |      1 |       0.9623 |       1      |   0.9877 |        0 |        2 |           14 |       114 |      17.5 | LR(C=1.37, class_weight=None) · 14 features · limiar 0.36      |
| E1_pop10_mut_fraca |      2 |       0.9624 |       1      |   0.9877 |        0 |        2 |           12 |       113 |      18.4 | LR(C=0.378, class_weight=balanced) · 12 features · limiar 0.38 |
| E1_pop10_mut_fraca |      3 |       0.9604 |       0.9375 |   0.9434 |        2 |        1 |           15 |       114 |       8.4 | LR(C=0.747, class_weight=None) · 15 features · limiar 0.33     |
| E2_pop20_mut_media |      1 |       0.9679 |       0.9375 |   0.9202 |        2 |        5 |           12 |       262 |      17.5 | LR(C=4.56, class_weight=balanced) · 12 features · limiar 0.28  |
| E2_pop20_mut_media |      2 |       0.961  |       1      |   0.9816 |        0 |        3 |           14 |       245 |      14.3 | LR(C=0.325, class_weight=balanced) · 14 features · limiar 0.39 |
| E2_pop20_mut_media |      3 |       0.961  |       0.9688 |   0.9509 |        1 |        4 |           12 |       266 |      23.6 | LR(C=1.11, class_weight=balanced) · 12 features · limiar 0.38  |
| E3_pop30_mut_forte |      1 |       0.9603 |       0.9062 |   0.9006 |        3 |        4 |           17 |       420 |      29.5 | LR(C=4.23, class_weight=None) · 17 features · limiar 0.35      |
| E3_pop30_mut_forte |      2 |       0.9632 |       0.9375 |   0.9259 |        2 |        4 |           15 |       416 |      28.8 | LR(C=1.12, class_weight=None) · 15 features · limiar 0.26      |
| E3_pop30_mut_forte |      3 |       0.97   |       0.9688 |   0.9509 |        1 |        4 |           15 |       414 |      30.5 | LR(C=7.06, class_weight=balanced) · 15 features · limiar 0.25  |



**Custo:** cada execução do AG fez em média 263 avaliações de fitness (cada uma = CV de 5 dobras, ou seja, ~1313 treinos). O GridSearchCV da Fase 1 fez 250 treinos, mas num espaço muito menor (sem seleção de medidas e com o limiar ajustado à parte).


![Convergência e diversidade](figuras/convergencia_diversidade.png)


## 2. Escolha do modelo (validação)

**Regra:** maior recall (M) na validação -> maior F2 na validação -> menos medidas -> maior fitness em CV (regra definida antes de ver os resultados, como na Fase 1).


**Vencedor:** E1_pop10_mut_fraca (semente 2): `LR(C=0.378, class_weight=balanced) | 12 features | limiar 0.38`


| Modelo | Medidas | Recall (M) | F2 (M) | Precisão (M) | FN | FP |
|---|---|---|---|---|---|---|
| Fase 1 (GridSearch + limiar) | 24 | 1.000 | 0.988 | 0.941 | 0 | 2 |
| AG (vencedor) | 12 | 1.000 | 0.988 | 0.941 | 0 | 2 |


## 3. Comparativo final no teste (avaliado uma única vez)

|                                 |   Medidas |   Recall (M) |   Precisão (M) |   F1 (M) |   F2 (M) |   Accuracy |   Falsos negativos |   Falsos positivos |   AUC-ROC |    AP |
|:--------------------------------|----------:|-------------:|---------------:|---------:|---------:|-----------:|-------------------:|-------------------:|----------:|------:|
| Fase 1 (GridSearch + limiar)    |        24 |        0.969 |          0.969 |    0.969 |    0.969 |      0.977 |                  1 |                  1 |     0.999 | 0.999 |
| AG (E1_pop10_mut_fraca, seed 2) |        12 |        1     |          0.941 |    0.97  |    0.988 |      0.977 |                  0 |                  2 |     1     | 1     |



![Comparativo no teste](figuras/comparativo_teste.png)


## 4. Qualidade das explicações da LLM

Médias por variante de prompt (checagens automáticas de 0 a 1; juiz de 1 a 5):

|                        |   completo |   sem few-shot |
|:-----------------------|-----------:|---------------:|
| nota_checagens         |      1     |          1     |
| tokens                 |   1325.2   |       1089.9   |
| latencia_s             |      6.573 |          3.708 |
| json_valido            |      1     |          1     |
| campos_completos       |      1     |          1     |
| aviso_nao_diagnostico  |      1     |          1     |
| classe_coerente        |      1     |          1     |
| numeros_fieis          |      1     |          1     |
| cita_fatores           |      1     |          1     |
| alerta_faixa_atencao   |      1     |          1     |
| tamanho_ok             |      1     |          1     |
| juiz_fidelidade        |      5     |        nan     |
| juiz_clareza           |      5     |        nan     |
| juiz_utilidade_clinica |      4.9   |        nan     |
| juiz_cautela           |      5     |        nan     |



**Exemplo de explicação gerada:**

```json

{
  "resumo": "Probabilidade de malignidade > 0,99, acima do limiar de 0,38, classificando o exame como maligno (alta suspeita).",
  "fatores": [
    "Raio (pior valor) acima da média (+3,5 desvios‑padrão), empurrando para maligno.",
    "Área (média) acima da média (+4,5 desvios‑padrão), empurrando para maligno.",
    "Perímetro (média) acima da média (+3,7 desvios‑padrão), empurrando para maligno.",
    "Raio (variação) acima da média (+1,5 desvios‑padrão), empurrando para maligno."
  ],
  "recomendacao": "Resultado indica alta suspeita; considerar investigação diagnóstica adicional conforme avaliação clínica.",
  "aviso": "Este modelo fornece apoio à triagem e não realiza diagnóstico; a decisão final cabe ao médico."
}

```


## 5. Onde ver mais

- MLflow: `mlflow ui --backend-store-uri sqlite:///mlflow.db` (pasta tech-challenge/)

- Históricos por geração: `reports/experimentos/*_historico.csv`

- Arquitetura e decisões: `docs/arquitetura.md`, `docs/adr/`
