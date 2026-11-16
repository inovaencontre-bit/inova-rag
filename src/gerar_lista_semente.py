"""Gera a lista-semente provisória a partir da 1ª página dos PDFs em data/pdf_nao_lido/.

Os PDFs do INPI trazem campos numerados: (21) pedido, (22) depósito,
(43) publicação, (54) título, (51) IPC, (71) depositante, (72) inventores.
Saída: lista_semente.csv (UTF-8 com BOM, abre certo no Excel).
Substituível pela lista oficial da InovaUFRJ quando ela chegar.
"""
import csv
import hashlib
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import pymupdf  # PyMuPDF (antes importado como "fitz", nome obsoleto)

RAIZ = Path(__file__).resolve().parent.parent
PASTA_NAO_LIDO = RAIZ / "data" / "pdf_nao_lido"  # entrada: você solta o PDF aqui
PASTA_LIDO = RAIZ / "data" / "pdf_lido"          # PDFs já registrados na lista
PASTA_ERRO = RAIZ / "data" / "pdf_erro"          # PDFs com problema, 1 subpasta por tipo
LOG_ERROS = RAIZ / "logs" / "erros_pdf.csv"
# Em ordem de gravidade: se houver vários erros, vale a subpasta do primeiro.
TIPOS_ERRO = ["pdf_ilegivel", "pdf_sem_texto", "sem_numero_pedido", "sem_titulo",
              "sem_data_deposito", "sem_titulares", "nome_diverge", "nome_conflito", "ja_registrado"]
SAIDA = RAIZ / "lista_semente.csv"
COLUNAS = ["pedido", "pedido_original", "titulo", "data_deposito",
           "data_publicacao", "ipc", "titulares", "inventores",
           "pdf", "em_lista_semente", "sha256", "data_registro"]


def normalizar_pedido(texto: str) -> str:
    """'BR 10 2020 013081-1' -> 'BR1020200130811' (sem espaços/pontuação)."""
    return re.sub(r"[^A-Za-z0-9]", "", texto).upper()


