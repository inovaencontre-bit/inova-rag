"""Etapa 5 - Chunks (trechos para a busca).

Lê as seções do banco (etapa 4) e grava a tabela chunks:
  - resumo         -> 1 trecho
  - reivindicações -> 1 trecho por reivindicação (mesmo as longas: a reivindicação é a unidade jurídica)
  - descritivo     -> trechos de ~N palavras (padrão 300), respeitando parágrafos, com pequena
                      sobreposição (padrão 50 palavras, em frases inteiras) entre um trecho e o seguinte.
Cada trecho tem um cabeçalho: número do pedido + título + seção (e subtítulo / nº da reivindicação).
O texto é guardado SEM o cabeçalho; a etapa 7 junta os dois na hora de indexar.

Tamanho e sobreposição são HIPÓTESES a testar no conjunto de avaliação (etapa 9), não valores finais.
Idempotente: refazer uma patente substitui os trechos dela.
Uso:  python src/s05_chunks.py [--pedido BR...] [--palavras 300] [--sobreposicao 50]
"""
import argparse
import re
import sys

import db

PALAVRAS_PADRAO = 300
SOBREPOSICAO_PADRAO = 50
MINIMO = 80   # trecho final menor que isso é juntado ao anterior; título só "fecha" um trecho com pelo menos isso

RE_FRASE = re.compile(r"(?<=[.;:!?])\s+(?=[\[\(\"“A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9])")


def n_palavras(t: str) -> int:
    return len(t.split())


def formatar_pedido(p: str) -> str:
    """BR1020200130811 -> BR 10 2020 013081-1 (formato do INPI)."""
    return f"{p[:2]} {p[2:4]} {p[4:8]} {p[8:14]}-{p[14:]}" if len(p) == 15 else p


def _so_letras(t: str) -> str:
    return re.sub(r"[^a-zà-ÿ]", "", t.lower())


def _quebrar(paragrafo: str, limite: int) -> list[str]:
    """Parte um parágrafo maior que o limite: tabela por linha, texto por frase; frase gigante, por palavras."""
    unidades = paragrafo.split("\n") if paragrafo.lstrip().startswith("|") else RE_FRASE.split(paragrafo)
    pedacos, atual = [], []
    for u in unidades:
        if n_palavras(u) > limite:                      # frase sem pontuação por centenas de palavras
            if atual:
                pedacos.append(" ".join(atual)); atual = []
            ws = u.split()
            pedacos += [" ".join(ws[i:i + limite]) for i in range(0, len(ws), limite)]
            continue
        if atual and n_palavras(" ".join(atual + [u])) > limite:
            pedacos.append(" ".join(atual)); atual = []
        atual.append(u)
    if atual:
        pedacos.append("\n".join(atual) if paragrafo.lstrip().startswith("|") else " ".join(atual))
    return pedacos


def _cauda(texto: str, sobreposicao: int) -> str:
    """Últimas frases inteiras do texto que somem até `sobreposicao` palavras (vazio se a última frase já passa)."""
    frases, cauda = RE_FRASE.split(texto), []
    for f in reversed(frases):
        if n_palavras(" ".join([f] + cauda)) > sobreposicao:
            break
        cauda.insert(0, f)
    return " ".join(cauda)


def _encher(pedaco: str, espaco: int) -> tuple[str, str]:
    """Tira do início do pedaço as frases que cabem em `espaco` palavras; devolve (o_que_cabe, o_resto)."""
    frases, cabem = RE_FRASE.split(pedaco), []
    while frases and n_palavras(" ".join(cabem + [frases[0]])) <= espaco:
        cabem.append(frases.pop(0))
    return " ".join(cabem), " ".join(frases)


def dividir_descritivo(texto: str, titulo: str, limite: int, sobreposicao: int) -> list[tuple[str, str]]:
    """Devolve [(subtitulo, texto_do_trecho)]. Trechos ficam entre MINIMO e `limite` palavras (contando a sobreposição)."""
    paragrafos = [p.strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]
    trechos, atual, sub_atual, sub_trecho = [], [], "", ""
    n_sob = 0   # quantas palavras do trecho atual são sobreposição (repetidas do anterior)

    def fechar():
        nonlocal atual, n_sob
        corpo = "\n\n".join(atual).strip()
        if corpo:
            trechos.append((sub_trecho, corpo))
        atual, n_sob = [], 0

    def fechar_com_sobreposicao():
        nonlocal atual, n_sob, sub_trecho
        anterior = "\n\n".join(atual)
        fechar()
        cauda = _cauda(anterior, sobreposicao)                  # últimas frases inteiras do trecho anterior
        atual, n_sob, sub_trecho = ([cauda] if cauda else []), n_palavras(cauda), sub_atual

    # Pedaços de no máximo (limite - sobreposição) palavras: assim a sobreposição sempre cabe no trecho seguinte.
    maximo_pedaco = max(limite - sobreposicao, MINIMO)
    for p in paragrafos:
        if p.startswith("#"):                                   # subtítulo de seção
            nome = re.sub(r"^#+\s*", "", p).strip().strip('"“”')
            if _so_letras(nome) and _so_letras(titulo).startswith(_so_letras(nome)[:30]):
                continue                                        # é só o título da patente repetido
            if n_palavras("\n\n".join(atual)) - n_sob >= MINIMO:
                fechar()                                        # assunto novo: começa trecho novo, sem sobreposição
            sub_atual = nome
            if not atual:
                sub_trecho = nome
            atual.append(nome)                                  # o subtítulo fica também no texto
            continue
        fila = _quebrar(p, maximo_pedaco) if n_palavras(p) > maximo_pedaco else [p]
        while fila:
            pedaco = fila.pop(0)
            if not atual:
                sub_trecho = sub_atual
            total = n_palavras("\n\n".join(atual))
            if total + n_palavras(pedaco) <= limite:
                atual.append(pedaco)
                continue
            if total - n_sob < MINIMO:                          # trecho ainda pequeno: completa com frases do pedaço
                parte, resto = _encher(pedaco, limite - total)
                if parte:
                    atual.append(parte)
                    pedaco = resto
            fechar_com_sobreposicao()
            if pedaco:
                fila.insert(0, pedaco)
    fechar()
    if len(trechos) > 1 and n_palavras(trechos[-1][1]) < MINIMO:   # sobra pequena: junta ao anterior
        sub, corpo = trechos.pop()
        trechos[-1] = (trechos[-1][0], trechos[-1][1] + "\n\n" + corpo)
    return trechos


