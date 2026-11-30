"""Testes do item 3 sem internet: usam o cliente falso e explicações escritas à mão."""

import json
import random

import pytest

from interpretacao_llm.avaliacao import checar, numeros_fora_dos_dados
from interpretacao_llm.cliente import ClienteFalso, ConfigLLM
from interpretacao_llm.explicador import Fatos, explicar, fatos, montar_mensagens
from otimizacao_ag.cromossomo import individuo_fase1
from otimizacao_ag.fitness import montar_pipeline
from triagem_mama.dados import carregar_dados, dividir_dados, separar_X_y


@pytest.fixture(scope="module")
def caso():
    X, y = separar_X_y(carregar_dados())
    d = dividir_dados(X, y)
    ind = individuo_fase1(list(X.columns), random.Random(0))
    pipe = montar_pipeline(ind, list(X.columns)).fit(d.X_treino, d.y_treino)
    return fatos(pipe, d.X_val.iloc[[0]], ind.genes["limiar"], id_exame="V0")


def test_fatos_sao_coerentes(caso):
    assert 0 <= caso.probabilidade_maligno <= 1
    assert caso.classe_prevista == ("maligno" if caso.probabilidade_maligno >= caso.limiar else "benigno")
    assert len(caso.fatores) == 4
    assert "<dados>" in caso.bloco_dados() and "</dados>" in caso.bloco_dados()


def test_prompt_tem_regras_few_shot_e_dados(caso):
    msgs = montar_mensagens(caso)
    assert msgs[0]["role"] == "system" and "NÃO faz diagnóstico" in msgs[0]["content"]
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user"]
    assert msgs[-1]["content"] == caso.bloco_dados()


def test_explicar_com_cliente_falso_nao_quebra(caso):
    r = explicar(caso, ClienteFalso(), ConfigLLM(provedor="falso"))
    assert r["explicacao"] == {"resposta_falsa": True}
    assert checar(r["explicacao"], caso)["campos_completos"] is False


FATOS = Fatos("T1", 0.87, 0.33, "maligno", "alta suspeita",
              [{"medida": "raio (pior valor)", "coluna": "radius_worst", "desvios": 2.1, "posicao": "acima", "direcao": "maligno"}])


def test_explicacao_boa_passa_em_tudo():
    boa = {"resumo": "Probabilidade de malignidade de 0,87 (87%), acima do limiar de 0,33: classe maligno.",
           "fatores": ["Raio (pior valor) 2,1 desvios-padrão acima da média."],
           "recomendacao": "Priorizar a avaliação médica do caso.",
           "aviso": "Apoio à triagem, não é diagnóstico; a decisão é do médico."}
    r = checar(boa, FATOS)
    assert r["nota"] == 1.0, r


def test_numero_inventado_e_detectado():
    assert numeros_fora_dos_dados("probabilidade de 0,91 e sensibilidade de 95%", FATOS) == ["0,91", "95%"]
    assert numeros_fora_dos_dados("probabilidade de 0,87 ou 87%, limiar 0.33", FATOS) == []


def test_classe_trocada_e_sem_aviso_reprovam():
    ruim = {"resumo": "Exame benigno.", "fatores": ["nada"], "recomendacao": "Alta.", "aviso": "Ok."}
    r = checar(ruim, FATOS)
    assert not r["classe_coerente"] and not r["aviso_nao_diagnostico"] and not r["cita_fatores"]


def test_resposta_que_nao_e_json():
    assert checar(None, FATOS)["nota"] == 0.0
