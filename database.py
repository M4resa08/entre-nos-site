
import sqlite3
import os
from pathlib import Path

# Caminho do banco de dados
# Permite configurar o caminho no Render
CAMINHO_BANCO = Path(
    os.getenv(
        "DATABASE_PATH",
        str(Path(__file__).parent / "entre_nos.db")
    )
)


def conectar():
    # Cria a pasta caso ainda não exista
    CAMINHO_BANCO.parent.mkdir(parents=True, exist_ok=True)

    conexao = sqlite3.connect(CAMINHO_BANCO)
    conexao.row_factory = sqlite3.Row

    # Ativa o relacionamento entre as tabelas
    conexao.execute("PRAGMA foreign_keys = ON")

    return conexao


def criar_tabelas():
    conexao = conectar()
    cursor = conexao.cursor()

    # Tabela de conversas
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            status TEXT NOT NULL DEFAULT 'aguardando',
            criada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Participantes anônimos
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS participantes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo_temporario TEXT UNIQUE NOT NULL,
            papel TEXT NOT NULL,
            conversa_id INTEGER,
            FOREIGN KEY (conversa_id)
                REFERENCES conversas(id)
                ON DELETE CASCADE
        )
    """)

    # Mensagens da conversa
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mensagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversa_id INTEGER NOT NULL,
            participante_id INTEGER NOT NULL,
            conteudo TEXT NOT NULL,
            enviada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (conversa_id)
                REFERENCES conversas(id)
                ON DELETE CASCADE,
            FOREIGN KEY (participante_id)
                REFERENCES participantes(id)
                ON DELETE CASCADE
        )
    """)

    # Avaliação anônima
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS avaliacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nota INTEGER NOT NULL,
            comentario TEXT,
            enviada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Denúncias de mensagens
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS denuncias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mensagem_id INTEGER NOT NULL,
            conversa_id INTEGER NOT NULL,
            conteudo_mensagem TEXT NOT NULL,
            motivo TEXT NOT NULL,
            enviada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conexao.commit()
    conexao.close()


if __name__ == "__main__":
    criar_tabelas()
    print("Banco de dados criado com sucesso!")
