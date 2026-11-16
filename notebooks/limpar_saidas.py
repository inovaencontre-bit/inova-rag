"""Remove as SAÍDAS dos notebooks (resultados, imagens, caminhos do seu computador) antes de commitar.

Um notebook executado carrega, dentro do arquivo, tudo o que foi impresso: inclusive o caminho da sua pasta
(com o seu nome de usuário) e centenas de KB de imagens. Isso não deve ir para o GitHub.

Uso:  python notebooks/limpar_saidas.py              limpa todos os .ipynb de notebooks/ e colab/
      python notebooks/limpar_saidas.py arquivo.ipynb   limpa só esse

A pasta notebooks/_com_saidas/ (cópias executadas, só suas) é ignorada.
"""
import sys
from pathlib import Path

import nbformat

RAIZ = Path(__file__).resolve().parent.parent


def limpar(caminho: Path) -> bool:
    nb = nbformat.read(caminho, 4)
    mudou = False
    for c in nb.cells:
        c.metadata.pop("execution", None)
        if c.cell_type == "code" and (c.outputs or c.execution_count is not None):
            c.outputs, c.execution_count, mudou = [], None, True
    if mudou:
        nbformat.write(nb, caminho)
    return mudou


def main() -> int:
    alvos = [Path(a) for a in sys.argv[1:]] or sorted(
        p for pasta in ("notebooks", "colab") if (RAIZ / pasta).is_dir()
        for p in (RAIZ / pasta).rglob("*.ipynb") if "_com_saidas" not in p.parts and ".ipynb_checkpoints" not in p.parts)
    for a in alvos:
        print(f"  {'limpo' if limpar(a) else 'já estava limpo':<15} {a.relative_to(RAIZ) if a.is_absolute() and RAIZ in a.parents else a}")
    print(f"{len(alvos)} notebook(s) verificado(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
