import pytest
from google.genai import errors
from ingestao import dividir_em_trechos, indexar_documento, ler_arquivo, TAMANHO_TRECHO, SOBREPOSICAO
from models import Documento, Trecho


def test_texto_curto_vira_um_trecho():
    assert dividir_em_trechos("Um parágrafo curto.") == ["Um parágrafo curto."]


def test_texto_vazio_nao_gera_trechos():
    assert dividir_em_trechos("") == []
    assert dividir_em_trechos("   \n\n  \n") == []


def test_texto_longo_e_dividido_e_respeita_o_tamanho():
    paragrafos = [f"Parágrafo {i}. " + "palavra " * 40 for i in range(20)]
    trechos = dividir_em_trechos("\n\n".join(paragrafos))
    assert len(trechos) > 1
    # cada trecho tem no máximo o tamanho mais a parte repetida do anterior
    assert all(len(t) <= TAMANHO_TRECHO + SOBREPOSICAO + 2 for t in trechos)


def test_trecho_comeca_repetindo_o_fim_do_anterior():
    paragrafos = [f"Parágrafo {i}. " + "palavra " * 40 for i in range(10)]
    trechos = dividir_em_trechos("\n\n".join(paragrafos), tamanho=500, sobreposicao=60)
    for anterior, seguinte in zip(trechos, trechos[1:]):
        # a última palavra do anterior aparece logo no começo do seguinte
        ultima = anterior.split()[-1]
        assert ultima in seguinte[:80]


def test_nenhuma_palavra_se_perde_na_divisao():
    palavras = [f"termo{i}" for i in range(500)]
    trechos = dividir_em_trechos(" ".join(palavras), tamanho=300, sobreposicao=40)
    juntos = " ".join(trechos)
    assert all(p in juntos for p in palavras)


def test_paragrafo_sem_espacos_e_cortado_no_tamanho():
    trechos = dividir_em_trechos("a" * 1000, tamanho=300, sobreposicao=0)
    assert len(trechos) == 4
    assert "".join(trechos) == "a" * 1000


def test_nao_cria_trecho_so_com_a_repeticao():
    # sem isso o último trecho podia ser só a cauda do penúltimo
    texto = "\n\n".join(["x" * 290, "y" * 290, "z" * 290])
    trechos = dividir_em_trechos(texto, tamanho=300, sobreposicao=50)
    assert all("x" in t or "y" in t or "z" in t for t in trechos)
    assert not any(len(set(t.replace("\n", "").replace(" ", ""))) == 1 and len(t) <= 50 for t in trechos)


def test_indexar_salva_documento_trechos_e_vetores(session, gemini_falso):
    documento, quantidade = indexar_documento(session, gemini_falso, "Serviço A", "http://exemplo.invalid/a", "Texto do serviço A com informações.")
    assert quantidade == 1
    salvo = session.query(Documento).one()
    assert salvo.titulo == "Serviço A"
    assert salvo.fonte == "http://exemplo.invalid/a"
    trecho = session.query(Trecho).one()
    assert trecho.documento == documento.id
    assert trecho.posicao == 0
    assert len(trecho.embedding) == 512          # o vetor volta do banco como lista de números


def test_indexar_pede_vetor_de_documento_com_o_titulo_junto(session, gemini_falso):
    indexar_documento(session, gemini_falso, "Serviço A", None, "Texto do serviço A.")
    chamada = gemini_falso.chamadas_vetores[0]
    assert chamada["model"] == "embedding-de-teste"
    assert chamada["config"].task_type == "RETRIEVAL_DOCUMENT"
    assert chamada["config"].output_dimensionality == 768
    assert chamada["contents"][0].startswith("Serviço A")


def test_indexar_texto_vazio_da_erro(session, gemini_falso):
    with pytest.raises(ValueError):
        indexar_documento(session, gemini_falso, "Vazio", None, "   ")
    assert gemini_falso.chamadas_vetores == []


def test_se_o_gemini_falhar_nada_e_gravado(session, gemini_falso):
    gemini_falso.erro_nos_vetores = errors.ServerError(503, {"error": {"message": "fora do ar"}})
    with pytest.raises(errors.ServerError):
        indexar_documento(session, gemini_falso, "Serviço A", None, "Texto do serviço A.")
    assert session.query(Documento).count() == 0
    assert session.query(Trecho).count() == 0


def test_ler_arquivo_com_titulo_e_fonte(tmp_path):
    arquivo = tmp_path / "servico.md"
    arquivo.write_text("# Meu serviço\nFonte: http://exemplo.invalid\n\nPrimeiro parágrafo.\n\nSegundo.", encoding="utf-8")
    titulo, fonte, texto = ler_arquivo(arquivo)
    assert titulo == "Meu serviço"
    assert fonte == "http://exemplo.invalid"
    assert texto.startswith("Primeiro parágrafo.")


def test_ler_arquivo_sem_cabecalho_usa_o_nome_do_arquivo(tmp_path):
    arquivo = tmp_path / "sem-cabecalho.txt"
    arquivo.write_text("Só o texto, sem título.", encoding="utf-8")
    titulo, fonte, texto = ler_arquivo(arquivo)
    assert titulo == "sem-cabecalho"
    assert fonte is None
    assert texto == "Só o texto, sem título."
