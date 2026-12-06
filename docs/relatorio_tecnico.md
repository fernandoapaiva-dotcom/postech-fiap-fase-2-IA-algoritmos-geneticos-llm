# Relatório técnico: Tech Challenge Fase 2 (Projeto 1)
## Otimização dos modelos de diagnóstico com algoritmos genéticos e interpretação dos resultados com LLM

**Grupo:** [PREENCHER nomes e RMs]
**Repositório:** [PREENCHER link do GitHub]
**Vídeo:** [PREENCHER link do YouTube/Vimeo, não listado]

---

## 1. Contexto e objetivo
Na Fase 1, o grupo treinou um modelo de apoio à triagem de câncer de mama (Breast Cancer Wisconsin Diagnostic, 569 exames, 30 medidas do núcleo celular). O campeão foi uma **Regressão Logística** com 24 medidas e limiar 0,33, escolhida por **recall** e **F2**: deixar passar um maligno é o erro mais grave.

Na Fase 2, o objetivo é:
1. usar um **algoritmo genético (AG)** para otimizar o modelo de diagnóstico;
2. registrar e monitorar os experimentos e preparar a solução para escalar;
3. usar uma **LLM** para transformar o resultado numérico em uma explicação útil para o médico.

**Protocolo (o mesmo da Fase 1, para a comparação ser justa):**
- split estratificado de 70/15/15 (treino/validação/teste), com seed 42;
- o AG só enxerga o **treino** (validação cruzada de 5 dobras);
- a escolha do vencedor é feita na **validação**, por regra fixa;
- o **teste** é usado **uma única vez**.

## 2. Implementação do algoritmo genético

### 2.1 Codificação (cromossomo híbrido), ADR 001
Otimizar só o `C` da Regressão Logística deixaria pouco espaço de ganho (AUC de 0,999 na Fase 1). Por isso, cada indivíduo carrega:

| Parte | Tipo de gene | Valores |
|---|---|---|
| Tipo de modelo | categórico | Regressão Logística, Random Forest, KNN |
| LR: `C` | real (escala log₁₀) | 10⁻³ a 10² |
| LR / RF: `class_weight` | categórico | None, balanced |
| RF: `n_estimators`, `max_depth`, `min_samples_leaf` | inteiros | 50–300, 2–20, 1–10 |
| KNN: `n_neighbors`, `weights` | inteiro, categórico | 3–25; uniform, distance |
| Máscara de medidas | 30 bits | usa / não usa cada medida |
| Limiar de decisão | real | 0,10 a 0,70 |

Todos os genes existem em todos os indivíduos (só os do modelo ativo são usados), então o cruzamento entre modelos diferentes gera sempre um indivíduo válido.

### 2.2 Operadores
- **Seleção:** torneio de 3. A roleta foi descartada porque os F2 ficam todos entre 0,90 e 0,96, e ela quase não diferenciaria os indivíduos.
- **Cruzamento:** uniforme para os genes categóricos, inteiros e a máscara; aritmético (α aleatório) para os reais. Taxa de 0,9.
- **Mutação:** gaussiana com limite (*clip*) para reais e inteiros (desvio = intensidade × amplitude do gene), sorteio para categóricos, *bit flip* (5%) na máscara e troca de modelo (10%). Há a garantia de pelo menos 1 medida ativa.
- **Elitismo:** os 2 melhores passam direto, então o melhor fitness nunca piora.
- **Hotstart:** o campeão da Fase 1 entra na população inicial, então o AG nunca termina pior que a linha de base.
- **Parada:** número máximo de gerações ou 8 gerações sem melhora.

### 2.3 Função fitness, ADR 002
`fitness = F2 (validação cruzada de 5 dobras no treino, mesmas dobras da Fase 1) − 0,02 × (medidas usadas / 30)`

A penalidade desempata a favor de modelos mais simples. Os resultados ficam em **cache** (indivíduos repetidos não são retreinados), e os indivíduos de cada geração são avaliados **em paralelo** (seção 5).

### 2.4 Experimentos (o TC pede pelo menos 3)
| Experimento | População | Prob. de mutação por gene | Intensidade | Sementes |
|---|---|---|---|---|
| E1 | 10 | 0,10 | 0,05 | 1, 2, 3 |
| E2 | 20 | 0,20 | 0,15 | 1, 2, 3 |
| E3 | 30 | 0,40 | 0,30 | 1, 2, 3 |

