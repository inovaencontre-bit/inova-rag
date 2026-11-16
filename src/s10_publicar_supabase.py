"""Etapa 10 - Publicar no Supabase: copia o banco local (SQLite) para o PostgreSQL do Supabase.

O Supabase é um ESPELHO do db/inova.sqlite, para o grupo ler os mesmos dados. A cópia substitui
tudo numa única transação: quem está lendo vê o estado antigo OU o novo, nunca um meio-termo, e se
algo falhar (ou as contagens não baterem) nada é alterado. Rodar de novo não duplica.

A conexão vem do arquivo .env (DATABASE_URL), que fica FORA do git e NUNCA é impresso.
O modelo está em env.exemplo; o esquema (tabelas, vetores, regras de segurança) em sql/supabase_schema.sql.

Uso (nesta ordem, na primeira vez):
  python src/s10_publicar_supabase.py --dry-run         só mostra o que seria copiado (não conecta)
  python src/s10_publicar_supabase.py --testar          conecta e confere o servidor (não grava)
  python src/s10_publicar_supabase.py --criar-esquema   cria as tabelas (não apaga dados)
  python src/s10_publicar_supabase.py                   copia os dados e roda as verificações
"""
import argparse
import os
import sys
import time

import numpy as np
from dotenv import load_dotenv

import db
import gerar_lista_semente as lista

RAIZ = lista.RAIZ
ESQUEMA = RAIZ / "sql" / "supabase_schema.sql"
DIM = 1024                      # a coluna vetor do esquema tem tamanho fixo (BGE-M3)
ORDEM = ["patentes", "secoes", "reivindicacoes", "chunks", "embeddings", "falhas"]   # respeita as chaves estrangeiras

SQL_INSERIR = {
    "patentes": "INSERT INTO public.patentes (pedido, titulo, data_deposito, data_concessao, titulares, ipc, link, em_lista_semente, sha256) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
    "secoes": "INSERT INTO public.secoes (id, pedido, tipo, texto, conversor) VALUES (%s,%s,%s,%s,%s)",
    "reivindicacoes": "INSERT INTO public.reivindicacoes (id, pedido, numero, texto, independente, conversor) VALUES (%s,%s,%s,%s,%s,%s)",
    "chunks": "INSERT INTO public.chunks (id, pedido, secao, reivindicacao_numero, ordem, texto, cabecalho, n_palavras, parametros) "
              "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
    "embeddings": "INSERT INTO public.embeddings (chunk_id, modelo, dim, vetor, texto_hash) VALUES (%s,%s,%s,%s::extensions.vector,%s)",
    "falhas": "INSERT INTO public.falhas (id, pedido, etapa, erro, data) VALUES (%s,%s,%s,%s,%s)",
}


# ---------------------------------------------------------------- lado local (SQLite)
def _vazio_para_none(v):
    return v if v not in ("", None) else None


def carregar_local(con) -> tuple[dict, list[str]]:
    """Lê as tabelas do SQLite já no formato que o PostgreSQL espera. Devolve (dados, avisos)."""
    avisos = []
    q = lambda sql: [tuple(r) for r in con.execute(sql)]
    dados = {
        "patentes": [(p, t, _vazio_para_none(d), _vazio_para_none(c), ti, i, _vazio_para_none(lk), bool(e), _vazio_para_none(h))
                     for p, t, d, c, ti, i, lk, e, h in q(
                         "SELECT pedido, titulo, data_deposito, data_concessao, titulares, ipc, link, em_lista_semente, sha256 "
                         "FROM patentes ORDER BY pedido")],
        "secoes": q("SELECT id, pedido, tipo, texto, conversor FROM secoes ORDER BY id"),
        "reivindicacoes": [(i, p, n, t, bool(ind), c) for i, p, n, t, ind, c in q(
            "SELECT id, pedido, numero, texto, independente, conversor FROM reivindicacoes ORDER BY id")],
        "chunks": q("SELECT id, pedido, secao, reivindicacao_numero, ordem, texto, cabecalho, n_palavras, parametros FROM chunks ORDER BY id"),
        "falhas": q("SELECT id, pedido, etapa, erro, data FROM falhas ORDER BY id"),
    }
    emb = []
    for cid, modelo, dim, blob, h in q("SELECT chunk_id, modelo, dim, vetor, texto_hash FROM embeddings ORDER BY chunk_id, modelo"):
        if dim != DIM:
            avisos.append(f"vetor do trecho {cid} ({modelo}) tem {dim} dimensões, a tabela aceita {DIM}: ignorado")
            continue
        v = np.frombuffer(blob, dtype=np.float32)
        emb.append((cid, modelo, int(dim), "[" + ",".join(f"{x:.7g}" for x in v) + "]", h))
    dados["embeddings"] = emb
    return dados, avisos


