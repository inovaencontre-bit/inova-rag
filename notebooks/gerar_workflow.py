"""Gera notebooks/workflow.ipynb: acompanha UMA patente por todas as etapas do pipeline.

Diferença para o painel (painel_inova.ipynb): o painel é um quadro de controle com números e comparações;
este notebook é um passo a passo "entrada -> saída" de cada etapa, e roda o fluxo inteiro com um botão.

Rodar:  python notebooks/gerar_workflow.py   e depois executar/abrir notebooks/workflow.ipynb
Editar este gerador, não o .ipynb (regenerar sobrescreve o notebook).
"""
from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
md = lambda s: nbf.v4.new_markdown_cell(s.strip())
code = lambda s: nbf.v4.new_code_cell(s.strip())

nb.cells = [
md(r'''
# INOVA-RAG — Workflow passo a passo

Este caderno **acompanha uma patente** por todas as etapas, mostrando em cada uma **o que entra e o que sai**.
Dá para trocar a patente (célula 2) e rodar de novo; e a seção 1 roda o fluxo inteiro para PDFs novos.

```
PDF  →  lista-semente  →  texto  →  texto limpo  →  seções  →  trechos  →  índices  →  busca
        (registro)       (etapa 2)    (etapa 3)     (etapa 4)  (etapa 5)   (etapa 7)
```

Cada etapa é um programa em `src/`; este caderno só os **chama** e mostra o resultado.
'''),

code(r'''
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn                      # IMPORTANTE: antes de torch (a ordem inversa derruba o Python neste ambiente)
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from IPython.display import display, Image

# Acha a raiz do projeto (a pasta com src/gerar_lista_semente.py), de onde o Jupyter foi aberto.
MARCA = Path("src") / "gerar_lista_semente.py"
aqui = Path.cwd()
candidatas = [aqui, *aqui.parents, *aqui.glob("*"), *aqui.glob("*/*")]
RAIZ = next((p for p in candidatas if (p / MARCA).is_file()), None)
if RAIZ is None:
    raise FileNotFoundError(f"Não achei o projeto (src/gerar_lista_semente.py) a partir de {aqui}. Abra o Jupyter dentro da pasta do projeto.")
sys.path.insert(0, str(RAIZ / "src"))

import pymupdf
import db
import embeddings
import buscar
import gerar_lista_semente as lista
import s02_pdf_to_md as s02
import s03_limpeza as s03
import s04_secoes as s04
import s05_chunks as s05
import s07_indices as s07

plt.rcParams.update({"figure.figsize": (8, 3.2), "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .25, "axes.axisbelow": True, "figure.facecolor": "white"})
COR = "#2f6f9f"
con = db.conectar()
patentes = pd.read_sql_query("SELECT pedido, titulo FROM patentes ORDER BY pedido", con)

PEDIDO = patentes["pedido"].iloc[2]   # <- TROQUE AQUI a patente acompanhada (copie um número da tabela abaixo)
TITULO = patentes.loc[patentes["pedido"] == PEDIDO, "titulo"].iloc[0]
print("Raiz do projeto:", RAIZ)
print(f"\nPatente acompanhada: {PEDIDO}\n{TITULO}\n")
display(patentes.style.hide(axis="index"))
'''),

md(r'''
## O mapa do fluxo

Verde = pronto · amarelo = parcial · cinza = ainda não existe · azul = só o plano.
'''),

code(r'''
etapas = [("Registro\nde PDFs", "pronto"), ("1 Metadados", "parcial"), ("2 PDF → texto", "pronto"), ("3 Limpeza", "pronto"), ("4 Seções", "pronto"),
          ("5 Trechos", "pronto"), ("7 Índices\ne busca", "quase"), ("6 Resumo\n(Gemini)", "nao"), ("8 Status\n(RPI)", "nao"), ("9 Avaliação", "plano")]
cores = {"pronto": "#7fbf8e", "parcial": "#f0c36a", "quase": "#f0c36a", "nao": "#c9c9c9", "plano": "#9ec1e6"}
fig, ax = plt.subplots(figsize=(11, 3.4)); ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 3.4)
for i, (nome, st) in enumerate(etapas):
    linha, col = divmod(i, 5)
    x, y = 0.2 + col * 1.95, 2.0 - linha * 1.5
    ax.add_patch(FancyBboxPatch((x, y), 1.55, 0.95, boxstyle="round,pad=0.03", fc=cores[st], ec="#555", lw=1))
    ax.text(x + 0.775, y + 0.475, nome, ha="center", va="center", fontsize=9, color="black")
    if col < 4:
        ax.annotate("", xy=(x + 1.93, y + 0.475), xytext=(x + 1.58, y + 0.475), arrowprops=dict(arrowstyle="->", color="#555"))
ax.set_title("Etapas do pipeline e situação de cada uma", fontsize=11); plt.show()
'''),

md(r'''
## 1. Rodar o fluxo inteiro (para PDFs novos)

Para adicionar patentes: **solte os PDFs em `data/pdf_nao_lido/`** e rode a célula abaixo. Ela chama cada etapa **na ordem**;
cada uma só processa o que ainda não foi feito, então rodar sem PDFs novos é rápido e não muda nada.

PDF com problema (corrompido, duplicado, sem título...) vai para `data/pdf_erro/<tipo>/` com o motivo em `logs/erros_pdf.csv`.
'''),

code(r'''
RODAR_FLUXO = True   # mude para False para só olhar os resultados já gravados

if RODAR_FLUXO:
    passos = [
        ("Registro: PDFs novos → lista-semente",      lambda: lista.main()),
        ("Etapa 2: PDF → texto (2 conversores)",      lambda: s02.main([])),
        ("Etapa 3: limpeza do texto",                 lambda: s03.main(["--conversor", "todos"])),
        ("Etapa 4: seções e reivindicações → banco",  lambda: s04.main([])),
        ("Etapa 5: trechos (chunks) → banco",         lambda: s05.main([])),
        ("Etapa 7: índice de palavras + vetores",     lambda: s07.main(["--vetores"])),
    ]
    for nome, f in passos:
        print(f"\n━━ {nome}")
        f()
    con = db.conectar()
    patentes = pd.read_sql_query("SELECT pedido, titulo FROM patentes ORDER BY pedido", con)
    print(f"\nPronto. {len(patentes)} patentes no banco.")
'''),

md(r'''
## Funil: onde cada patente está no fluxo

Uma linha por patente. Se algum número fica zerado, a patente **parou** naquela etapa.
'''),

code(r'''
lista_ = {l["pedido"]: l for l in lista.ler_lista()}
f = pd.read_sql_query("""
    SELECT p.pedido,
      (SELECT COUNT(*) FROM secoes s WHERE s.pedido = p.pedido)           AS secoes,
      (SELECT COUNT(*) FROM reivindicacoes r WHERE r.pedido = p.pedido)   AS reivindicacoes,
      (SELECT COUNT(*) FROM chunks c WHERE c.pedido = p.pedido)           AS trechos,
      (SELECT COUNT(*) FROM embeddings e JOIN chunks c ON c.id = e.chunk_id
         WHERE c.pedido = p.pedido AND e.modelo = 'bge-m3')               AS vetores,
      (SELECT COUNT(*) FROM falhas x WHERE x.pedido = p.pedido)           AS falhas
    FROM patentes p ORDER BY p.pedido""", con)
f.insert(1, "pdf", [(lista.PASTA_LIDO / lista_[p]["pdf"]).exists() if p in lista_ else False for p in f["pedido"]])
f.insert(2, "texto", [(s02.PASTA_MD / "docling" / f"{p}.md").exists() for p in f["pedido"]])
f.insert(3, "texto limpo", [(s03.PASTA_LIMPO / "docling" / f"{p}.md").exists() for p in f["pedido"]])
sim = lambda v: "✓" if v is True else ("✗" if v is False else v)
display(f.style.hide(axis="index").format({c: sim for c in ["pdf", "texto", "texto limpo"]})
        .map(lambda v: "background-color:#f3c9c4;color:#000" if v == 0 or v is False else "", subset=["secoes", "reivindicacoes", "trechos", "vetores", "pdf", "texto", "texto limpo"])
        .map(lambda v: "background-color:#f3c9c4;color:#000" if v else "", subset=["falhas"]))
'''),

md(r'''
---
# Acompanhando uma patente
'''),

md(r'''
## 2. Entrada: o PDF e o registro

O **PDF** é a entrada. Ao ser lido, a capa fornece o **número do pedido** (a chave da patente), título, datas e titulares.
O registro guarda ainda uma "impressão digital" (`sha256`) do arquivo, para nunca registrar o mesmo PDF duas vezes.
'''),

code(r'''
reg = lista_[PEDIDO]
pdf = lista.PASTA_LIDO / reg["pdf"]
with pymupdf.open(pdf) as d:
    n_pag, png = len(d), d[0].get_pixmap(dpi=60).tobytes("png")
print(f"Arquivo: {pdf.name}  |  {n_pag} páginas  |  {pdf.stat().st_size / 1e6:.1f} MB\n")
display(pd.Series({"pedido (chave)": reg["pedido"], "título": reg["titulo"], "depósito": reg["data_deposito"],
                   "IPC": reg["ipc"], "titulares": reg["titulares"], "sha256": reg["sha256"][:16] + "…",
                   "registrado em": reg["data_registro"]}, name="registro").to_frame())
print("\nPrimeira página do PDF (a capa, de onde saem esses campos):")
display(Image(data=png, width=420))
'''),

md(r'''
## 3. Etapa 2 — PDF → texto

Dois conversores transformam o PDF em Markdown. Abaixo, o **início** do texto de cada um e as métricas da comparação.
Repare que a estrutura (títulos, parágrafos) é parecida, mas o ruído diferente.
'''),

code(r'''
for conv in s02.CONVERSORES:
    t = (s02.PASTA_MD / conv / f"{PEDIDO}.md").read_text(encoding="utf-8")
    print(f"━━ {conv}: {len(t):,} caracteres")
    print(t[:450].replace("\n\n", "\n"), "…\n")
m = pd.DataFrame([r for (c, p), r in s02.ler_metricas().items() if p == PEDIDO])
display(m[["conversor", "paginas", "caracteres", "tempo_s", "n_reivindicacoes", "reivindicacoes_ok",
           "rodapes_peticao", "blocos_figura", "tags_br"]].style.hide(axis="index"))
'''),

md(r'''
## 4. Etapa 3 — Limpeza

Remove marcas de figura, rodapés de página, tags `<br>`, cercas soltas e espaços estranhos. **Regra de ouro:** não pode perder
reivindicação nem palavra legítima. A tabela mostra **quanto cada regra removeu** nesta patente.
'''),

code(r'''
lm = pd.DataFrame([r for (c, p), r in s03.ler_metricas().items() if p == PEDIDO])
cols = ["car_antes", "car_depois", "reiv_antes", "reiv_depois", "figuras_removidas", "cercas_removidas", "br_trocados",
        "rodapes_removidos", "hifens_mantidos", "formulas_nao_decodificadas"]
display(lm[["conversor"] + cols].style.hide(axis="index"))

# Exemplos do que a limpeza mexeu (no conversor mais "sujo"): linhas do texto original que não existem no limpo.
antes = (s02.PASTA_MD / "pymupdf4llm" / f"{PEDIDO}.md").read_text(encoding="utf-8").splitlines()
depois = {l.strip() for l in (s03.PASTA_LIMPO / "pymupdf4llm" / f"{PEDIDO}.md").read_text(encoding="utf-8").splitlines()}
mexidas = [l.strip() for l in antes if l.strip() and l.strip() not in depois]
print(f"\npymupdf4llm: {len(mexidas)} linhas mudaram ou saíram. Primeiras:")
for l in mexidas[:8]:
    print("  ✗", l[:110])
'''),

md(r'''
## 5. Etapa 4 — Seções e reivindicações

O texto limpo é dividido em **resumo**, **descritivo** e **reivindicações**, e cada reivindicação recebe a marca de
**independente** (não cita outra, ou abre uma categoria nova). Isso é gravado no banco `db/inova.sqlite`.
'''),

code(r'''
sec = pd.read_sql_query("SELECT tipo, LENGTH(texto) AS caracteres FROM secoes WHERE pedido = ?", con, params=(PEDIDO,)).set_index("tipo")
ax = sec["caracteres"].sort_values().plot.barh(color=COR); ax.set_xlabel("caracteres"); ax.set_ylabel("")
ax.set_title("Tamanho de cada seção"); plt.show()

resumo = con.execute("SELECT texto FROM secoes WHERE pedido = ? AND tipo = 'resumo'", (PEDIDO,)).fetchone()
print("RESUMO:", " ".join(resumo[0].split())[:420], "…\n")
reiv = pd.read_sql_query("""SELECT numero AS "nº", CASE independente WHEN 1 THEN 'independente' ELSE '' END AS tipo,
                                   substr(texto, 1, 120) || '…' AS início FROM reivindicacoes WHERE pedido = ? ORDER BY numero""", con, params=(PEDIDO,))
display(reiv.style.hide(axis="index").map(lambda v: "font-weight:bold" if v == "independente" else "", subset=["tipo"]))
fl = pd.read_sql_query("SELECT erro FROM falhas WHERE pedido = ? AND etapa = 's04_secoes'", con, params=(PEDIDO,))
print("Falhas na divisão:", "nenhuma" if fl.empty else fl["erro"].tolist())
'''),

md(r'''
## 6. Etapa 5 — Trechos (chunks)

As seções viram **trechos** para a busca: o resumo é 1 trecho, **cada reivindicação é 1 trecho** e o descritivo é cortado
em blocos de até ~300 palavras, respeitando parágrafos, com ~50 palavras de **sobreposição** entre blocos vizinhos.
Cada trecho leva um **cabeçalho** (pedido + título + seção).
'''),

code(r'''
ch = pd.read_sql_query("SELECT id, ordem, secao, n_palavras, cabecalho, texto FROM chunks WHERE pedido = ? ORDER BY ordem", con, params=(PEDIDO,))
paleta = {"resumo": "#5a9e6f", "reivindicacoes": "#c26a2e", "descritivo": COR}
fig, ax = plt.subplots(figsize=(10, 2.8))
ax.bar(ch["ordem"], ch["n_palavras"], color=[paleta[s] for s in ch["secao"]])
ax.set_xlabel("ordem do trecho na patente"); ax.set_ylabel("palavras"); ax.set_title(f"{len(ch)} trechos desta patente")
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in paleta.values()], labels=paleta.keys(), ncol=3, fontsize=8); plt.show()

print("Exemplo — um trecho do descritivo, como será indexado (cabeçalho + texto):\n")
ex = ch[ch["secao"] == "descritivo"].iloc[min(2, (ch["secao"] == "descritivo").sum() - 1)]
print(ex["cabecalho"], f"  ({ex['n_palavras']} palavras)\n")
print(" ".join(ex["texto"].split())[:600], "…")
'''),

md(r'''
## 7. Etapa 7 — Índices e vetores

Cada trecho entra em **dois índices**:
- **Palavras** (FTS5): como um Ctrl+F esperto, acha as palavras da pergunta.
- **Vetores** (BGE-M3, 1024 números por trecho): representam o **significado**. Trechos de assunto parecido ficam **próximos**.

O gráfico projeta os 385 vetores em 2 dimensões: **cada ponto é um trecho, cada cor uma patente**. Trechos da mesma patente
tendem a ficar juntos, e assuntos parecidos ficam perto.
'''),

code(r'''
ids, M = embeddings.matriz(con)
dono = {r["id"]: r["pedido"] for r in con.execute("SELECT id, pedido FROM chunks")}
pedidos_pts = np.array([dono[i] for i in ids])
centro = M.mean(axis=0)
_, _, Vt = np.linalg.svd(M - centro, full_matrices=False)
XY = (M - centro) @ Vt[:2].T                     # projeção em 2 dimensões (PCA)
titulos = dict(zip(patentes["pedido"], patentes["titulo"]))

def mapa(consulta=None, titulo="Mapa dos trechos (cada cor = uma patente)"):
    fig, ax = plt.subplots(figsize=(9, 5.4))
    cmap = plt.get_cmap("tab10")
    for k, p in enumerate(sorted(set(pedidos_pts))):
        sel = pedidos_pts == p
        destaque = p == PEDIDO
        ax.scatter(XY[sel, 0], XY[sel, 1], s=46 if destaque else 18, color=cmap(k % 10), alpha=1 if destaque else .55,
                   edgecolor="black" if destaque else "none", linewidth=.8, label=("★ " if destaque else "") + titulos[p][:34])
    if consulta:
        q = embeddings.codificar([consulta])[0]
        qx, qy = (q - centro) @ Vt[:2].T
        ax.scatter([qx], [qy], marker="*", s=420, color="gold", edgecolor="black", zorder=5, label="pergunta")
        ax.annotate(consulta, (qx, qy), textcoords="offset points", xytext=(10, 10), fontsize=9, weight="bold")
    ax.set_title(titulo); ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
    ax.legend(fontsize=7, loc="center left", bbox_to_anchor=(1.01, .5)); plt.show()

mapa()
'''),

md(r'''
## 8. A busca: da pergunta à patente

Escreva uma pergunta. O sistema a compara com **todos os trechos** e devolve as patentes dos trechos mais parecidos.
São 3 modos: **palavras**, **vetor** e **híbrida** (junta as duas).

⚠ **Cuidado ao ler o mapa:** ele é uma "sombra" em 2 dimensões de vetores de 1.024 números. Perto no mapa **não garante** perto
de verdade (a estrela pode cair longe da patente que a busca de fato devolve). O resultado confiável é a **tabela** e o
**gráfico de barras** com a semelhança real, calculada com os vetores completos.
'''),

code(r'''
CONSULTA = "comboio suspenso no ar por magnetismo"   # <- ESCREVA SUA PERGUNTA AQUI (tente com linguagem leiga!)

print(f'Pergunta: "{CONSULTA}"   |   palavras usadas na busca por palavras: {buscar.termos(CONSULTA)}\n')
linhas_ = []
for modo in buscar.MODOS:
    for pos, r in enumerate(buscar.buscar(con, CONSULTA, modo, n_patentes=3), 1):
        linhas_.append({"modo": modo, "posição": pos, "patente": r["titulo"][:62], "pedido": r["pedido"], "nota": round(r["score"], 3)})
res = pd.DataFrame(linhas_)
if res.empty:
    print("Nenhuma patente encontrada.")
else:
    display(res.pivot(index="posição", columns="modo", values="patente")[list(buscar.MODOS)].style.set_properties(**{"text-align": "left"}))
# Semelhança REAL (vetores completos de 1.024 números): para cada patente, a do trecho mais parecido com a pergunta.
q = embeddings.codificar([CONSULTA])[0]
por_patente = pd.Series(M @ q, index=pedidos_pts).groupby(level=0).max().sort_values()
fig, ax = plt.subplots(figsize=(9, 3.6))
ax.barh([titulos[p][:48] for p in por_patente.index], por_patente.values,
        color=[("#c26a2e" if v == por_patente.values.max() else COR) for v in por_patente.values])
ax.set_xlabel("semelhança de significado (0 a 1) com o trecho mais parecido de cada patente")
ax.set_title("Semelhança REAL entre a pergunta e cada patente (este é o resultado confiável)"); plt.show()

mapa(CONSULTA, "Mapa em 2D (apenas ilustrativo): a estrela é a pergunta")
'''),

code(r'''
# O trecho que justifica o resultado (modo híbrido): é isso que o sistema mostraria ao usuário.
for i, p in enumerate(buscar.buscar(con, CONSULTA, "hibrida", n_patentes=2), 1):
    print(f"{i}. {p['titulo']}  ({p['pedido']})")
    for t in p["trechos"]:
        print(f"     · {t['secao']}: {t['texto'][:240]}")
    print()
'''),

md(r'''
---
## O que falta para fechar o fluxo

| Etapa | Situação |
|---|---|
| 6. Resumo simples (Gemini) | depende da chave da API do grupo |
| 8. Status pela RPI | depende de acesso ao boletim do INPI |
| 9. Avaliação | plano em `docs/avaliacao.md`; precisa de ≥ 50 patentes e perguntas reais |

Para ver números e comparações (conversores, limpeza, modos de busca), abra o **painel**: `notebooks/painel_inova.ipynb`.
'''),
]

nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
out = Path(__file__).resolve().parent / "workflow.ipynb"
nbf.write(nb, out)
print("ok", out)