def gerar(con, pedido: str, limite: int, sobreposicao: int) -> list[dict]:
    pat = con.execute("SELECT titulo FROM patentes WHERE pedido = ?", (pedido,)).fetchone()
    titulo = (pat["titulo"] if pat else "") or ""
    base = f"{formatar_pedido(pedido)} | {titulo}"
    secoes = {r["tipo"]: r["texto"] for r in con.execute("SELECT tipo, texto FROM secoes WHERE pedido = ?", (pedido,))}
    trechos = []

    if secoes.get("resumo"):
        trechos.append(dict(secao="resumo", num=None, cab=f"{base} | Resumo", texto=secoes["resumo"]))

    for r in con.execute("SELECT numero, texto, independente FROM reivindicacoes WHERE pedido = ? ORDER BY numero", (pedido,)):
        tipo = "independente" if r["independente"] else "dependente"
        trechos.append(dict(secao="reivindicacoes", num=r["numero"],
                            cab=f"{base} | Reivindicação {r['numero']} ({tipo})", texto=f"{r['numero']}. {r['texto']}"))

    partes = dividir_descritivo(secoes.get("descritivo", ""), titulo, limite, sobreposicao)
    for i, (sub, corpo) in enumerate(partes, 1):
        rotulo = f"Descritivo — {sub}" if sub else "Descritivo"
        trechos.append(dict(secao="descritivo", num=None, cab=f"{base} | {rotulo} (parte {i}/{len(partes)})", texto=corpo))
    return trechos


def gravar(con, pedido: str, trechos: list[dict], parametros: str) -> bool:
    """Grava os trechos da patente. Devolve False (e não toca no banco) se já estão idênticos:
    regravar mudaria os ids e invalidaria os vetores da etapa 7 sem necessidade."""
    novos = [(t["secao"], t["num"], i, t["texto"], t["cab"], parametros) for i, t in enumerate(trechos)]
    atuais = [tuple(r) for r in con.execute(
        "SELECT secao, reivindicacao_numero, ordem, texto, cabecalho, parametros FROM chunks WHERE pedido = ? ORDER BY ordem",
        (pedido,))]
    if novos == atuais:
        return False
    with con:
        con.execute("DELETE FROM chunks WHERE pedido = ?", (pedido,))
        con.executemany(
            "INSERT INTO chunks (pedido, secao, reivindicacao_numero, ordem, texto, cabecalho, n_palavras, parametros) "
            "VALUES (?,?,?,?,?,?,?,?)",
            [(pedido, t["secao"], t["num"], i, t["texto"], t["cab"], n_palavras(t["texto"]), parametros)
             for i, t in enumerate(trechos)])
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pedido", help="processa só este pedido")
    ap.add_argument("--palavras", type=int, default=PALAVRAS_PADRAO, help="palavras por trecho do descritivo (%(default)s)")
    ap.add_argument("--sobreposicao", type=int, default=SOBREPOSICAO_PADRAO, help="palavras repetidas entre trechos (%(default)s)")
    args = ap.parse_args(argv)
    parametros = f"p{args.palavras}_s{args.sobreposicao}"

    con = db.conectar()
    pedidos = [r["pedido"] for r in con.execute("SELECT DISTINCT pedido FROM secoes ORDER BY pedido")]
    if args.pedido:
        pedidos = [p for p in pedidos if p == args.pedido]
    if not pedidos:
        print("Nenhuma patente com seções no banco (rode a etapa 4 antes).")
        return 1
    total = alteradas = 0
    for p in pedidos:
        trechos = gerar(con, p, args.palavras, args.sobreposicao)
        alteradas += gravar(con, p, trechos, parametros)
        total += len(trechos)
        cont = {s: sum(t["secao"] == s for t in trechos) for s in ("resumo", "reivindicacoes", "descritivo")}
        tam = [n_palavras(t["texto"]) for t in trechos if t["secao"] == "descritivo"]
        print(f"  {p}  {len(trechos):>3} trechos  (resumo {cont['resumo']}, reivindicações {cont['reivindicacoes']:>2}, "
              f"descritivo {cont['descritivo']:>2}: {min(tam, default=0)}–{max(tam, default=0)} palavras)")
    print(f"{total} trechos em {len(pedidos)} patentes  [{parametros}]  |  "
          f"{alteradas} patente(s) regravada(s), {len(pedidos) - alteradas} sem mudança")
    return 0


if __name__ == "__main__":
    sys.exit(main())