Todos com até 15 gerações, torneio 3, elitismo 2 e hotstart.

**Média das 3 sementes por configuração** (dp = desvio padrão; `fn_val` = falsos negativos na validação; `medidas` = medidas usadas; `treinos` = avaliações de fitness, cada uma com 5 treinos da CV):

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

![Convergência (melhor fitness por geração) e diversidade (indivíduos únicos como fração da população), média de 3 sementes por configuração](../reports/figuras/convergencia_diversidade.png)

*Figura 1: à esquerda, melhor fitness por geração; à direita, fração de indivíduos únicos na população. Faixas = variação entre as 3 sementes.*

**Análise:**

- **Todas as 9 execuções terminaram em Regressão Logística.** RF e KNN continuam aparecendo nas populações, reintroduzidos pela troca de modelo na mutação (na última geração, de 0 a 3 indivíduos por execução), mas nunca chegaram ao topo. Todas também ficaram com menos medidas que a Fase 1 (12 a 17, contra 24).
- **Mais exploração deu fitness maior em CV, mas validação pior.** O E3 (população 30, mutação forte) teve o maior fitness médio em CV (0,964; a melhor execução isolada, E3 seed 3, chegou a 0,970). Foi também o que teve o **pior recall na validação** (0,938 em média, com 2 falsos negativos em média e 3 no E3 seed 1). O E1, com o menor fitness em CV (0,962), teve o melhor recall na validação (0,979; duas das três sementes com 0 FN). É **sobreajuste à validação cruzada**: depois de centenas de avaliações nas mesmas 5 dobras, o AG acha combinações de medidas e limiar que se encaixam nessas dobras e não generalizam. Quanto mais o AG busca (E3 fez ~417 avaliações por execução), mais otimista fica o fitness. Isso justifica escolher o vencedor na validação, com regra fixa, e usar o teste uma única vez.
- **Diversidade (exploração × explotação).** Pela Figura 1, o E1 perde diversidade ao longo das gerações: a fração de indivíduos únicos cai para cerca de 0,90 a 0,93 entre as gerações 8 e 13. Com população 10 e mutação fraca, o AG explota: refina a vizinhança da elite, com convergência mais lenta em fitness. O E3 mantém a fração perto de 1,0 em quase todas as gerações, e o desvio do fitness na população fica alto até o fim (0,011 a 0,052 nos históricos do E3, contra 0,002 a 0,033 no E1). A mutação forte mantém a exploração, mas boa parte dela vira ruído ajustado às dobras. Aqui, a busca mais conservadora generalizou melhor. O E2 fica no meio-termo nos dois eixos.
- **Parada por estagnação.** O E2 seed 2 parou na geração 13 (14 gerações em vez de 15). O histórico mostra o melhor fitness travado em 0,9610 da geração 5 à 13: são 8 gerações sem melhora, que é exatamente a paciência configurada.
- **Custo.** Em média, cada execução do AG fez 263 avaliações de fitness. Como cada avaliação é uma CV de 5 dobras, isso dá **~1.313 treinos por execução**, contra **250 treinos** do GridSearchCV da Fase 1 (50 combinações × 5 dobras). Por configuração: ~114 avaliações no E1 (~570 treinos, 14,8 s em média), ~258 no E2 (~1.290 treinos, 18,5 s) e ~417 no E3 (~2.080 treinos, 29,6 s). O espaço de busca, porém, é muito maior: modelo, hiperparâmetros, seleção de medidas (2³⁰ máscaras) e limiar ao mesmo tempo, enquanto o GridSearch não selecionava medidas e ajustava o limiar à parte. O cache e o elitismo explicam por que o número de avaliações fica abaixo de população × gerações. O custo extra do E3 não comprou desempenho na validação.

## 3. Comparativo: modelo original × otimizado

### 3.1 Escolha na validação
**Regra (definida antes dos resultados):** maior recall (M) → maior F2 → menos medidas → maior fitness em CV.

**Vencedor:** E1_pop10_mut_fraca (semente 2): `LR(C=0.378, class_weight=balanced) | 12 features | limiar 0.38`

| Modelo | Medidas | Recall (M) | F2 (M) | Precisão (M) | FN | FP |
|---|---|---|---|---|---|---|
| Fase 1 (GridSearch + limiar) | 24 | 1.000 | 0.988 | 0.941 | 0 | 2 |
| AG (vencedor) | 12 | 1.000 | 0.988 | 0.941 | 0 | 2 |

