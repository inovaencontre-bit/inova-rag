"""Etapa 4 - Seções: resumo, descritivo e reivindicações.

Lê o texto limpo (data/md_limpo/<conversor>/<pedido>.md, etapa 3) e grava no banco (db/inova.sqlite):
  secoes(pedido, tipo[resumo|descritivo|reivindicacoes], texto)
  reivindicacoes(pedido, numero, texto, independente)
  falhas(pedido, etapa, erro, data)          <- o que a regra não conseguiu: revisão manual

Como as seções são achadas (estrutura confirmada nas 10 patentes de teste):
  capa -> descritivo (títulos internos VARIAM) -> REIVINDICAÇÕES -> legendas dos desenhos -> RESUMO
  - reivindicações: do título "REIVINDICAÇÕES" até as legendas de figura ("FIG. 1", "FIGURAS") ou até "RESUMO".
    A numeração (1, 2, 3...) é procurada DENTRO do texto, em ordem, sem depender de quebra de linha.
  - resumo: texto depois do último título "RESUMO" (última página). Sem ele, usa o campo (57) da capa (aviso).
  - descritivo: tudo entre o fim da capa (parágrafo do "(57) Resumo") e o título "REIVINDICAÇÕES".
  - independente: não cita outra reivindicação (definição do CLAUDE.md).

Idempotente: refazer uma patente substitui as seções/reivindicações/falhas DELA (não duplica).
Uso:  python src/s04_secoes.py [--pedido BR1020200130811] [--conversor docling|pymupdf4llm]
"""
import argparse
import re
import sys
from dataclasses import dataclass, field

import db
import s02_pdf_to_md as s02
import s03_limpeza as s03

ETAPA = "s04_secoes"
LIMITE_DESCRITIVO_CURTO = 500        # caracteres: abaixo disso, provável erro de corte
LIMITE_REIVINDICACAO_LONGA = 8000    # caracteres: acima disso, provável que engoliu legendas/desenhos

RE_TITULO_REIV = re.compile(r"REIVINDICA[ÇC][ÕO]ES", re.I)
RE_TITULO_RESUMO = re.compile(r"RESUMO", re.I)
RE_LEGENDA_FIG = re.compile(r"(FIGURAS?|DESENHOS?|FIG(URA)?S?\.?\s*\d+[A-Za-z]?)", re.I)  # linha inteira
RE_CAPA_RESUMO = re.compile(r"\(57\)\s*Resumo", re.I)
# Campo da capa do INPI: "(51) Int. Cl.:", "(72) Inventor(es):", "(21) BR 10...". Exige rótulo + ":" (ou "BR")
# para não confundir com números de peça do texto, como "suporte (21) da roda".
RE_CAMPO_CAPA = re.compile(r"\((?:21|22|30|43|51|52|54|57|71|72|73|74|86|87)\)\s*(?:BR\b|[A-ZÁ][^:()]{0,40}(?:\([^)]{0,4}\))?\s*:)")
RE_CITA_OUTRA = re.compile(r"reivindica(?:ç|c)(?:ão|ões|ao|oes)\s*(?:n[º°o.]*\s*)?\d"
                           r"|reivindica(?:ç|c)\w*\s+(?:anterior|precedente)", re.I)


RE_CITACAO = re.compile(r"reivindica(?:ç|c)(?:ão|ões|ao|oes)\s*(?:n[º°o.]*\s*)?"
                        r"(\d+(?:\s*(?:,|\be\b|\bou\b|\ba\b|\baté\b|-)\s*\d+)*)", re.I)
ARTIGOS = {"um", "uma", "o", "a", "os", "as"}


def categoria(texto: str) -> str:
    """Substantivo que abre a reivindicação: 'Sistema', 'MÉTODO', 'Um trilho' -> 'sistema', 'método', 'trilho'."""
    palavras = re.findall(r"[A-Za-zÀ-ÿ]+", texto[:80])
    while palavras and palavras[0].lower() in ARTIGOS:
        palavras.pop(0)
    return palavras[0].lower().rstrip("s") if palavras else ""


def citadas(texto: str, numero: int) -> list[int]:
    """Números das reivindicações que esta cita: 'reivindicações 1 a 3 e 5' -> [1, 2, 3, 5]."""
    nums = set()
    for m in RE_CITACAO.finditer(texto):
        partes = re.split(r"\s*(?:,|\be\b|\bou\b)\s*", m.group(1))
        for p in partes:
            ab = re.split(r"\s*(?:\ba\b|\baté\b|-)\s*", p)
            if len(ab) == 2 and ab[0].isdigit() and ab[1].isdigit():
                nums.update(range(int(ab[0]), int(ab[1]) + 1))
            elif ab[0].isdigit():
                nums.add(int(ab[0]))
    if re.search(r"reivindica(?:ç|c)\w*\s+(?:anterior|precedente)", texto, re.I):
        nums.update(range(1, numero))
    return sorted(n for n in nums if n < numero)   # só pode citar reivindicação anterior