# ---------------------------------------------------------------- lado remoto (PostgreSQL)
def conectar_pg():
    load_dotenv(RAIZ / ".env")
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url or "SUA_SENHA" in url or "SEU_PROJETO" in url:
        sys.exit("DATABASE_URL não está preenchido. Copie env.exemplo para .env (na raiz do projeto) e siga as instruções dele.")
    try:
        import psycopg
    except ImportError:
        sys.exit('Falta o driver do PostgreSQL. Instale com:  python -m pip install "psycopg[binary]"')
    try:
        return psycopg.connect(url, connect_timeout=20)
    except psycopg.OperationalError as e:
        msg = " ".join(str(e).split())[:300]
        sys.exit(f"Não consegui conectar ao Supabase: {msg}\n"
                 "  • Senha errada? Em Project Settings > Database você pode redefinir a senha do banco.\n"
                 "  • Senha com @ : / # ? precisa ser codificada na URL (ex.: @ vira %40).\n"
                 "  • Erro de rede/IPv6? Use a string do 'Session pooler' (aba Direct), que funciona em IPv4.")


def testar(pg) -> bool:
    cur = pg.cursor()
    print("Servidor:", cur.execute("select version()").fetchone()[0][:70])
    ext = {n: (v, d) for n, v, d in cur.execute(
        "select name, installed_version, default_version from pg_available_extensions where name in ('vector','unaccent')")}
    for n in ("vector", "unaccent"):
        v, d = ext.get(n, (None, None))
        print(f"  extensão {n:<9}", "disponível" if d else "INDISPONÍVEL", "| instalada:", v or "não (o esquema instala)")
    tabelas = [r[0] for r in cur.execute("select tablename from pg_tables where schemaname = 'public' order by 1")]
    print("Tabelas já existentes em public:", tabelas or "nenhuma")
    return all(ext.get(n, (None, None))[1] for n in ("vector", "unaccent"))


def criar_esquema(pg) -> None:
    pg.execute(ESQUEMA.read_text(encoding="utf-8"))
    pg.commit()
    print("Esquema aplicado (tabelas, extensões, índices e regras de segurança).")


def publicar(pg, dados: dict) -> None:
    cur = pg.cursor()
    with pg.transaction():
        cur.execute("TRUNCATE public.falhas, public.embeddings, public.chunks, public.reivindicacoes, public.secoes, public.patentes")
        for tabela in ORDEM:
            if dados[tabela]:
                cur.executemany(SQL_INSERIR[tabela], dados[tabela])
            remoto = cur.execute(f"SELECT count(*) FROM public.{tabela}").fetchone()[0]
            ok = remoto == len(dados[tabela])
            print(f"  {tabela:<15} local {len(dados[tabela]):>5} -> supabase {remoto:>5}  {'ok' if ok else 'DIVERGE'}")
            if not ok:
                raise RuntimeError(f"contagem de {tabela} não bate; nada foi gravado (transação desfeita)")


