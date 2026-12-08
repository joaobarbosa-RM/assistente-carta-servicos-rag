import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
# usado só quando o modelo principal está sobrecarregado. Deixe vazio pra não usar reserva
GEMINI_MODEL_RESERVA = os.getenv("GEMINI_MODEL_RESERVA", "gemini-3.5-flash-lite")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
NOME_ORGAO = os.getenv("NOME_ORGAO", "Carta de Serviços da Prefeitura")
CHAVE_EQUIPE = os.getenv("CHAVE_EQUIPE")

# abaixo dessa nota o trecho é considerado "sem relação com a pergunta" (vai de 0 a 1)
SIMILARIDADE_MINIMA = float(os.getenv("SIMILARIDADE_MINIMA", "0.55"))

# tamanho do vetor. Precisa ser igual ao vector(768) do banco/criar_tabelas.sql
DIMENSOES = 768

if not DATABASE_URL:
    raise RuntimeError("Faltou a DATABASE_URL no arquivo .env")
