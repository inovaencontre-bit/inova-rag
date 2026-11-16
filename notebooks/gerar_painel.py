import nbformat as nbf
from pathlib import Path

nb = nbf.v4.new_notebook()
md = lambda s: nbf.v4.new_markdown_cell(s.strip())
code = lambda s: nbf.v4.new_code_cell(s.strip())

nb.cells = [
md("""
# INOVA-RAG — Painel de dados (Fase 1)

Assistente em português para encontrar e explicar patentes da UFRJ (apoio: InovaUFRJ).
Este caderno tem duas funções:

- **Operar:** registrar PDFs novos e ver o que deu errado (seções 1 a 3 e 6).
- **Apresentar:** mostrar o que já está na base (seções 4 e 5).

Como usar: coloque os PDFs novos em `data/pdf_nao_lido/` e rode as células de cima para baixo.
"""),

code("""
import sys
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

# Acha a raiz do projeto (a pasta com src/gerar_lista_semente.py), de onde o Jupyter foi aberto:
# primeiro a pasta atual e as de cima, depois até 2 níveis para baixo.
MARCA = Path("src") / "gerar_lista_semente.py"
aqui = Path.cwd()
candidatas = [aqui, *aqui.parents, *aqui.glob("*"), *aqui.glob("*/*")]
RAIZ = next((p for p in candidatas if (p / MARCA).is_file()), None)
if RAIZ is None:
    raise FileNotFoundError(f"Não achei o projeto (src/gerar_lista_semente.py) a partir de {aqui}. "
                            "Abra o Jupyter dentro da pasta do projeto ou defina RAIZ à mão aqui.")
sys.path.insert(0, str(RAIZ / "src"))

import gerar_lista_semente as lista   # o caderno só CHAMA os scripts, não copia o código
import s02_pdf_to_md as s02
import s03_limpeza as s03
import s04_secoes as s04
import s05_chunks as s05
import embeddings   # importa sklearn antes de torch (a ordem inversa derruba o Python neste ambiente)
import s07_indices as s07
import buscar
import db

pd.set_option("display.max_colwidth", 70)
plt.rcParams.update({"figure.figsize": (7, 3.2), "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True,
                     "grid.alpha": .25, "axes.axisbelow": True})
COR = "#2f6f9f"
print("Raiz do projeto:", RAIZ)
"""),

md("""
## 1. Registrar PDFs novos

Lê cada PDF em `data/pdf_nao_lido/` e acrescenta **só os novos** à lista-semente (nada é apagado ou reescrito).

- Registrado com sucesso → o PDF vai para `data/pdf_lido/`.
- Com problema → vai para `data/pdf_erro/<tipo do erro>/` e o motivo fica no log.

Se a pasta de entrada estiver vazia, a célula só avisa e não faz nada.
"""),

code("lista.main()"),

md("""
## 2. Funil: onde estão os PDFs?

Quantos arquivos estão em cada etapa. Hoje o funil tem só o começo (lista e erros);
as próximas etapas (texto, seções, trechos, vetores) entram aqui conforme forem construídas.
"""),

code("""
def contar(pasta):
    return sum(1 for p in pasta.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf")

c = lista.verificar_consistencia()
funil = pd.DataFrame({
    "Etapa": ["Aguardando leitura (pdf_nao_lido)", "Registrados na lista", "PDFs guardados (pdf_lido)", "Com problema (pdf_erro)",
              "Convertidos para texto (etapa 2)", "Texto limpo (etapa 3, conversor padrão)",
              "Seções separadas sem falha (etapa 4)", "Com trechos para busca (etapa 5)",
              "No índice de palavras (etapa 7)", "Com vetores (etapa 7, bge-m3)"],
    "PDFs": [contar(lista.PASTA_NAO_LIDO), c["registrados"], c["guardados"], contar(lista.PASTA_ERRO),
             len({p for (_, p) in s02.ler_metricas()}),
             len({p for (c_, p) in s03.ler_metricas() if c_ == s03.CONVERSOR_PADRAO}),
             (db.conectar().execute(
                 \"\"\"SELECT COUNT(*) FROM patentes p WHERE (SELECT COUNT(*) FROM secoes s WHERE s.pedido = p.pedido) = 3
                    AND NOT EXISTS (SELECT 1 FROM falhas f WHERE f.pedido = p.pedido AND f.etapa = 's04_secoes')\"\"\").fetchone()[0]
              if db.CAMINHO.exists() else 0),
             (db.conectar().execute("SELECT COUNT(DISTINCT pedido) FROM chunks").fetchone()[0] if db.CAMINHO.exists() else 0),
             (db.conectar().execute("SELECT COUNT(DISTINCT c.pedido) FROM chunks c JOIN chunks_fts f ON f.rowid = c.id").fetchone()[0]
              if db.CAMINHO.exists() and s07.indice_em_dia(db.conectar()) else 0),
             (db.conectar().execute("SELECT COUNT(DISTINCT c.pedido) FROM chunks c JOIN embeddings e ON e.chunk_id = c.id "
                                    "WHERE e.modelo = 'bge-m3'").fetchone()[0] if db.CAMINHO.exists() else 0)],
})
display(funil.style.hide(axis="index"))

# Conferência: cada PDF guardado deve ter exatamente 1 registro na lista (comparado pelo conteúdo, não pelo nome).
if c["sem_registro"] or c["sem_arquivo"] or c["copias_repetidas"]:
    print("⚠ A lista e a pasta pdf_lido NÃO batem:")
    if c["sem_registro"]:     print("  - guardados sem registro na lista:", c["sem_registro"])
    if c["copias_repetidas"]: print("  - cópias repetidas do mesmo arquivo:", c["copias_repetidas"])
    if c["sem_arquivo"]:      print("  - registrados na lista sem o PDF guardado:", c["sem_arquivo"])
else:
    print(f"✓ Conferido: {c['registrados']} registro(s) na lista = {c['guardados']} PDF(s) guardado(s), sem cópias.")
"""),

md("### Problemas por tipo"),

code("""
erros = pd.Series({t: contar(lista.PASTA_ERRO / t) for t in lista.TIPOS_ERRO}, name="PDFs")
if erros.sum() == 0:
    print("Nenhum PDF com problema.")
else:
    ax = erros[erros > 0].sort_values().plot.barh(color="#b5483a")
    ax.set_xlabel("PDFs"); ax.set_title("PDFs com problema, por tipo"); plt.show()
display(erros.to_frame().T.style.hide(axis="index"))
"""),

md("""
## 3. Lista-semente

Uma linha por patente registrada. Esta é a lista **provisória**, montada a partir da capa dos PDFs;
a lista oficial da InovaUFRJ vai substituí-la quando chegar.
"""),

code("""
df = pd.read_csv(lista.SAIDA, encoding="utf-8-sig")
df["data_deposito"] = pd.to_datetime(df["data_deposito"])
df["data_publicacao"] = pd.to_datetime(df["data_publicacao"])
df[["pedido", "titulo", "data_deposito", "titulares"]].sort_values("data_deposito")
"""),

md("""
## 4. Panorama da base

Resumo do que há na base hoje.
"""),

code("""
anos = df["data_deposito"].dt.year
n_titulares = df["titulares"].str.split(";").explode().str.strip().nunique()
print(f"Patentes: {len(df)}    |    Depósitos em: {anos.min()}–{anos.max()}    |    Titulares distintos: {n_titulares}")
"""),

code("""
por_ano = df.groupby(df["data_deposito"].dt.year).size()
ax = por_ano.plot.bar(color=COR, rot=0)
ax.set_title("Patentes por ano de depósito"); ax.set_xlabel(""); ax.set_ylabel("Patentes")
ax.yaxis.get_major_locator().set_params(integer=True); plt.show()
"""),

code("""
# Seção da classificação IPC = 1ª letra do código (A, B, C...).
SECAO = {"A": "Necessidades humanas", "B": "Operações e transportes", "C": "Química e metalurgia",
         "D": "Têxteis e papel", "E": "Construções", "F": "Mecânica e engenharia",
         "G": "Física", "H": "Eletricidade"}
secao = df["ipc"].fillna("").str.strip().str[0].map(SECAO).fillna("Sem IPC")
ax = secao.value_counts().sort_values().plot.barh(color=COR)
ax.set_title("Patentes por área tecnológica (IPC)"); ax.set_xlabel("Patentes")
ax.xaxis.get_major_locator().set_params(integer=True); plt.show()
"""),

code("""
# Quem mais aparece como titular (uma patente pode ter mais de um).
titulares = df["titulares"].str.split(";").explode().str.strip().str.title()
ax = titulares.value_counts().head(8).sort_values().plot.barh(color=COR)
ax.set_title("Titulares mais frequentes"); ax.set_xlabel("Patentes")
ax.xaxis.get_major_locator().set_params(integer=True); plt.show()
"""),

md("""
## 5. Ficha de uma patente

Troque o número abaixo para ver a ficha de outra patente.
"""),

code("""
PEDIDO = df["pedido"].iloc[0]   # <- troque aqui, ex.: "BR1020200248588"
f = df[df["pedido"] == PEDIDO].iloc[0]
print(f["titulo"], "\\n")
for rotulo, col in [("Pedido", "pedido_original"), ("Depósito", "data_deposito"), ("Publicação", "data_publicacao"),
                    ("IPC", "ipc"), ("Titulares", "titulares"), ("Inventores", "inventores"), ("Arquivo", "pdf")]:
    v = f[col]
    v = v.date() if hasattr(v, "date") else v
    print(f"{rotulo:<11}{v}")
"""),

md("""
## 6. Etapa 2 — PDF → texto

Converte cada PDF registrado em texto Markdown (`data/md/<conversor>/<pedido>.md`). Só converte o que ainda não foi
convertido. Hoje há **dois** conversores (`pymupdf4llm` e `docling`); o `marker` entra na mesma tabela se for instalado.
"""),

code("s02.main([])   # [] = sem opções; para refazer tudo: s02.main(['--forcar'])"),

md("""
### Comparação dos conversores

Como ler as colunas:

- **reivindicações ok** = achou todas as reivindicações numeradas (1, 2, 3…), procurando a numeração dentro do texto.
  Não depende das quebras de linha, que os conversores colam ou separam de forma inconsistente.
- **Ruído** = lixo que as etapas 3 e 5 teriam de limpar: rodapés `Petição … pág.`, blocos de figura e tags `<br>`.
  Quanto menor, melhor. (As marcas `<!-- image -->` do docling são fáceis de remover.)
"""),

code("""
met = pd.DataFrame(s02.ler_metricas().values())
num = ["paginas", "caracteres", "tempo_s", "n_reivindicacoes", "rodapes_peticao", "blocos_figura", "tags_br", "tabelas"]
met[num] = met[num].apply(pd.to_numeric)
for c_ in ["titulo_resumo", "titulo_reivindicacoes", "reivindicacoes_ok"]:
    met[c_] = met[c_].astype(str).eq("True")

resumo = met.groupby("conversor").agg(
    patentes=("pedido", "count"),
    tempo_medio_s=("tempo_s", "mean"),
    titulo_resumo=("titulo_resumo", "mean"),
    titulo_reivindicacoes=("titulo_reivindicacoes", "mean"),
    reivindicacoes_ok=("reivindicacoes_ok", "mean"),
    rodapes_no_texto=("rodapes_peticao", "sum"),
    blocos_de_figura=("blocos_figura", "sum"),
    tags_br=("tags_br", "sum"),
)
display(resumo.style.format({"tempo_medio_s": "{:.1f}", "titulo_resumo": "{:.0%}",
                             "titulo_reivindicacoes": "{:.0%}", "reivindicacoes_ok": "{:.0%}"}))
"""),

code("""
# Detalhe por patente: onde o conversor falhou fica visível (False).
det = met[["conversor", "pedido", "paginas", "tempo_s", "titulo_resumo", "titulo_reivindicacoes",
           "n_reivindicacoes", "reivindicacoes_ok", "rodapes_peticao", "blocos_figura"]]
display(det.sort_values(["pedido", "conversor"]).style.hide(axis="index")
        .map(lambda v: "background-color:#f3c9c4;color:#000" if v is False else "",
             subset=["titulo_resumo", "titulo_reivindicacoes", "reivindicacoes_ok"]))
"""),

code("""
# Tempo de conversão x tamanho do PDF.
CORES = {"pymupdf4llm": "#2f6f9f", "docling": "#c26a2e"}
for nome, g in met.groupby("conversor"):
    plt.scatter(g["paginas"], g["tempo_s"], label=nome, color=CORES.get(nome, COR), s=45)
plt.xlabel("Páginas do PDF"); plt.ylabel("Tempo (s)"); plt.title("Tempo de conversão por tamanho"); plt.legend(); plt.show()
"""),

md("### Ver o texto convertido de uma patente"),

code("""
CONVERSOR = "docling"   # <- ou "pymupdf4llm"
PEDIDO_TXT = df["pedido"].iloc[0]   # <- troque aqui
texto = (s02.PASTA_MD / CONVERSOR / f"{PEDIDO_TXT}.md").read_text(encoding="utf-8")
print(f"{CONVERSOR} | {PEDIDO_TXT} | {len(texto):,} caracteres\\n")
print(texto[:1800])
"""),

md("""
## 7. Etapa 3 — Limpeza do texto

Lê o texto da etapa 2 e grava a versão limpa em `data/md_limpo/<conversor>/` (o original não é alterado).
Remove marcas de figura, rodapés de página (`Petição … pág. 17/22`), tags `<br>`, cercas ``` soltas e espaços estranhos.

**Regra de ouro:** limpar não pode perder reivindicações. O script compara a contagem antes e depois e **se recusa a gravar**
se cair. Também mantém o conteúdo de blocos de "figura" (o conversor às vezes põe texto legítimo ali) e trata hífen de fim de
linha com cuidado: `pode-se` e `pré-tratamento` são hífens reais e não podem virar `podese`.
"""),

code("s03.main(['--conversor', 'todos'])   # para refazer tudo: adicione '--forcar'"),

md("### O que a limpeza removeu, por conversor"),

code("""
lim = pd.DataFrame(s03.ler_metricas().values())
cols = ["car_antes", "car_depois", "reiv_antes", "reiv_depois", "figuras_removidas", "cercas_removidas", "br_trocados",
        "rodapes_removidos", "repetidas_removidas", "hifens_juntados", "hifens_mantidos", "formulas_nao_decodificadas", "ajuste_unicode"]
lim[cols] = lim[cols].apply(pd.to_numeric)
lim["reiv_preservadas"] = lim["reiv_preservadas"].astype(str).eq("True")

res = lim.groupby("conversor").agg(
    patentes=("pedido", "count"),
    caracteres_antes=("car_antes", "sum"), caracteres_depois=("car_depois", "sum"),
    reivindicacoes_antes=("reiv_antes", "sum"), reivindicacoes_depois=("reiv_depois", "sum"),
    reiv_preservadas_em=("reiv_preservadas", "sum"),
    marcas_de_figura=("figuras_removidas", "sum"), cercas=("cercas_removidas", "sum"), tags_br=("br_trocados", "sum"),
    rodapes=("rodapes_removidos", "sum"), hifens_mantidos=("hifens_mantidos", "sum"),
    formulas_nao_extraidas=("formulas_nao_decodificadas", "sum"),
)
res["reducao"] = 1 - res["caracteres_depois"] / res["caracteres_antes"]
display(res.style.format({"caracteres_antes": "{:,.0f}", "caracteres_depois": "{:,.0f}", "reducao": "{:.1%}"}))
"""),

md("""
`formulas_nao_extraidas` conta fórmulas que o conversor não conseguiu ler: o conteúdo **falta** no texto e não há o que limpar.
Isso será pauta para a etapa 4 (marcar essas patentes para revisão).
"""),

code("""
# Antes x depois de uma patente: o início do texto, lado a lado.
CONVERSOR_L = "pymupdf4llm"   # <- ou "docling"
PEDIDO_L = df["pedido"].iloc[0]  # <- troque aqui
antes = (s02.PASTA_MD / CONVERSOR_L / f"{PEDIDO_L}.md").read_text(encoding="utf-8")
depois = (s03.PASTA_LIMPO / CONVERSOR_L / f"{PEDIDO_L}.md").read_text(encoding="utf-8")
print(f"{CONVERSOR_L} | {PEDIDO_L}\\n\\n===== ANTES (primeiros 700 caracteres) =====\\n{antes[:700]}\\n\\n===== DEPOIS =====\\n{depois[:700]}")
"""),

md("""
## 8. Etapa 4 — Seções e reivindicações

Separa cada patente em **resumo**, **descritivo** e **reivindicações** e grava no banco `db/inova.sqlite`
(tabelas `secoes`, `reivindicacoes` e `falhas`). Estrutura usada, confirmada nos PDFs:
capa → descritivo (títulos internos variam) → REIVINDICAÇÕES → legendas dos desenhos → RESUMO.

**Independente** = não cita outra reivindicação **ou** abre uma categoria nova
(ex.: "Método … com o sistema da reivindicação 1", "Uso dos compostos das reivindicações 1 e 2").
"""),

code("s04.main([])   # lê o texto limpo do conversor padrão; refazer é seguro (substitui, não duplica)"),

code("""
con = db.conectar()
sec = pd.read_sql_query(\"\"\"
    SELECT p.pedido,
           LENGTH(MAX(CASE WHEN s.tipo='resumo' THEN s.texto END))     AS resumo_car,
           LENGTH(MAX(CASE WHEN s.tipo='descritivo' THEN s.texto END)) AS descritivo_car,
           (SELECT COUNT(*) FROM reivindicacoes r WHERE r.pedido = p.pedido)                     AS reivindicacoes,
           (SELECT GROUP_CONCAT(numero, ', ') FROM reivindicacoes r
              WHERE r.pedido = p.pedido AND r.independente = 1)                                  AS independentes,
           (SELECT COUNT(*) FROM falhas f WHERE f.pedido = p.pedido AND f.etapa = 's04_secoes')  AS falhas
    FROM patentes p LEFT JOIN secoes s ON s.pedido = p.pedido
    GROUP BY p.pedido ORDER BY p.pedido\"\"\", con)
ok = int(((sec["resumo_car"] > 0) & (sec["descritivo_car"] > 0) & (sec["reivindicacoes"] > 0) & (sec["falhas"] == 0)).sum())
print(f"{ok} de {len(sec)} patentes com as 3 seções e sem falha  |  {int(sec['reivindicacoes'].sum())} reivindicações no banco")
display(sec.style.hide(axis="index").map(lambda v: "background-color:#f3c9c4;color:#000" if v else "", subset=["falhas"]))
"""),

code("""
falhas = pd.read_sql_query("SELECT pedido, erro, data FROM falhas WHERE etapa = 's04_secoes' ORDER BY pedido", con)
print("Nenhuma falha na etapa 4." if falhas.empty else "Fila de revisão manual:")
if not falhas.empty:
    display(falhas)
"""),

md("### Ver as seções de uma patente"),

code("""
PEDIDO_S = df["pedido"].iloc[0]   # <- troque aqui
res = con.execute("SELECT texto FROM secoes WHERE pedido=? AND tipo='resumo'", (PEDIDO_S,)).fetchone()
print(f"===== RESUMO ({PEDIDO_S}) =====\\n{res[0][:800] if res else '(sem resumo)'}\\n")
print("===== REIVINDICAÇÕES =====")
for numero, indep, texto in con.execute(
        "SELECT numero, independente, texto FROM reivindicacoes WHERE pedido=? ORDER BY numero", (PEDIDO_S,)):
    print(f"{'[INDEPENDENTE] ' if indep else ''}{numero}. {texto[:220]}{'…' if len(texto) > 220 else ''}\\n")
"""),

md("""
## 9. Etapa 5 — Trechos (chunks) para a busca

Corta cada patente em trechos que a busca vai indexar (etapa 7):

- **resumo** → 1 trecho; **cada reivindicação** → 1 trecho (é a unidade jurídica, não se corta);
- **descritivo** → trechos de até ~300 palavras, respeitando parágrafos e subtítulos, com ~50 palavras de
  **sobreposição** (frases inteiras do fim do trecho anterior) para uma ideia não ficar partida ao meio.

Cada trecho leva um **cabeçalho** (número + título + seção). Tamanho e sobreposição são **hipóteses**:
o conjunto de avaliação (etapa 9) é que vai dizer se 300/50 é bom. Para testar outro tamanho: `s05.main(['--palavras', '200'])`.
"""),

code("s05.main([])   # refazer é seguro: substitui os trechos de cada patente"),

code("""
ch = pd.read_sql_query("SELECT pedido, secao, n_palavras, parametros FROM chunks", con)
print(f"{len(ch)} trechos em {ch['pedido'].nunique()} patentes  |  parâmetros: {', '.join(ch['parametros'].unique())}")
display(ch.pivot_table(index="pedido", columns="secao", values="n_palavras", aggfunc="count", fill_value=0)
          .assign(total=lambda t: t.sum(axis=1)))
"""),

code("""
# Tamanho dos trechos: o descritivo deve ficar perto do limite; reivindicações variam com o texto.
fig, ax = plt.subplots()
for s_, cor in [("descritivo", COR), ("reivindicacoes", "#c26a2e"), ("resumo", "#5a9e6f")]:
    ax.hist(ch.loc[ch["secao"] == s_, "n_palavras"], bins=range(0, 460, 20), alpha=.75, label=s_, color=cor)
ax.set_xlabel("Palavras por trecho"); ax.set_ylabel("Trechos"); ax.set_title("Tamanho dos trechos por seção"); ax.legend(); plt.show()
"""),

md("### Ver os trechos de uma patente (como a busca vai enxergá-los)"),

code("""
PEDIDO_C = df["pedido"].iloc[2]   # <- troque aqui
for ordem, cab, txt, n in con.execute(
        "SELECT ordem, cabecalho, texto, n_palavras FROM chunks WHERE pedido=? ORDER BY ordem", (PEDIDO_C,)):
    print(f"[{ordem}] {cab}  ({n} palavras)\\n     {' '.join(txt.split())[:180]}…\\n")
"""),

md("""
## 10. Etapa 7 — Busca

Dois índices sobre os mesmos trechos, e três modos de busca:

- **palavras** (FTS5 do SQLite, ranking BM25): acha as palavras da pergunta, ignorando acentos. Boa para termos exatos
  (`Inconel 718`, `Soxhlet`). Não entende sinônimos: `flutua` não acha `levitação`.
- **vetor** (modelo BGE-M3, local, na GPU): compara o *significado*. Acha `comboio suspenso por magnetismo` → levitação magnética.
- **híbrida** (padrão): junta as duas listas por RRF. É a mais equilibrada nos testes abaixo.

Lembrete: é busca de **descoberta**. Mostrar as 5 primeiras não garante lista completa (perguntas de "quantas/todas" são fase 2).
Limitação conhecida: titulares e inventores **não** estão nos trechos, então "patentes da Vale" ainda não funciona.
"""),

code("s07.main(['--vetores'])   # índice de palavras + vetores (só gera vetor de trecho novo ou alterado)"),

md("### Faça uma pergunta"),

code("""
CONSULTA = "comboio suspenso no ar por magnetismo"   # <- escreva sua pergunta aqui
MODO = "hibrida"                                      # "hibrida", "palavras" ou "vetor"
res = buscar.buscar(con, CONSULTA, MODO, n_patentes=5)
print(f'Pergunta: "{CONSULTA}"  [modo: {MODO}]\\n')
for i, p in enumerate(res, 1):
    print(f"{i}. {p['titulo']}  ({p['pedido']}, nota {p['score']:.3f})")
    for t in p["trechos"]:
        print(f"     · {t['secao']}: {t['texto'][:220]}")
    print()
if not res:
    print("Nenhuma patente encontrada.")
"""),

md("""
### Comparação dos três modos

Três conjuntos pequenos, **todos escritos pelo assistente** (não por usuários reais):

- `perguntas_rascunho.csv`: perguntas diretas, com palavras que costumam estar no texto;
- `perguntas_parafrase.csv`: a mesma ideia dita com **outras palavras** (onde a busca por palavras deve falhar);
- termos exatos: nomes de materiais, marcas, siglas e número de pedido (onde a busca por palavras deve ir bem).

**Ressalva:** são só 10 patentes de assuntos distintos. Isto mostra o comportamento de cada modo, não é a avaliação final
(etapa 9: perguntas reais e mais patentes, com assuntos parecidos competindo).
"""),

code("""
def posicao(pergunta, esperado, modo):
    ped = [r["pedido"] for r in buscar.buscar(con, pergunta, modo, n_patentes=10)]
    return ped.index(esperado) + 1 if esperado in ped else None

conjuntos = {
    "diretas": pd.read_csv(RAIZ / "tests" / "perguntas_rascunho.csv")[["pergunta", "pedido_esperado"]],
    "paráfrase": pd.read_csv(RAIZ / "tests" / "perguntas_parafrase.csv")[["pergunta", "pedido_esperado"]],
    "termos exatos": pd.DataFrame([("Inconel 718", "BR1020230180752"), ("REMSTAR", "BR1020200248588"), ("MPPT", "BR1020240274890"),
                                   ("Soxhlet", "BR1020230207480"), ("GC-MS", "BR1020230180752"), ("iodeto de propídeo", "BR1020230044891"),
                                   ("VALE S.A.", "BR1020200130811"), ("BR 10 2022 015282-9", "BR1020220152829")],
                                  columns=["pergunta", "pedido_esperado"]),
}
detalhe = []
for nome_, tab in conjuntos.items():
    for _, q in tab.iterrows():
        detalhe.append({"conjunto": nome_, "pergunta": q["pergunta"],
                        **{m: posicao(q["pergunta"], q["pedido_esperado"], m) for m in ("palavras", "vetor", "hibrida")}})
detalhe = pd.DataFrame(detalhe)

linhas_ = []
for nome_, g in detalhe.groupby("conjunto", sort=False):
    for m in ("palavras", "vetor", "hibrida"):
        linhas_.append({"conjunto": nome_, "modo": m, "perguntas": len(g), "1º lugar": int((g[m] == 1).sum()),
                        "top 3": int((g[m] <= 3).sum()), "MRR": round((1 / g[m]).fillna(0).mean(), 2)})
comparacao = pd.DataFrame(linhas_)
display(comparacao.pivot(index="modo", columns="conjunto", values="1º lugar")[list(conjuntos)].rename_axis(columns="acertos em 1º lugar"))
"""),

code("""
# Gráfico: fração de perguntas com a patente certa em 1º lugar, por tipo de pergunta e modo.
CORES_MODO = {"palavras": "#2f6f9f", "vetor": "#c26a2e", "hibrida": "#5a9e6f"}
fr = comparacao.assign(fracao=comparacao["1º lugar"] / comparacao["perguntas"]).pivot(index="conjunto", columns="modo", values="fracao")
ax = fr.loc[list(conjuntos), ["palavras", "vetor", "hibrida"]].plot.bar(rot=0, color=[CORES_MODO[m] for m in ("palavras", "vetor", "hibrida")], width=.75)
ax.set_ylim(0, 1.05); ax.set_ylabel("Patente certa em 1º lugar"); ax.set_xlabel(""); ax.set_title("Acerto por tipo de pergunta e modo de busca")
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}")); ax.legend(title="modo"); plt.show()
"""),

code("""
# Detalhe: posição da patente certa em cada modo ("None"/vazio = não apareceu entre as 10 primeiras).
display(detalhe.style.hide(axis="index").format({m: lambda v: "—" if pd.isna(v) else f"{int(v)}" for m in ("palavras", "vetor", "hibrida")})
        .map(lambda v: "background-color:#f3c9c4;color:#000" if pd.isna(v) or v > 3 else "", subset=["palavras", "vetor", "hibrida"]))
"""),

md("""
## 11. Log de erros

Histórico de tudo que foi para `data/pdf_erro/`, com todos os motivos de cada arquivo.
"""),

code("""
if lista.LOG_ERROS.exists():
    display(pd.read_csv(lista.LOG_ERROS, encoding="utf-8-sig"))
else:
    print("Nenhum erro registrado até agora.")
"""),

md("""
## Andamento das etapas

*Quadro escrito à mão (não se atualiza sozinho): última revisão em 16/11/2026.*

| Etapa | Situação | Observação |
|---|---|---|
| Registro de PDFs | Pronto | pastas `pdf_nao_lido` / `pdf_lido` / `pdf_erro`, lista com `sha256` |
| 1. Metadados | **Parcial** | lista provisória já está no banco; falta a lista oficial da InovaUFRJ e os dados do INPI (concessão, link) |
| 2. PDF → texto | Pronta | `docling` e `pymupdf4llm` comparados; `marker` não testado |
| 3. Limpeza | Pronta | sem perder reivindicações nem palavras |
| 4. Seções | Pronta | resumo, descritivo e reivindicações (118, com 20 independentes) |
| 5. Trechos (chunks) | Pronta | 300 palavras / 50 de sobreposição são **hipóteses** a testar |
| 6. Resumo simples (Gemini) | Não iniciada | depende da chave da API do grupo |
| 7. Índices e busca | **Quase pronta** | palavras (FTS5) e vetor (BGE-M3) prontos; falta comparar com o embedding do Gemini |
| 8. Status (RPI) | Não iniciada | depende de acesso ao boletim do INPI |
| 9. Verificação e avaliação | **Só o plano** | `docs/avaliacao.md`; faltam `s09` e `avaliar_busca.py`; o funil acima já mostra a parte de dados |

A avaliação de verdade precisa de **≥ 50 patentes** e de **perguntas reais** (InovaUFRJ ou grupo).
"""),
]

nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
out = Path(__file__).resolve().parent / "painel_inova.ipynb"   # relativo a este arquivo: funciona no computador de qualquer pessoa
out.parent.mkdir(exist_ok=True)
nbf.write(nb, out)
print("ok", out)