Três execuções tiveram recall 1,000 na validação: E1 seed 1, E1 seed 2 e E2 seed 2. O E2 seed 2 ficou para trás no F2 (0,982 × 0,988). Entre as duas do E1, empatadas em F2, o desempate foi por **menos medidas**: a seed 2 usa 12, contra 14 da seed 1. Na validação, o vencedor empata com a Fase 1 em todas as métricas usando **metade das medidas**.

**O vencedor** (`reports/experimentos/E1_pop10_mut_fraca_s2_melhor.json`): Regressão Logística com `C ≈ 0,378`, `class_weight = balanced` e limiar ≈ 0,38. Fitness em CV de 0,962 (F2 em CV de 0,970, recall em CV de 0,973). As 12 medidas são:

| Grupo | Medidas |
|---|---|
| Média | `texture_mean`, `perimeter_mean`, `area_mean` |
| Erro padrão | `radius_se`, `texture_se`, `compactness_se`, `concavity_se` |
| Pior valor | `radius_worst`, `texture_worst`, `smoothness_worst`, `symmetry_worst`, `fractal_dimension_worst` |

As medidas de tamanho (raio, perímetro e área) são quase redundantes entre si. Das seis versões em média e pior valor, o AG manteve só `perimeter_mean`, `area_mean` e `radius_worst`, e descartou `radius_mean`, `perimeter_worst` e `area_worst`. É efeito da penalidade por número de medidas: uma medida que repete a informação de outra custa fitness e não acrescenta F2.

![MLflow: JSON do melhor indivíduo (configuração, hiperparâmetros e limiar)](../reports/prints/print_3_artefato_vencedor.jpg)

*Print 3: artefato do run vencedor no MLflow, com a configuração do AG, o modelo, os hiperparâmetros e o limiar.*

![MLflow: as 12 medidas do vencedor](../reports/prints/print_3b_features_vencedor.jpg)

*Print 3b: continuação do mesmo artefato, com a lista das 12 medidas selecionadas.*

### 3.2 Avaliação final no teste (uma única vez)

|                                 |   Medidas |   Recall (M) |   Precisão (M) |   F1 (M) |   F2 (M) |   Accuracy |   Falsos negativos |   Falsos positivos |   AUC-ROC |    AP |
|:--------------------------------|----------:|-------------:|---------------:|---------:|---------:|-----------:|-------------------:|-------------------:|----------:|------:|
| Fase 1 (GridSearch + limiar)    |        24 |        0.969 |          0.969 |    0.969 |    0.969 |      0.977 |                  1 |                  1 |     0.999 | 0.999 |
| AG (E1_pop10_mut_fraca, seed 2) |        12 |        1     |          0.941 |    0.97  |    0.988 |      0.977 |                  0 |                  2 |     1     | 1     |

![Comparativo no teste: Fase 1 × AG](../reports/figuras/comparativo_teste.png)

*Figura 2: métricas no conjunto de teste, Fase 1 × AG.*

**Leitura:** no teste, o modelo do AG teve **recall 1,000, com 0 falsos negativos**, contra 0,969 e 1 FN da Fase 1, usando **12 medidas em vez de 24**. A troca foi 1 falso positivo a mais: a precisão caiu de 0,969 para 0,941. A accuracy ficou igual (0,977), e F2 (0,988 × 0,969) e F1 (0,970 × 0,969) ficaram iguais ou maiores. AUC-ROC e AP foram de 0,999 para 1,000. Na triagem, trocar um maligno não detectado por um benigno a mais encaminhado para investigação é a troca certa.

É preciso ser honesto sobre o tamanho do efeito. O teste tem **32 malignos**, então cada caso vale cerca de 3 pontos de recall. A diferença entre os dois modelos é **1 exame** e **não é estatisticamente conclusiva**. O resultado defensável é: o AG chegou a **desempenho equivalente com metade das medidas**, sem perder recall, e não "o AG é melhor que a Fase 1".

## 4. Integração com LLM para interpretação dos resultados, ADR 003

### 4.1 Abordagem
- **A LLM não calcula nada.** Probabilidade, limiar, faixa (baixa suspeita, atenção, alta suspeita) e as medidas que mais pesaram são calculados em Python (para a LR, coeficiente × valor padronizado) e enviados prontos. A LLM só traduz em linguagem clínica. É a principal defesa contra alucinação.
- Cliente compatível com a API da OpenAI, com provedor configurável pelo `.env`. Usamos a **Groq**, com o modelo **`openai/gpt-oss-120b`**. O modelo planejado era o `llama-3.3-70b-versatile`, que a Groq desligou em 16/08/2026 (seção 6).
- Saída obrigatoriamente em **JSON**: `resumo`, `fatores`, `recomendacao`, `aviso`.

