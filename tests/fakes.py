import re
import unicodedata
import zlib
from google.genai import types

PALAVRAS_SEM_VALOR = {"de", "da", "do", "das", "dos", "para", "por", "com", "que", "uma", "um", "como", "qual", "quais",
                      "quanto", "quando", "onde", "pra", "pelo", "pela", "sem", "ser", "tem", "preciso", "posso", "para"}


def vetor_falso(texto, tamanho=512):
    """
    Vetor de mentirinha: conta as palavras (sem acento, sem as palavras comuns) em 512 posições
    (ou no tamanho que pedir). Tiro a terminação (idoso e idosa viram idos) pra palavras parecidas contarem como iguais.
    Dois textos com palavras em comum ficam parecidos, o que basta pra testar a busca sem o Gemini.
    """
    sem_acento = unicodedata.normalize("NFD", texto.lower())
    sem_acento = "".join(c for c in sem_acento if unicodedata.category(c) != "Mn")
    vetor = [0.0] * tamanho
    for palavra in re.findall(r"[a-z0-9]{3,}", sem_acento):
        if palavra not in PALAVRAS_SEM_VALOR:
            raiz = re.sub(r"[aeos]+$", "", palavra) if len(palavra) > 4 else palavra
            vetor[zlib.crc32(raiz.encode()) % tamanho] += 1.0
    return vetor


class ModelosFalsos:
    def __init__(self, pai):
        self.pai = pai

    def generate_content(self, model, contents, config=None):
        self.pai.chamadas.append({"model": model, "contents": list(contents), "config": config})
        if isinstance(self.pai.respostas[0], Exception):
            raise self.pai.respostas.pop(0)
        return self.pai.respostas.pop(0)

    def embed_content(self, model, contents, config=None):
        self.pai.chamadas_vetores.append({"model": model, "contents": list(contents), "config": config})
        if self.pai.erro_nos_vetores:
            raise self.pai.erro_nos_vetores
        return types.EmbedContentResponse(embeddings=[types.ContentEmbedding(values=vetor_falso(t, self.pai.tamanho_vetor)) for t in contents])


class GeminiFalso:
    """
    Faz o papel do cliente do Gemini nos testes. As respostas de texto saem na ordem que eu colocar
    e os vetores são os de mentirinha acima.
    """
    def __init__(self, respostas, tamanho_vetor=512):
        self.respostas = list(respostas)
        self.tamanho_vetor = tamanho_vetor
        self.chamadas = []
        self.chamadas_vetores = []
        self.erro_nos_vetores = None
        self.models = ModelosFalsos(self)


def resposta_texto(texto):
    return types.GenerateContentResponse(candidates=[
        types.Candidate(content=types.Content(role="model", parts=[types.Part(text=texto)]))
    ])
