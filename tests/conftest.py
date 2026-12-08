import os

# as variáveis precisam existir antes de importar o main
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["CHAVE_EQUIPE"] = "chave-de-teste"
os.environ["GEMINI_MODEL"] = "modelo-de-teste"
os.environ["EMBEDDING_MODEL"] = "embedding-de-teste"
os.environ["NOME_ORGAO"] = "Carta de Serviços de Teste"
os.environ["SIMILARIDADE_MINIMA"] = "0.2"       # os vetores de mentirinha dão notas mais baixas que os de verdade
os.environ["GEMINI_API_KEY"] = ""      # vazio, senão o load_dotenv puxa a chave do .env

from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import app
from models import Base
from dependencies import pegar_sessao, pegar_gemini
from ingestao import ler_arquivo, indexar_documento
from tests.fakes import GeminiFalso

PASTA_EXEMPLO = Path(__file__).parent.parent / "dados_exemplo"


@pytest.fixture
def gemini_falso():
    return GeminiFalso([])


@pytest.fixture
def fabrica_de_sessoes():
    # banco SQLite na memória, um novo a cada teste
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)


@pytest.fixture
def session(fabrica_de_sessoes):
    # pros testes que chamam as funções direto, sem passar pela API
    return fabrica_de_sessoes()


@pytest.fixture
def client(fabrica_de_sessoes, gemini_falso):
    def sessao_de_teste():
        session = fabrica_de_sessoes()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[pegar_sessao] = sessao_de_teste
    app.dependency_overrides[pegar_gemini] = lambda: gemini_falso
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def equipe():
    return {"X-Chave-Equipe": "chave-de-teste"}


@pytest.fixture
def cadastrar_exemplo(session, gemini_falso):
    """
    Coloca os documentos da pasta dados_exemplo no banco, com os vetores de mentirinha.
    """
    for arquivo in sorted(PASTA_EXEMPLO.glob("*.md")):
        titulo, fonte, texto = ler_arquivo(arquivo)
        indexar_documento(session, gemini_falso, titulo, fonte, texto)
    gemini_falso.chamadas_vetores.clear()
