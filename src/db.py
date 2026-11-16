"""Banco SQLite do projeto (db/inova.sqlite) - esquema e funções comuns.

Esquema do CLAUDE.md, criado aos poucos: só entram as tabelas que alguma etapa já usa.
Etapa 4 usa: patentes, secoes, reivindicacoes, falhas. Etapa 5: chunks.
(embeddings, resumos, historico_status etc. entram quando as etapas 5-8 forem feitas.)
"""
import sqlite3
from datetime import datetime

import gerar_lista_semente as lista

CAMINHO = lista.RAIZ / "db" / "inova.sqlite"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS patentes (
    pedido           TEXT PRIMARY KEY,          -- número do pedido normalizado (BR1020200130811)
    titulo           TEXT,
    data_deposito    TEXT,
    data_concessao   TEXT,                      -- vem da RPI (etapa 8), nunca de LLM
    titulares        TEXT,
    ipc              TEXT,
    link             TEXT,
    pdf_path         TEXT,
    md_path          TEXT,
    em_lista_semente INTEGER NOT NULL DEFAULT 1,
    sha256           TEXT
);
CREATE TABLE IF NOT EXISTS secoes (
    id        INTEGER PRIMARY KEY,
    pedido    TEXT NOT NULL REFERENCES patentes(pedido) ON DELETE CASCADE,
    tipo      TEXT NOT NULL CHECK (tipo IN ('resumo','descritivo','reivindicacoes')),
    texto     TEXT NOT NULL,
    conversor TEXT,                             -- de qual conversão veio (rastreabilidade)
    UNIQUE (pedido, tipo)
);
CREATE TABLE IF NOT EXISTS reivindicacoes (
    id          INTEGER PRIMARY KEY,
    pedido      TEXT NOT NULL REFERENCES patentes(pedido) ON DELETE CASCADE,
    numero      INTEGER NOT NULL,
    texto       TEXT NOT NULL,
    independente INTEGER NOT NULL,              -- 1 = não cita outra reivindicação
    conversor   TEXT,
    UNIQUE (pedido, numero)
);
CREATE TABLE IF NOT EXISTS chunks (             -- etapa 5: trechos que serão indexados (etapa 7)
    id                  INTEGER PRIMARY KEY,
    pedido              TEXT NOT NULL REFERENCES patentes(pedido) ON DELETE CASCADE,
    secao               TEXT NOT NULL CHECK (secao IN ('resumo','descritivo','reivindicacoes')),
    reivindicacao_numero INTEGER,               -- só para secao = 'reivindicacoes'
    ordem               INTEGER NOT NULL,       -- posição do trecho dentro da patente
    texto               TEXT NOT NULL,          -- conteúdo, SEM o cabeçalho
    cabecalho           TEXT NOT NULL,          -- número + título + seção (a etapa 7 junta com o texto)
    n_palavras          INTEGER NOT NULL,
    parametros          TEXT,                   -- ex.: "p300_s50" (palavras por trecho, sobreposição)
    UNIQUE (pedido, ordem)
);
CREATE INDEX IF NOT EXISTS idx_chunks_pedido ON chunks(pedido);
CREATE TABLE IF NOT EXISTS embeddings (         -- etapa 7: vetor de cada trecho, por modelo (permite comparar A e B)
    chunk_id   INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
    modelo     TEXT NOT NULL,                   -- ex.: "bge-m3"; o nome do modelo fica sempre junto do vetor
    dim        INTEGER NOT NULL,
    vetor      BLOB NOT NULL,                   -- float32, já normalizado (produto interno = cosseno)
    texto_hash TEXT NOT NULL,                   -- hash do texto indexado: detecta trecho que mudou
    PRIMARY KEY (chunk_id, modelo)
);
CREATE TABLE IF NOT EXISTS falhas (             -- fila de revisão manual
    id     INTEGER PRIMARY KEY,
    pedido TEXT NOT NULL,
    etapa  TEXT NOT NULL,
    erro   TEXT NOT NULL,
    data   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reiv_pedido ON reivindicacoes(pedido);
CREATE INDEX IF NOT EXISTS idx_falhas_pedido ON falhas(pedido, etapa);
"""


def agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def conectar() -> sqlite3.Connection:
    CAMINHO.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(CAMINHO)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(ESQUEMA)
    return con


def sincronizar_patentes(con: sqlite3.Connection) -> int:
    """Carrega a lista-semente na tabela patentes (parte mínima da etapa 1).
    Idempotente: atualiza o que mudou e NÃO apaga data_concessao/link (preenchidos depois)."""
    n = 0
    for l in lista.ler_lista():
        con.execute(
            """INSERT INTO patentes (pedido, titulo, data_deposito, titulares, ipc, pdf_path, em_lista_semente, sha256)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(pedido) DO UPDATE SET titulo=excluded.titulo, data_deposito=excluded.data_deposito,
                 titulares=excluded.titulares, ipc=excluded.ipc, pdf_path=excluded.pdf_path,
                 em_lista_semente=excluded.em_lista_semente, sha256=excluded.sha256""",
            (l["pedido"], l["titulo"], l["data_deposito"], l["titulares"], l["ipc"],
             str(lista.PASTA_LIDO / l["pdf"]), int(l.get("em_lista_semente") or 1), l.get("sha256") or None))
        n += 1
    con.commit()
    return n
