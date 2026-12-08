from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from dependencies import pegar_sessao, pegar_gemini, verificar_equipe, ERROS_DO_GEMINI, traduzir_erro_do_gemini
from schemas import DocumentoSchema, ResponseDocumentoSchema, ResponseBuscaSchema
from models import Documento, Trecho
from assistente import buscar_trechos, dados_dos_documentos, SIMILARIDADE_MINIMA
from ingestao import indexar_documento
from typing import List

documentos_router = APIRouter(prefix="/documentos", tags=["documentos"], dependencies=[Depends(verificar_equipe)])


def contar_trechos(session: Session, id_documento: int):
    return session.query(func.count(Trecho.id)).filter(Trecho.documento == id_documento).scalar()


def montar_resposta(documento: Documento, quantidade: int):
    return ResponseDocumentoSchema(id=documento.id, titulo=documento.titulo, fonte=documento.fonte,
                                   criado_em=documento.criado_em, quantidade_trechos=quantidade)


@documentos_router.post("", response_model=ResponseDocumentoSchema)
def cadastrar_documento(documento_schema: DocumentoSchema, session: Session = Depends(pegar_sessao), gemini=Depends(pegar_gemini)):
    """
    Cadastra um documento: o texto é dividido em trechos e cada trecho ganha um vetor para a busca.
    """
    if session.query(Documento).filter(Documento.titulo == documento_schema.titulo).first():
        raise HTTPException(status_code=400, detail="Já existe um documento com esse título")
    try:
        documento, quantidade = indexar_documento(session, gemini, documento_schema.titulo, documento_schema.fonte, documento_schema.texto)
    except ERROS_DO_GEMINI as erro:
        session.rollback()
        raise traduzir_erro_do_gemini(erro)
    except ValueError as erro:
        raise HTTPException(status_code=400, detail=str(erro))
    return montar_resposta(documento, quantidade)


@documentos_router.get("", response_model=List[ResponseDocumentoSchema])
def listar_documentos(session: Session = Depends(pegar_sessao)):
    """
    Lista os documentos cadastrados e quantos trechos cada um tem.
    """
    documentos = session.query(Documento).order_by(Documento.id).all()
    return [montar_resposta(d, contar_trechos(session, d.id)) for d in documentos]


@documentos_router.get("/busca", response_model=List[ResponseBuscaSchema])
def testar_busca(pergunta: str, session: Session = Depends(pegar_sessao), gemini=Depends(pegar_gemini)):
    """
    Mostra quais trechos a busca acharia para uma pergunta, com a nota de cada um.
    Serve para a equipe ajustar os documentos e a SIMILARIDADE_MINIMA.
    """
    try:
        pares = buscar_trechos(session, gemini, pergunta)
    except ERROS_DO_GEMINI as erro:
        raise traduzir_erro_do_gemini(erro)
    achados = dados_dos_documentos(session, pares)
    return [
        ResponseBuscaSchema(trecho=t.id, documento=t.documento, titulo=titulo, texto=t.texto,
                            similaridade=round(nota, 4), passou=nota >= SIMILARIDADE_MINIMA)
        for (t, titulo, _), (_, nota) in zip(achados, pares)
    ]


@documentos_router.delete("/{id_documento}")
def apagar_documento(id_documento: int, session: Session = Depends(pegar_sessao)):
    """
    Apaga o documento e todos os trechos dele.
    """
    documento = session.query(Documento).filter(Documento.id == id_documento).first()
    if not documento:
        raise HTTPException(status_code=404, detail="Documento não encontrado")
    session.delete(documento)
    session.commit()
    return {"mensagem": f"Documento número: {id_documento} apagado"}
