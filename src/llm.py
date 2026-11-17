"""LLM da geração de respostas (Claude Haiku via API da Anthropic).

Recebe a pergunta + as FONTES numeradas (de recuperar.py) e devolve a resposta em pedaços (streaming).
O modelo só pode usar as fontes e deve citar [n] em toda frase com fato.

Modos (variável INOVA_LLM no .env ou no ambiente):
  claude (padrão) : chama a API real. Precisa de ANTHROPIC_API_KEY no .env (nunca no git nem no front).
  falso           : sem rede e sem custo; devolve um texto fixo citando as fontes. Serve para testar o resto.
Modelo: INOVA_LLM_MODELO (padrão claude-haiku-5-5).
"""
import json
import os
import re
import time
from pathlib import Path
from typing import Iterator

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

MODELO = os.environ.get("INOVA_LLM_MODELO", "claude-haiku-5-5")
MAX_TOKENS = 4000

VAR_PROMPT_RESPOSTA = "INOVA_PROMPT_RESPOSTA"


NOTEBOOK_PROMPT = Path(__file__).resolve().parents[1] / "colab" / "4_perguntar.ipynb"


def _ler_do_notebook() -> tuple[str, str] | None:
    """(prompt, versão) da seção 3 do notebook colab/4_perguntar.ipynb, lidos do arquivo do repositório."""
    try:
        celulas = json.loads(NOTEBOOK_PROMPT.read_text(encoding="utf-8"))["cells"]
    except (OSError, ValueError, KeyError):
        return None
    for celula in celulas:
        fonte = "".join(celula.get("source", [])) if celula.get("cell_type") == "code" else ""
        achou = re.search(r'PROMPT_RESPOSTA = """(.*?)"""', fonte, re.S)
        if achou:
            versao = re.search(r'VERSAO_PROMPT_RESPOSTA = "(.*?)"', fonte)
            return achou.group(1).strip(), (versao.group(1) if versao else "?")
    return None


def prompt_da_resposta() -> str:
    """O prompt NÃO é escrito aqui: a única fonte é a seção 3 do colab/4_perguntar.ipynb, que este programa lê do
    arquivo do repositório (então editar o notebook e salvar no GitHub muda o backend). A variável INOVA_PROMPT_RESPOSTA,
    se existir, tem prioridade (para testar um texto sem mexer no notebook). Sem nenhum dos dois, para."""
    texto = (os.environ.get(VAR_PROMPT_RESPOSTA) or "").strip()
    if texto:
        return texto
    do_notebook = _ler_do_notebook()
    if not do_notebook:
        raise RuntimeError(f"Não achei o prompt da resposta em {NOTEBOOK_PROMPT.name} (seção 3). Defina a variável "
                           f"{VAR_PROMPT_RESPOSTA} ou use INOVA_LLM=falso.")
    return do_notebook[0]


def versao_do_prompt() -> str:
    """Versão do prompt em uso (para os logs): 'ambiente' se veio da variável, senão a do notebook."""
    if (os.environ.get(VAR_PROMPT_RESPOSTA) or "").strip():
        return "ambiente"
    do_notebook = _ler_do_notebook()
    return do_notebook[1] if do_notebook else "?"


def montar_mensagem(pergunta: str, fontes: list[dict]) -> str:
    blocos = [f"[{f['n']}] Patente {f['pedido']} - {f['titulo']} (seção: {f['secao']})\n{f['texto']}" for f in fontes]
    return "FONTES:\n\n" + "\n\n".join(blocos) + f"\n\nPERGUNTA: {pergunta}"


def _gerar_falso(pergunta: str, fontes: list[dict]) -> Iterator[str]:
    ns = [f["n"] for f in fontes[:2]]
    texto = (f"(resposta de teste, sem LLM) Encontrei {len(fontes)} trechos sobre \"{pergunta}\". "
             f"O mais relacionado trata de \"{fontes[0]['titulo']}\" [{ns[0]}]. ")
    if len(ns) > 1:
        texto += f"Também há conteúdo parecido em \"{fontes[1]['titulo']}\" [{ns[1]}]."
    for palavra in re.findall(r"\S+\s*", texto):
        time.sleep(0.02)
        yield palavra


def _gerar_claude(pergunta: str, fontes: list[dict]) -> Iterator[str]:
    import anthropic
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("Falta ANTHROPIC_API_KEY no .env (ou use INOVA_LLM=falso para testar sem a API).")
    sistema = prompt_da_resposta()
    client = anthropic.Anthropic()   # lê ANTHROPIC_API_KEY do ambiente
    # Haiku 5.5: pensamento adaptativo ligado por padrão; effort "low" deixa mais rápido e barato para RAG simples.
    # Sem temperature/top_p (valores não padrão dão erro 400 neste modelo).
    with client.messages.stream(
        model=MODELO,
        max_tokens=MAX_TOKENS,
        system=sistema,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": montar_mensagem(pergunta, fontes)}],
    ) as stream:
        for pedaco in stream.text_stream:
            yield pedaco
        final = stream.get_final_message()
    if final.stop_reason == "refusal":
        raise RuntimeError("O modelo recusou responder a esta pergunta.")
    if final.stop_reason == "max_tokens":
        yield "\n\n(resposta cortada por limite de tamanho)"


def modelo_ativo() -> str:
    """Nome que fica gravado junto do que o LLM escreveu ("falso" quando INOVA_LLM=falso)."""
    return "falso" if os.environ.get("INOVA_LLM", "claude").strip().lower() == "falso" else MODELO


def completar(sistema: str, usuario: str, max_tokens: int = 2000) -> str:
    """Uma chamada simples, sem streaming: devolve o texto inteiro (usada pela etapa 6, resumos).

    max_tokens inclui o 'pensamento' do modelo, por isso é folgado mesmo para resumos curtos."""
    if modelo_ativo() == "falso":
        return "(resumo de teste, sem LLM) Texto fixo gerado só para conferir o fluxo da etapa de resumos das patentes da universidade."
    import anthropic
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("Falta ANTHROPIC_API_KEY no .env (ou use INOVA_LLM=falso para testar sem a API).")
    resp = anthropic.Anthropic().messages.create(
        model=MODELO, max_tokens=max_tokens, system=sistema, output_config={"effort": "low"},
        messages=[{"role": "user", "content": usuario}])
    if resp.stop_reason == "refusal":
        raise RuntimeError("O modelo recusou gerar este texto.")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Resposta cortada pelo limite de tamanho (max_tokens).")
    return "".join(b.text for b in resp.content if b.type == "text").strip()


def gerar_resposta(pergunta: str, fontes: list[dict]) -> Iterator[str]:
    """Gera a resposta aos poucos. Pré-condição: fontes não vazia (a API trata o caso 'nada encontrado')."""
    if os.environ.get("INOVA_LLM", "claude").strip().lower() == "falso":
        return _gerar_falso(pergunta, fontes)
    return _gerar_claude(pergunta, fontes)


if __name__ == "__main__":
    import sys
    fontes_teste = [{"n": 1, "pedido": "BR000", "titulo": "Exemplo", "secao": "Resumo", "texto": "Texto de exemplo."}]
    for p in gerar_resposta(" ".join(sys.argv[1:]) or "teste", fontes_teste):
        print(p, end="", flush=True)
    print()
