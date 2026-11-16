"""PDFs no Supabase Storage (bucket privado "pdfs"): a caixa de entrada compartilhada do grupo.

Pastas dentro do bucket (a mesma ideia das pastas locais data/pdf_*):
    nao_lido/        entrada: o PDF novo é solto aqui (arrastar no site do Supabase)
    lido/            já registrado na tabela patentes
    erro/<tipo>/     com problema (sem_titulo, pdf_sem_texto, ja_registrado, ...)

Fluxo no Colab (veja colab/3_pipeline.ipynb):
    python src/armazenamento.py baixar    # nao_lido/ do bucket -> data/pdf_nao_lido/ (local)
    INOVA_BANCO=supabase python src/gerar_lista_semente.py   # registra; move local para pdf_lido/ ou pdf_erro/
    python src/armazenamento.py arrumar   # espelha no bucket o que aconteceu com cada PDF baixado
    python src/armazenamento.py recuperar # patente registrada mas inacabada (sessão caiu): baixa o PDF de lido/
Outros: `listar` (mostra o bucket) e `enviar ARQUIVO.pdf [pasta]`.

Precisa de SUPABASE_URL e SUPABASE_SECRET_KEY (chave de ESCRITA: nunca no git, nunca em chat). Só o código; o bucket
é criado por sql/bucket_pdfs.sql. O programa não apaga nada: só baixa, copia e MOVE (e nunca sobrescreve no destino).
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

import gerar_lista_semente as lista

BUCKET = "pdfs"
MANIFESTO = lista.RAIZ / "data" / "armazenamento_manifesto.json"
TIMEOUT = 120


def _config() -> tuple[str, dict]:
    try:
        from dotenv import load_dotenv
        load_dotenv(lista.RAIZ / ".env")
    except ImportError:
        pass
    url, chave = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SECRET_KEY", "")
    if not url or not chave:
        raise SystemExit("Faltam SUPABASE_URL e SUPABASE_SECRET_KEY (no .env ou no ambiente).")
    url = re.sub(r"(/rest/v1)?/*$", "", url.strip())          # aceita com ou sem /rest/v1
    cab = {"apikey": chave} if chave.startswith("sb_") else {"apikey": chave, "Authorization": f"Bearer {chave}"}
    return url, cab


def _chave_url(chave: str) -> str:
    return quote(chave, safe="/")


def listar(pasta: str) -> list[dict]:
    """Arquivos de uma pasta do bucket (sem subpastas). Cada item: {name, size}."""
    url, cab = _config()
    achados, offset = [], 0
    while True:
        r = requests.post(f"{url}/storage/v1/object/list/{BUCKET}", headers=cab, timeout=TIMEOUT,
                          json={"prefix": pasta.strip("/"), "limit": 100, "offset": offset,
                                "sortBy": {"column": "name", "order": "asc"}})
        r.raise_for_status()
        lote = r.json()
        achados += [{"name": i["name"], "size": (i.get("metadata") or {}).get("size", 0)}
                    for i in lote if i.get("id") and not i["name"].startswith(".")]   # pastas não têm id
        if len(lote) < 100:
            return achados
        offset += 100


def baixar_arquivo(chave: str, destino: Path) -> None:
    url, cab = _config()
    r = requests.get(f"{url}/storage/v1/object/{BUCKET}/{_chave_url(chave)}", headers=cab, timeout=TIMEOUT)
    r.raise_for_status()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(r.content)


def enviar_arquivo(arquivo: Path, chave: str) -> None:
    """Envia sem sobrescrever (se já existir, o Supabase recusa com 400/409)."""
    url, cab = _config()
    with open(arquivo, "rb") as f:
        r = requests.post(f"{url}/storage/v1/object/{BUCKET}/{_chave_url(chave)}", timeout=TIMEOUT,
                          headers={**cab, "Content-Type": "application/pdf", "x-upsert": "false"}, data=f)
    r.raise_for_status()


def existe(chave: str) -> bool:
    pasta, _, nome = chave.rpartition("/")
    return any(a["name"] == nome for a in listar(pasta))


def mover(origem: str, destino: str) -> str:
    """Move dentro do bucket SEM sobrescrever: se o destino existir, acrescenta _<hora> ao nome. Devolve o destino final."""
    url, cab = _config()
    if existe(destino):
        base, ponto, ext = destino.rpartition(".")
        destino = f"{base}_{time.strftime('%H%M%S')}.{ext}" if ponto else f"{destino}_{time.strftime('%H%M%S')}"
    r = requests.post(f"{url}/storage/v1/object/move", headers=cab, timeout=TIMEOUT,
                      json={"bucketId": BUCKET, "sourceKey": origem, "destinationKey": destino})
    r.raise_for_status()
    return destino


# ---------------------------------------------------------------- comandos
def cmd_listar(_args) -> int:
    for pasta in ("nao_lido", "lido"):
        itens = listar(pasta)
        print(f"{pasta}/: {len(itens)} arquivo(s)")
        for i in itens:
            print(f"   {i['name']}  {i['size'] / 1048576:.2f} MB")
    erros = [t for t in lista.TIPOS_ERRO if listar(f"erro/{t}")]
    print("erro/: " + (", ".join(f"{t} ({len(listar(f'erro/{t}'))})" for t in erros) if erros else "vazio"))
    return 0


def cmd_baixar(_args) -> int:
    """nao_lido/ do bucket -> data/pdf_nao_lido/. Guarda a lista no manifesto. Não move nada no bucket ainda."""
    itens = [i for i in listar("nao_lido") if i["name"].lower().endswith(".pdf")]
    lista.PASTA_NAO_LIDO.mkdir(parents=True, exist_ok=True)
    nomes = []
    for i in itens:
        baixar_arquivo(f"nao_lido/{i['name']}", lista.PASTA_NAO_LIDO / i["name"])
        nomes.append(i["name"])
        print(f"  baixado  {i['name']}  {i['size'] / 1048576:.2f} MB")
    MANIFESTO.parent.mkdir(parents=True, exist_ok=True)
    MANIFESTO.write_text(json.dumps(nomes, ensure_ascii=False), encoding="utf-8")
    print(f"{len(nomes)} PDF(s) baixado(s) de nao_lido/." if nomes else "Nenhum PDF novo em nao_lido/.")
    return 0


def _destino_local(nome: str) -> str | None:
    """Onde o registro deixou o PDF baixado: 'lido', 'erro/<tipo>' ou None (ainda em pdf_nao_lido = não processado)."""
    if (lista.PASTA_LIDO / nome).exists():
        return "lido"
    for pasta in sorted(lista.PASTA_ERRO.glob("*")):
        if (pasta / nome).exists() or any(pasta.glob(f"{Path(nome).stem}_*{Path(nome).suffix}")):
            return f"erro/{pasta.name}"
    return None


def cmd_arrumar(_args) -> int:
    """Espelha no bucket o que aconteceu com cada PDF baixado: lido/ ou erro/<tipo>/. O que não foi processado fica."""
    if not MANIFESTO.exists():
        print("Nada a arrumar (rode `baixar` antes).")
        return 0
    nomes = json.loads(MANIFESTO.read_text(encoding="utf-8"))
    movidos = ficaram = 0
    for nome in nomes:
        destino = _destino_local(nome)
        if destino is None:
            print(f"  ficou em nao_lido/  {nome}  (não foi processado)")
            ficaram += 1
            continue
        final = mover(f"nao_lido/{nome}", f"{destino}/{nome}")
        print(f"  nao_lido/{nome} -> {final}")
        movidos += 1
    print(f"{movidos} movido(s), {ficaram} ficou(aram) em nao_lido/.")
    MANIFESTO.unlink(missing_ok=True)
    return 0


SQL_INACABADAS = """
SELECT p.pedido, p.pdf FROM patentes p
WHERE p.pdf IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM falhas f WHERE f.pedido = p.pedido)          -- falha registrada: revisão manual, não repete
  AND (NOT EXISTS (SELECT 1 FROM chunks c WHERE c.pedido = p.pedido)
       OR EXISTS (SELECT 1 FROM chunks c WHERE c.pedido = p.pedido
                  AND NOT EXISTS (SELECT 1 FROM embeddings e WHERE e.chunk_id = c.id AND e.modelo = 'bge-m3')))
