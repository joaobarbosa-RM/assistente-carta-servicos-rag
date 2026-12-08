"""
Estes testes usam um PostgreSQL de verdade, com o pgvector. Só rodam se você definir
a variável TESTE_POSTGRES_URL apontando pra um banco DE TESTE, porque eles apagam as tabelas:

    $env:TESTE_POSTGRES_URL = "postgresql+psycopg2://postgres:SENHA@localhost:5432/banco_de_teste"
    pytest tests/test_postgres.py -v
"""
import os
from pathlib import Path
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from assistente import buscar_trechos, buscar_na_memoria, buscar_no_postgres, dados_dos_documentos
from ingestao import ler_arquivo, indexar_documento
from models import Documento, Trecho
from tests.fakes import GeminiFalso, vetor_falso

URL = os.getenv("TESTE_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not URL, reason="defina TESTE_POSTGRES_URL para testar com o PostgreSQL")

RAIZ = Path(__file__).parent.parent


@pytest.fixture
def banco():
    engine = create_engine(URL)
    with engine.begin() as conexao:
        conexao.execute(text("DROP TABLE IF EXISTS mensagens, conversas, trechos, documentos CASCADE"))
        # o mesmo script que o README manda rodar
        conexao.exec_driver_sql((RAIZ / "banco" / "criar_tabelas.sql").read_text(encoding="utf-8"))
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def gemini768():
    # o banco foi criado com vector(768), então os vetores falsos precisam ter esse tamanho
    return GeminiFalso([], tamanho_vetor=768)


def cadastrar_exemplos(session, gemini):
    for arquivo in sorted((RAIZ / "dados_exemplo").glob("*.md")):
        titulo, fonte, texto = ler_arquivo(arquivo)
        indexar_documento(session, gemini, titulo, fonte, texto)


def test_vetor_vai_e_volta_do_banco_sem_mudar(banco, gemini768):
    indexar_documento(banco, gemini768, "Serviço A", None, "Texto do serviço de teste sobre o cartão de estacionamento.")
    banco.expire_all()
    trecho = banco.query(Trecho).one()
    esperado = vetor_falso("Serviço A\n\nTexto do serviço de teste sobre o cartão de estacionamento.", 768)
    assert len(trecho.embedding) == 768
    assert trecho.embedding == pytest.approx(esperado)


def test_pgvector_acha_o_documento_certo(banco, gemini768):
    cadastrar_exemplos(banco, gemini768)
    pares = buscar_trechos(banco, gemini768, "Qual o prazo para recorrer de uma multa de trânsito?")
    titulos = [titulo for _, titulo, _ in dados_dos_documentos(banco, pares)]
    assert "multa" in titulos[0].lower()
    notas = [nota for _, nota in pares]
    assert notas == sorted(notas, reverse=True)


def test_pgvector_e_a_busca_em_python_dao_o_mesmo_resultado(banco, gemini768):
    cadastrar_exemplos(banco, gemini768)
    vetor = vetor_falso("cartão de estacionamento para pessoa idosa", 768)
    no_banco = buscar_no_postgres(banco, vetor, 4)
    na_memoria = buscar_na_memoria(banco, vetor, 4)
    assert [i for i, _ in no_banco] == [i for i, _ in na_memoria]
    assert [n for _, n in no_banco] == pytest.approx([n for _, n in na_memoria], abs=1e-6)


def test_apagar_documento_apaga_os_trechos_no_banco(banco, gemini768):
    cadastrar_exemplos(banco, gemini768)
    documento = banco.query(Documento).first()
    banco.delete(documento)
    banco.commit()
    assert banco.query(Trecho).filter(Trecho.documento == documento.id).count() == 0
