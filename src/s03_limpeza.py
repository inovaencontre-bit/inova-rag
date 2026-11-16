"""Etapa 3 - Limpeza do texto convertido.

Lê data/md/<conversor>/<pedido>.md (saída da etapa 2) e grava a versão limpa em
data/md_limpo/<conversor>/<pedido>.md, sem mexer no original.

Regras (nesta ordem; cada uma é contada para auditoria):
  1. normalizar acentos (Unicode NFC) e espaços raros (NBSP etc.); U+FFFD -> espaço
  2. tirar as MARCAS de figura (<!-- image -->, <!-- Start/End of picture text -->) e cercas ``` soltas.
     O CONTEÚDO de um bloco "picture text" é mantido: o conversor às vezes põe texto legítimo ali
     (ex.: início de uma reivindicação), e perder reivindicação é pior que manter algum ruído.
  3. <br> -> espaço
  4. tirar rodapés de página ("Petição 8702..., pág. 17/22") e números de página soltos ("7/10")
  5. tirar linhas curtas repetidas em quase todas as páginas (cabeçalho/rodapé)
  6. hífen no fim da linha: mantém o hífen (pode-se, pré-tratamento) e só cola sem hífen se a palavra
     colada já existe no documento ("inven-\\nção" -> "invenção")
  7. normalizar espaços e linhas em branco (sem mexer no alinhamento de tabelas)

Regra de ouro: limpar NÃO pode perder reivindicações. A contagem de reivindicações antes e depois é
conferida e gravada em data/md_limpo/metricas_s03.csv.

Idempotente: o que já está limpo e é mais novo que o original é pulado (--forcar refaz).
Uso:  python src/s03_limpeza.py [--pedido BR1020200130811] [--conversor docling|pymupdf4llm|todos] [--forcar]
"""
import argparse
import csv
import math
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

import gerar_lista_semente as lista
import s02_pdf_to_md as s02

RAIZ = lista.RAIZ
PASTA_LIMPO = RAIZ / "data" / "md_limpo"
METRICAS = PASTA_LIMPO / "metricas_s03.csv"
LOG_FALHAS = RAIZ / "logs" / "erros_s03.csv"
CONVERSOR_PADRAO = "docling"  # conclusão provisória da etapa 2 (texto mais limpo)
COLUNAS_METRICAS = ["conversor", "pedido", "car_antes", "car_depois", "reiv_antes", "reiv_depois",
                    "reiv_preservadas", "ajuste_unicode", "figuras_removidas", "cercas_removidas", "br_trocados",
                    "formulas_nao_decodificadas", "rodapes_removidos", "repetidas_removidas",
                    "hifens_juntados", "hifens_mantidos", "data"]

RE_FIGURA_MARCA = re.compile(r"[ \t]*<!-- (?:image|Start of picture text|End of picture text) -->[ \t]*\n?")
RE_CERCA = re.compile(r"^[ \t]*```[ \t]*$\n?", re.M)  # cerca de "bloco de código" que o conversor põe em texto comum
RE_RODAPE = re.compile(r"^\W*Peti[çc][ãa]o\s+\d+.*?p[áa]g\.?\s*\d+\s*/\s*\d+\W*$", re.I)
RE_PAGINA = re.compile(r"^\W*\d{1,3}\s*/\s*\d{1,3}\W*$")
RE_RARO = re.compile("[  -   　]")      # espaços "especiais" -> espaço
RE_INVISIVEL = re.compile("[­​‌‍⁠﻿]")   # hífen suave, largura zero -> nada


def _sem_marcas(linha: str) -> str:
    return re.sub(r"</?u>|[#*_`]", "", linha).strip()


