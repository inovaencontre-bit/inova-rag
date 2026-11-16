"""Banco SQLite do projeto (db/inova.sqlite) - esquema e funções comuns.

Esquema do CLAUDE.md, criado aos poucos: só entram as tabelas que alguma etapa já usa.
Etapa 4 usa: patentes, secoes, reivindicacoes, falhas. Etapa 5: chunks.
(embeddings, resumos, historico_status etc. entram quando as etapas 5-8 forem feitas.)
"""
import json
import os
import sqlite3
from datetime import datetime

import numpy as np

import gerar_lista_semente as lista

CAMINHO = lista.RAIZ / "db" / "inova.sqlite"

# Dois bancos, o mesmo código: INOVA_BANCO=sqlite (padrão, db/inova.sqlite) ou INOVA_BANCO=supabase (PostgreSQL,
# precisa de DATABASE_URL no .env). Para testar sem tocar nos dados reais: INOVA_SCHEMA=teste (padrão: public).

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
CREATE TABLE IF NOT EXISTS resumos (            -- etapa 6: resumo em linguagem simples (LLM), 1 por patente
    pedido        TEXT PRIMARY KEY REFERENCES patentes(pedido) ON DELETE CASCADE,
    texto         TEXT NOT NULL,
    modelo        TEXT NOT NULL,                -- qual LLM escreveu (ex.: claude-haiku-5-5); "falso" = texto de teste
    versao_prompt TEXT NOT NULL,                -- muda quando o prompt muda: permite regerar só os antigos
    entrada_hash  TEXT NOT NULL,                -- hash do que o LLM leu (resumo + 1a reivindicação): detecta mudança
    revisado      INTEGER NOT NULL DEFAULT 0,   -- 1 = a InovaUFRJ conferiu este resumo
    data          TEXT NOT NULL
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


class Linha(tuple):
    """Linha de resultado do PostgreSQL que age como sqlite3.Row: r[0], r["coluna"], tuple(r), desempacotar."""

    def __new__(cls, nomes, valores):
        o = super().__new__(cls, valores)
        o._nomes = tuple(nomes)
        return o

    def __getitem__(self, k):
        return super().__getitem__(self._nomes.index(k) if isinstance(k, str) else k)

    def keys(self):
        return list(self._nomes)


def _fabrica_linha(cursor):
    nomes = [d.name for d in cursor.description] if cursor.description else []
    return lambda valores: Linha(nomes, valores)


def limpar_url(url: str) -> str:
    """Conserta erros comuns ao colar o DATABASE_URL: espaços, aspas, 'DATABASE_URL=' na frente e o 'postgresql:' que some."""
    import re
    u = url.strip().strip("\"'").strip()
    u = re.sub(r"^DATABASE_URL\s*=\s*", "", u, flags=re.I).strip().strip("\"'").strip()
    u = re.sub(r"^=+", "", u).strip()                  # '=' sobrando (DATABASE_URL==postgresql://...)
    if u.startswith("//"):
        u = "postgresql:" + u
    return u


def sem_senha(texto: str, url: str) -> str:
    """Troca a senha do endereço por *** em qualquer texto (mensagens de erro, logs)."""
    from urllib.parse import unquote, urlsplit
    try:
        senha = urlsplit(url).password or ""
    except ValueError:
        senha = ""
    for s in {senha, unquote(senha)}:
        if len(s) >= 3:
            texto = texto.replace(s, "***")
    import re
    return re.sub(r"(//[^:/@\s]+):[^@\s]+@", r"\1:***@", texto)      # rede de segurança: qualquer 'usuario:senha@'


class PgConexao:
    """Conexão PostgreSQL com a mesma interface que as etapas usam no SQLite:
    execute/executemany com '?', 'with con:' (confirma ao sair, desfaz se der erro), commit(), close().
    O esquema do Postgres NÃO é criado aqui: vem de sql/ (rodado pelo responsável pelo banco)."""
    eh_postgres = True

    def __init__(self, url: str, schema: str = "public"):
        import psycopg
        url = limpar_url(url)
        try:
            self._con = psycopg.connect(url, connect_timeout=30, row_factory=_fabrica_linha)
        except psycopg.Error as e:        # as mensagens do psycopg trazem o endereço COM a senha: nunca deixar vazar
            raise RuntimeError(sem_senha(str(e), url)) from None
        self.schema = schema
        self._con.execute(f'SET search_path = "{schema}", extensions, public')
        self._con.commit()

    @staticmethod
    def _traduzir(sql: str) -> str:
        return sql.replace("%", "%%").replace("?", "%s")

    def execute(self, sql, params=()):
        return self._con.execute(self._traduzir(sql), params)

    def executemany(self, sql, linhas):
        with self._con.cursor() as cur:
            cur.executemany(self._traduzir(sql), linhas)

    def executar_script(self, sql: str):
        """Roda um arquivo SQL inteiro (vários comandos) e confirma. Só PostgreSQL; usado para criar tabelas de sql/."""
        self._con.execute(sql)
        self._con.commit()

    def commit(self):
        self._con.commit()

    def rollback(self):
        self._con.rollback()

    def close(self):
        self._con.close()

    def __enter__(self):
        return self

    def __exit__(self, tipo, valor, tb):
        # Igual ao sqlite3: confirma se deu certo, desfaz se deu erro. NÃO fecha a conexão.
        (self.rollback if tipo else self.commit)()
        return False


def eh_postgres(con) -> bool:
    return getattr(con, "eh_postgres", False)


def banco_escolhido() -> str:
    return os.environ.get("INOVA_BANCO", "sqlite").strip().lower()


def conectar():
    if banco_escolhido() == "supabase":
        from dotenv import load_dotenv
        load_dotenv(lista.RAIZ / ".env")
        url = os.environ.get("DATABASE_URL")
        if not url:
            raise RuntimeError("INOVA_BANCO=supabase precisa de DATABASE_URL (no .env ou no ambiente).")
        return PgConexao(url, os.environ.get("INOVA_SCHEMA", "public"))
    CAMINHO.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(CAMINHO)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(ESQUEMA)
    return con


# ---------- vetores: a parte que realmente difere entre os dois bancos ----------
def _vetor_texto(v: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in v) + "]"


def gravar_vetores(con, modelo: str, linhas: list[tuple]) -> None:
    """linhas = [(chunk_id, dim, vetor float32 normalizado, texto_hash)]. Substitui o vetor do trecho se já existir."""
    if eh_postgres(con):
        con.executemany(
            "INSERT INTO embeddings (chunk_id, modelo, dim, vetor, texto_hash) VALUES (?, ?, ?, ?::vector, ?) "
            "ON CONFLICT (chunk_id, modelo) DO UPDATE SET dim = excluded.dim, vetor = excluded.vetor, texto_hash = excluded.texto_hash",
            [(cid, modelo, dim, _vetor_texto(v), h) for cid, dim, v, h in linhas])
    else:
        con.executemany(
            "INSERT OR REPLACE INTO embeddings (chunk_id, modelo, dim, vetor, texto_hash) VALUES (?,?,?,?,?)",
            [(cid, modelo, dim, v.tobytes(), h) for cid, dim, v, h in linhas])


def ler_vetores(con, modelo: str) -> tuple[np.ndarray, np.ndarray]:
    """(ids dos trechos, matriz float32), em ordem de chunk_id."""
    if eh_postgres(con):
        rows = con.execute("SELECT chunk_id, vetor::text AS v FROM embeddings WHERE modelo = ? ORDER BY chunk_id", (modelo,)).fetchall()
        ids = np.array([r["chunk_id"] for r in rows], dtype=np.int64)
        m = np.array([json.loads(r["v"]) for r in rows], dtype=np.float32) if rows else np.zeros((0, 1), np.float32)
        return ids, m
    rows = con.execute("SELECT chunk_id, vetor FROM embeddings WHERE modelo = ? ORDER BY chunk_id", (modelo,)).fetchall()
    ids = np.array([r["chunk_id"] for r in rows], dtype=np.int64)
    m = np.vstack([np.frombuffer(r["vetor"], dtype=np.float32) for r in rows]) if rows else np.zeros((0, 1), np.float32)
    return ids, m


def sincronizar_patentes(con) -> int:
    """Carrega a lista-semente na tabela patentes (parte mínima da etapa 1).
    Idempotente: atualiza o que mudou e NÃO apaga data_concessao/link (preenchidos depois)."""
    if eh_postgres(con):     # no banco, a tabela patentes JÁ é o registro: nada a carregar de CSV
        return con.execute("SELECT COUNT(*) FROM patentes").fetchone()[0]
    n = 0
    for l in lista.ler_lista():
        con.execute(
            """INSERT INTO patentes (pedido, titulo, data_deposito, titulares, ipc, pdf_path, em_lista_semente, sha256)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(pedido) DO UPDATE SET titulo=excluded.titulo, data_deposito=excluded.data_deposito,
                 titulares=excluded.titulares, ipc=excluded.ipc, pdf_path=excluded.pdf_path,
                 em_lista_semente=excluded.em_lista_semente, sha256=excluded.sha256""",
            (l["pedido"], l["titulo"], l["data_deposito"] or None, l["titulares"], l["ipc"],      # "" -> NULL (coluna date)
             str(lista.PASTA_LIDO / l["pdf"]), bool(int(l.get("em_lista_semente") or 1)), l.get("sha256") or None))
        n += 1
    con.commit()
    return n
