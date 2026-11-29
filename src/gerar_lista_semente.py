"""Gera a lista-semente provisória a partir da 1ª página dos PDFs em data/pdf_nao_lido/.

Os PDFs do INPI trazem campos numerados: (21) pedido, (22) depósito,
(43) publicação, (54) título, (51) IPC, (71) depositante, (72) inventores.
Saída: lista_semente.csv (UTF-8 com BOM, abre certo no Excel).
Substituível pela lista oficial da InovaUFRJ quando ela chegar.
"""
import csv
import hashlib
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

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
    # Importado aqui (e FORA do try): quem só lê o banco (db.py, api.py) não precisa do leitor de PDF, e
    # a falta dele tem de dar erro claro, não virar "pdf_ilegivel" e mover o PDF para pdf_erro/.
    import pymupdf  # PyMuPDF (antes importado como "fitz", nome obsoleto)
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


def usa_banco() -> bool:
    """Registro no banco (INOVA_BANCO=supabase, tabela patentes) em vez do lista_semente.csv."""
    return os.environ.get("INOVA_BANCO", "sqlite").strip().lower() == "supabase"


def _vazio_none(v):
    return v or None


def ler_lista() -> list[dict]:
    """Os registros: do CSV (padrão) ou da tabela patentes (INOVA_BANCO=supabase). Valores sempre texto ('' se vazio)."""
    if usa_banco():
        import db
        con = db.conectar()
        try:
            rows = con.execute("SELECT " + ", ".join(COLUNAS) + " FROM patentes ORDER BY pedido").fetchall()
        finally:
            con.close()
        return [{k: ("" if v is None else str(v)) for k, v in zip(r.keys(), r)} for r in rows]
    if not SAIDA.exists():
        return []
    with open(SAIDA, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def gravar_registro(novas: list[tuple[Path, dict]]) -> list[bool]:
    """Acrescenta as linhas ao registro. Devolve, para cada uma, se ENTROU (False = já existia: perdeu a corrida
    para outro registro do mesmo sha256/pedido). No CSV só acrescenta no fim; nunca reescreve."""
    if usa_banco():
        import db
        con = db.conectar()
        entrou = []
        try:
            for _, l in novas:
                cur = con.execute(
                    "INSERT INTO patentes (pedido, pedido_original, titulo, data_deposito, data_publicacao, ipc, titulares, "
                    "inventores, pdf, em_lista_semente, sha256, data_registro) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) "
                    "ON CONFLICT DO NOTHING",
                    (l["pedido"], l["pedido_original"], l["titulo"], _vazio_none(l["data_deposito"]),
                     _vazio_none(l["data_publicacao"]), l["ipc"], l["titulares"], l["inventores"], l["pdf"],
                     True, l["sha256"], l["data_registro"]))
                con.commit()                     # confirma uma a uma: o que entrou fica, mesmo se a próxima falhar
                entrou.append(cur.rowcount == 1)
        finally:
            con.close()
        return entrou
    existe = SAIDA.exists()
    with open(SAIDA, "a", newline="", encoding="utf-8" if existe else "utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS, extrasaction="ignore")
        if not existe:
            w.writeheader()
        w.writerows(l for _, l in novas)
    return [True] * len(novas)


def importar_csv_para_banco() -> int:
    """Uma vez só: copia os campos de registro do lista_semente.csv para a tabela patentes (INOVA_BANCO=supabase).
    Não apaga nada: só preenche/atualiza os campos de registro das patentes que já existem ou cria as que faltam."""
    if not usa_banco():
        raise SystemExit("Defina INOVA_BANCO=supabase antes de importar o CSV.")
    import db
    linhas = []
    if SAIDA.exists():
        with open(SAIDA, newline="", encoding="utf-8-sig") as f:
            linhas = list(csv.DictReader(f))
    con = db.conectar()
    try:
        for l in linhas:
            con.execute(
                "INSERT INTO patentes (pedido, pedido_original, titulo, data_deposito, data_publicacao, ipc, titulares, "
                "inventores, pdf, em_lista_semente, sha256, data_registro) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT (pedido) DO UPDATE SET pedido_original = excluded.pedido_original, "
                "data_publicacao = excluded.data_publicacao, inventores = excluded.inventores, pdf = excluded.pdf, "
                "sha256 = COALESCE(patentes.sha256, excluded.sha256), "
                "data_registro = COALESCE(patentes.data_registro, excluded.data_registro)",
                (l["pedido"], l.get("pedido_original"), l["titulo"], _vazio_none(l["data_deposito"]),
                 _vazio_none(l.get("data_publicacao")), l["ipc"], l["titulares"], l.get("inventores"), l["pdf"],
                 bool(int(l.get("em_lista_semente") or 1)), _vazio_none(l.get("sha256")), _vazio_none(l.get("data_registro"))))
        con.commit()
    finally:
        con.close()
    return len(linhas)


def migrar_lista() -> None:
    """Lista antiga (sem sha256): calcula o hash a partir do PDF já guardado em pdf_lido."""
    if usa_banco():
        return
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

    registradas = 0
    if novas:
        entrou = gravar_registro(novas)
        for (pdf, l), ok in zip(novas, entrou):  # só move depois de gravar no registro
            if ok:
                shutil.move(str(pdf), str(PASTA_LIDO / pdf.name))
                print(f"  NOVO           {l['pedido']:<18} {l['titulo'][:50]}")
                registradas += 1
            else:                                # outra pessoa registrou o mesmo arquivo/pedido no meio tempo
                destino = mandar_para_erro(pdf, ["ja_registrado"])
                print(f"  ERRO           {pdf.name}: ja_registrado -> {destino.parent.name}/")
    print(f"{registradas} registrada(s), {len(pdfs) - registradas} não registrada(s).")

    if usa_banco():        # o registro é o banco, compartilhado: a pasta local só tem os PDFs desta sessão
        return 0
    c = verificar_consistencia()
    if c["sem_registro"] or c["sem_arquivo"] or c["copias_repetidas"]:
        print("ATENÇÃO - lista e pasta não batem:", {k: v for k, v in c.items() if v and k not in ("registrados", "guardados")})
    return 0


if __name__ == "__main__":
    if "--importar-csv" in sys.argv:       # uma vez, ao passar do CSV para o banco (INOVA_BANCO=supabase)
        print(f"{importar_csv_para_banco()} linha(s) do CSV copiadas para a tabela patentes.")
        sys.exit(0)
    sys.exit(main())