def e_independente(texto: str, cat_propria: str, cats_citadas: list[str]) -> bool:
    """Decide se a reivindicação é independente.

    texto        : texto da reivindicação, sem o número ("Método de avaliação ..., a partir do sistema ...")
    cat_propria  : categoria dela ("método")
    cats_citadas : categorias das reivindicações que ela cita (["sistema", "sistema", ...]); vazia se não cita nenhuma
    """
    # Regra (b), "categoria nova" (prática de patentes): é independente se não cita nenhuma reivindicação,
    # OU se cita mas abre uma categoria diferente (ex.: "Método ... com o sistema da reivindicação 1").
    # Um "sistema" que cita outro "sistema" continua dependente. Categoria vazia = cai na regra literal.
    # Limitação conhecida: sinônimos ("processo" x "método") contam como categorias diferentes.
    return not cats_citadas or (cat_propria != "" and cat_propria not in cats_citadas)


@dataclass
class Secoes:
    resumo: str = ""
    descritivo: str = ""
    reivindicacoes: list = field(default_factory=list)   # [(numero, texto, independente)]
    falhas: list = field(default_factory=list)           # [texto do problema]
    avisos: list = field(default_factory=list)


def _achar_reivindicacoes(regiao: str) -> list[tuple[int, str]]:
    """Procura '1.', depois '2.', depois '3.'... em ordem; devolve [(numero, texto)]."""
    marcas, pos, n = [], 0, 0
    while True:
        m = re.compile(rf"(?:^|[\s.;:]){n + 1}\s*\.\s*(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ“\"])").search(regiao, pos)
        if not m:
            break
        n += 1
        marcas.append((n, m.start(), m.end()))
        pos = m.end()
    achadas = []
    for i, (num, _, fim_marca) in enumerate(marcas):
        fim = marcas[i + 1][1] if i + 1 < len(marcas) else len(regiao)
        achadas.append((num, re.sub(r"\s+", " ", regiao[fim_marca:fim]).strip(" ;")))
    return achadas


def dividir(texto: str) -> Secoes:
    s = Secoes()
    linhas = texto.split("\n")
    limpas = [s02.limpar_linha(l) for l in linhas]

    # --- âncoras ---
    t_reiv = next((i for i, x in enumerate(limpas) if RE_TITULO_REIV.fullmatch(x)), None)
    if t_reiv is None:
        s.falhas.append("sem_titulo_reivindicacoes: não achei o título REIVINDICAÇÕES")
        return s
    t_resumo = next((i for i in range(len(limpas) - 1, t_reiv, -1) if RE_TITULO_RESUMO.fullmatch(limpas[i])), None)
    fim_regiao = t_resumo if t_resumo is not None else len(linhas)

    # --- reivindicações: corta nas legendas de figura ---
    corte = next((i for i in range(t_reiv + 1, fim_regiao) if RE_LEGENDA_FIG.fullmatch(limpas[i])), fim_regiao)
    regiao = " ".join(limpas[t_reiv + 1:corte])
    achadas = _achar_reivindicacoes(regiao)
    marcadores = len(re.findall(r"caracteriz", regiao, re.I))
    if not achadas:
        s.falhas.append("nenhuma_reivindicacao: título achado, mas nenhuma numeração 1., 2., 3.")
    else:
        if len(achadas) < marcadores:
            s.falhas.append(f"reivindicacoes_incompletas: achou {len(achadas)} mas há {marcadores} marcadores 'caracterizado'")
        for num, txt in achadas:
            if len(txt) > LIMITE_REIVINDICACAO_LONGA:
                s.falhas.append(f"reivindicacao_muito_longa: nº {num} com {len(txt)} caracteres (engoliu legendas?)")
        cats = {num: categoria(txt) for num, txt in achadas}
        s.reivindicacoes = [(num, txt, e_independente(txt, cats[num], [cats[c] for c in citadas(txt, num) if c in cats]))
                            for num, txt in achadas]
        if not any(ind for _, _, ind in s.reivindicacoes):
            s.falhas.append("sem_reivindicacao_independente: todas citam outra (provável erro de detecção)")

    # --- resumo: página final; senão, o campo (57) da capa ---
    i57 = next((i for i, x in enumerate(limpas) if RE_CAPA_RESUMO.search(x)), None)
    if t_resumo is not None:
        s.resumo = "\n".join(l for l in linhas[t_resumo + 1:]).strip()
    elif i57 is not None:
        s.resumo = re.sub(r"^.*?\(57\)\s*Resumo\s*:?\s*", "", limpas[i57], flags=re.I).strip()
        s.avisos.append("resumo_da_capa: título RESUMO não encontrado, usei o campo (57)")
    if not s.resumo:
        s.falhas.append("sem_resumo")

    # --- descritivo: depois do ÚLTIMO campo da capa (a ordem dos campos varia entre PDFs), até REIVINDICAÇÕES ---
    campos = [i for i in range(t_reiv) if RE_CAMPO_CAPA.search(limpas[i])]
    if not campos:
        s.falhas.append("capa_nao_encontrada: nenhum campo (21)/(54)/(57)/(72)... antes das reivindicações")
        inicio = 0
    else:
        inicio = campos[-1]
        while inicio < t_reiv and linhas[inicio].strip():   # avança até o fim do parágrafo desse campo
            inicio += 1
        if i57 is None:
            s.avisos.append("capa_sem_campo_57: capa sem o campo (57) Resumo")
    s.descritivo = "\n".join(linhas[inicio:t_reiv]).strip()
    if len(s.descritivo) < LIMITE_DESCRITIVO_CURTO:
        s.falhas.append(f"descritivo_curto: só {len(s.descritivo)} caracteres")
    return s


