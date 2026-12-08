import re
from pathlib import Path
from sqlalchemy.orm import Session
from assistente import gerar_vetores
from models import Documento, Trecho

TAMANHO_TRECHO = 800        # tamanho aproximado de cada trecho, em letras
SOBREPOSICAO = 100          # quanto do fim do trecho anterior se repete no começo do próximo


def cortar_paragrafo(paragrafo, tamanho):
    """
    Parágrafo maior que o limite é cortado no último espaço antes do limite.
    """
    partes = []
    while len(paragrafo) > tamanho:
        corte = paragrafo.rfind(" ", 0, tamanho)
        if corte < 1:
            corte = tamanho
        partes.append(paragrafo[:corte].strip())
        paragrafo = paragrafo[corte:].strip()
    partes.append(paragrafo)
    return partes


def fim_do_texto(texto, tamanho):
    """
    Pega as últimas letras do texto sem começar no meio de uma palavra.
    """
    if tamanho <= 0:
        return ""
    cauda = texto[-tamanho:]
    if " " in cauda:
        cauda = cauda[cauda.index(" ") + 1:]
    return cauda


def dividir_em_trechos(texto, tamanho=TAMANHO_TRECHO, sobreposicao=SOBREPOSICAO):
    """
    Corta o texto em trechos de mais ou menos `tamanho` letras, juntando parágrafos
    inteiros quando dá. Cada trecho começa repetindo o fim do anterior, pra uma
    informação que ficou na divisa não se perder.
    """
    paragrafos = [p.strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]

    trechos = []
    atual = ""
    tem_novo = False        # false quando o trecho atual só tem a repetição do anterior
    for paragrafo in paragrafos:
        for parte in cortar_paragrafo(paragrafo, tamanho):
            if tem_novo and len(atual) + len(parte) + 2 > tamanho:
                trechos.append(atual)
                atual = fim_do_texto(atual, sobreposicao)
                tem_novo = False
            atual = f"{atual}\n\n{parte}" if atual else parte
            tem_novo = True
    if tem_novo:
        trechos.append(atual)
    return trechos


def indexar_documento(session: Session, gemini, titulo, fonte, texto):
    """
    Divide o documento em trechos, gera o vetor de cada um e salva tudo.
    Os vetores saem primeiro: se o Gemini falhar, nada foi gravado.
    """
    trechos = dividir_em_trechos(texto)
    if not trechos:
        raise ValueError("O texto do documento está vazio")

    # o título vai junto na hora de gerar o vetor, ajuda a busca a achar o documento certo
    vetores = gerar_vetores(gemini, [f"{titulo}\n\n{t}" for t in trechos], "RETRIEVAL_DOCUMENT")

    documento = Documento(titulo=titulo, fonte=fonte)
    session.add(documento)
    session.flush()
    for posicao, (trecho, vetor) in enumerate(zip(trechos, vetores)):
        session.add(Trecho(documento=documento.id, posicao=posicao, texto=trecho, embedding=vetor))
    session.commit()
    return documento, len(trechos)


def ler_arquivo(caminho: Path):
    """
    Lê um arquivo .md, .txt ou .pdf e devolve (título, fonte, texto).
    Nos .md e .txt a primeira linha pode ser "# Título" e a próxima "Fonte: link".
    """
    if caminho.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        paginas = [p.extract_text() or "" for p in PdfReader(caminho).pages]
        # no PDF cada linha vira uma quebra, junto de novo as que estão no meio do parágrafo
        texto = "\n\n".join(re.sub(r"(?<!\n)\n(?!\n)", " ", p) for p in paginas)
        return caminho.stem.replace("_", " ").replace("-", " "), None, texto

    linhas = caminho.read_text(encoding="utf-8").splitlines()
    titulo, fonte = caminho.stem, None

    while linhas and not linhas[0].strip():
        linhas.pop(0)
    if linhas and linhas[0].startswith("# "):
        titulo = linhas.pop(0)[2:].strip()
    while linhas and not linhas[0].strip():
        linhas.pop(0)
    if linhas and linhas[0].lower().startswith("fonte:"):
        fonte = linhas.pop(0)[6:].strip()
    return titulo, fonte, "\n".join(linhas).strip()
