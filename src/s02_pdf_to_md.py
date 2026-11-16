"""Etapa 2 - PDF -> Markdown.

Converte cada PDF registrado na lista-semente (e guardado em data/pdf_lido/) em
texto Markdown, com um ou mais conversores, para compará-los.

Saídas:
  data/md/<conversor>/<pedido>.md      texto convertido
  data/md/metricas_s02.csv             tempo, tamanho e achados por (conversor, pedido)
  logs/erros_s02.csv                   falhas (fila de revisão manual)

Idempotente: o que já foi convertido é pulado (use --forcar para refazer).
Uso:  python src/s02_pdf_to_md.py [--pedido BR1020200130811] [--conversor pymupdf4llm] [--forcar]
"""
import argparse
import csv
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import pymupdf

import gerar_lista_semente as lista

RAIZ = lista.RAIZ
PASTA_MD = RAIZ / "data" / "md"
METRICAS = PASTA_MD / "metricas_s02.csv"
LOG_FALHAS = RAIZ / "logs" / "erros_s02.csv"
COLUNAS_METRICAS = ["conversor", "pedido", "paginas", "caracteres", "tempo_s",
                    "titulo_resumo", "titulo_reivindicacoes", "n_reivindicacoes",
                    "marcadores_caracterizado", "reivindicacoes_ok", "rodapes_peticao",
                    "blocos_figura", "tags_br", "titulos_maiusculos", "tabelas", "data"]


# ---------- conversores (cada um: caminho do PDF -> texto Markdown) ----------
def _pymupdf4llm(pdf: Path) -> str:
    import pymupdf4llm
    return pymupdf4llm.to_markdown(str(pdf))


_docling_conv = None


def _preparar_docling() -> None:
    """Carrega os modelos uma vez, fora da medição de tempo. OCR desligado: os PDFs têm texto de verdade."""
    global _docling_conv
    if _docling_conv is not None:
        return
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    import sklearn  # noqa: F401 -- antes de torch (que o docling carrega): a ordem inversa derruba o Python neste ambiente
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    opcoes = PdfPipelineOptions(do_ocr=False)
    _docling_conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opcoes)})
    _docling_conv.initialize_pipeline(InputFormat.PDF)


def _docling(pdf: Path) -> str:
    _preparar_docling()
    return _docling_conv.convert(str(pdf)).document.export_to_markdown()


CONVERSORES = {
    "pymupdf4llm": _pymupdf4llm,
    "docling": _docling,
    # "marker": ...,  # entra aqui se for instalado (mesma assinatura: caminho do PDF -> texto)
}
PREPARAR = {"docling": _preparar_docling}  # preparos opcionais, executados antes de medir o tempo


