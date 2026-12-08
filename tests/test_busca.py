from assistente import similaridade, buscar_trechos, dados_dos_documentos, QUANTIDADE_TRECHOS


def titulos_dos_achados(session, pares):
    return [titulo for _, titulo, _ in dados_dos_documentos(session, pares)]


def test_similaridade_de_vetores_iguais_e_um():
    assert similaridade([1, 2, 3], [1, 2, 3]) == 1.0 or abs(similaridade([1, 2, 3], [1, 2, 3]) - 1) < 1e-9


def test_similaridade_de_vetores_sem_relacao_e_zero():
    assert similaridade([1, 0], [0, 1]) == 0


def test_similaridade_com_vetor_zerado_nao_quebra():
    assert similaridade([0, 0], [1, 1]) == 0


def test_acha_o_documento_certo_para_cada_assunto(session, gemini_falso, cadastrar_exemplo):
    perguntas = {
        "Quanto tempo vale o cartão de estacionamento do idoso?": "idosa",
        "Preciso de laudo médico para o cartão de pessoa com deficiência?": "deficiência",
        "Qual o prazo para recorrer de uma multa de trânsito?": "multa",
        "Como peço autorização para fechar a rua para um evento?": "evento",
    }
    for pergunta, palavra in perguntas.items():
        pares = buscar_trechos(session, gemini_falso, pergunta)
        assert palavra in titulos_dos_achados(session, pares)[0].lower()


def test_devolve_do_mais_parecido_pro_menos_parecido(session, gemini_falso, cadastrar_exemplo):
    pares = buscar_trechos(session, gemini_falso, "recurso contra multa de trânsito")
    notas = [nota for _, nota in pares]
    assert notas == sorted(notas, reverse=True)


def test_devolve_no_maximo_a_quantidade_pedida(session, gemini_falso, cadastrar_exemplo):
    assert len(buscar_trechos(session, gemini_falso, "cartão de estacionamento")) <= QUANTIDADE_TRECHOS
    assert len(buscar_trechos(session, gemini_falso, "cartão de estacionamento", quantidade=2)) == 2


def test_pergunta_vira_vetor_de_consulta(session, gemini_falso, cadastrar_exemplo):
    buscar_trechos(session, gemini_falso, "cartão de estacionamento")
    chamada = gemini_falso.chamadas_vetores[0]
    assert chamada["contents"] == ["cartão de estacionamento"]
    assert chamada["config"].task_type == "RETRIEVAL_QUERY"


def test_assunto_fora_dos_documentos_tem_nota_baixa(session, gemini_falso, cadastrar_exemplo):
    pares = buscar_trechos(session, gemini_falso, "receita de bolo de cenoura com cobertura de chocolate")
    assert all(nota < 0.2 for _, nota in pares)


def test_banco_vazio_nao_quebra(session, gemini_falso):
    assert buscar_trechos(session, gemini_falso, "qualquer coisa") == []
