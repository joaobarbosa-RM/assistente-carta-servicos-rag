"""
Mede a qualidade do assistente com perguntas que eu já sei a resposta.

Uso:
    python avaliar.py                    (só a busca, gasta poucas chamadas)
    python avaliar.py --respostas        (gera as respostas e confere se têm os fatos esperados)
    python avaliar.py --arquivo avaliacao/outras_perguntas.json

Cada pergunta do arquivo tem:
    pergunta      o que o cidadão escreveria
    documento     título do documento que tem a resposta (null se é um assunto que não existe nos documentos)
    deve_conter   (opcional) textos que precisam aparecer na resposta, por exemplo "5 anos"
"""
import argparse
import json
from pathlib import Path
from sqlalchemy.orm import Session, sessionmaker
from assistente import buscar_trechos, dados_dos_documentos, gerar_resposta, SIMILARIDADE_MINIMA, SEM_RESPOSTA
from models import db, Conversa, Mensagem


def responder(session: Session, gemini, pergunta):
    """
    Gera a resposta como se fosse uma conversa nova, e desfaz tudo no fim, sem sujar o banco.
    """
    conversa = Conversa(cidadao="avaliacao")
    session.add(conversa)
    session.flush()
    session.add(Mensagem(conversa=conversa.id, autor="cidadao", texto=pergunta))
    session.flush()
    try:
        texto, _ = gerar_resposta(gemini, session, conversa, pergunta)
    finally:
        session.rollback()
    return texto


def avaliar(session: Session, gemini, perguntas, com_respostas=False):
    resultados = []
    for item in perguntas:
        pares = buscar_trechos(session, gemini, item["pergunta"])
        passaram = [(t, nota) for t, nota in pares if nota >= SIMILARIDADE_MINIMA]
        titulos = [titulo for _, titulo, _ in dados_dos_documentos(session, passaram)]
        esperado = item.get("documento")

        resultado = {
            "pergunta": item["pergunta"],
            "esperado": esperado,
            "achou": titulos,
            "melhor_nota": round(pares[0][1], 3) if pares else 0,
            # assunto que não existe nos documentos: a busca não pode achar nada
            "busca_ok": (not passaram) if esperado is None else esperado in titulos,
        }

        if com_respostas:
            resposta = responder(session, gemini, item["pergunta"])
            resultado["resposta"] = resposta
            if esperado is None:
                resultado["resposta_ok"] = resposta == SEM_RESPOSTA
            else:
                resultado["resposta_ok"] = all(t.lower() in resposta.lower() for t in item.get("deve_conter", []))
        resultados.append(resultado)
    return resultados


def resumir(resultados):
    """
    Conta os acertos separando as perguntas que têm resposta das que estão fora do assunto.
    """
    com_resposta = [r for r in resultados if r["esperado"] is not None]
    fora_do_assunto = [r for r in resultados if r["esperado"] is None]
    resumo = {
        "busca_certa": sum(r["busca_ok"] for r in com_resposta),
        "total_com_resposta": len(com_resposta),
        "recusas_certas": sum(r["busca_ok"] for r in fora_do_assunto),
        "total_fora_do_assunto": len(fora_do_assunto),
    }
    if resultados and "resposta_ok" in resultados[0]:
        resumo["respostas_certas"] = sum(r["resposta_ok"] for r in resultados)
        resumo["total_respostas"] = len(resultados)
    return resumo


def porcentagem(parte, total):
    return f"{100 * parte / total:.0f}%" if total else "-"


def imprimir(resultados):
    resumo = resumir(resultados)
    print(f"\nBusca achou o documento certo: {resumo['busca_certa']}/{resumo['total_com_resposta']} ({porcentagem(resumo['busca_certa'], resumo['total_com_resposta'])})")
    print(f"Recusou o que não tem nos documentos: {resumo['recusas_certas']}/{resumo['total_fora_do_assunto']} ({porcentagem(resumo['recusas_certas'], resumo['total_fora_do_assunto'])})")
    if "respostas_certas" in resumo:
        print(f"Respostas com os fatos esperados: {resumo['respostas_certas']}/{resumo['total_respostas']} ({porcentagem(resumo['respostas_certas'], resumo['total_respostas'])})")

    erros = [r for r in resultados if not r["busca_ok"] or r.get("resposta_ok") is False]
    if erros:
        print("\nO que errou:")
        for r in erros:
            print(f"- {r['pergunta']}")
            print(f"    esperado: {r['esperado']} | achou: {r['achou'] or 'nada'} | melhor nota: {r['melhor_nota']}")
            if r.get("resposta_ok") is False:
                print(f"    resposta: {r['resposta']}")


def main():
    parser = argparse.ArgumentParser(description="Avalia o assistente com perguntas conhecidas")
    parser.add_argument("--arquivo", default="avaliacao/perguntas_exemplo.json")
    parser.add_argument("--respostas", action="store_true", help="gera e confere também as respostas")
    argumentos = parser.parse_args()

    from config import GEMINI_API_KEY
    from dependencies import pegar_gemini
    if not GEMINI_API_KEY:
        raise SystemExit("Faltou a GEMINI_API_KEY no arquivo .env")

    perguntas = json.loads(Path(argumentos.arquivo).read_text(encoding="utf-8"))
    session = sessionmaker(bind=db)()
    imprimir(avaliar(session, pegar_gemini(), perguntas, com_respostas=argumentos.respostas))


if __name__ == "__main__":
    main()