### 4.2 Prompt engineering
| Técnica | Como foi aplicada |
|---|---|
| Persona e público | "Você explica, para MÉDICOS, o resultado de um modelo de apoio à triagem..." |
| Regras numeradas | não é diagnóstico; usar só os números de `<dados>`; não citar estudos; destacar a incerteza na faixa de atenção; máximo de 2 frases por campo |
| Delimitadores | dados entre `<dados>...</dados>` (separa dado de instrução e protege contra *prompt injection*) |
| Few-shot | um exemplo completo (caso benigno → JSON ideal) antes do caso real |
| Formato | `response_format = json_object` + esquema descrito no prompt |
| Temperatura | 0,2 (consistência) |

O prompt completo está em `src/interpretacao_llm/explicador.py` (`SYSTEM_PROMPT`).

### 4.3 Avaliação da qualidade
1. **8 checagens automáticas** por resposta: JSON válido, campos completos, aviso de "não é diagnóstico", classe coerente, **números fiéis aos dados** (detecta valores inventados), cita os fatores, alerta na faixa de atenção e tamanho.
2. **LLM como juiz:** notas de 1 a 5 para fidelidade, clareza, utilidade clínica e cautela.
3. Comparação **com e sem few-shot**.

A amostra tem 10 exames da validação (4 de alta suspeita, 3 de baixa suspeita e 3 na faixa de atenção), cada um explicado pelas duas variantes do prompt: 20 chamadas no total.

Médias por variante de prompt (checagens automáticas de 0 a 1; juiz de 1 a 5):

|                        |   completo |   sem few-shot |
|:-----------------------|-----------:|---------------:|
| nota_checagens         |      1     |           1    |
| tokens                 |   1338.5   |        1085.1  |
| latencia_s             |      7.265 |           4.94 |
| json_valido            |      1     |           1    |
| campos_completos       |      1     |           1    |
| aviso_nao_diagnostico  |      1     |           1    |
| classe_coerente        |      1     |           1    |
| numeros_fieis          |      1     |           1    |
| cita_fatores           |      1     |           1    |
| alerta_faixa_atencao   |      1     |           1    |
| tamanho_ok             |      1     |           1    |
| juiz_fidelidade        |      5     |         nan    |
| juiz_clareza           |      5     |         nan    |
| juiz_utilidade_clinica |      4.9   |         nan    |
| juiz_cautela           |      5     |         nan    |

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

**Análise:**
- **As 8 checagens automáticas deram 100% nas duas variantes**, nos 10 exames. Nenhum número inventado foi detectado (`numeros_fieis` = 1 em todas as respostas). O juiz deu notas de **4,9 a 5** à variante completa. A única nota abaixo de 5 foi um 4 em utilidade clínica, num caso benigno de baixa suspeita (VAL-443).
- **O few-shot não melhorou nenhuma checagem**, porque a variante sem few-shot também acertou tudo. E custou mais: **~23% mais tokens** (1.338,5 × 1.085,1 em média, +23,4%) e mais latência (7,27 s × 4,94 s em média, +47%). A latência variou muito entre chamadas (de 1,1 s a 10,4 s na variante completa), então essa diferença é menos confiável que a de tokens. Com este modelo, o exemplo few-shot é dispensável para o formato. Ele pode valer como garantia ao trocar para um modelo menor ou local.
- **O juiz só avaliou a variante completa**, por isso as notas aparecem como NaN na coluna "sem few-shot". Não dá para comparar as duas variantes pelo juiz.
- **A explicação não é enviesada para a classe prevista.** Como os fatores vêm do Python, a LLM recebe e reproduz também os que vão contra a classe. No exame VAL-86 (probabilidade 0,43, acima do limiar de 0,38, classe maligno, faixa de atenção), dois dos quatro fatores empurram para benigno, e a explicação reproduz os dois. No Print 5b (seção 5), a resposta da API para um exame maligno de alta suspeita inclui "Textura (pior valor) abaixo da média (-1,4 desvios-padrão), empurra para benigno".
- **Limitações observadas:**
  - Como todas as checagens saturaram em 1, nesta amostra elas não diferenciam as variantes. Servem como rede de segurança, não como medida de qualidade fina.
  - O juiz usa o mesmo modelo que gerou a explicação (`avaliar_com_juiz` recebe a mesma configuração), o que tende a inflar as notas.
  - A LLM às vezes reformata os números (ponto × vírgula decimal, "DP" em vez de "desvios-padrão") e encurta os nomes das medidas ("Raio (variação)"). Não altera o valor, mas é uma diferença de redação em relação aos dados.