def verificar(pg, dados: dict) -> bool:
    """Confere no PRÓPRIO Supabase (em conexão nova) que os dados foram gravados e que o esquema cumpre o que promete:
    contagens, busca em português, sem acento, vetores, RLS ligado e papel de leitura que só lê."""
    cur = pg.cursor()
    ok = True

    gravado = {t: cur.execute(f"SELECT count(*) FROM public.{t}").fetchone()[0] for t in ORDEM}
    iguais = all(gravado[t] == len(dados[t]) for t in ORDEM) and gravado["chunks"] > 0
    print("  gravado:       ", " | ".join(f"{t} {gravado[t]}" for t in ORDEM), "-> ok" if iguais else "-> ATENÇÃO: não bate com o banco local")
    if not iguais:
        return False

    def contar(consulta):
        return cur.execute("SELECT count(*) FROM public.chunks WHERE fts @@ plainto_tsquery('portuguese', public.sem_acento(%s))",
                           (consulta,)).fetchone()[0]

    a, b = contar("sensor"), contar("sensores")
    print(f"  radicalização: 'sensor' acha {a} trechos, 'sensores' acha {b}", "-> ok" if a == b and a > 0 else "-> ATENÇÃO")
    ok &= a == b and a > 0
    a, b = contar("cancer"), contar("câncer")
    print(f"  acentos:       'cancer' acha {a} trechos, 'câncer' acha {b}", "-> ok" if a == b and a > 0 else "-> ATENÇÃO")
    ok &= a == b and a > 0

    r = cur.execute("""select e.chunk_id, e.vetor <=> (select vetor from public.embeddings order by chunk_id limit 1) as dist
                       from public.embeddings e order by dist limit 2""").fetchall()
    if r:
        auto = r[0][1] < 1e-4
        print(f"  vetores:       distância do 1º trecho a ele mesmo = {r[0][1]:.6f}; ao vizinho mais próximo = {r[1][1]:.3f}" if len(r) > 1
              else f"  vetores:       distância a si mesmo = {r[0][1]:.6f}", "-> ok" if auto else "-> ATENÇÃO")
        ok &= auto
    sem_rls = [t for (t,) in cur.execute(
        "select relname from pg_class where relnamespace = 'public'::regnamespace and relkind = 'r' "
        "and relname in ('patentes','secoes','reivindicacoes','chunks','embeddings','falhas') and not relrowsecurity")]
    print("  segurança RLS: ", "ligada nas 6 tabelas -> ok" if not sem_rls else f"DESLIGADA em {sem_rls} -> ATENÇÃO")
    ok &= not sem_rls

    # O que um colega (papel "anon", o da chave pública) consegue fazer. Tudo em transação desfeita no fim.
    import psycopg
    pg.rollback()
    cur = pg.cursor()
    cur.execute("set local role anon")
    le = {t: cur.execute(f"SELECT count(*) FROM public.{t}").fetchone()[0] for t in ("patentes", "chunks", "embeddings")}
    le_ok = all(le[t] == len(dados[t]) for t in le)
    print(f"  leitor (anon): lê {le['patentes']} patentes, {le['chunks']} trechos, {le['embeddings']} vetores", "-> ok" if le_ok else "-> ATENÇÃO: não enxerga tudo")
    bloqueios = []
    for nome, sql, so_erro in [("inserir", "insert into public.patentes (pedido, titulo) values ('TESTE', 'x')", False),
                               ("alterar", "update public.patentes set titulo = 'x'", False),
                               ("apagar", "delete from public.chunks", False),
                               ("esvaziar", "truncate public.falhas", True)]:
        cur.execute("savepoint s")
        try:
            cur.execute(sql)
            bloqueado = (not so_erro) and cur.rowcount == 0      # RLS filtra: 0 linhas afetadas
        except psycopg.Error:
            bloqueado = True                                      # negado com erro
        cur.execute("rollback to savepoint s")
        bloqueios.append((nome, bloqueado))
    print("  leitor (anon): " + ", ".join(f"{n} {'bloqueado' if b else 'PERMITIDO'}" for n, b in bloqueios),
          "-> ok" if all(b for _, b in bloqueios) else "-> ATENÇÃO: o leitor consegue escrever")
    pg.rollback()
    ok &= le_ok and all(b for _, b in bloqueios)
    return bool(ok)


# ---------------------------------------------------------------- execução
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", help="mostra o que seria copiado; não conecta")
    g.add_argument("--testar", action="store_true", help="conecta e confere o servidor; não grava")
    g.add_argument("--criar-esquema", action="store_true", help="cria as tabelas; não apaga dados")
    args = ap.parse_args(argv)

    con = db.conectar()
    dados, avisos = carregar_local(con)
    print("Banco local:", " | ".join(f"{t} {len(dados[t])}" for t in ORDEM))
    for a in avisos:
        print("  aviso:", a)

    if args.dry_run:
        print(".env existe:", (RAIZ / ".env").exists(), "| esquema:", ESQUEMA.exists())
        if dados["embeddings"]:
            amostra = dados["embeddings"][0]
            print(f"exemplo de vetor enviado (trecho {amostra[0]}, {amostra[1]}): {amostra[3][:60]}…  ({len(amostra[3]) // 1024} KB de texto por vetor)")
        total_kb = sum(len(v[3]) for v in dados["embeddings"]) / 1024
        print(f"Nada foi enviado. Volume aproximado a transferir: {total_kb / 1024:.1f} MB.")
        return 0

    pg = conectar_pg()
    try:
        if args.testar:
            return 0 if testar(pg) else 1
        if args.criar_esquema:
            criar_esquema(pg)
            return 0
        if not pg.execute("select to_regclass('public.chunks') is not null").fetchone()[0]:
            sys.exit("As tabelas ainda não existem no Supabase. Rode antes:  python src/s10_publicar_supabase.py --criar-esquema")
        # A consulta acima abriu uma transação implícita. Sem este commit, o bloco "with pg.transaction()"
        # de publicar() viraria só um ponto de salvamento dentro dela e TUDO seria desfeito ao fechar a conexão.
        pg.commit()
        inicio = time.perf_counter()
        print("Copiando (tudo numa transação):")
        publicar(pg, dados)
        pg.commit()
        pg.close()
        print(f"Copiado em {time.perf_counter() - inicio:.1f}s. Verificando numa conexão NOVA (prova de que foi gravado):")
        pg = conectar_pg()           # conexão nova: só enxerga o que foi de fato gravado (commit feito)
        ok = verificar(pg, dados)
        print("Pronto." if ok else "ATENÇÃO: alguma verificação falhou (veja acima).")
        return 0 if ok else 2
    finally:
        pg.close()


if __name__ == "__main__":
    sys.exit(main())
