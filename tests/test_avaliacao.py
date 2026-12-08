import json
from pathlib import Path
from avaliar import avaliar, resumir, responder
from assistente import SEM_RESPOSTA
from models import Conversa, Mensagem
from tests.fakes import resposta_texto

ARQUIVO_DE_PERGUNTAS = Path(__file__).parent.parent / "avaliacao" / "perguntas_exemplo.json"


def carregar_perguntas():
    return json.loads(ARQUIVO_DE_PERGUNTAS.read_text(encoding="utf-8"))


def test_busca_acha_o_documento_certo_nas_perguntas_de_exemplo(session, gemini_falso, cadastrar_exemplo):
    resultados = avaliar(session, gemini_falso, carregar_perguntas())
    erros = [r for r in resultados if not r["busca_ok"]]
    assert erros == []


def test_resumo_separa_perguntas_com_resposta_das_fora_do_assunto(session, gemini_falso, cadastrar_exemplo):
    perguntas = carregar_perguntas()
    resumo = resumir(avaliar(session, gemini_falso, perguntas))
    assert resumo["total_com_resposta"] == len([p for p in perguntas if p["documento"]])
    assert resumo["total_fora_do_assunto"] == len([p for p in perguntas if not p["documento"]])
    assert resumo["busca_certa"] == resumo["total_com_resposta"]
    assert resumo["recusas_certas"] == resumo["total_fora_do_assunto"]
    assert "respostas_certas" not in resumo         # sem --respostas não gera resposta


def test_avaliacao_percebe_quando_a_busca_erra(session, gemini_falso, cadastrar_exemplo):
    perguntas = [{"pergunta": "Qual o prazo para recorrer de uma multa de trânsito?", "documento": "Outro documento qualquer"}]
    resultado = avaliar(session, gemini_falso, perguntas)[0]
    assert resultado["busca_ok"] is False
    assert "multa" in resultado["achou"][0].lower()


def test_avaliacao_percebe_quando_deveria_recusar_e_nao_recusou(session, gemini_falso, cadastrar_exemplo):
    perguntas = [{"pergunta": "Qual o prazo para recorrer de uma multa de trânsito?", "documento": None}]
    assert avaliar(session, gemini_falso, perguntas)[0]["busca_ok"] is False


def test_confere_se_a_resposta_tem_os_fatos_esperados(session, gemini_falso, cadastrar_exemplo):
    perguntas = [
        {"pergunta": "Quanto tempo vale o cartão de estacionamento para pessoa idosa?", "documento": "Cartão de estacionamento para pessoa idosa (exemplo)", "deve_conter": ["5 anos"]},
        {"pergunta": "Qual o prazo para recorrer de uma multa de trânsito?", "documento": "Recurso contra multa de trânsito (exemplo)", "deve_conter": ["30 dias"]},
        {"pergunta": "Qual a receita de bolo de cenoura com cobertura de chocolate?", "documento": None},
    ]
    # a primeira resposta tem o fato, a segunda erra de propósito
    gemini_falso.respostas = [resposta_texto("Vale 5 anos [1]."), resposta_texto("O prazo é de 90 dias [1].")]
    resultados = avaliar(session, gemini_falso, perguntas, com_respostas=True)
    assert [r["resposta_ok"] for r in resultados] == [True, False, True]
    assert resultados[2]["resposta"] == SEM_RESPOSTA
    resumo = resumir(resultados)
    assert (resumo["respostas_certas"], resumo["total_respostas"]) == (2, 3)


def test_avaliar_nao_deixa_conversas_no_banco(session, gemini_falso, cadastrar_exemplo):
    gemini_falso.respostas = [resposta_texto("Vale 5 anos [1].")]
    perguntas = [{"pergunta": "Quanto tempo vale o cartão de estacionamento para pessoa idosa?", "documento": "Cartão de estacionamento para pessoa idosa (exemplo)"}]
    avaliar(session, gemini_falso, perguntas, com_respostas=True)
    assert session.query(Conversa).count() == 0
    assert session.query(Mensagem).count() == 0


def test_responder_devolve_o_texto_do_modelo(session, gemini_falso, cadastrar_exemplo):
    gemini_falso.respostas = [resposta_texto("Vale 5 anos [1].")]
    assert responder(session, gemini_falso, "Quanto tempo vale o cartão de estacionamento para pessoa idosa?") == "Vale 5 anos."
