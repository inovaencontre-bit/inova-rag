"""Busca de linha de comando (fase 1: descoberta).

Recebe uma pergunta em português, procura nos trechos (chunks) e devolve as PATENTES mais relevantes,
cada uma com o(s) trecho(s) que justificam o resultado. Três modos:

  palavras : FTS5 + BM25. Acha as palavras da pergunta (sem acento); não entende sinônimos.
  vetor    : semelhança de significado (embeddings). Entende "trem que flutua" ~ "levitação magnética".
  hibrida  : junta as duas listas por RRF (soma de 1/(60 + posição) de cada trecho em cada lista).

Lembrete do CLAUDE.md: top-k NÃO garante lista completa; perguntas de auditoria ("quantas...", "todas...") são fase 2.

Uso:  python src/buscar.py "tratamento de câncer de mama" [--modo hibrida|palavras|vetor] [--patentes 5]
"""
import argparse
import re
import sys

import db
import s07_indices

# Palavras muito comuns que só atrapalham a busca por palavras.
STOPWORDS = set("""
a à ao aos as às o os um uma uns umas de da das do dos dum duma em na nas no nos num numa por pela pelas pelo pelos
para pra com sem sob sobre contra entre e ou mas que se é são ser foi como mais menos muito muita muitos muitas já também
eu tu ele ela nós vós eles elas me te lhe nos vos lhes meu minha seu sua seus suas este esta isto esse essa isso
aquele aquela aquilo qual quais quem onde quando porque porquê há ter tem têm tinha existe existem algum alguma
alguns algumas patente patentes invenção invencao ufrj quero queria gostaria procuro procurando sobre coisa coisas
""".split())

PESO_TEXTO, PESO_CABECALHO = 1.0, 2.0   # título/seção do cabeçalho pesam mais na busca por palavras
RRF_K = 60                              # constante usual do Reciprocal Rank Fusion
MODOS = ("hibrida", "palavras", "vetor")


def termos(consulta: str) -> list[str]:
    ts = [t.lower() for t in re.findall(r"\w+", consulta)]
    return [t for t in ts if t not in STOPWORDS and len(t) > 1]


def montar_match(ts: list[str]) -> str:
    """'câncer mama' -> '"câncer" OR "mama"' (aspas evitam que palavras virem operadores do FTS5)."""
    return " OR ".join(f'"{t}"' for t in dict.fromkeys(ts))


def rank_palavras(con, consulta: str, k: int) -> list[tuple[int, float, str]]:
    """[(chunk_id, nota, trecho com os termos marcados)], melhor primeiro."""
    ts = termos(consulta)
    if not ts:
        return []
    if db.eh_postgres(con):       # índice de palavras do PostgreSQL (sql/leitura_funcoes.sql); radicaliza e ignora acentos
        rows = con.execute("SELECT chunk_id, nota FROM buscar_palavras(?, ?)", (list(dict.fromkeys(ts)), k)).fetchall()
        return [(r["chunk_id"], r["nota"], "") for r in rows]     # sem trecho marcado: buscar() usa o início do texto
    rows = con.execute(
        f"""SELECT rowid AS id, -bm25(chunks_fts, {PESO_TEXTO}, {PESO_CABECALHO}) AS nota,
                   snippet(chunks_fts, 0, '[', ']', ' … ', 24) AS trecho
            FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY nota DESC LIMIT ?""", (montar_match(ts), k)).fetchall()
    return [(r["id"], r["nota"], " ".join(r["trecho"].split())) for r in rows]


def rank_vetor(con, consulta: str, k: int, modelo: str | None = None) -> list[tuple[int, float]]:
    import embeddings   # import tardio: carregar o modelo é lento e a busca por palavras não precisa dele
    return embeddings.mais_parecidos(con, consulta, modelo or embeddings.MODELO_PADRAO, k)


