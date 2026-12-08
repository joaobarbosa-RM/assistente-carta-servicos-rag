import secrets
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from dependencies import pegar_sessao, pegar_gemini, ERROS_DO_GEMINI, traduzir_erro_do_gemini
from schemas import PerguntaSchema, ResponseConsultaSchema, ResponseMensagemSchema
from models import Conversa, Mensagem
from assistente import gerar_resposta, SEM_RESPOSTA
from typing import List

consulta_router = APIRouter(prefix="/consulta", tags=["consulta"])

# as rotas são def e não async def de propósito: o banco e o Gemini travam enquanto
# esperam, e com def o FastAPI roda cada pedido numa thread separada


def pegar_conversa(session: Session, id_conversa: int, chave: str):
    conversa = session.query(Conversa).filter(Conversa.id == id_conversa).first()
    # mesmo erro pra conversa que não existe e chave errada, assim não dá pra adivinhar os ids
    if not conversa or not chave or not secrets.compare_digest(conversa.chave, chave):
        raise HTTPException(status_code=404, detail="Conversa não encontrada")
    return conversa


@consulta_router.post("/pergunta", response_model=ResponseConsultaSchema)
def fazer_pergunta(pergunta_schema: PerguntaSchema, session: Session = Depends(pegar_sessao), gemini=Depends(pegar_gemini)):
    """
    O cidadão pergunta sobre um serviço. Sem o campo conversa, abre uma conversa nova
    e a resposta traz a chave dela, que precisa ir junto nas próximas perguntas.
    """
    if not pergunta_schema.conversa:
        conversa = Conversa(cidadao=pergunta_schema.cidadao)
        session.add(conversa)
        session.flush()                         # flush: gera o id sem fechar a transação
    else:
        conversa = pegar_conversa(session, pergunta_schema.conversa, pergunta_schema.chave)

    # salvo a pergunta antes de chamar o Gemini, assim ela não se perde se der erro
    session.add(Mensagem(conversa=conversa.id, autor="cidadao", texto=pergunta_schema.texto))
    session.commit()

    try:
        texto, fontes = gerar_resposta(gemini, session, conversa, pergunta_schema.texto)
    except ERROS_DO_GEMINI as erro:
        session.rollback()
        raise traduzir_erro_do_gemini(erro)

    session.add(Mensagem(conversa=conversa.id, autor="bot", texto=texto, fontes=fontes))
    session.commit()
    return ResponseConsultaSchema(conversa=conversa.id, chave=conversa.chave, resposta=texto, fontes=fontes,
                                  encontrou=texto != SEM_RESPOSTA and bool(fontes))


@consulta_router.get("/{id_conversa}/mensagens", response_model=List[ResponseMensagemSchema])
def listar_mensagens(id_conversa: int, chave: str, session: Session = Depends(pegar_sessao)):
    """
    Mostra as mensagens de uma conversa. Precisa mandar a chave dela.
    """
    pegar_conversa(session, id_conversa, chave)
    return session.query(Mensagem).filter(Mensagem.conversa == id_conversa).order_by(Mensagem.id).all()
