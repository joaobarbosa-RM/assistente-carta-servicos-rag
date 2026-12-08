import sys
import pytest
from google.genai import errors
import indexar
from ingestao import indexar_documento
from models import Documento, Trecho


@pytest.fixture
def rodar(monkeypatch, session, gemini_falso):
    # roda o indexar.py como se fosse pelo terminal, mas com o banco e o Gemini dos testes
    monkeypatch.setattr(indexar, "GEMINI_API_KEY", "chave-de-teste")
    monkeypatch.setattr(indexar, "pegar_gemini", lambda: gemini_falso)
    monkeypatch.setattr(indexar, "sessionmaker", lambda bind: lambda: session)

    def rodar(*argumentos):
        monkeypatch.setattr(sys, "argv", ["indexar.py", *argumentos])
        indexar.main()
    return rodar


def criar_pasta(tmp_path, texto):
    (tmp_path / "servico.md").write_text(f"# Serviço A\n\n{texto}", encoding="utf-8")
    return str(tmp_path)


def test_refazer_troca_o_documento(rodar, session, gemini_falso, tmp_path):
    indexar_documento(session, gemini_falso, "Serviço A", None, "Texto antigo do serviço.")
    rodar(criar_pasta(tmp_path, "Texto novo do serviço."), "--refazer")
    assert session.query(Documento).count() == 1
    assert session.query(Trecho).one().texto == "Texto novo do serviço."


def test_refazer_com_o_gemini_fora_do_ar_mantem_o_antigo(rodar, session, gemini_falso, tmp_path):
    indexar_documento(session, gemini_falso, "Serviço A", None, "Texto antigo do serviço.")
    gemini_falso.erro_nos_vetores = errors.ServerError(503, {"error": {"message": "fora do ar"}})
    with pytest.raises(SystemExit):
        rodar(criar_pasta(tmp_path, "Texto novo do serviço."), "--refazer")
    # antes da correção o antigo já tinha sido apagado aqui
    assert session.query(Documento).one().titulo == "Serviço A"
    assert session.query(Trecho).one().texto == "Texto antigo do serviço."


def test_sem_refazer_pula_o_que_ja_existe(rodar, session, gemini_falso, tmp_path):
    indexar_documento(session, gemini_falso, "Serviço A", None, "Texto antigo do serviço.")
    rodar(criar_pasta(tmp_path, "Texto novo do serviço."))
    assert session.query(Trecho).one().texto == "Texto antigo do serviço."