### 4.4 Base para o Módulo 3
O explicador separa dados de instruções. No Módulo 3, o bloco `<dados>` passa a receber também trechos de protocolos e laudos recuperados por **RAG** (já estudado com Chroma e embeddings).

## 5. Escalabilidade, monitoramento e arquitetura (item 2), ADR 004

```mermaid
flowchart LR
    subgraph Offline["Offline: otimização (item 1)"]
        D[(data.csv<br/>569 exames)] --> S[Split 70/15/15<br/>seed 42]
        S -->|treino| AG[Algoritmo genético<br/>população x gerações]
        AG -->|indivíduos da geração| FIT[[Fitness em paralelo<br/>F2 em CV 5 dobras<br/>joblib n_jobs]]
        FIT --> AG
        AG -->|parâmetros, métricas por geração,<br/>melhor indivíduo| ML[(MLflow<br/>tracking + artefatos)]
        AG -->|vencedor| VAL{Validação<br/>regra fixa}
        VAL -->|uma vez| TESTE[Teste final]
        VAL --> ART[modelo_triagem.joblib]
    end

    subgraph Online["Online: serviço (itens 2 e 3)"]
        LB[Balanceador] --> A1[API réplica 1]
        LB --> A2[API réplica 2]
        LB --> AN[API réplica N]
        A1 & A2 & AN -->|/explicar| LLM[(LLM via API<br/>Groq / OpenAI / Gemini<br/>ou Ollama local)]
        A1 & A2 & AN --> LOG[(Logs JSON<br/>/metricas)]
    end

    ART --> A1 & A2 & AN
    MED[Médico / sistema do hospital] --> LB
```

*(No GitHub, o Mermaid é desenhado automaticamente; no Word, use um print.)*

### 5.1 Monitoramento do AG com MLflow
Cada execução do AG vira um *run* no **MLflow** (experimento `tc-fase2-ag`), com:
- parâmetros (a configuração completa do AG);
- métricas **por geração**, com `step` = geração (melhor e médio fitness, diversidade, treinos, tempo);
- métricas finais (`final_fitness`, `final_f2_cv`, `final_recall_cv`, `final_n_features`);
- dois **artefatos**: o histórico por geração (CSV) e o melhor indivíduo (JSON).

O modelo **não** foi registrado no *Model Registry* do MLflow. O modelo final servido pela API é gerado à parte e fica em `models/modelo_triagem.joblib`.

![MLflow: os 9 runs do experimento tc-fase2-ag](../reports/prints/print_1_9_runs.jpg)

*Print 1: os 9 runs (3 configurações × 3 sementes) com final_f2_cv, final_fitness, final_n_features e final_recall_cv.*

![MLflow: melhor_fitness por geração, semente 2](../reports/prints/print_2_melhor_fitness.jpg)

*Print 2: curva de melhor_fitness por geração dos 3 runs da semente 2 (E1, E2 e E3).*

### 5.2 Escalabilidade do treino
A avaliação do fitness dos indivíduos de cada geração roda em paralelo (`joblib`). O resultado é idêntico ao sequencial: há um teste automatizado para isso, e na medição abaixo as duas versões chegaram ao mesmo melhor fitness (0,947688) com as mesmas 39 avaliações.

**Medição do ganho** (script `scripts/benchmark_paralelismo.py`): configuração E1 (população 10), seed 1, 5 gerações, **só com os dados de treino** (397 exames), sem MLflow. Foram duas rodadas, cada uma com 3 repetições de cada modo, alternando a ordem, num Intel Core i7-8750H (**6 núcleos físicos, 12 lógicos**).