def limpar(md: str, paginas: int | None = None) -> tuple[str, dict]:
    c = {}
    t = unicodedata.normalize("NFC", md)

    # 1. caracteres: invisíveis somem; espaços raros e U+FFFD (separador que o conversor não soube
    #    representar, ex.: "ESTADO�DA�TÉCNICA") viram espaço comum.
    c["ajuste_unicode"] = (len(RE_INVISIVEL.findall(t)) + len(RE_RARO.findall(t)) + t.count("�")
                           + int(unicodedata.normalize("NFC", md) != md))
    t = RE_INVISIVEL.sub("", t)
    t = RE_RARO.sub(" ", t)
    t = t.replace("�", " ")

    # 2. marcas de figura e cercas soltas (o texto de dentro é preservado)
    t, c["figuras_removidas"] = RE_FIGURA_MARCA.subn("", t)
    t, c["cercas_removidas"] = RE_CERCA.subn("", t)

    # 3. <br>, e marca de fórmula que o docling não conseguiu extrair (conta por patente: é conteúdo faltando)
    t, c["br_trocados"] = re.subn(r"<br\s*/?>", " ", t)
    t, c["formulas_nao_decodificadas"] = re.subn(r"[ \t]*<!-- formula-not-decoded -->[ \t]*", " ", t)

    # 4 e 5 trabalham por linha
    linhas = t.split("\n")
    mantidas, rodapes = [], 0
    for l in linhas:
        s = _sem_marcas(l)
        if s and not s.startswith("|") and (RE_RODAPE.match(s) or RE_PAGINA.match(s)):
            rodapes += 1
            continue
        mantidas.append(l)
    c["rodapes_removidos"] = rodapes

    # 5. linha curta que se repete em quase todas as páginas = cabeçalho/rodapé.
    #    Limiar: metade das páginas (mínimo 4). Tabelas, listas e reivindicações numeradas ficam fora.
    limiar = max(4, math.ceil(0.5 * paginas)) if paginas else 6
    freq = Counter(_sem_marcas(l) for l in mantidas)

    def e_candidata(s: str) -> bool:
        return 4 <= len(s) <= 90 and not re.match(r"(\d+[.)]|[-•–]|\|)", s) and bool(re.search(r"[A-Za-zÀ-ÿ]{3}", s))
    repetidas = {s for s, n in freq.items() if n >= limiar and e_candidata(s)}
    antes = len(mantidas)
    mantidas = [l for l in mantidas if _sem_marcas(l) not in repetidas]
    c["repetidas_removidas"] = antes - len(mantidas)
    t = "\n".join(mantidas)

    # 6. hífen no fim da linha. Em português costuma ser hífen REAL (pode-se, pré-tratamento), então
    #    por padrão MANTÉM o hífen e só tira a quebra. Só cola sem hífen se a palavra colada já existe
    #    em outro ponto do documento (sinal de quebra silábica, ex.: "inven-ção" e "invenção").
    vocab = {w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ]{3,}", t)}
    juntados = mantidos = 0

    def resolver_hifen(m: re.Match) -> str:
        nonlocal juntados, mantidos
        a, b = m.group(1), m.group(2)
        if (a + b).lower() in vocab:
            juntados += 1
            return a + b
        mantidos += 1
        return f"{a}-{b}"
    t = re.sub(r"([A-Za-zÀ-ÿ]+)-[ \t]*\n[ \t]*([a-zà-ÿ]+)", resolver_hifen, t)
    c["hifens_juntados"], c["hifens_mantidos"] = juntados, mantidos

    # 7. espaços: colapsa repetidos no meio da linha (tabelas ficam como estão) e limpa linhas em branco
    def ajustar(l: str) -> str:
        if l.lstrip().startswith("|"):
            return l.rstrip()
        return re.sub(r"(?<=\S)[ \t]{2,}", " ", l).rstrip()
    t = "\n".join(ajustar(l) for l in t.split("\n"))
    t = re.sub(r"\n{3,}", "\n\n", t).strip() + "\n"
    return t, c


