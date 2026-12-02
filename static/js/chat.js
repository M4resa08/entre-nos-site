
const estado = document.getElementById("estado");
const areaChat = document.getElementById("area-chat");
const listaMensagens = document.getElementById("mensagens");
const formulario = document.getElementById("form-mensagem");
const campoMensagem = document.getElementById("campo-mensagem");

let conectado = false;
let participanteId = null;
let mensagensExibidas = new Set();
let conversaEncerrada = false;


// Verifica se a pessoa está conectada
async function verificarConexao() {
    if (conversaEncerrada) {
        return;
    }

    try {
        const resposta = await fetch("/status");
        const dados = await resposta.json();

        if (dados.status === "encerrada") {
            conversaEncerrada = true;
            conectado = false;

            estado.textContent = "Esta conversa foi encerrada.";
            areaChat.hidden = true;

            return;
        }

        if (dados.status === "conectado") {
            conectado = true;
            participanteId = dados.participante_id;

            estado.textContent = "Você está conectado!";
            areaChat.hidden = false;

            await carregarMensagens();

        } else {
            conectado = false;

            estado.textContent = "Procurando alguém para conversar...";
            areaChat.hidden = true;
        }

    } catch (erro) {
        estado.textContent = "Não foi possível verificar a conexão.";
    }
}


// Envia uma denúncia
async function denunciarMensagem(mensagemId) {
    const escolha = prompt(
        "Por que deseja denunciar esta mensagem?\n\n" +
        "1 - Ofensa ou insulto\n" +
        "2 - Ameaça\n" +
        "3 - Assédio\n" +
        "4 - Conteúdo inadequado\n" +
        "5 - Outro\n\n" +
        "Digite o número do motivo:"
    );

    if (escolha === null) {
        return;
    }

    const motivos = {
        "1": "Ofensa ou insulto",
        "2": "Ameaça",
        "3": "Assédio",
        "4": "Conteúdo inadequado",
        "5": "Outro"
    };

    const motivo = motivos[escolha];

    if (!motivo) {
        alert("Escolha um número válido de 1 a 5.");
        return;
    }

    try {
        const resposta = await fetch("/denunciar", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                mensagem_id: mensagemId,
                motivo: motivo
            })
        });

        const dados = await resposta.json();

        if (!resposta.ok) {
            alert(dados.erro || "Não foi possível registrar a denúncia.");
            return;
        }

        alert(dados.mensagem);

    } catch (erro) {
        alert("Erro ao enviar a denúncia.");
    }
}


// Busca as mensagens da conversa
async function carregarMensagens() {
    if (!conectado || conversaEncerrada) {
        return;
    }

    try {
        const resposta = await fetch("/mensagens");

        if (!resposta.ok) {
            return;
        }

        const mensagens = await resposta.json();

        mensagens.forEach(function (mensagem) {

            // Evita mostrar a mesma mensagem várias vezes
            if (mensagensExibidas.has(mensagem.id)) {
                return;
            }

            mensagensExibidas.add(mensagem.id);

            const elemento = document.createElement("div");

            // Identifica quem enviou a mensagem
            if (mensagem.participante_id === participanteId) {
                elemento.classList.add("mensagem", "mensagem-enviada");
            } else {
                elemento.classList.add("mensagem", "mensagem-recebida");
            }

            const remetente = document.createElement("span");
            remetente.classList.add("nome-remetente");

            if (mensagem.participante_id === participanteId) {
                remetente.textContent = "Você";
            } else {
                remetente.textContent = "Pessoa na conversa";
            }

            const conteudo = document.createElement("p");
            conteudo.classList.add("conteudo-mensagem");
            conteudo.textContent = mensagem.conteudo;

            elemento.appendChild(remetente);
            elemento.appendChild(conteudo);

            // Adiciona botão de denúncia somente
            // nas mensagens recebidas
            if (mensagem.participante_id !== participanteId) {
                const botaoDenunciar = document.createElement("button");

                botaoDenunciar.textContent = "Denunciar";
                botaoDenunciar.classList.add("botao-denunciar");
                botaoDenunciar.type = "button";

                botaoDenunciar.addEventListener("click", function () {
                    denunciarMensagem(mensagem.id);
                });

                elemento.appendChild(botaoDenunciar);
            }

            listaMensagens.appendChild(elemento);
        });

        // Desce automaticamente até a mensagem mais recente
        listaMensagens.scrollTop = listaMensagens.scrollHeight;

    } catch (erro) {
        console.error("Erro ao carregar mensagens:", erro);
    }
}


// Envia uma mensagem
formulario.addEventListener("submit", async function (evento) {
    evento.preventDefault();

    const texto = campoMensagem.value.trim();

    if (texto === "") {
        return;
    }

    if (!conectado) {
        alert("Você ainda não está conectado.");
        return;
    }

    try {
        const resposta = await fetch("/mensagens", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                conteudo: texto
            })
        });

        const dados = await resposta.json();

        if (!resposta.ok) {
            alert(dados.erro || "Não foi possível enviar a mensagem.");
            return;
        }

        campoMensagem.value = "";

        if (dados.alerta) {
            alert(dados.alerta);
        }

        await carregarMensagens();

    } catch (erro) {
        alert("Erro ao enviar a mensagem.");
    }
});


// Inicia a verificação
verificarConexao();


// Atualiza a conexão periodicamente
setInterval(verificarConexao, 3000);


// Atualiza as mensagens periodicamente
setInterval(carregarMensagens, 2000);