# ---------- achados no texto convertido ----------
def limpar_linha(linha: str) -> str:
    """Tira marcas de Markdown/HTML (#, **, _, `, <u>) e caracteres estranhos de uma linha."""
    s = re.sub(r"</?u>", "", linha)
    s = re.sub(r"[#*_`­�]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def achados(md: str) -> dict:
    """Métricas que distinguem conversores (a mera presença da palavra no texto não distingue:
    'reivindicação' aparece dentro das próprias reivindicações)."""
    linhas = [limpar_linha(l) for l in md.splitlines()]
    titulo_reiv = next((i for i, s in enumerate(linhas)
                        if re.fullmatch(r"REIVINDICA[ÇC][ÕO]ES", s, re.I)), None)
    n = marcadores = 0
    if titulo_reiv is not None:
        # Não depende das quebras de linha (os conversores colam ou separam reivindicações de forma
        # inconsistente): junta o texto depois do título e procura "1.", depois "2.", depois "3."...
        # na ordem. Uma numeração falsa fora de ordem (ex.: "2." de página) é ignorada.
        regiao = " ".join(linhas[titulo_reiv + 1:])
        pos = 0
        while True:
            m = re.compile(rf"(?:^|[\s.;:]){n + 1}\s*\.\s*(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ“\"])").search(regiao, pos)
            if not m:
                break
            n, pos = n + 1, m.end()
        marcadores = len(re.findall(r"caracteriz", regiao, re.I))  # ~1 por reivindicação
    return {
        "titulo_resumo": any(re.fullmatch(r"RESUMO", s, re.I) for s in linhas),
        "titulo_reivindicacoes": titulo_reiv is not None,
        "n_reivindicacoes": n,
        "marcadores_caracterizado": marcadores,
        # Se achou MENOS reivindicações que marcadores "caracterizado", perdeu alguma com certeza.
        "reivindicacoes_ok": n > 0 and n >= marcadores,
        # Ruído que as etapas 3 e 5 teriam de limpar:
        "rodapes_peticao": len(re.findall(r"Peti[çc][ãa]o\s+\d+", md)),          # "Petição 8702... pág. 17/22"
        "blocos_figura": len(re.findall(r"<!-- (?:Start of picture text|image) -->", md)),
        "tags_br": len(re.findall(r"<br\s*/?>", md)),
        "titulos_maiusculos": sum(1 for s in linhas if 3 < len(s) < 60 and s.upper() == s
                                  and re.search(r"[A-ZÇÃÕ]{4}", s) and not re.search(r"\d{3}", s)),
        "tabelas": len(re.findall(r"^\|[\s:-]*-{3,}", md, re.M)),
    }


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
    ap.add_argument("--pedido", help="processa só este pedido (ex.: BR1020200130811)")
    ap.add_argument("--conversor", choices=CONVERSORES, help="usa só este conversor")
    ap.add_argument("--forcar", action="store_true", help="refaz mesmo o que já existe")
    ap.add_argument("--recalcular", action="store_true",
                    help="só recalcula as métricas a partir dos .md existentes (não converte nada)")
    args = ap.parse_args(argv)  # argv=None lê da linha de comando; no notebook use main([])

    if args.recalcular:
        metricas = ler_metricas()
        for (nome, pedido), linha in metricas.items():
            arq = PASTA_MD / nome / f"{pedido}.md"
            if arq.exists():
                linha.update(achados(arq.read_text(encoding="utf-8")))
        gravar_metricas(metricas)
        print(f"Métricas recalculadas para {len(metricas)} conversão(ões).")
        return 0

    patentes = lista.ler_lista()
    if lista.usa_banco():    # o registro é o banco (todas as patentes), mas a sessão só tem os PDFs que baixou
        com_pdf = [p for p in patentes if (lista.PASTA_LIDO / p["pdf"]).exists()]
        if len(com_pdf) < len(patentes):
            print(f"({len(patentes) - len(com_pdf)} patente(s) registrada(s) sem PDF nesta sessão: ignoradas)")
        patentes = com_pdf
    if args.pedido:
        patentes = [p for p in patentes if p["pedido"] == args.pedido]
        if not patentes:
            print(f"Pedido {args.pedido} não está na lista-semente.")
            return 1
    conversores = [args.conversor] if args.conversor else list(CONVERSORES)

    metricas = ler_metricas()
    feitos = pulados = falhas = 0
    for nome in conversores:
        (PASTA_MD / nome).mkdir(parents=True, exist_ok=True)
        pendentes = [p for p in patentes if args.forcar or not (PASTA_MD / nome / f"{p['pedido']}.md").exists()
                     or (nome, p["pedido"]) not in metricas]
        if pendentes and nome in PREPARAR:
            PREPARAR[nome]()
        for p in patentes:
            pedido, pdf = p["pedido"], lista.PASTA_LIDO / p["pdf"]
            saida = PASTA_MD / nome / f"{pedido}.md"
            if saida.exists() and (nome, pedido) in metricas and not args.forcar:
                pulados += 1
                continue
            try:
                inicio = time.perf_counter()
                md = CONVERSORES[nome](pdf)
                tempo = time.perf_counter() - inicio
                if not md.strip():
                    raise ValueError("conversor devolveu texto vazio")
                saida.write_text(md, encoding="utf-8")
                with pymupdf.open(pdf) as d:
                    paginas = len(d)
                metricas[(nome, pedido)] = {
                    "conversor": nome, "pedido": pedido, "paginas": paginas,
                    "caracteres": len(md), "tempo_s": f"{tempo:.1f}",
                    **achados(md), "data": datetime.now().isoformat(timespec="seconds")}
                feitos += 1
                print(f"  OK     {nome:<12} {pedido}  {paginas:>3} pág  {len(md):>7} car  {tempo:5.1f}s")
            except Exception as e:  # um PDF ruim não derruba o lote
                registrar_falha(nome, pedido, f"{type(e).__name__}: {e}")
                falhas += 1
                print(f"  FALHA  {nome:<12} {pedido}: {type(e).__name__}: {e}")
        gravar_metricas(metricas)  # grava a cada conversor, para não perder progresso
    print(f"{feitos} convertido(s), {pulados} já existia(m), {falhas} falha(s).")
    return 0 if not falhas else 2


if __name__ == "__main__":
    sys.exit(main())
