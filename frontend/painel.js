const campoChave = document.getElementById("chave");
const listaDocumentos = document.getElementById("documentos");
const avisoLista = document.getElementById("aviso-lista");
const formNovo = document.getElementById("novo");
const avisoNovo = document.getElementById("aviso-novo");
const formBusca = document.getElementById("busca");
const avisoBusca = document.getElementById("aviso-busca");
const resultado = document.getElementById("resultado");

// a chave fica só nesta aba do navegador
campoChave.value = sessionStorage.getItem("chave") || "";


async function chamar(url, opcoes = {}) {
    opcoes.headers = { ...(opcoes.headers || {}), "X-Chave-Equipe": campoChave.value };
    const resposta = await fetch(url, opcoes);
    const dados = await resposta.json().catch(() => ({}));
    if (!resposta.ok) {
        const detalhe = typeof dados.detail === "string" ? dados.detail : "Algo deu errado, tente de novo";
        const erro = new Error(detalhe);
        erro.status = resposta.status;
        throw erro;
    }
    return dados;
}

function elemento(tag, classe, texto) {
    const e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto !== undefined) e.textContent = texto;
    return e;
}

function mostrarAviso(caixa, texto, erro = false) {
    caixa.hidden = !texto;
    caixa.textContent = texto;
    caixa.className = "aviso" + (erro ? " erro" : "");
}

function emJson(corpo) {
    return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) };
}


async function carregarDocumentos() {
    if (!campoChave.value) return;
    try {
        const documentos = await chamar("/documentos");
        listaDocumentos.replaceChildren();
        mostrarAviso(avisoLista, documentos.length ? "" : "Nenhum documento cadastrado ainda.");
        for (const d of documentos) {
            const item = elemento("li");
            const info = elemento("div");
            info.appendChild(elemento("strong", "", d.titulo));
            info.appendChild(elemento("small", "", `${d.quantidade_trechos} trecho(s)` + (d.fonte ? ` · ${d.fonte}` : "")));
            const apagar = elemento("button", "leve perigo", "Apagar");
            apagar.addEventListener("click", () => apagarDocumento(d, apagar));
            item.append(info, apagar);
            listaDocumentos.appendChild(item);
        }
    } catch (erro) {
        listaDocumentos.replaceChildren();
        mostrarAviso(avisoLista, erro.message, true);
    }
}

async function apagarDocumento(documento, botao) {
    if (!confirm(`Apagar "${documento.titulo}" e todos os trechos dele?`)) return;
    botao.disabled = true;
    try {
        await chamar(`/documentos/${documento.id}`, { method: "DELETE" });
        carregarDocumentos();
    } catch (erro) {
        botao.disabled = false;
        mostrarAviso(avisoLista, erro.message, true);
    }
}


campoChave.addEventListener("change", () => {
    sessionStorage.setItem("chave", campoChave.value);
    carregarDocumentos();
});

formNovo.addEventListener("submit", async e => {
    e.preventDefault();
    const botao = document.getElementById("salvar");
    botao.disabled = true;
    mostrarAviso(avisoNovo, "Gerando os vetores, pode levar alguns segundos...");
    try {
        const corpo = {
            titulo: document.getElementById("titulo").value,
            texto: document.getElementById("texto").value,
        };
        const fonte = document.getElementById("fonte").value.trim();
        if (fonte) corpo.fonte = fonte;

        const criado = await chamar("/documentos", emJson(corpo));
        mostrarAviso(avisoNovo, `Cadastrado com ${criado.quantidade_trechos} trecho(s).`);
        formNovo.reset();
        carregarDocumentos();
    } catch (erro) {
        mostrarAviso(avisoNovo, erro.message, true);
    } finally {
        botao.disabled = false;
    }
});

// mostra o que a busca acharia, com a nota de cada trecho
formBusca.addEventListener("submit", async e => {
    e.preventDefault();
    resultado.replaceChildren();
    mostrarAviso(avisoBusca, "Buscando...");
    try {
        const pergunta = encodeURIComponent(document.getElementById("pergunta").value);
        const achados = await chamar(`/documentos/busca?pergunta=${pergunta}`);
        mostrarAviso(avisoBusca, achados.length ? "" : "Não tem nenhum documento cadastrado.");
        for (const a of achados) {
            const cartao = elemento("div", "achado" + (a.passou ? " passou" : ""));
            const topo = elemento("div", "achado-topo");
            topo.appendChild(elemento("strong", "", a.titulo));
            topo.appendChild(elemento("span", "nota", `${a.similaridade.toFixed(3)} · ${a.passou ? "usado na resposta" : "abaixo do mínimo"}`));
            cartao.append(topo, elemento("p", "", a.texto));
            resultado.appendChild(cartao);
        }
    } catch (erro) {
        mostrarAviso(avisoBusca, erro.message, true);
    }
});


carregarDocumentos();
