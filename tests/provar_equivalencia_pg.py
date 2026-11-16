"""Prova que o pipeline gravando no PostgreSQL (Supabase) dá o MESMO resultado que o SQLite.

Usa um esquema SEPARADO ("teste_pipeline") no mesmo banco, então NÃO toca nas tabelas reais (schema public).
Passos: (1) cria o esquema de teste, (2) roda as etapas 4, 5 e 7 apontando para ele, (3) compara com o SQLite.

Uso (da raiz do projeto, com DATABASE_URL no .env):
    python tests/provar_equivalencia_pg.py            # cria, roda o pipeline e compara
    python tests/provar_equivalencia_pg.py --comparar # só compara (se já rodou)
    python tests/provar_equivalencia_pg.py --apagar   # remove o esquema de teste
O que é comparado: contagens e conteúdo das tabelas, vetores (cosseno) e acertos da busca nos CSV de tests/.
A busca por PALAVRAS pode divergir de propósito: o PostgreSQL radicaliza ("sensores" = "sensor"), o SQLite não.
"""
import argparse
import csv
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
ESQUEMA = "teste_pipeline"

import numpy as np  # noqa: E402
import sqlite3  # noqa: E402
import db  # noqa: E402


def sql_do_esquema() -> str:
    """Os arquivos de sql/ trocando 'public.' pelo esquema de teste (não toca em 'from public' = papel público)."""
    partes = []
    for nome in ("supabase_schema.sql", "leitura_funcoes.sql", "migracao_pipeline.sql"):
        t = (RAIZ / "sql" / nome).read_text(encoding="utf-8")
        partes.append(t.replace("public.", f"{ESQUEMA}.").replace("'public'", f"'{ESQUEMA}'")
                       .replace("search_path = public, extensions", f"search_path = {ESQUEMA}, extensions"))
    return "\n".join(partes)


def conectar_admin():
    import psycopg
    from dotenv import load_dotenv
    load_dotenv(RAIZ / ".env")
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=30)


def criar():
    with conectar_admin() as c:
        c.execute(f"create schema if not exists {ESQUEMA}")
        c.execute(sql_do_esquema())
    print(f"esquema {ESQUEMA} pronto")


def apagar():
    with conectar_admin() as c:
        c.execute(f"drop schema if exists {ESQUEMA} cascade")
    print(f"esquema {ESQUEMA} removido")


def rodar_pipeline():
    env = {**os.environ, "INOVA_BANCO": "supabase", "INOVA_SCHEMA": ESQUEMA, "PYTHONIOENCODING": "utf-8"}
    for args in (["src/s04_secoes.py"], ["src/s05_chunks.py"], ["src/s07_indices.py", "--vetores"]):
        print("\n$ python", " ".join(args))
        r = subprocess.run([sys.executable, *args], cwd=RAIZ, env=env)
        if r.returncode not in (0, 2):          # 2 = etapa 4 com alguma falha registrada (esperado em alguns casos)
            raise SystemExit(f"falhou: {args} (código {r.returncode})")


def _tabela(con, sql):
    return sorted(tuple(r) for r in con.execute(sql).fetchall())


def comparar() -> bool:
    lite = sqlite3.connect(db.CAMINHO)
    lite.row_factory = sqlite3.Row
    os.environ["INOVA_BANCO"], os.environ["INOVA_SCHEMA"] = "supabase", ESQUEMA
    pg = db.conectar()
    ok = True

    def conferir(nome, a, b):
        nonlocal ok
        igual = a == b
        ok &= igual
        print(f"  {'OK  ' if igual else 'DIFF'} {nome}: sqlite {len(a)} | postgres {len(b)}")

    print("Conteúdo das tabelas:")
    conferir("patentes", _tabela(lite, "SELECT pedido, titulo, titulares, ipc, sha256 FROM patentes"),
             _tabela(pg, "SELECT pedido, titulo, titulares, ipc, sha256 FROM patentes"))
    conferir("secoes", _tabela(lite, "SELECT pedido, tipo, texto FROM secoes"), _tabela(pg, "SELECT pedido, tipo, texto FROM secoes"))
    conferir("reivindicacoes", [(p, n, t, bool(i)) for p, n, t, i in _tabela(lite, "SELECT pedido, numero, texto, independente FROM reivindicacoes")],
             [(p, n, t, bool(i)) for p, n, t, i in _tabela(pg, "SELECT pedido, numero, texto, independente FROM reivindicacoes")])
    cols = "pedido, ordem, secao, reivindicacao_numero, texto, cabecalho, n_palavras, parametros"
    conferir("chunks", _tabela(lite, f"SELECT {cols} FROM chunks"), _tabela(pg, f"SELECT {cols} FROM chunks"))

    print("Vetores (mesmo trecho, bancos diferentes):")
    q = ("SELECT c.pedido, c.ordem, e.chunk_id FROM embeddings e JOIN chunks c ON c.id = e.chunk_id WHERE e.modelo = 'bge-m3'")
    chave_l = {(r[0], r[1]): r[2] for r in lite.execute(q)}
    chave_p = {(r[0], r[1]): r[2] for r in pg.execute(q)}
    ids_l, m_l = db.ler_vetores(lite, "bge-m3")
    ids_p, m_p = db.ler_vetores(pg, "bge-m3")
    vl = {cid: m_l[i] for i, cid in enumerate(ids_l)}
    vp = {cid: m_p[i] for i, cid in enumerate(ids_p)}
    cos = [float(vl[chave_l[k]] @ vp[chave_p[k]]) for k in chave_l if k in chave_p]
    mesmo = set(chave_l) == set(chave_p)
    ok &= mesmo and bool(cos) and min(cos) >= 0.999
    print(f"  {'OK  ' if mesmo and cos and min(cos) >= 0.999 else 'DIFF'} {len(cos)} vetores comparados | "
          f"cosseno mínimo {min(cos, default=0):.5f} | mesmo conjunto de trechos: {mesmo}")

    print("Busca (acertos em 1º lugar):")
    import buscar
    for arq in ("perguntas_rascunho.csv", "perguntas_parafrase.csv"):
        casos = list(csv.DictReader((RAIZ / "tests" / arq).open(encoding="utf-8")))
        for modo in ("palavras", "vetor", "hibrida"):
            acertos = []
            for con in (lite, pg):
                acertos.append(sum(1 for c in casos
                                   if (r := buscar.buscar(con, c["pergunta"], modo, 1)) and r[0]["pedido"] == c["pedido_esperado"]))
            print(f"  {arq:<26} {modo:<9} sqlite {acertos[0]}/{len(casos)} | postgres {acertos[1]}/{len(casos)}")
            if modo == "vetor":
                ok &= acertos[0] == acertos[1]
    print("\nRESULTADO:", "EQUIVALENTE" if ok else "HÁ DIFERENÇAS (veja DIFF acima)")
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--comparar", action="store_true")
    ap.add_argument("--apagar", action="store_true")
    a = ap.parse_args()
    if a.apagar:
        apagar()
        return 0
    if not a.comparar:
        criar()
        rodar_pipeline()
    return 0 if comparar() else 1


if __name__ == "__main__":
    sys.exit(main())