| Rodada | Modo | Tempos (s) | Mediana (s) | Speedup |
|---|---|---|---|---|
| 1 | Sequencial (`n_jobs_fitness=1`) | 8,16 / 7,99 / 7,98 | 7,99 | **2,74×** |
| 1 | Paralelo (`n_jobs_fitness=-1`) | 8,84 / 2,89 / 2,92 | 2,92 | |
| 2 | Sequencial (`n_jobs_fitness=1`) | 8,22 / 8,13 / 8,30 | 8,22 | **2,85×** |
| 2 | Paralelo (`n_jobs_fitness=-1`) | 9,13 / 2,88 / 2,81 | 2,88 | |

**O ganho ficou entre 2,74× e 2,85×** (duas rodadas de 3 repetições cada, speedup calculado pelas medianas). Nas duas rodadas, os dois modos chegaram ao mesmo melhor fitness com as mesmas 39 avaliações. A primeira execução paralela de cada rodada (8,84 s e 9,13 s) é lenta porque inclui a criação do *pool* de processos. Depois disso, o *pool* é reaproveitado. O ganho fica bem abaixo de 12× por três motivos:
- a população é de apenas 10 indivíduos, e com o cache só 6 a 8 são treinados por geração;
- o laço do AG (seleção, cruzamento, mutação) e a cópia dos dados para os processos são sequenciais (Lei de Amdahl);
- os 12 núcleos lógicos são 6 físicos.

Com populações maiores (E3), a fração paralela cresce e o ganho tende a aumentar.

### 5.3 Serviço
- **API:** FastAPI **stateless** (`/prever`, `/explicar`, `/metricas`, `/saude`) em Docker. A escala horizontal foi demonstrada com 3 réplicas atrás do nginx (`docker-compose.yml` + `deploy/nginx.conf`): as 3 réplicas subiram saudáveis pelo healthcheck (Print 7), e 9 chamadas seguidas ao `/saude` se distribuíram entre as 3 réplicas (IPs 172.19.0.2, .3 e .4). A distribuição é comprovada pelo header `X-Replica`, que o nginx devolve com o endereço da réplica que atendeu (Print 9). O `/explicar` também respondeu pelo nginx (header `server: nginx/1.27.5`), com latência de ~2 s (2.043 ms), parecida com a da API local (Print 8). No `docker compose`, porém, as réplicas são **fixas**. A escala **automática** foi demonstrada à parte, com Kubernetes (próximo item).
- **Escalabilidade automática (Kubernetes + HPA):** a mesma imagem da API rodou no **Kubernetes local do Docker Desktop** (cluster kubeadm), com os manifestos em `k8s/` (`deployment.yaml`, `service.yaml`, `hpa.yaml`; passo a passo em `k8s/README.md`). O **HPA (Horizontal Pod Autoscaler)** mede a CPU a cada ~15 s e mantém de **1 a 4 réplicas**, com alvo de **50% de CPU** (em relação à reserva de 250m de cada réplica). O `/explicar` também respondeu pelo Service do Kubernetes, em `localhost:8081` (Print 10). No teste de carga (`scripts/teste_carga.py`, 30 conexões em paralelo por 5 min, chamando o `/prever`):
  - a CPU foi de **2%** para **399%** (com alvo de 50%, ou seja, cerca de 8× o alvo), e o HPA escalou **sozinho** de **1 para 4 réplicas**, o máximo configurado (Print 11);
  - as 4 réplicas ficaram `Running`, com **0 reinícios** (Print 12);
  - a vazão subiu de **~90 para ~260 requisições/s**;
  - depois da carga, a CPU caiu para 2% e, passada a janela de estabilização de 2 min, o HPA **voltou para 1 réplica** (Print 13).

  Houve ~2% de erros no gerador de carga, explicados na seção 6. O máximo de 4 réplicas é um limite do PC usado no teste, não da solução.
- **Latência:** o `/explicar` levou **2.984 ms** (~3 s, Print 5b). Pelo `/metricas` (Print 6: média de 1.497 ms nas 2 requisições), o `/prever` levou **~10 ms**. A LLM domina o tempo do `/explicar`, e isso justifica separar as rotas: quem só precisa da classificação não espera pela LLM, e uma falha da LLM não derruba a previsão.
- **Validação da entrada:** se faltam medidas, a API devolve **422** com a lista das ausentes. Isso aconteceu no teste com o exemplo genérico do Swagger (`/docs`), que não traz as medidas do modelo (seção 6).
- **Logs e monitoramento:** cada requisição gera um log em JSON (rota, classe, latência, tokens). O `/metricas` agrega requisições por rota, distribuição das classes previstas, latência média e p95, e tokens da LLM. A distribuição das classes é o sinal de *drift*: se a proporção de malignos mudar, algo mudou na entrada.

