"""Backend FastAPI do INOVA-RAG (roda só no computador do usuário).

Contrato: frontend/encontra-prototipo/docs/API.md. Por enquanto só POST /ask (streaming SSE) e GET /health.
Fluxo de /ask:  pergunta -> recuperar() [BGE-M3 local + Supabase] -> evento 'sources' -> llm.gerar_resposta()
-> eventos 'delta' -> verificação das citações [n] -> evento 'done'.

Subir:   python -m uvicorn api:app --app-dir src --port 8000
Testar sem gastar com a API do Claude:   INOVA_LLM=falso  (veja src/llm.py)
"""
import json
import logging
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import citacoes
import db
import llm
import recuperar   # define INOVA_BANCO (padrão: supabase) e lê o .env

log = logging.getLogger("inova.api")
_estado = {"n_patentes": 0}


@asynccontextmanager
async def ciclo_de_vida(_app):
    # Carrega o BGE-M3 uma vez só (~40 s); sem isso a 1ª pergunta demoraria esse tempo todo.
    if os.environ.get("INOVA_PRECARREGAR", "1") != "0":
        import embeddings
        embeddings.carregar()
        if recuperar.RERANK:
            try:
                import reranker
                reranker.carregar()
            except Exception:       # sem o reranker (download falhou, memória da GPU...) a busca segue sem ele
                log.exception("Reranker não carregou: seguindo sem ele")
                recuperar.RERANK = False
    con = db.conectar()
    try:
        _estado["n_patentes"] = con.execute("SELECT COUNT(*) FROM patentes").fetchone()[0]
    finally:
        con.close()
    yield


app = FastAPI(title="INOVA-RAG", lifespan=ciclo_de_vida)
# Só páginas locais (localhost / 127.0.0.1, qualquer porta: o Vite pula para 5174 se a 5173 estiver ocupada).
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
                   allow_methods=["*"], allow_headers=["*"])


class Filtro(BaseModel):
    kind: str
    value: str


class Pergunta(BaseModel):
    conversationId: str = ""
    question: str
    filters: list[Filtro] = []   # ainda não aplicados: dependem do status (etapa 8) e do IPC no banco


def sse(evento: str, dados: dict) -> str:
    return f"event: {evento}\ndata: {json.dumps(dados, ensure_ascii=False)}\n\n"


def numero_formatado(pedido: str) -> str:
    """'BR1020200130811' -> 'BR 10 2020 013081-1' (formato que o front exibe); outro formato fica como está."""
    m = re.fullmatch(r"BR(\d{2})(\d{4})(\d{6})(\d)", pedido)
    return f"BR {m[1]} {m[2]} {m[3]}-{m[4]}" if m else pedido


def fonte_para_front(f: dict) -> dict:
    """Fonte do recuperar() -> objeto Source do contrato (excerpt + highlight)."""
    texto = f["texto"]
    primeiro = f["destaque"].replace("[", "").replace("]", "").split(" … ")[0].strip()
    ini = texto.find(primeiro) if primeiro else -1
    ini = max(ini, 0)
    fim = min(ini + (len(primeiro) or 260), len(texto))
    return {"n": f["n"], "patentNumber": numero_formatado(f["pedido"]), "title": f["titulo"], "section": f["secao"],
            "excerpt": texto, "highlight": [ini, fim], "inpiUrl": ""}   # inpiUrl: ainda não temos o link no banco


def pedacos_seguros(pedacos):
    """Reagrupa o texto do LLM para nunca cortar '[n]' nem '**negrito**' no meio (o front mostraria cru)."""
    buf = ""
    for p in pedacos:
        buf += p
        corte = len(buf)
        aberto = buf.rfind("[")
        if aberto > buf.rfind("]"):
            corte = aberto
        if buf[:corte].count("**") % 2 == 1:
            corte = min(corte, buf[:corte].rfind("**"))
        if corte > 0:
            yield buf[:corte]
            buf = buf[corte:]
    if buf:
        yield buf


def fluxo(pergunta: str):
    n = _estado["n_patentes"]
    try:
        yield sse("step", {"step": 1, "patentCount": n})
        yield sse("step", {"step": 2, "patentCount": n})
        fontes = recuperar.recuperar(pergunta)
        front = [fonte_para_front(f) for f in fontes]
        cits = [{"n": s["n"], "patentNumber": s["patentNumber"], "section": s["section"]} for s in front]
        if not fontes:
            yield sse("sources", {"citations": [], "sources": []})
            yield sse("done", {"answer": "Não encontrei patentes sobre isso no acervo.", "citations": [], "sources": [],
                               "patents": [], "empty": True, "followUps": []})
            return
        yield sse("sources", {"citations": cits, "sources": front})
        yield sse("step", {"step": 3, "patentCount": n})
        resposta = ""
        for pedaco in pedacos_seguros(llm.gerar_resposta(pergunta, fontes)):
            resposta += pedaco
            yield sse("delta", {"text": pedaco})
        ruins = citacoes.invalidas(resposta, len(fontes))
        if ruins:
            log.warning("LLM citou fontes inexistentes: %s", ruins)
            resposta = citacoes.tratar_invalidas(resposta, ruins, len(fontes))
        yield sse("done", {"answer": resposta, "citations": cits, "sources": front,
                           "patents": [], "followUps": []})
    except Exception as e:   # o front mostra "Tentar de novo"; detalhes só no log do servidor
        log.exception("falha em /ask")
        yield sse("error", {"message": "Não consegui responder agora. Tente de novo."})


@app.post("/ask")
def ask(corpo: Pergunta):
    # Função síncrona: o FastAPI a roda em thread; se o cliente fechar a conexão, o gerador é fechado
    # e a chamada ao LLM é interrompida.
    return StreamingResponse(fluxo(corpo.question), media_type="text/event-stream")


@app.get("/conversations")
def conversas():
    # Ainda sem histórico guardado: lista vazia (sem isso o front mostra "Não foi possível carregar o histórico").
    return []


@app.get("/health")
def health():
    return {"ok": True, "patentes": _estado["n_patentes"], "llm": os.environ.get("INOVA_LLM", "claude"),
            "rerank": recuperar.RERANK, "nota_minima": recuperar.NOTA_MINIMA}


# Opcional (usado no Colab, notebook 5): se INOVA_FRONT_DIST aponta para o front já montado (npm run build), o próprio
# backend serve a tela no mesmo endereço da API. Vem por ÚLTIMO para as rotas acima terem prioridade.
_dist = os.environ.get("INOVA_FRONT_DIST")
if _dist and Path(_dist).is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="front")
