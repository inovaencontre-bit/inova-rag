"""Verificador de citações [n] da resposta do LLM.

Regra do contrato da API: toda citação [n] do texto precisa existir na lista de fontes (1..n_fontes).
O LLM pode errar e citar [7] quando só existem 5 fontes; este módulo detecta isso.
"""
import re

PADRAO = re.compile(r"\[(\d+)\]")


def extrair(texto: str) -> list[int]:
    """Números citados no texto, na ordem em que aparecem, sem repetir. 'A [2] B [1] C [2]' -> [2, 1]."""
    return list(dict.fromkeys(int(m) for m in PADRAO.findall(texto)))


def invalidas(texto: str, n_fontes: int) -> list[int]:
    """Citações que apontam para uma fonte que não existe (menor que 1 ou maior que n_fontes)."""
    return [n for n in extrair(texto) if n < 1 or n > n_fontes]


def tratar_invalidas(texto: str, ruins: list[int], n_fontes: int) -> str:
    """Decide o que fazer quando o LLM cita fonte inexistente. Devolve o texto final que o usuário verá.

    É chamada pela API só quando `ruins` não está vazia (o texto já foi mostrado aos poucos, mas o objeto
    'done' substitui a versão final no front-end).
    """
    # TODO(human): escolha a política e implemente (2 a 10 linhas). Opções, com seus riscos:
    #   (a) apagar só os marcadores ruins:  re.sub(rf"\[({'|'.join(map(str, ruins))})\]", "", texto)
    #       -> a frase fica sem fonte, mas parece normal (risco: afirmação sem citação passa batida);
    #   (b) trocar por um aviso, ex. "[fonte não encontrada]" -> o usuário vê que há falha;
    #   (c) recusar a resposta inteira (raise ValueError) -> o front mostra "Tentar de novo".
    return texto