# ---------- métricas e execução ----------
def ler_metricas() -> dict:
    if not METRICAS.exists():
        return {}
    with open(METRICAS, newline="", encoding="utf-8-sig") as f:
        return {(l["conversor"], l["pedido"]): l for l in csv.DictReader(f)}


def gravar_metricas(m: dict) -> None:
    METRICAS.parent.mkdir(parents=True, exist_ok=True)
    with open(METRICAS, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS_METRICAS, extrasaction="ignore")
        w.writeheader()
        w.writerows(m[k] for k in sorted(m))


def registrar_falha(conversor: str, pedido: str, erro: str) -> None:
    LOG_FALHAS.parent.mkdir(parents=True, exist_ok=True)
    novo = not LOG_FALHAS.exists()
    with open(LOG_FALHAS, "a", newline="", encoding="utf-8-sig" if novo else "utf-8") as f:
        w = csv.writer(f)
        if novo:
            w.writerow(["data", "conversor", "pedido", "erro"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), conversor, pedido, erro])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pedido", help="processa só este pedido")
    ap.add_argument("--conversor", default=CONVERSOR_PADRAO, help="docling, pymupdf4llm ou todos")
    ap.add_argument("--forcar", action="store_true", help="refaz mesmo o que já está limpo")
    args = ap.parse_args(argv)

    conversores = list(s02.CONVERSORES) if args.conversor == "todos" else [args.conversor]
    if any(c not in s02.CONVERSORES for c in conversores):
        print(f"Conversor desconhecido. Opções: {', '.join(s02.CONVERSORES)} ou todos.")
        return 1
    paginas = {(m["conversor"], m["pedido"]): int(m["paginas"]) for m in s02.ler_metricas().values()}
    metricas = ler_metricas()
    feitos = pulados = falhas = 0

    for nome in conversores:
        (PASTA_LIMPO / nome).mkdir(parents=True, exist_ok=True)
        origens = sorted((s02.PASTA_MD / nome).glob("*.md"))
        if args.pedido:
            origens = [o for o in origens if o.stem == args.pedido]
        if not origens:
            print(f"  (nada para limpar em {s02.PASTA_MD / nome}; rode a etapa 2 antes)")
        for orig in origens:
            pedido, saida = orig.stem, PASTA_LIMPO / nome / orig.name
            if (saida.exists() and (nome, pedido) in metricas and not args.forcar
                    and saida.stat().st_mtime >= orig.stat().st_mtime):
                pulados += 1
                continue
            try:
                bruto = orig.read_text(encoding="utf-8")
                limpo, c = limpar(bruto, paginas.get((nome, pedido)))
                r_antes = s02.achados(bruto)["n_reivindicacoes"]
                r_depois = s02.achados(limpo)["n_reivindicacoes"]
                if r_depois < r_antes:  # a limpeza nunca pode perder reivindicação
                    raise ValueError(f"limpeza perdeu reivindicações ({r_antes} -> {r_depois}); texto NÃO gravado")
                saida.write_text(limpo, encoding="utf-8")
                metricas[(nome, pedido)] = {
                    "conversor": nome, "pedido": pedido, "car_antes": len(bruto), "car_depois": len(limpo),
                    "reiv_antes": r_antes, "reiv_depois": r_depois, "reiv_preservadas": r_depois >= r_antes,
                    **c, "data": datetime.now().isoformat(timespec="seconds")}
                feitos += 1
                print(f"  OK     {nome:<12} {pedido}  {len(bruto):>7} -> {len(limpo):>7} car  reiv {r_antes}->{r_depois}")
            except Exception as e:
                registrar_falha(nome, pedido, f"{type(e).__name__}: {e}")
                falhas += 1
                print(f"  FALHA  {nome:<12} {pedido}: {type(e).__name__}: {e}")
        gravar_metricas(metricas)
    print(f"{feitos} limpo(s), {pulados} já estava(m) limpo(s), {falhas} falha(s).")
    return 0 if not falhas else 2


if __name__ == "__main__":
    sys.exit(main())