def campo(txt: str, rotulo: str, proximo: str) -> str:
    """Texto entre '(rotulo)' e '(proximo)', com quebras de linha unidas."""
    m = re.search(rf"\({rotulo}\)[^:]*:?\s*(.*?)\s*\({proximo}\)", txt, re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip(" .") if m else ""


def data_iso(txt: str, rotulo: str) -> str:
    m = re.search(rf"\({rotulo}\)[^\d]*(\d{{2}})/(\d{{2}})/(\d{{4}})", txt, re.S)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def extrair(pdf: Path) -> tuple[dict, list[str]]:
    """Devolve (linha, erros). erros vazio = PDF ok para registrar."""
    try:
        txt = pymupdf.open(pdf)[0].get_text()
    except Exception:
        return {"pedido": "", "pdf": pdf.name}, ["pdf_ilegivel"]
    if len(txt.strip()) < 50:  # provável PDF escaneado (contingência: OCR)
        return {"pedido": "", "pdf": pdf.name}, ["pdf_sem_texto"]
    m = re.search(r"\(21\)\s*(BR\s*[\d\s-]+)", txt)
    original = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    # Pedido vem só do PDF: o nome do arquivo não é chave confiável.
    pedido = normalizar_pedido(original)
    linha = {
        "pedido": pedido,
        "pedido_original": original,
        "titulo": campo(txt, "54", "51"),
        "data_deposito": data_iso(txt, "22"),
        "data_publicacao": data_iso(txt, "43"),
        "ipc": campo(txt, "51", r"(?:52|57|71)"),
        "titulares": campo(txt, "71", "72"),
        "inventores": campo(txt, "72", "57"),
        "pdf": pdf.name,
        "em_lista_semente": 1,
    }
    erros = [nome for campo_, nome in (
        ("pedido", "sem_numero_pedido"), ("titulo", "sem_titulo"),
        ("data_deposito", "sem_data_deposito"), ("titulares", "sem_titulares"))
        if not linha[campo_]]
    # Confere se o nome do arquivo bate com o pedido lido do PDF.
    if pedido and normalizar_pedido(pdf.stem) not in pedido:
        erros.append("nome_diverge")
    return linha, erros


def sha256_arquivo(pdf: Path) -> str:
    """Impressão digital do conteúdo: identifica o arquivo mesmo se for renomeado."""
    h = hashlib.sha256()
    with open(pdf, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def ler_lista() -> list[dict]:
    if not SAIDA.exists():
        return []
    with open(SAIDA, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def migrar_lista() -> None:
    """Lista antiga (sem sha256): calcula o hash a partir do PDF já guardado em pdf_lido."""
    linhas = ler_lista()
    if not linhas or "sha256" in linhas[0]:
        return
    for l in linhas:
        arq = PASTA_LIDO / l["pdf"]
        l["sha256"] = sha256_arquivo(arq) if arq.exists() else ""
        l["data_registro"] = ""
    with open(SAIDA, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS, extrasaction="ignore")
        w.writeheader()
        w.writerows(linhas)
    print(f"  Lista migrada: coluna sha256 adicionada a {len(linhas)} linha(s).")


def pdfs_guardados() -> list[Path]:
    return [p for p in PASTA_LIDO.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf"]


def verificar_consistencia() -> dict:
    """Compara o que está na lista com o que está em pdf_lido."""
    linhas = ler_lista()
    hashes = {l.get("sha256") for l in linhas if l.get("sha256")}
    guardados = pdfs_guardados()
    por_hash: dict[str, list[str]] = {}
    for p in guardados:
        por_hash.setdefault(sha256_arquivo(p), []).append(p.name)
    return {
        "registrados": len(linhas),
        "guardados": len(guardados),
        "sem_registro": [n for h, ns in por_hash.items() if h not in hashes for n in ns],
        "copias_repetidas": [ns for ns in por_hash.values() if len(ns) > 1],
        "sem_arquivo": [l["pedido"] for l in linhas if not (PASTA_LIDO / l["pdf"]).exists()],
    }


def mandar_para_erro(pdf: Path, erros: list[str]) -> Path:
    """Move o PDF para pdf_erro/<primeiro erro>/ e registra todos no log."""
    pasta = PASTA_ERRO / erros[0]
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / pdf.name
    n = 1
    while destino.exists():  # nunca sobrescreve
        destino = pasta / f"{pdf.stem}_{n}{pdf.suffix}"
        n += 1
    shutil.move(str(pdf), str(destino))
    LOG_ERROS.parent.mkdir(parents=True, exist_ok=True)
    novo = not LOG_ERROS.exists()
    with open(LOG_ERROS, "a", newline="", encoding="utf-8-sig" if novo else "utf-8") as f:
        w = csv.writer(f)
        if novo:
            w.writerow(["data", "arquivo", "erros", "pasta"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), pdf.name,
                    ";".join(erros), erros[0]])
    return destino


def main() -> int:
    PASTA_NAO_LIDO.mkdir(parents=True, exist_ok=True)
    PASTA_LIDO.mkdir(parents=True, exist_ok=True)
    for tipo in TIPOS_ERRO:  # cria as subpastas de erro já na 1ª execução
        (PASTA_ERRO / tipo).mkdir(parents=True, exist_ok=True)

    migrar_lista()
    pdfs = sorted(p for p in PASTA_NAO_LIDO.iterdir() if p.suffix.lower() == ".pdf")
    if not pdfs:
        print("Nenhum PDF novo em", PASTA_NAO_LIDO)
        return 0

    registro = ler_lista()
    if not registro and pdfs_guardados():
        # Sem a lista não dá para saber o que já foi registrado: melhor parar do que duplicar.
        print("PARADO: lista_semente.csv está vazia/ausente, mas há PDFs em pdf_lido. "
              "Restaure a lista antes de registrar PDFs novos.")
        return 1

    hashes = {l["sha256"] for l in registro if l.get("sha256")}
    pedidos = {l["pedido"] for l in registro}
    novas = []
    for pdf in pdfs:
        h = sha256_arquivo(pdf)
        if h in hashes:                      # mesmo arquivo, mesmo com outro nome
            linha, erros = None, ["ja_registrado"]
        else:
            linha, erros = extrair(pdf)
            if not erros and linha["pedido"] in pedidos:   # mesmo pedido, arquivo diferente
                erros = ["ja_registrado"]
            elif not erros and (PASTA_LIDO / pdf.name).exists():
                erros = ["nome_conflito"]
        if erros:
            destino = mandar_para_erro(pdf, erros)
            print(f"  ERRO           {pdf.name}: {', '.join(erros)} -> {destino.parent.name}/")
            continue
        linha["sha256"] = h
        linha["data_registro"] = datetime.now().isoformat(timespec="seconds")
        novas.append((pdf, linha))
        hashes.add(h)
        pedidos.add(linha["pedido"])

    if novas:
        existe = SAIDA.exists()
        # Acrescenta no fim; nunca reescreve o que já está na lista.
        with open(SAIDA, "a", newline="", encoding="utf-8" if existe else "utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=COLUNAS, extrasaction="ignore")
            if not existe:
                w.writeheader()
            w.writerows(l for _, l in novas)
        for pdf, l in novas:  # só move depois de gravar na lista
            shutil.move(str(pdf), str(PASTA_LIDO / pdf.name))
            print(f"  NOVO           {l['pedido']:<18} {l['titulo'][:50]}")
    print(f"{len(novas)} registrada(s), {len(pdfs) - len(novas)} não registrada(s).")

    c = verificar_consistencia()
    if c["sem_registro"] or c["sem_arquivo"] or c["copias_repetidas"]:
        print("ATENÇÃO - lista e pasta não batem:", {k: v for k, v in c.items() if v and k not in ("registrados", "guardados")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
