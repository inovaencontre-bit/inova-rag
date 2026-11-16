"""Etapa 7 - Índices para a busca.

Parte 1: índice de PALAVRAS com FTS5 (BM25) sobre a tabela chunks.
  - chunks_fts(texto, cabecalho): índice "de conteúdo externo" que aponta para chunks.id
  - tokenizador unicode61 com remove_diacritics: "cancer" acha "câncer", "invencao" acha "invenção"
  - sem radicalização (stemming): "sensores" NÃO acha "sensor" (ver CLAUDE.md)
Parte 2: VETORES (embeddings) na tabela embeddings, por modelo (hoje: bge-m3 local). Ver src/embeddings.py.

Idempotente: o índice de palavras é reconstruído inteiro (rápido); vetores só são gerados para trechos
novos ou que mudaram. Rode de novo sempre que a etapa 5 rodar.
Uso:  python src/s07_indices.py              (só palavras)
      python src/s07_indices.py --vetores    (palavras + vetores com o modelo padrão)
"""
import argparse
import sys
import time

import db

ESQUEMA_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    texto, cabecalho,
    content = 'chunks', content_rowid = 'id',
    tokenize = 'unicode61 remove_diacritics 2'
);
"""


def reconstruir_fts(con) -> int:
    if db.eh_postgres(con):      # no PostgreSQL o índice é a coluna chunks.fts, gerada sozinha: nada a reconstruir
        return con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    con.executescript(ESQUEMA_FTS)
    with con:
        con.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('rebuild')")
    return con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]


def indice_em_dia(con) -> bool:
    """O índice de palavras cobre exatamente os trechos atuais? (falso se a etapa 5 rodou depois da 7)."""
    if db.eh_postgres(con):
        return True
    try:
        ids_fts ={r[0] for r in con.execute("SELECT rowid FROM chunks_fts")}
    except Exception:
        return False
    return ids_fts == {r[0] for r in con.execute("SELECT id FROM chunks")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--vetores", nargs="?", const="bge-m3", metavar="MODELO",
                    help="também gera os vetores (modelo padrão: bge-m3)")
    ap.add_argument("--forcar", action="store_true", help="apaga e regera todos os vetores do modelo")
    args = ap.parse_args(argv)

    con = db.conectar()
    n = reconstruir_fts(con)
    if n == 0:
        print("Nenhum trecho em chunks (rode a etapa 5 antes).")
        return 1
    print(f"Índice de palavras (FTS5) reconstruído: {n} trechos | em dia com chunks: {indice_em_dia(con)}")

    if args.vetores:
        import embeddings
        if args.vetores not in embeddings.MODELOS:
            print(f"Modelo desconhecido: {args.vetores}. Opções: {', '.join(embeddings.MODELOS)}")
            return 1
        if args.forcar:
            with con:
                con.execute("DELETE FROM embeddings WHERE modelo = ?", (args.vetores,))
        inicio = time.perf_counter()
        gerados, ja = embeddings.gerar(con, args.vetores, lote=16)
        print(f"Vetores ({args.vetores}): {gerados} gerado(s), {ja} já existia(m), em {time.perf_counter() - inicio:.0f}s | "
              f"em dia com chunks: {embeddings.em_dia(con, args.vetores)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
