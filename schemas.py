from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class PerguntaSchema(BaseModel):
    cidadao: str = Field(min_length=1, max_length=50)
    texto: str = Field(min_length=1, max_length=500)
    conversa: Optional[int] = None      # vazio na primeira pergunta
    chave: Optional[str] = None         # a chave que veio na primeira resposta

    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)


class FonteSchema(BaseModel):
    numero: int         # o número que aparece no texto da resposta, como [1]
    documento: int
    titulo: str
    fonte: Optional[str] = None
    texto: str

    model_config = ConfigDict(from_attributes=True)


class ResponseConsultaSchema(BaseModel):
    conversa: int
    chave: str
    resposta: str
    fontes: List[FonteSchema]
    encontrou: bool         # false quando os documentos não tinham a resposta

    model_config = ConfigDict(from_attributes=True)


class ResponseMensagemSchema(BaseModel):
    id: int
    autor: str
    texto: str
    fontes: Optional[List[FonteSchema]] = None
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentoSchema(BaseModel):
    titulo: str = Field(min_length=3, max_length=200)
    fonte: Optional[str] = Field(default=None, max_length=300)
    texto: str = Field(min_length=20, max_length=200000)

    # tira os espaços antes de validar, senão um título só de espaços passaria
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)


class ResponseDocumentoSchema(BaseModel):
    id: int
    titulo: str
    fonte: Optional[str] = None
    criado_em: datetime
    quantidade_trechos: int

    model_config = ConfigDict(from_attributes=True)


class ResponseBuscaSchema(BaseModel):
    trecho: int
    documento: int
    titulo: str
    texto: str
    similaridade: float     # de 0 a 1, quanto maior mais parecido com a pergunta
    passou: bool            # true se passou da SIMILARIDADE_MINIMA

    model_config = ConfigDict(from_attributes=True)
