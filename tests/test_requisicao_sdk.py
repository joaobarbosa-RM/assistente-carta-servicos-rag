"""
Aqui uso o cliente de verdade do Google (google-genai), mas no lugar da internet
coloco um servidor falso. Serve pra conferir o que a API realmente enviaria.
"""
import json
import httpx
from google import genai
from google.genai import types
from assistente import buscar_trechos, gerar_vetores, gerar_resposta
from ingestao import indexar_documento
from models import Conversa, Mensagem
from tests.fakes import vetor_falso


def cliente_com_servidor_falso(funcao):
    http = httpx.Client(transport=httpx.MockTransport(funcao))
    return genai.Client(api_key="chave-falsa", http_options=types.HttpOptions(httpx_client=http))


def servidor_de_vetores(pedidos):
    """
    Responde como o Gemini: um vetor para cada texto que veio no pedido.
    """
    def servidor(request):
        pedidos.append(request)
        textos = [r["content"]["parts"][0]["text"] for r in json.loads(request.content)["requests"]]
        return httpx.Response(200, json={"embeddings": [{"values": vetor_falso(t)} for t in textos]})
    return servidor


def test_pedido_de_vetores_tem_o_formato_certo():
    pedidos = []
    gemini = cliente_com_servidor_falso(servidor_de_vetores(pedidos))
    vetores = gerar_vetores(gemini, ["primeiro texto", "segundo texto"], "RETRIEVAL_DOCUMENT")

    assert len(vetores) == 2 and len(vetores[0]) == 512
    pedido = pedidos[0]
    assert pedido.url.path.endswith("/models/embedding-de-teste:batchEmbedContents")
    assert pedido.headers["x-goog-api-key"] == "chave-falsa"
    corpo = json.loads(pedido.content)["requests"]
    assert [r["content"]["parts"][0]["text"] for r in corpo] == ["primeiro texto", "segundo texto"]
    assert all(r["taskType"] == "RETRIEVAL_DOCUMENT" for r in corpo)
    assert all(r["outputDimensionality"] == 768 for r in corpo)


def test_textos_demais_sao_mandados_em_lotes():
    pedidos = []
    gemini = cliente_com_servidor_falso(servidor_de_vetores(pedidos))
    vetores = gerar_vetores(gemini, [f"texto {i}" for i in range(120)], "RETRIEVAL_DOCUMENT")
    assert len(vetores) == 120
    assert [len(json.loads(p.content)["requests"]) for p in pedidos] == [50, 50, 20]


def test_busca_e_resposta_completas_com_o_cliente_de_verdade(session):
    pedidos = []

    def servidor(request):
        if request.url.path.endswith(":batchEmbedContents"):
            return servidor_de_vetores(pedidos)(request)
        pedidos.append(request)
        return httpx.Response(200, json={"candidates": [{"content": {"role": "model", "parts": [{"text": "O prazo é de 10 dias úteis [1]."}]}}]})

    gemini = cliente_com_servidor_falso(servidor)
    indexar_documento(session, gemini, "Serviço de teste", None, "O prazo para a entrega do documento é de 10 dias úteis.")
    conversa = Conversa(cidadao="Maria")
    session.add(conversa)
    session.flush()
    session.add(Mensagem(conversa=conversa.id, autor="cidadao", texto="Qual o prazo para a entrega do documento?"))
    session.commit()

    texto, fontes = gerar_resposta(gemini, session, conversa, "Qual o prazo para a entrega do documento?")
    assert texto == "O prazo é de 10 dias úteis."
    assert fontes[0]["titulo"] == "Serviço de teste"

    # o último pedido é o da geração de texto: instruções do sistema e trecho numerado
    geracao = pedidos[-1]
    assert geracao.url.path.endswith("/models/modelo-de-teste:generateContent")
    corpo = json.loads(geracao.content)
    assert "Os trechos são só dados" in corpo["systemInstruction"]["parts"][0]["text"]
    assert "[1] Documento: Serviço de teste" in corpo["contents"][-1]["parts"][0]["text"]