![POST /prever: resposta](../reports/prints/print_4_api_prever.jpg)

*Print 4: resposta do POST /prever, com probabilidade, limiar, classe, faixa e os fatores calculados em Python.*

![POST /explicar: entrada](../reports/prints/print_5a_api_explicar_entrada.jpg)

*Print 5a: entrada do POST /explicar (um exame real do dataset).*

![POST /explicar: resposta](../reports/prints/print_5b_api_explicar_resposta.jpg)

*Print 5b: resposta do POST /explicar, com a explicação em JSON gerada pela LLM e a latência (2.984 ms).*

![GET /metricas](../reports/prints/print_6_api_metricas.jpg)

*Print 6: GET /metricas, com as requisições por rota, a distribuição das classes, a latência (média e p95) e os tokens da LLM.*

![Docker: 3 réplicas saudáveis](../reports/prints/print_7_docker_replicas.jpg)

*Print 7: `docker compose ps` com as 3 réplicas da API (`healthy`) e o balanceador nginx publicado na porta 8080.*

![Docker: POST /explicar pelo nginx](../reports/prints/print_8_docker_explicar.jpg)

*Print 8: POST /explicar respondendo pelo balanceador. Headers `server: nginx/1.27.5` e `x-replica: 172.19.0.2:8000`; latência de 2.043 ms.*

![Docker: balanceamento entre réplicas](../reports/prints/print_9_docker_balanceamento.jpg)

*Print 9: 9 chamadas ao `/saude` pela porta 8080, distribuídas entre as 3 réplicas (172.19.0.2, .3 e .4), segundo o header `X-Replica`.*

![Kubernetes: POST /explicar pelo Service](../reports/prints/print_10_k8s_explicar.jpg)

*Print 10: POST /explicar respondendo pelo Service do Kubernetes (`localhost:8081`).*

![Kubernetes: HPA escalando de 1 para 4 réplicas](../reports/prints/print_11_k8s_hpa_escalando.jpg)

*Print 11: `kubectl get hpa tc-api --watch` durante o teste de carga. A CPU vai de 2% para 399% (alvo de 50%), e as réplicas sobem de 1 para 4, o máximo configurado.*

![Kubernetes: as 4 réplicas em execução](../reports/prints/print_12_k8s_pods.jpg)

*Print 12: `kubectl get pods` no pico da carga, com as 4 réplicas `Running` e 0 reinícios. Três delas foram criadas pelo HPA (idade de 3m48s, contra 8m48s da réplica original).*

![Kubernetes: HPA reduzindo para 1 réplica](../reports/prints/print_13_k8s_hpa_reduzindo.jpg)

*Print 13: depois da carga, a CPU cai para 2–3% e, passada a janela de estabilização de 2 min, o HPA volta para 1 réplica.*

### 5.4 Implantação em nuvem (opcional)
A implantação em nuvem é **opcional** no enunciado e **ainda não foi concluída**. Ela foi preparada na **OCI (Oracle Cloud Infrastructure)** como pontuação extra (item TC-008 do `docs/ROADMAP.md`), com a infraestrutura como código em **Terraform**, na pasta `infra/oci/` (passo a passo em `infra/oci/README.md`):
- um **Load Balancer** (Always Free, porta 80), com *round robin* e *health check* em `/saude`. Ele faz o papel do nginx do `docker compose`;
- um **pool de VMs ARM** (Ampere A1, 1 OCPU e 6 GB cada), em que cada VM roda a mesma imagem da API em Docker;
- uma regra de **autoscaling por CPU**: de 1 a 2 VMs, sobe acima de 60% e desce abaixo de 20%. O máximo de 2 VMs é o que cabe na cota Always Free;
- rede em que só o Load Balancer fica exposto: a porta 8000 da API só aceita tráfego de dentro da rede.

**Situação (06/12/2026):** o `Plan` do Terraform foi validado, e o `Apply` criou a rede, o Load Balancer e o pool. A criação das VMs, e por consequência a do autoscaling, ficou bloqueada por **"Out of host capacity"**: faltavam máquinas ARM gratuitas na OCI. Quando houver capacidade, basta rodar o `Apply` de novo. Enquanto isso, a escala automática foi demonstrada localmente, com Kubernetes e HPA (seção 5.3).

