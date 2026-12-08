import json
import secrets
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Text, JSON, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.types import TypeDecorator, UserDefinedType
from config import DATABASE_URL, DIMENSOES

# pool_pre_ping: o banco na nuvem derruba conexão parada, assim ele reconecta em vez de dar erro
db = create_engine(DATABASE_URL, pool_pre_ping=True)
Base = declarative_base()


class VetorDoPostgres(UserDefinedType):
    """
    O tipo vector do pgvector. Só serve pra dizer ao SQLAlchemy o nome da coluna no PostgreSQL.
    """
    cache_ok = True

    def get_col_spec(self, **kw):
        return f"vector({DIMENSOES})"


class Vetor(TypeDecorator):
    """
    Guarda o vetor (uma lista de números) como texto no formato [0.1,0.2,...].
    É o formato que a coluna vector do pgvector aceita. No PostgreSQL a coluna é vector,
    nos testes (SQLite) é texto, e o código do resto do projeto é o mesmo.
    """
    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(VetorDoPostgres())
        return dialect.type_descriptor(Text())

    def process_bind_param(self, valor, dialect):
        if valor is None:
            return None
        return "[" + ",".join(str(float(n)) for n in valor) + "]"

    def process_result_value(self, valor, dialect):
        if valor is None:
            return None
        return json.loads(valor)


class Documento(Base):
    __tablename__ = "documentos"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    titulo = Column("titulo", String, nullable=False, unique=True)
    fonte = Column("fonte", String)     # de onde veio, por exemplo o link do documento oficial
    criado_em = Column("criado_em", DateTime, default=datetime.now)
    trechos = relationship("Trecho", order_by="Trecho.posicao", cascade="all, delete-orphan")

    def __init__(self, titulo, fonte=None):
        self.titulo = titulo
        self.fonte = fonte


class Trecho(Base):
    __tablename__ = "trechos"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    documento = Column("documento", Integer, ForeignKey("documentos.id"), nullable=False)
    posicao = Column("posicao", Integer, nullable=False)       # ordem do trecho dentro do documento
    texto = Column("texto", Text, nullable=False)
    embedding = Column("embedding", Vetor, nullable=False)

    def __init__(self, documento, posicao, texto, embedding):
        self.documento = documento
        self.posicao = posicao
        self.texto = texto
        self.embedding = embedding


class Conversa(Base):
    __tablename__ = "conversas"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    cidadao = Column("cidadao", String, nullable=False)
    chave = Column("chave", String, nullable=False)     # só quem tem a chave continua ou lê a conversa
    criado_em = Column("criado_em", DateTime, default=datetime.now)

    def __init__(self, cidadao):
        self.cidadao = cidadao
        self.chave = secrets.token_urlsafe(16)


class Mensagem(Base):
    __tablename__ = "mensagens"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    conversa = Column("conversa", Integer, ForeignKey("conversas.id"), nullable=False)
    autor = Column("autor", String, nullable=False)     # cidadao ou bot
    texto = Column("texto", Text, nullable=False)
    fontes = Column("fontes", JSON)     # trechos que sustentam a resposta do bot
    criado_em = Column("criado_em", DateTime, default=datetime.now)

    def __init__(self, conversa, autor, texto, fontes=None):
        self.conversa = conversa
        self.autor = autor
        self.texto = texto
        self.fontes = fontes
