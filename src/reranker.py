"""Reranker: relê cada par (pergunta, trecho) JUNTOS e dá uma nota de quanto o trecho responde à pergunta.

Mesmo modelo e mesma ideia do notebook colab/4_perguntar.ipynb (BAAI/bge-reranker-v2-m3, já treinado: não
treinamos nada). Roda local, em float16 na GPU. Entra entre a busca híbrida e o LLM: a busca acha ~30 trechos
candidatos, o reranker reordena, e só os melhores vão para o Claude. NÃO guarda nada no banco.

Ligar/desligar: INOVA_RERANK=1 (padrão) ou 0.  A 1ª vez baixa ~2 GB.
"""
import os

import sklearn  # noqa: F401  -- precisa vir ANTES de torch neste ambiente (Windows + Python 3.14), como em embeddings.py

NOME = "BAAI/bge-reranker-v2-m3"
_modelo = None


def ativo() -> bool:
    return os.environ.get("INOVA_RERANK", "1").strip() != "0"


def carregar():
    global _modelo
    if _modelo is None:
        import torch
        from sentence_transformers import CrossEncoder
        if torch.cuda.is_available():
            _modelo = CrossEncoder(NOME, device="cuda", max_length=512, model_kwargs={"torch_dtype": torch.float16})
        else:
            _modelo = CrossEncoder(NOME, device="cpu", max_length=512)
    return _modelo


def notas(pergunta: str, trechos: list[tuple[str, str]]) -> list[float]:
    """trechos = [(cabeçalho, texto), ...]. Devolve uma nota por trecho (maior = responde melhor)."""
    pares = [(pergunta, f"{cab}\n\n{texto}") for cab, texto in trechos]
    return [float(n) for n in carregar().predict(pares, batch_size=8, show_progress_bar=False)]