## 6. Desafios enfrentados e soluções
| Desafio | Solução |
|---|---|
| Modelo da Fase 1 já quase perfeito: pouco espaço para "otimizar hiperparâmetros" | Cromossomo híbrido com seleção de medidas e limiar, buscando **mesmo desempenho com modelo mais simples** (resultado: 12 medidas em vez de 24) |
| Fitness caro (cada avaliação = 5 treinos) | Cache por indivíduo, hotstart, paralelismo por geração (ganho medido entre 2,74× e 2,85×), parada por estagnação |
| Fitness otimista depois de muitas avaliações nas mesmas dobras (o E3 teve o maior fitness em CV e o pior recall na validação) | Escolha na validação com regra fixa; teste usado uma vez, com trava (`reports/TESTE_JA_AVALIADO.json`) |
| LLM inventando números ou "diagnosticando" | Fatos calculados em Python, regras explícitas, JSON e checagem automática de números |
| Dados de pacientes saindo para uma API externa (LGPD) | Provedor configurável; possibilidade de LLM local (Ollama); anonimização (só medidas, sem identificação) |
| Python ausente no Windows (só o atalho da Microsoft Store) | Instalação pelo `winget` e ajuste do PATH |
| Modelo do Groq descontinuado: o `llama-3.3-70b-versatile` foi desligado em 16/08/2026 e as chamadas passaram a dar erro 404 | Troca do modelo no `.env` para `openai/gpt-oss-120b`, sem mudar código (ADR 003) |
| Tasks do VS Code falhando sem a extensão Python | Instalação da extensão e seleção do interpretador do `.venv` |
| Exemplo genérico do Swagger (`/docs`) rejeitado pela API com 422 (medidas ausentes) | Uso de um exame real do dataset como entrada |
| O nginx enviava todas as requisições para uma única réplica (6 de 6 para a `api-3`), porque resolvia o nome `api` uma vez só, ao ligar. A configuração parecia correta, e o problema só apareceu porque o teste com Docker foi feito de fato | `resolver 127.0.0.11 valid=5s` com `proxy_pass` por variável (o nginx volta a consultar o DNS do Docker), mais `depends_on` com `condition: service_healthy`. O header `X-Replica` comprova a distribuição (Print 9) |
| ~1.000 erros (~2% das requisições) no teste de carga do Kubernetes, mesmo com **0 reinícios** das réplicas (Print 12). Como as réplicas não caíram, a causa provável está no **gerador de carga**: no Windows, o `teste_carga.py` abre uma conexão nova por requisição e pode **esgotar as portas locais** | Rodar o teste com **menos conexões** (`--conexoes`). Os erros não afetaram a demonstração: o HPA escalou e reduziu normalmente |

## 7. Limitações
- Dataset pequeno (569 exames) e de um único centro dos EUA (anos 1990): não representa a população brasileira atual.
- Validação e teste pequenos (86 exames cada, 32 malignos), com intervalos de confiança largos. A diferença Fase 1 × AG no teste é de 1 exame.
- As explicações foram avaliadas por checagens automáticas e por uma LLM-juiz (o mesmo modelo que as gerou), **não por médicos**. A amostra é de 10 exames.
- A escala automática foi demonstrada **localmente**, com Kubernetes e HPA (seção 5.3), não em produção. O máximo de **4 réplicas** é um limite do PC usado no teste. A implantação na nuvem (OCI, Terraform em `infra/oci/`) ficou **pendente** por falta de capacidade ARM gratuita ("Out of host capacity", seção 5.4).
- O ganho do paralelismo foi medido numa única máquina e numa configuração pequena (E1, 5 gerações).

## 8. Como reproduzir
```bash
python -m venv .venv && .venv\Scripts\activate      # Windows
pip install -r requirements.txt
copy .env.exemplo .env                               # coloque a chave da LLM
python scripts/executar_tc.py tudo                   # gera reports/resultados.md
pytest                                               # testes automatizados
python scripts/benchmark_paralelismo.py              # ganho do paralelismo (seção 5.2), só treino
```

## Referências
- Dataset: Wolberg, W. et al. *Breast Cancer Wisconsin (Diagnostic)*, UCI Machine Learning Repository.
- Material da disciplina: Algoritmos Genéticos, LLMs, ML na Cloud (FIAP Pós Tech IA para Devs, Fase 2).
- Holland, J. H. *Adaptation in Natural and Artificial Systems* (1975).
- Vaswani, A. et al. *Attention Is All You Need* (2017).