ORDER BY p.pedido
"""


def cmd_recuperar(_args) -> int:
    """Patentes JÁ registradas mas sem trechos/vetores (a sessão caiu no meio): baixa o PDF de lido/ para pdf_lido/
    para as etapas 2 a 7 as completarem. Sem isso, rodar de novo recusaria o PDF como duplicado."""
    import db
    con = db.conectar()
    try:
        pendentes = [(r["pedido"], r["pdf"]) for r in con.execute(SQL_INACABADAS).fetchall()]
    finally:
        con.close()
    lista.PASTA_LIDO.mkdir(parents=True, exist_ok=True)
    baixados = 0
    for pedido, pdf in pendentes:
        if (lista.PASTA_LIDO / pdf).exists():
            baixados += 1                      # já está aqui (acabou de ser registrada nesta sessão)
            continue
        try:
            baixar_arquivo(f"lido/{pdf}", lista.PASTA_LIDO / pdf)
            print(f"  recuperado  {pedido}  ({pdf})")
            baixados += 1
        except requests.HTTPError as e:
            print(f"  NÃO ACHEI lido/{pdf} no bucket ({pedido}): {e.response.status_code}")
    print(f"{len(pendentes)} patente(s) por completar, {baixados} com PDF disponível nesta sessão.")
    return 0


def cmd_enviar(args) -> int:
    enviar_arquivo(Path(args.arquivo), f"{args.pasta.strip('/')}/{Path(args.arquivo).name}")
    print("enviado:", f"{args.pasta}/{Path(args.arquivo).name}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    sub.add_parser("listar", help="mostra o que há no bucket").set_defaults(f=cmd_listar)
    sub.add_parser("baixar", help="nao_lido/ do bucket -> data/pdf_nao_lido/").set_defaults(f=cmd_baixar)
    sub.add_parser("arrumar", help="move no bucket os PDFs baixados para lido/ ou erro/<tipo>/").set_defaults(f=cmd_arrumar)
    sub.add_parser("recuperar", help="baixa o PDF de patentes registradas mas inacabadas").set_defaults(f=cmd_recuperar)
    e = sub.add_parser("enviar", help="envia um PDF para uma pasta do bucket")
    e.add_argument("arquivo")
    e.add_argument("pasta", nargs="?", default="nao_lido")
    e.set_defaults(f=cmd_enviar)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
