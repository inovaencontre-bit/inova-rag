"""Vetores (embeddings) dos trechos - parte 2 da etapa 7.

Cada trecho vira um vetor: textos de significado parecido ficam com vetores parecidos, mesmo usando
palavras diferentes ("trem que flutua" ~ "levitação magnética"). Guardados na tabela embeddings,
sempre com o nome do modelo, para poder comparar modelos (A: Gemini, B: BGE-M3).

Por enquanto: só "bge-m3" (BAAI/bge-m3, local, 1024 dimensões, multilíngue).
Comparação: vetores normalizados + produto interno com numpy (suficiente para milhares de trechos;
sqlite-vec fica para quando o acervo crescer).
"""
import hashlib

import numpy as np
import sklearn  # noqa: F401  -- IMPORTANTE: precisa vir ANTES de torch neste ambiente (Windows + Python 3.14).
#                              "import torch" seguido de "import sklearn" derruba o Python (access violation).

MODELOS = {"bge-m3": "BAAI/bge-m3"}
MODELO_PADRAO = "bge-m3"
_carregados: dict = {}
_matrizes: dict = {}


def carregar(modelo: str = MODELO_PADRAO):
    if modelo not in _carregados:
        import torch
        from sentence_transformers import SentenceTransformer
        if torch.cuda.is_available():
            # Meia precisão (float16) na GPU: metade da memória. Em placas de ~4 GB o modelo em float32 transborda
            # para a memória comum e fica ~40x mais lento (medido: 95 s -> 2,4 s em 32 trechos). Os vetores
            # ficam praticamente iguais (cosseno >= 0,9998 contra float32).
            _carregados[modelo] = SentenceTransformer(MODELOS[modelo], device="cuda",
                                                      model_kwargs={"torch_dtype": torch.float16})
        else:
            _carregados[modelo] = SentenceTransformer(MODELOS[modelo], device="cpu")
    return _carregados[modelo]


def texto_para_indexar(cabecalho: str, texto: str) -> str:
    """O que vira vetor: cabeçalho (número, título, seção) + texto do trecho."""
    return f"{cabecalho}\n\n{texto}"


def _hash(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def codificar(textos: list[str], modelo: str = MODELO_PADRAO, lote: int = 8) -> np.ndarray:
    v = carregar(modelo).encode(textos, batch_size=lote, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(v, dtype=np.float32)


def gerar(con, modelo: str = MODELO_PADRAO, lote: int = 8) -> tuple[int, int]:
    """Gera vetores só para trechos novos ou que mudaram. Devolve (gerados, já_existiam)."""
    existentes = {r["chunk_id"]: r["texto_hash"] for r in
                  con.execute("SELECT chunk_id, texto_hash FROM embeddings WHERE modelo = ?", (modelo,))}
    pendentes = []
    for r in con.execute("SELECT id, cabecalho, texto FROM chunks ORDER BY id"):
        t = texto_para_indexar(r["cabecalho"], r["texto"])
        if existentes.get(r["id"]) != _hash(t):
            pendentes.append((r["id"], t))
    for i in range(0, len(pendentes), 64):                    # grava aos poucos: não perde tudo se cair no meio
        bloco = pendentes[i:i + 64]
        vetores = codificar([t for _, t in bloco], modelo, lote)
        with con:
            con.executemany(
                "INSERT OR REPLACE INTO embeddings (chunk_id, modelo, dim, vetor, texto_hash) VALUES (?,?,?,?,?)",
                [(cid, modelo, int(v.shape[0]), v.tobytes(), _hash(t)) for (cid, t), v in zip(bloco, vetores)])
    _matrizes.pop(modelo, None)
    return len(pendentes), len(existentes) - sum(1 for cid, _ in pendentes if cid in existentes)


def matriz(con, modelo: str = MODELO_PADRAO) -> tuple[np.ndarray, np.ndarray]:
    """(ids dos trechos, matriz de vetores). Fica em memória enquanto o nº de vetores não mudar."""
    n = con.execute("SELECT COUNT(*), COALESCE(MAX(chunk_id), 0) FROM embeddings WHERE modelo = ?", (modelo,)).fetchone()
    chave = (n[0], n[1])
    if modelo not in _matrizes or _matrizes[modelo][0] != chave:
        rows = con.execute("SELECT chunk_id, vetor FROM embeddings WHERE modelo = ? ORDER BY chunk_id", (modelo,)).fetchall()
        ids = np.array([r["chunk_id"] for r in rows], dtype=np.int64)
        m = np.vstack([np.frombuffer(r["vetor"], dtype=np.float32) for r in rows]) if rows else np.zeros((0, 1), np.float32)
        _matrizes[modelo] = (chave, ids, m)
    return _matrizes[modelo][1], _matrizes[modelo][2]


def em_dia(con, modelo: str = MODELO_PADRAO) -> bool:
    """Todo trecho tem vetor deste modelo?"""
    falta = con.execute("""SELECT COUNT(*) FROM chunks c
                           WHERE NOT EXISTS (SELECT 1 FROM embeddings e WHERE e.chunk_id = c.id AND e.modelo = ?)""",
                        (modelo,)).fetchone()[0]
    return falta == 0 and con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] > 0


def mais_parecidos(con, consulta: str, modelo: str = MODELO_PADRAO, k: int = 60) -> list[tuple[int, float]]:
    """[(chunk_id, semelhança de 0 a 1)] dos k trechos mais parecidos com a pergunta."""
    ids, m = matriz(con, modelo)
    if len(ids) == 0:
        return []
    q = codificar([consulta], modelo)[0]
    notas = m @ q
    ordem = np.argsort(-notas)[:k]
    return [(int(ids[i]), float(notas[i])) for i in ordem]