# ---------- gravação ----------
def gravar(con, pedido: str, conversor: str, caminho_md: str, s: Secoes) -> None:
    """Substitui tudo da patente numa transação (idempotente)."""
    with con:
        con.execute("DELETE FROM secoes WHERE pedido = ?", (pedido,))
        con.execute("DELETE FROM reivindicacoes WHERE pedido = ?", (pedido,))
        con.execute("DELETE FROM falhas WHERE pedido = ? AND etapa = ?", (pedido, ETAPA))
        for tipo, txt in (("resumo", s.resumo), ("descritivo", s.descritivo)):
            if txt:
                con.execute("INSERT INTO secoes (pedido, tipo, texto, conversor) VALUES (?,?,?,?)",
                            (pedido, tipo, txt, conversor))
        if s.reivindicacoes:
            todas = "\n".join(f"{n}. {t}" for n, t, _ in s.reivindicacoes)
            con.execute("INSERT INTO secoes (pedido, tipo, texto, conversor) VALUES (?,?,?,?)",
                        (pedido, "reivindicacoes", todas, conversor))
            con.executemany("INSERT INTO reivindicacoes (pedido, numero, texto, independente, conversor) VALUES (?,?,?,?,?)",
                            [(pedido, n, t, bool(ind), conversor) for n, t, ind in s.reivindicacoes])
        con.executemany("INSERT INTO falhas (pedido, etapa, erro, data) VALUES (?,?,?,?)",
                        [(pedido, ETAPA, f, db.agora()) for f in s.falhas])
        con.execute("UPDATE patentes SET md_path = ? WHERE pedido = ?", (caminho_md, pedido))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pedido", help="processa só este pedido")
    ap.add_argument("--conversor", default=s03.CONVERSOR_PADRAO, help="de qual conversão ler (padrão: %(default)s)")
    args = ap.parse_args(argv)

    con = db.conectar()
    db.sincronizar_patentes(con)
    origens = sorted((s03.PASTA_LIMPO / args.conversor).glob("*.md"))
    if args.pedido:
        origens = [o for o in origens if o.stem == args.pedido]
    if not origens:
        print(f"Nada para processar em {s03.PASTA_LIMPO / args.conversor} (rode as etapas 2 e 3 antes).")
        return 1

    conhecidas = {r["pedido"] for r in con.execute("SELECT pedido FROM patentes")}
    com_falha = 0
    for orig in origens:
        pedido = orig.stem
        if pedido not in conhecidas:
            print(f"  IGNORADO  {pedido}: não está na lista-semente")
            continue
        s = dividir(orig.read_text(encoding="utf-8"))
        gravar(con, pedido, args.conversor, str(orig), s)
        indep = sum(1 for _, _, i in s.reivindicacoes if i)
        estado = "OK    " if not s.falhas else "FALHA "
        com_falha += bool(s.falhas)
        print(f"  {estado} {pedido}  resumo {len(s.resumo):>5}  descritivo {len(s.descritivo):>6}  "
              f"reivindicações {len(s.reivindicacoes):>2} ({indep} indep.)" + "".join(f"\n           ! {f}" for f in s.falhas)
              + "".join(f"\n           ~ aviso: {a}" for a in s.avisos))
    print(f"{len(origens) - com_falha} sem falha, {com_falha} com falha (ver tabela falhas).")
    return 0 if not com_falha else 2


if __name__ == "__main__":
    sys.exit(main())
