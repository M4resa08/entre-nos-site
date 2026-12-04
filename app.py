
import os
import secrets

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    jsonify
)

from database import conectar, criar_tabelas


# ==========================================
# CONFIGURAÇÃO DA APLICAÇÃO
# ==========================================

app = Flask(__name__)

# Chave de segurança da sessão
app.secret_key = os.environ.get("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("Configure a variável SECRET_KEY.")

# Cria as tabelas caso ainda não existam
criar_tabelas()


# ==========================================
# MODERAÇÃO DE MENSAGENS
# ==========================================

PALAVRAS_OFENSIVAS = [
    "idiota",
    "retardado",
    "lixo humano",
    "cala a boca",
    "vou te humilhar"
]

TERMOS_DE_ALERTA = [
    "quero me matar",
    "vou me matar",
    "não quero mais viver",
    "quero desaparecer",
    "vou me machucar",
    "não aguento mais viver"
]


def verificar_moderacao(mensagem):
    texto = mensagem.lower()

    for palavra in PALAVRAS_OFENSIVAS:
        if palavra in texto:
            return "bloqueada"

    for termo in TERMOS_DE_ALERTA:
        if termo in texto:
            return "alerta"

    return "normal"


# ==========================================
# PÁGINA INICIAL
# ==========================================

@app.route("/")
def inicio():
    return render_template("index.html")


# ==========================================
# ENTRADA E PAREAMENTO
# ==========================================

@app.route("/entrar", methods=["POST"])
def entrar():
    papel = request.form.get("papel")

    if papel not in ["estudante", "ouvinte"]:
        return redirect(url_for("inicio"))

    codigo = secrets.token_hex(16)

    conexao = conectar()
    cursor = conexao.cursor()

    cursor.execute("""
        INSERT INTO participantes
            (codigo_temporario, papel)
        VALUES (?, ?)
    """, (codigo, papel))

    participante_id = cursor.lastrowid

    # Procura alguém com o papel oposto
    if papel == "estudante":
        papel_oposto = "ouvinte"
    else:
        papel_oposto = "estudante"

    cursor.execute("""
        SELECT id
        FROM participantes
        WHERE papel = ?
          AND conversa_id IS NULL
          AND id != ?
        ORDER BY id
        LIMIT 1
    """, (papel_oposto, participante_id))

    pessoa_aguardando = cursor.fetchone()

    # Se encontrar alguém, cria a conversa
    if pessoa_aguardando:
        cursor.execute("""
            INSERT INTO conversas (status)
            VALUES ('ativa')
        """)

        conversa_id = cursor.lastrowid

        cursor.execute("""
            UPDATE participantes
            SET conversa_id = ?
            WHERE id = ?
        """, (conversa_id, participante_id))

        cursor.execute("""
            UPDATE participantes
            SET conversa_id = ?
            WHERE id = ?
        """, (conversa_id, pessoa_aguardando["id"]))

    conexao.commit()
    conexao.close()

    # Guarda somente o código temporário na sessão
    session["codigo_temporario"] = codigo
    session["papel"] = papel

    return redirect(url_for("chat"))


# ==========================================
# PÁGINA DO CHAT
# ==========================================

@app.route("/chat")
def chat():
    codigo = session.get("codigo_temporario")

    if not codigo:
        return redirect(url_for("inicio"))

    return render_template(
        "chat.html",
        papel=session.get("papel")
    )


# ==========================================
# VERIFICAR ESTADO DA CONVERSA
# ==========================================

@app.route("/status")
def status():
    codigo = session.get("codigo_temporario")

    if not codigo:
        return jsonify({
            "status": "encerrada"
        })

    conexao = conectar()

    participante = conexao.execute("""
        SELECT id, conversa_id
        FROM participantes
        WHERE codigo_temporario = ?
    """, (codigo,)).fetchone()

    if not participante:
        conexao.close()

        return jsonify({
            "status": "encerrada"
        })

    if participante["conversa_id"] is None:
        conexao.close()

        return jsonify({
            "status": "aguardando"
        })

    conversa = conexao.execute("""
        SELECT status
        FROM conversas
        WHERE id = ?
    """, (participante["conversa_id"],)).fetchone()

    conexao.close()

    if not conversa or conversa["status"] != "ativa":
        return jsonify({
            "status": "encerrada"
        })

    return jsonify({
        "status": "conectado",
        "participante_id": participante["id"]
    })


# ==========================================
# ENVIAR E RECEBER MENSAGENS
# ==========================================

@app.route("/mensagens", methods=["GET", "POST"])
def mensagens():
    codigo = session.get("codigo_temporario")

    if not codigo:
        return jsonify({
            "erro": "Sessão inválida"
        }), 401

    conexao = conectar()

    participante = conexao.execute("""
        SELECT id, conversa_id
        FROM participantes
        WHERE codigo_temporario = ?
    """, (codigo,)).fetchone()

    if not participante or participante["conversa_id"] is None:
        conexao.close()

        return jsonify({
            "erro": "Você ainda não está conectado"
        }), 400

    conversa_id = participante["conversa_id"]

    # Confere se a conversa ainda está ativa
    conversa = conexao.execute("""
        SELECT status
        FROM conversas
        WHERE id = ?
    """, (conversa_id,)).fetchone()

    if not conversa or conversa["status"] != "ativa":
        conexao.close()

        return jsonify({
            "erro": "Esta conversa foi encerrada"
        }), 400

    # ENVIO DE MENSAGEM
    if request.method == "POST":
        dados = request.get_json(silent=True) or {}

        conteudo = dados.get("conteudo", "").strip()

        if not conteudo:
            conexao.close()

            return jsonify({
                "erro": "Mensagem vazia"
            }), 400

        if len(conteudo) > 1000:
            conexao.close()

            return jsonify({
                "erro": "Mensagem muito longa"
            }), 400

        resultado_moderacao = verificar_moderacao(conteudo)

        # Bloqueia mensagens ofensivas
        if resultado_moderacao == "bloqueada":
            conexao.close()

            return jsonify({
                "erro": (
                    "Sua mensagem foi bloqueada pelo filtro "
                    "de respeito. Reescreva-a de forma acolhedora."
                )
            }), 400

        # Prepara alerta de apoio
        alerta = None

        if resultado_moderacao == "alerta":
            alerta = (
                "Você não precisa enfrentar isso sozinho. "
                "O CVV oferece apoio gratuito pelo número 188, "
                "24 horas por dia. Acesse cvv.org.br. "
                "Se houver perigo imediato, ligue para o SAMU 192."
            )

        # Salva a mensagem no banco
        conexao.execute("""
            INSERT INTO mensagens
                (conversa_id, participante_id, conteudo)
            VALUES (?, ?, ?)
        """, (
            conversa_id,
            participante["id"],
            conteudo
        ))

        conexao.commit()
        conexao.close()

        return jsonify({
            "sucesso": True,
            "alerta": alerta
        })

    # RECEBIMENTO DE MENSAGENS
    mensagens_salvas = conexao.execute("""
        SELECT id, participante_id, conteudo, enviada_em
        FROM mensagens
        WHERE conversa_id = ?
        ORDER BY id
    """, (conversa_id,)).fetchall()

    conexao.close()

    return jsonify([
        {
            "id": mensagem["id"],
            "participante_id": mensagem["participante_id"],
            "conteudo": mensagem["conteudo"],
            "enviada_em": mensagem["enviada_em"]
        }
        for mensagem in mensagens_salvas
    ])


# ==========================================
# DENUNCIAR MENSAGEM
# ==========================================

@app.route("/denunciar", methods=["POST"])
def denunciar():
    codigo = session.get("codigo_temporario")

    if not codigo:
        return jsonify({
            "erro": "Sessão inválida."
        }), 401

    dados = request.get_json(silent=True) or {}

    mensagem_id = dados.get("mensagem_id")
    motivo = dados.get("motivo", "").strip()

    motivos_permitidos = [
        "Ofensa ou insulto",
        "Ameaça",
        "Assédio",
        "Conteúdo inadequado",
        "Outro"
    ]

    if not mensagem_id:
        return jsonify({
            "erro": "Mensagem não identificada."
        }), 400

    if motivo not in motivos_permitidos:
        return jsonify({
            "erro": "Selecione um motivo válido."
        }), 400

    conexao = conectar()

    participante = conexao.execute("""
        SELECT id, conversa_id
        FROM participantes
        WHERE codigo_temporario = ?
    """, (codigo,)).fetchone()

    if not participante or participante["conversa_id"] is None:
        conexao.close()

        return jsonify({
            "erro": "Você não está em uma conversa."
        }), 400

    conversa_id = participante["conversa_id"]

    # Confere se a mensagem pertence à conversa atual
    mensagem = conexao.execute("""
        SELECT id, participante_id, conteudo
        FROM mensagens
        WHERE id = ?
          AND conversa_id = ?
    """, (mensagem_id, conversa_id)).fetchone()

    if not mensagem:
        conexao.close()

        return jsonify({
            "erro": "Mensagem não encontrada."
        }), 404

    # Não permite denunciar a própria mensagem
    if mensagem["participante_id"] == participante["id"]:
        conexao.close()

        return jsonify({
            "erro": "Você não pode denunciar sua própria mensagem."
        }), 400

    # Registra a denúncia sem identificar quem denunciou
    conexao.execute("""
        INSERT INTO denuncias (
            mensagem_id,
            conversa_id,
            conteudo_mensagem,
            motivo
        )
        VALUES (?, ?, ?, ?)
    """, (
        mensagem["id"],
        conversa_id,
        mensagem["conteudo"],
        motivo
    ))

    conexao.commit()
    conexao.close()

    return jsonify({
        "sucesso": True,
        "mensagem": "Denúncia registrada. Obrigado por ajudar a manter este espaço respeitoso."
    })


# ==========================================
# AVALIAÇÃO E ENCERRAMENTO
# ==========================================

@app.route("/encerrar", methods=["GET", "POST"])
def encerrar():
    codigo = session.get("codigo_temporario")

    if not codigo:
        return redirect(url_for("inicio"))

    # Mostra a página de avaliação
    if request.method == "GET":
        return render_template("avaliacao.html")

    nota = request.form.get("nota")
    comentario = request.form.get("comentario", "").strip()

    if nota not in ["1", "2", "3", "4", "5"]:
        return redirect(url_for("encerrar"))

    if len(comentario) > 500:
        comentario = comentario[:500]

    conexao = conectar()

    # A avaliação não guarda o código do participante
    conexao.execute("""
        INSERT INTO avaliacoes (nota, comentario)
        VALUES (?, ?)
    """, (int(nota), comentario))

    participante = conexao.execute("""
        SELECT conversa_id
        FROM participantes
        WHERE codigo_temporario = ?
    """, (codigo,)).fetchone()

    if participante:
        conversa_id = participante["conversa_id"]

        if conversa_id:
            # Apaga a conversa e as mensagens relacionadas
            conexao.execute("""
                DELETE FROM conversas
                WHERE id = ?
            """, (conversa_id,))

        # Apaga o participante atual
        conexao.execute("""
            DELETE FROM participantes
            WHERE codigo_temporario = ?
        """, (codigo,))

    conexao.commit()
    conexao.close()

    session.clear()

    return render_template("obrigado.html")


# ==========================================
# PÁGINA DE AJUDA
# ==========================================

@app.route("/ajuda")
def ajuda():
    return render_template("ajuda.html")


# ==========================================
# PÁGINA SOBRE O PROJETO
# ==========================================

@app.route("/sobre")
def sobre():
    return render_template("sobre.html")


# ==========================================
# INICIAR A APLICAÇÃO
# ==========================================

if __name__ == "__main__":
    app.run(debug=True)
