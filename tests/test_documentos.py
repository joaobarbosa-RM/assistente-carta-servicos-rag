from google.genai import errors
from models import Documento, Trecho

TEXTO = "O serviço de teste atende de segunda a sexta. O prazo para a entrega do documento é de 10 dias úteis."


def cadastrar(client, equipe, titulo="Serviço de teste", texto=TEXTO, fonte=None):
    corpo = {"titulo": titulo, "texto": texto}
    if fonte:
        corpo["fonte"] = fonte
    return client.post("/documentos", json=corpo, headers=equipe)


def test_rotas_pedem_a_chave_da_equipe(client):
    assert client.get("/documentos").status_code == 401
    assert client.post("/documentos", json={"titulo": "abc", "texto": TEXTO}).status_code == 401
    assert client.delete("/documentos/1").status_code == 401
    assert client.get("/documentos/busca", params={"pergunta": "oi"}).status_code == 401
    assert client.get("/documentos", headers={"X-Chave-Equipe": "errada"}).status_code == 401


def test_cadastra_documento(client, equipe, gemini_falso):
    resposta = cadastrar(client, equipe, fonte="http://exemplo.invalid/servico")
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["titulo"] == "Serviço de teste"
    assert dados["fonte"] == "http://exemplo.invalid/servico"
    assert dados["quantidade_trechos"] == 1
    assert gemini_falso.chamadas_vetores[0]["config"].task_type == "RETRIEVAL_DOCUMENT"


def test_documento_grande_vira_varios_trechos(client, equipe):
    texto = "\n\n".join(f"Parágrafo {i} do serviço. " + "informação importante " * 25 for i in range(10))
    assert cadastrar(client, equipe, texto=texto).json()["quantidade_trechos"] > 1


def test_titulo_repetido_da_400(client, equipe):
    cadastrar(client, equipe)
    resposta = cadastrar(client, equipe)
    assert resposta.status_code == 400
    assert "Já existe" in resposta.json()["detail"]


def test_valida_titulo_e_texto(client, equipe):
    assert cadastrar(client, equipe, titulo="ab").status_code == 422
    assert cadastrar(client, equipe, titulo="     ").status_code == 422
    assert cadastrar(client, equipe, texto="curto").status_code == 422


def test_erro_do_gemini_ao_cadastrar_vira_502_e_nada_e_gravado(client, equipe, gemini_falso, session):
    gemini_falso.erro_nos_vetores = errors.ServerError(503, {"error": {"message": "fora do ar"}})
    assert cadastrar(client, equipe).status_code == 502
    assert session.query(Documento).count() == 0
    assert session.query(Trecho).count() == 0


def test_limite_do_gemini_ao_cadastrar_vira_429(client, equipe, gemini_falso):
    gemini_falso.erro_nos_vetores = errors.ClientError(429, {"error": {"message": "quota"}})
    assert cadastrar(client, equipe).status_code == 429


def test_lista_os_documentos(client, equipe):
    cadastrar(client, equipe, titulo="Serviço A")
    cadastrar(client, equipe, titulo="Serviço B")
    documentos = client.get("/documentos", headers=equipe).json()
    assert [d["titulo"] for d in documentos] == ["Serviço A", "Serviço B"]
    assert documentos[0]["quantidade_trechos"] == 1


def test_apaga_o_documento_e_os_trechos(client, equipe, session):
    id_documento = cadastrar(client, equipe).json()["id"]
    resposta = client.delete(f"/documentos/{id_documento}", headers=equipe)
    assert resposta.status_code == 200
    assert session.query(Documento).count() == 0
    assert session.query(Trecho).count() == 0


def test_apagar_documento_que_nao_existe_da_404(client, equipe):
    assert client.delete("/documentos/999", headers=equipe).status_code == 404


def test_apagar_um_documento_nao_mexe_nos_outros(client, equipe, session):
    primeiro = cadastrar(client, equipe, titulo="Serviço A").json()["id"]
    cadastrar(client, equipe, titulo="Serviço B")
    client.delete(f"/documentos/{primeiro}", headers=equipe)
    assert [d.titulo for d in session.query(Documento).all()] == ["Serviço B"]
    assert session.query(Trecho).count() == 1


def test_busca_mostra_trechos_notas_e_se_passou_do_minimo(client, equipe, cadastrar_exemplo):
    resposta = client.get("/documentos/busca", params={"pergunta": "recurso contra multa de trânsito"}, headers=equipe)
    assert resposta.status_code == 200
    achados = resposta.json()
    assert "multa" in achados[0]["titulo"].lower()
    assert achados[0]["passou"] is True
    notas = [a["similaridade"] for a in achados]
    assert notas == sorted(notas, reverse=True)


def test_busca_de_assunto_que_nao_existe_nao_passa_do_minimo(client, equipe, cadastrar_exemplo):
    achados = client.get("/documentos/busca", params={"pergunta": "receita de bolo de cenoura com cobertura de chocolate"}, headers=equipe).json()
    assert all(a["passou"] is False for a in achados)
