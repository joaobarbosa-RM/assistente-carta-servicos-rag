import secrets
import httpx
from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader
from google import genai
from google.genai import errors, types
from sqlalchemy.orm import sessionmaker
from config import GEMINI_API_KEY, CHAVE_EQUIPE
from models import db

cabecalho_equipe = APIKeyHeader(name="X-Chave-Equipe", auto_error=False)

# erros que podem vir do Gemini (tanto da geração quanto dos embeddings)
ERROS_DO_GEMINI = (errors.APIError, httpx.HTTPError)


Session = sessionmaker(bind=db)


def pegar_sessao():
    session = Session()
    try:
        yield session
    finally:
        session.close()


def pegar_gemini():
    if not GEMINI_API_KEY:
        raise HTTPException(status_code=503, detail="O assistente não está configurado")
    # quando o Gemini está sobrecarregado (503) ou no limite (429), tenta de novo
    # algumas vezes esperando um pouco mais a cada vez, em vez de desistir na primeira
    tentativas = types.HttpRetryOptions(attempts=3, initial_delay=1, max_delay=6, http_status_codes=[429, 500, 503, 504])
    return genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=30000, retry_options=tentativas))


def verificar_equipe(chave: str = Depends(cabecalho_equipe)):
    """
    Só deixa passar quem mandar a chave da equipe no cabeçalho.
    """
    if not CHAVE_EQUIPE or not chave or not secrets.compare_digest(chave, CHAVE_EQUIPE):
        raise HTTPException(status_code=401, detail="Chave da equipe inválida")


def traduzir_erro_do_gemini(erro):
    """
    Transforma o erro do Gemini no erro que a API devolve pro cliente.
    """
    if getattr(erro, "code", None) == 429:
        return HTTPException(status_code=429, detail="O limite de uso do Gemini foi atingido, tente de novo em alguns instantes")
    return HTTPException(status_code=502, detail="Não consegui falar com o assistente agora")
