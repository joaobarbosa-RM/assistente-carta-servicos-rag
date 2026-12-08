const formPergunta = document.getElementById("pergunta");
const campoTexto = document.getElementById("texto");
const botaoPerguntar = document.getElementById("perguntar");
const caixaResposta = document.getElementById("resposta");

// cada pergunta é independente: não pede nome nem guarda conversa
const VISITANTE = "visitante";


function elemento(tag, classe, texto) {
    const e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto !== undefined) e.textContent = texto;
    return e;
}

// cada fonte abre e mostra o trecho do documento que sustenta a resposta
function criarFontes(fontes) {
    const caixa = elemento("div", "fontes");
    caixa.appendChild(elemento("span", "fontes-titulo", "Fontes"));
    for (const f of fontes) {
        const detalhe = elemento("details");
        detalhe.appendChild(elemento("summary", "", `[${f.numero}] ${f.titulo}`));
        detalhe.appendChild(elemento("blockquote", "", f.texto));
        if (f.fonte) {
            if (/^https?:\/\//.test(f.fonte)) {
                const link = elemento("a", "", "Abrir o documento original");
                link.href = f.fonte;
                link.target = "_blank";
                link.rel = "noopener";
                detalhe.appendChild(link);
            } else {
                detalhe.appendChild(elemento("small", "", "Origem: " + f.fonte));
            }
        }
        caixa.appendChild(detalhe);
    }
    return caixa;
}

function mostrar(...filhos) {
    caixaResposta.replaceChildren(...filhos);
    caixaResposta.hidden = false;
}

function mostrarResposta(dados) {
    if (!dados.encontrou) {
        caixaResposta.className = "resposta sem-resposta";
        mostrar(
            elemento("strong", "", "Não sei responder essa pergunta."),
            elemento("p", "", "Ela não está coberta pelos documentos da Carta de Serviços. Tente perguntar de outro jeito ou procure o atendimento oficial."),
        );
        return;
    }
    caixaResposta.className = "resposta";
    const filhos = [elemento("p", "texto-resposta", dados.resposta)];
    if (dados.fontes.length) filhos.push(criarFontes(dados.fontes));
    mostrar(...filhos);
}

async function perguntar(texto) {
    botaoPerguntar.disabled = true;
    caixaResposta.className = "resposta carregando";
    mostrar(elemento("p", "", "Procurando nos documentos..."));

    try {
        const resposta = await fetch("/consulta/pergunta", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ cidadao: VISITANTE, texto }),
        });
        const dados = await resposta.json().catch(() => ({}));
        if (!resposta.ok) {
            throw new Error(typeof dados.detail === "string" ? dados.detail : "Algo deu errado, tente de novo.");
        }
        mostrarResposta(dados);
    } catch (erro) {
        caixaResposta.className = "resposta erro";
        mostrar(elemento("p", "", erro.message));
    } finally {
        botaoPerguntar.disabled = false;
    }
}


formPergunta.addEventListener("submit", e => {
    e.preventDefault();
    const texto = campoTexto.value.trim();
    if (!texto || botaoPerguntar.disabled) return;
    perguntar(texto);
});

// Enter pergunta, Shift+Enter pula linha
campoTexto.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        formPergunta.requestSubmit();
    }
});

campoTexto.focus();
