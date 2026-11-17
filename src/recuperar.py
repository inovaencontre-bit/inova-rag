"""Recuperação para a API: pergunta -> lista numerada de FONTES (trechos de patentes).

Fina camada sobre buscar.buscar(): decide de qual banco ler (Supabase, por padrão), executa a busca
híbrida (palavras + vetor) e devolve os trechos já numerados [1], [2], ... no formato que o LLM e o
front-end usam. Cada fonte = um trecho; o número n é o que aparece nas citações "[n]" da resposta.

Rodar sozinho (teste):  python src/recuperar.py "tratamento de câncer de mama"
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Lê o .env antes de qualquer coisa; o banco padrão da API é o Supabase (INOVA_BANCO=sqlite força o local).
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
os.environ.setdefault("INOVA_BANCO", "supabase")

import buscar  # noqa: E402  (precisa vir depois de definir INOVA_BANCO)
import db      # noqa: E402


import reranker  # noqa: E402

RERANK = reranker.ativo()    # a API desliga (False) se o modelo não carregar: a busca segue sem reranker
# Abaixo desta nota do reranker, a pergunta é tratada como "fora do acervo" (nem chama o Claude). Sem valor = desligado:
# o corte precisa ser calibrado (seção 6 do colab/4_perguntar.ipynb) antes de ligar.
NOTA_MINIMA = float(os.environ["INOVA_NOTA_MINIMA"]) if os.environ.get("INOVA_NOTA_MINIMA") else None


def recuperar(pergunta: str, n_patentes: int = 5, trechos_por_patente: int = 2, modo: str = "hibrida") -> list[dict]:
    """Devolve as fontes numeradas: [{n, pedido, titulo, secao, texto, destaque, score}].

    Com o reranker ligado, os ~30 melhores trechos da busca são reordenados por ele (o 'score' passa a ser a nota dele).
    Lista vazia = nada encontrado (a API responde 'empty', e o LLM nem é chamado)."""
    con = db.conectar()
    try:
        patentes = buscar.buscar(con, pergunta, modo, n_patentes, trechos_por_patente, completo=True, rerank=RERANK)
    finally:
        con.close()
    if RERANK and NOTA_MINIMA is not None and patentes and patentes[0]["score"] < NOTA_MINIMA:
        return []
    fontes: list[dict] = []
    for p in patentes:
        for t in p["trechos"]:
            fontes.append({"n": len(fontes) + 1, "pedido": p["pedido"], "titulo": p["titulo"],
                           "secao": t["secao"], "texto": t["texto"], "destaque": t["destaque"],
                           "score": round(p["score"], 4)})
    return fontes


if __name__ == "__main__":
    pergunta = " ".join(sys.argv[1:]) or "tratamento de câncer de mama"
    for f in recuperar(pergunta):
        print(f"[{f['n']}] {f['titulo']} ({f['pedido']}) - {f['secao']}: {f['texto'][:120]}...")