def buscar(con, consulta: str, modo: str = "hibrida", n_patentes: int = 5, trechos_por_patente: int = 2,
           k_trechos: int = 60, modelo: str | None = None, completo: bool = False,
           rerank: bool = False, n_candidatos: int = 30) -> list[dict]:
    """Patentes mais relevantes: [{pedido, titulo, score, trechos: [{secao, texto}]}]. Score maior = melhor.

    completo=True (usado pela API/LLM): cada trecho traz o texto INTEIRO em 'texto', a frase achada em 'destaque'
    (trecho com os termos marcados, ou o início do texto) e o 'chunk_id'. Sem isso, 'texto' é só uma prévia."""
    if modo not in MODOS:
        raise ValueError(f"modo deve ser um de {MODOS}")
    pal = rank_palavras(con, consulta, k_trechos) if modo in ("palavras", "hibrida") else []
    vet = rank_vetor(con, consulta, k_trechos, modelo) if modo in ("vetor", "hibrida") else []
    marcado = {cid: tr for cid, _, tr in pal}

    if modo == "palavras":
        notas = {cid: nota for cid, nota, _ in pal}
    elif modo == "vetor":
        notas = dict(vet)
    else:  # híbrida: quem aparece bem colocado nas duas listas sobe
        notas = {}
        for lista in ([cid for cid, _, _ in pal], [cid for cid, _ in vet]):
            for pos, cid in enumerate(lista, 1):
                notas[cid] = notas.get(cid, 0.0) + 1.0 / (RRF_K + pos)
    if not notas:
        return []

    ids = sorted(notas, key=notas.get, reverse=True)
    if rerank:
        ids = ids[:n_candidatos]          # o reranker é lento: só os melhores da busca passam por ele
    marcas = ",".join("?" * len(ids))
    info = {r["id"]: r for r in con.execute(
        f"""SELECT c.id, c.pedido, c.cabecalho, c.texto, p.titulo FROM chunks c JOIN patentes p ON p.pedido = c.pedido
            WHERE c.id IN ({marcas})""", ids)}
    if rerank:
        import reranker                   # import tardio: carregar o modelo é lento e só vale quando o rerank está ligado
        ids = [c for c in ids if c in info]
        notas = dict(zip(ids, reranker.notas(consulta, [(info[c]["cabecalho"], info[c]["texto"]) for c in ids])))
        ids = sorted(ids, key=notas.get, reverse=True)    # a nota passa a ser a do reranker (outra escala que a da busca)
    por_patente: dict[str, dict] = {}
    for cid in ids:                                   # já em ordem: o 1º trecho de cada patente é o melhor dela
        r = info.get(cid)
        if r is None:
            continue
        p = por_patente.setdefault(r["pedido"], {"pedido": r["pedido"], "titulo": r["titulo"], "score": notas[cid], "trechos": []})
        if len(p["trechos"]) < trechos_por_patente:
            previa = marcado.get(cid) or " ".join(r["texto"].split())[:260]
            if completo:
                p["trechos"].append({"chunk_id": cid, "secao": r["cabecalho"].split(" | ")[-1],
                                     "texto": " ".join(r["texto"].split()), "destaque": previa})
            else:
                p["trechos"].append({"secao": r["cabecalho"].split(" | ")[-1], "texto": previa})
    return sorted(por_patente.values(), key=lambda p: p["score"], reverse=True)[:n_patentes]


def buscar_palavras(con, consulta: str, n_patentes: int = 5, trechos_por_patente: int = 2, k_trechos: int = 60) -> list[dict]:
    return buscar(con, consulta, "palavras", n_patentes, trechos_por_patente, k_trechos)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Busca patentes por uma pergunta em português.")
    ap.add_argument("consulta", nargs="+")
    ap.add_argument("--modo", choices=MODOS, default="hibrida")
    ap.add_argument("--patentes", type=int, default=5)
    args = ap.parse_args(argv)
    consulta = " ".join(args.consulta)

    con = db.conectar()
    if not s07_indices.indice_em_dia(con):
        print("(índice de palavras desatualizado ou inexistente: reconstruindo...)")
        s07_indices.reconstruir_fts(con)
    modo = args.modo
    if modo != "palavras":
        import embeddings
        if not embeddings.em_dia(con):
            print("(faltam vetores: rode `python src/s07_indices.py --vetores`; usando só a busca por palavras)")
            modo = "palavras"
    res = buscar(con, consulta, modo, args.patentes)
    print(f'Pergunta: "{consulta}"  [modo: {modo}]\n')
    if not res:
        print("Nenhuma patente encontrada.")
        return 0
    for i, p in enumerate(res, 1):
        print(f"{i}. {p['titulo']}  ({p['pedido']}, nota {p['score']:.3f})")
        for t in p["trechos"]:
            print(f"     · {t['secao']}: {t['texto'][:230]}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
