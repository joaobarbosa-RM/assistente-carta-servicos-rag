"""
Lê os arquivos de uma pasta (.md, .txt e .pdf) e coloca no banco, já com os vetores.

Uso:
    python indexar.py dados_exemplo
    python indexar.py dados --refazer      (apaga e cadastra de novo os que já existem)
"""
import sys
from pathlib import Path
from sqlalchemy.orm import sessionmaker
from config import GEMINI_API_KEY
from dependencies import pegar_gemini, ERROS_DO_GEMINI
from models import db, Documento
from ingestao import ler_arquivo, indexar_documento

EXTENSOES = {".md", ".txt", ".pdf"}


def main():
    argumentos = [a for a in sys.argv[1:] if not a.startswith("--")]
    refazer = "--refazer" in sys.argv
    if len(argumentos) != 1 or not Path(argumentos[0]).is_dir():
        sys.exit("Uso: python indexar.py PASTA [--refazer]")
    if not GEMINI_API_KEY:
        sys.exit("Faltou a GEMINI_API_KEY no arquivo .env")

    arquivos = sorted(a for a in Path(argumentos[0]).iterdir() if a.suffix.lower() in EXTENSOES)
    if not arquivos:
        sys.exit("Não achei nenhum arquivo .md, .txt ou .pdf nessa pasta")

    gemini = pegar_gemini()
    session = sessionmaker(bind=db)()

    for arquivo in arquivos:
        titulo, fonte, texto = ler_arquivo(arquivo)
        existente = session.query(Documento).filter(Documento.titulo == titulo).first()
        if existente and not refazer:
            print(f"pulei (já existe): {titulo}")
            continue
        try:
            if existente:
                # flush e não commit: o antigo só sai de vez junto com o novo,
                # se o Gemini falhar o rollback traz ele de volta
                session.delete(existente)
                session.flush()
            _, quantidade = indexar_documento(session, gemini, titulo, fonte, texto)
        except ERROS_DO_GEMINI as erro:
            session.rollback()
            sys.exit(f"Erro ao falar com o Gemini em {arquivo.name}: {erro}")
        except ValueError as erro:
            print(f"pulei ({erro}): {arquivo.name}")
            continue
        print(f"ok: {titulo} ({quantidade} trechos)")


if __name__ == "__main__":
    main()
