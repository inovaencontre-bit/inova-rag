"""Gera docs/INOVA-RAG_explicacao_leigos.pdf: o sistema explicado passo a passo, para leigos,
com a parte técnica explicada em caixas "Por dentro".

Rodar:  python docs/gerar_explicacao.py
Os números vêm do que foi medido no projeto (10 patentes de teste, em 16/11/2026); a figura da busca
é extraída do notebooks/workflow.ipynb. Se os números mudarem, atualize os textos abaixo.
"""
import base64
import io
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import nbformat
import pymupdf
from matplotlib.patches import FancyBboxPatch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (CondPageBreak, HRFlowable, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)
from reportlab.platypus.doctemplate import PageTemplate
from reportlab.platypus.frames import Frame

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = Path(__file__).resolve().parent / "INOVA-RAG_explicacao_leigos.pdf"

# ---------------------------------------------------------------- fontes e cores
FONTES = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
for nome, arq in [("DV", "DejaVuSans.ttf"), ("DV-B", "DejaVuSans-Bold.ttf"), ("DV-I", "DejaVuSans-Oblique.ttf"),
                  ("DV-BI", "DejaVuSans-BoldOblique.ttf"), ("DVM", "DejaVuSansMono.ttf"), ("DVM-B", "DejaVuSansMono-Bold.ttf")]:
    pdfmetrics.registerFont(TTFont(nome, str(FONTES / arq)))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-BI")
pdfmetrics.registerFontFamily("DVM", normal="DVM", bold="DVM-B", italic="DVM", boldItalic="DVM-B")

AZUL, LARANJA, VERDE, CINZA = "#1f4e79", "#c26a2e", "#2e7d4f", "#555555"
FUNDO = {"leigo": ("#e8f1fa", AZUL), "tec": ("#f1f1f1", "#6b6b6b"), "cuidado": ("#fdf3dc", "#b7791f"),
         "exemplo": ("#e6f4ea", VERDE), "falta": ("#fbe9e7", "#b23b2e")}

S = {
    "corpo": ParagraphStyle("corpo", fontName="DV", fontSize=9.6, leading=13.8, spaceAfter=5, textColor=colors.HexColor("#222222")),
    "h1": ParagraphStyle("h1", fontName="DV-B", fontSize=17, leading=21, textColor=colors.HexColor(AZUL), spaceBefore=6, spaceAfter=4),
    "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=12.5, leading=16, textColor=colors.HexColor(AZUL), spaceBefore=10, spaceAfter=4),
    "h3": ParagraphStyle("h3", fontName="DV-B", fontSize=10.5, leading=14, textColor=colors.HexColor(LARANJA), spaceBefore=6, spaceAfter=3),
    "peq": ParagraphStyle("peq", fontName="DV", fontSize=8, leading=11, textColor=colors.HexColor(CINZA)),
    "legenda": ParagraphStyle("legenda", fontName="DV-I", fontSize=8, leading=11, textColor=colors.HexColor(CINZA), alignment=TA_CENTER, spaceAfter=8),
    "cel": ParagraphStyle("cel", fontName="DV", fontSize=8.4, leading=11.2),
    "celb": ParagraphStyle("celb", fontName="DV-B", fontSize=8.4, leading=11.2, textColor=colors.white),
    "mono": ParagraphStyle("mono", fontName="DVM", fontSize=8, leading=10.6, textColor=colors.HexColor("#222222")),
    "capa_t": ParagraphStyle("capa_t", fontName="DV-B", fontSize=34, leading=40, textColor=colors.white),
    "capa_s": ParagraphStyle("capa_s", fontName="DV", fontSize=15, leading=21, textColor=colors.white),
    "bul": ParagraphStyle("bul", fontName="DV", fontSize=9.6, leading=13.4, leftIndent=14, bulletIndent=3, spaceAfter=2.5),
}
LARG = A4[0] - 4 * cm


def P(t, estilo="corpo"):
    return Paragraph(t, S[estilo])


def H1(t):
    return [CondPageBreak(5 * cm), P(t, "h1"), HRFlowable(width="100%", thickness=1.2, color=colors.HexColor(AZUL), spaceAfter=6)]


def H2(t):
    return [CondPageBreak(3.5 * cm), P(t, "h2")]


def H3(t):
    return [CondPageBreak(2.5 * cm), P(t, "h3")]


def B(itens):
    return [Paragraph(t, S["bul"], bulletText="•") for t in itens]


def caixa(tipo, titulo, *partes):
    """Caixa colorida com barra lateral. partes: textos (str) ou flowables."""
    fundo, barra = FUNDO[tipo]
    conteudo = [Paragraph(f'<b><font color="{barra}">{titulo}</font></b>', S["cel"]), Spacer(1, 3)]
    for p in partes:
        conteudo.append(Paragraph(p, S["cel"]) if isinstance(p, str) else p)
        conteudo.append(Spacer(1, 2.5))
    t = Table([["", conteudo]], colWidths=[0.28 * cm, LARG - 0.28 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), colors.HexColor(barra)), ("BACKGROUND", (1, 0), (1, 0), colors.HexColor(fundo)),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (1, 0), (1, 0), 8), ("RIGHTPADDING", (1, 0), (1, 0), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                           ("LEFTPADDING", (0, 0), (0, 0), 0), ("RIGHTPADDING", (0, 0), (0, 0), 0)]))
    return [KeepTogether(t), Spacer(1, 7)]


def tabela(cabec, linhas, larguras, zebra=True, fonte_cab=None):
    dados = [[Paragraph(c, S["celb"]) for c in cabec]] + [[Paragraph(str(c), S["cel"]) for c in l] for l in linhas]
    t = Table(dados, colWidths=[l * LARG for l in larguras], repeatRows=1)
    est = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(AZUL)), ("VALIGN", (0, 0), (-1, -1), "TOP"),
           ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c8c8c8")), ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]
    if zebra:
        est += [("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f6f8fa")) for i in range(2, len(dados), 2)]
    t.setStyle(TableStyle(est))
    return [t, Spacer(1, 8)]


def codigo(texto):
    t = Table([[Paragraph(texto.replace(" ", "&nbsp;").replace("\n", "<br/>"), S["mono"])]], colWidths=[LARG])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f4f4")), ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return [t, Spacer(1, 7)]


def figura(png_bytes, largura_cm, legenda):
    from PIL import Image as PILImage
    w, h = PILImage.open(io.BytesIO(png_bytes)).size
    larg = largura_cm * cm
    return [KeepTogether([Image(io.BytesIO(png_bytes), width=larg, height=larg * h / w), P(legenda, "legenda")])]


# ---------------------------------------------------------------- figuras (matplotlib)
def fig_bytes(fig):
    b = io.BytesIO()
    fig.savefig(b, format="png", dpi=190, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return b.getvalue()


def fig_fluxo():
    cor = {"pronto": "#7fbf8e", "parcial": "#f0c36a", "nao": "#d0d0d0", "plano": "#9ec1e6"}
    fig, ax = plt.subplots(figsize=(10.5, 4.3)); ax.axis("off"); ax.set_xlim(0, 10.5); ax.set_ylim(0, 4.3)
    ax.text(0.05, 4.05, "PREPARAR  (uma vez por patente)", fontsize=11, weight="bold", color=AZUL)
    prep = [("PDF\nda patente", "pronto"), ("Registro\n(lista-semente)", "pronto"), ("Etapa 2\nPDF → texto", "pronto"), ("Etapa 3\nLimpeza", "pronto"),
            ("Etapa 4\nSeções", "pronto"), ("Etapa 5\nTrechos", "pronto"), ("Etapa 7\nÍndices", "pronto")]
    for i, (n, st) in enumerate(prep):
        x = 0.05 + i * 1.5
        ax.add_patch(FancyBboxPatch((x, 2.55), 1.2, 1.0, boxstyle="round,pad=0.03", fc=cor[st], ec="#444", lw=1))
        ax.text(x + 0.6, 3.05, n, ha="center", va="center", fontsize=8.2)
        if i < len(prep) - 1:
            ax.annotate("", xy=(x + 1.47, 3.05), xytext=(x + 1.23, 3.05), arrowprops=dict(arrowstyle="->", color="#444"))
    ax.text(0.05, 2.05, "RESPONDER  (a cada pergunta)", fontsize=11, weight="bold", color=LARANJA)
    resp = [("Pergunta\nem português", "pronto"), ("Busca por\npalavras e por\nsignificado", "pronto"), ("Patentes +\ntrecho que\njustifica", "pronto"),
            ("Resposta em\ntexto (Gemini)", "nao")]
    for i, (n, st) in enumerate(resp):
        x = 0.05 + i * 1.85
        ax.add_patch(FancyBboxPatch((x, 0.6), 1.5, 1.1, boxstyle="round,pad=0.03", fc=cor[st], ec="#444", lw=1))
        ax.text(x + 0.75, 1.15, n, ha="center", va="center", fontsize=8.2)
        if i < len(resp) - 1:
            ax.annotate("", xy=(x + 1.82, 1.15), xytext=(x + 1.55, 1.15), arrowprops=dict(arrowstyle="->", color="#444"))
    ax.add_patch(FancyBboxPatch((8.0, 2.55 - 0.05), 0, 0, fc="none", ec="none"))
    leg = [("pronto", "pronto"), ("ainda não existe", "nao")]
    for i, (n, st) in enumerate(leg):
        ax.add_patch(FancyBboxPatch((7.7, 1.45 - i * 0.5), 0.3, 0.3, boxstyle="round,pad=0.02", fc=cor[st], ec="#444"))
        ax.text(8.12, 1.6 - i * 0.5, n, va="center", fontsize=8.5)
    ax.text(7.7, 0.45, "Faltam também: Etapa 6 (resumo simples),\nEtapa 8 (status pela RPI) e Etapa 9 (avaliação).", fontsize=7.6, color="#555", va="top")
    return fig_bytes(fig)


def fig_mapa_conceitual():
    fig, ax = plt.subplots(figsize=(7.2, 3.9)); ax.set_xticks([]); ax.set_yticks([])
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    grupos = {"levitação magnética\n(trilho, ímãs)": ((1.7, 3.0), "#c26a2e"), "extração de óleo\nde café": ((6.6, 1.0), "#2e7d4f"),
              "energia de fluidos\n(rio, correnteza)": ((5.2, 3.4), "#1f4e79")}
    import numpy as np
    rng = np.random.default_rng(3)
    for nome, ((x, y), c) in grupos.items():
        ax.scatter(x + rng.normal(0, .35, 9), y + rng.normal(0, .28, 9), s=26, color=c, alpha=.8)
        ax.text(x, y - 0.72, nome, ha="center", fontsize=8.2, color=c, weight="bold")
    ax.scatter([2.35], [2.25], marker="*", s=300, color="gold", edgecolor="black", zorder=5)
    ax.annotate("sua pergunta:\n\"trem que flutua com ímãs\"", (2.35, 2.25), xytext=(3.2, 1.2), fontsize=8.4,
                arrowprops=dict(arrowstyle="->", color="#333"), weight="bold")
    ax.set_xlim(0, 8); ax.set_ylim(0, 4.4)
    ax.set_title("Ilustração conceitual do \"mapa de significado\" (os pontos são inventados, só para explicar)", fontsize=8.6, color="#555")
    return fig_bytes(fig)


def fig_acertos():
    import numpy as np
    conj = ["Perguntas diretas\n(10)", "Paráfrase: outras palavras\n(10)", "Termos exatos\n(8)"]
    dados = {"Palavras": [9 / 10, 2 / 10, 7 / 8], "Significado (BGE-M3)": [9 / 10, 9 / 10, 6 / 8], "Híbrida": [8 / 10, 8 / 10, 7 / 8]}
    rot = {"Palavras": ["9/10", "2/10", "7/8"], "Significado (BGE-M3)": ["9/10", "9/10", "6/8"], "Híbrida": ["8/10", "8/10", "7/8"]}
    cores = ["#2f6f9f", "#c26a2e", "#5a9e6f"]
    fig, ax = plt.subplots(figsize=(8.4, 3.7)); x = np.arange(3); w = 0.26
    for i, (n, v) in enumerate(dados.items()):
        bars = ax.bar(x + (i - 1) * w, v, w, label=n, color=cores[i])
        for b, r in zip(bars, rot[n]):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.02, r, ha="center", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(conj, fontsize=8.5); ax.set_ylim(0, 1.12); ax.set_ylabel("patente certa em 1º lugar")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}")); ax.legend(fontsize=8, loc="upper center", ncol=3, frameon=False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", alpha=.25); ax.set_axisbelow(True)
    return fig_bytes(fig)


def fig_capa_pdf():
    with pymupdf.open(RAIZ / "data" / "pdf_lido" / "BR102022015282-9.pdf") as d:
        pg = d[0]
        r = pg.rect                                   # só a parte de cima da capa, onde estão os campos
        recorte = pymupdf.Rect(r.x0 + 25, r.y0 + 20, r.x1 - 25, r.y0 + r.height * 0.50)
        return pg.get_pixmap(dpi=125, clip=recorte).tobytes("png")


def fig_semelhanca_real():
    try:
        nb = nbformat.read(RAIZ / "notebooks" / "workflow.ipynb", 4)
        for c in nb.cells:
            if c.cell_type == "code" and "CONSULTA =" in c.source:
                for o in c.outputs:
                    if "image/png" in o.get("data", {}):
                        return base64.b64decode(o["data"]["image/png"])
    except Exception:
        pass
    return None


# ---------------------------------------------------------------- conteúdo
def conteudo():
    st = []
    # ---------------- Capa
    capa = Table([[[Spacer(1, 2.2 * cm), P("INOVA-RAG", "capa_t"), Spacer(1, 6),
                    P("Como o sistema funciona,<br/>passo a passo", "capa_s"), Spacer(1, 14),
                    P("Guia para leigos, com a parte técnica explicada", "capa_s"), Spacer(1, 3.0 * cm)]]],
                 colWidths=[LARG], rowHeights=[10.8 * cm])
    capa.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(AZUL)), ("LEFTPADDING", (0, 0), (-1, -1), 1.2 * cm)]))
    st += [capa, Spacer(1, 0.8 * cm),
           P("<b>Assistente para encontrar e explicar patentes da UFRJ</b> (apoio: InovaUFRJ)", "corpo"),
           P("Grupo 4 — disciplina de Inteligência Artificial (EEI005), UFRJ", "corpo"), Spacer(1, 0.5 * cm)]
    st += caixa("leigo", "O que é este documento",
                "Um passo a passo de <b>como o sistema trabalha hoje</b>, escrito para quem não é da área de computação, com caixas "
                "<b>\"Por dentro\"</b> que explicam a parte técnica em linguagem simples.",
                "<b>Situação em 16/11/2026.</b> Tudo foi testado com <b>10 patentes de teste</b>. Os resultados mostram como o sistema se "
                "comporta, mas <b>ainda não são uma avaliação final</b>: isso depende de mais patentes e de perguntas reais.")
    st += [PageBreak()]

    # ---------------- Como ler
    st += H1("Como ler este documento")
    st += caixa("leigo", "Em português claro", "Explicações simples, com analogias do dia a dia. <b>Se você só ler estas caixas, já entende o essencial.</b>")
    st += caixa("tec", "Por dentro (técnico)", "O que acontece por baixo: nomes de programas, números e fórmulas, sempre explicados.")
    st += caixa("exemplo", "Exemplo real", "Números e casos tirados do próprio sistema, com as 10 patentes de teste.")
    st += caixa("cuidado", "Cuidado / limite", "O que o sistema <b>não</b> faz bem, ou o que ainda não foi comprovado.")
    st += caixa("falta", "Ainda não existe", "Peças previstas no projeto que ainda não foram construídas.")

    # ---------------- 1. A ideia
    st += H1("1. A ideia em uma página")
    st += H2("O problema")
    st += [P("A UFRJ tem muitas patentes. Empresas e pesquisadores que querem saber <i>\"a universidade tem alguma tecnologia para isso?\"</i> "
             "raramente conhecem o vocabulário técnico dos documentos. Quem procura \"trem que flutua com ímãs\" precisa chegar a uma patente que "
             "diz \"levitação magnética supercondutora\".")]
    st += H2("A solução, numa analogia")
    st += caixa("leigo", "Em português claro",
                "Imagine uma <b>biblioteca de patentes com um bibliotecário-robô</b>. Você faz a pergunta do seu jeito, em português. O robô "
                "devolve as patentes mais parecidas com o que você descreveu, e mostra o <b>trecho</b> que justifica cada uma.",
                "Para o robô achar as coisas rápido, alguém precisa antes <b>ler, organizar e catalogar</b> cada livro. É isso que as "
                "\"etapas\" deste documento fazem.")
    st += [P("O trabalho tem <b>duas fases</b>, com custos muito diferentes:")]
    st += B(["<b>Preparar</b> (lento, feito <u>uma vez</u> por patente): ler o PDF, limpar, separar em partes, cortar em trechos e montar os índices.",
             "<b>Responder</b> (rápido, a <u>cada pergunta</u>): comparar a pergunta com os trechos já preparados e devolver as melhores patentes."])
    st += figura(fig_fluxo(), 16.5, "Figura 1 — As duas fases do sistema e o que já está pronto.")
    st += caixa("tec", "Por dentro (técnico): o que significa \"RAG\"",
                "RAG vem de <i>Retrieval-Augmented Generation</i>: \"geração aumentada por busca\". Primeiro o sistema <b>busca</b> trechos "
                "relevantes (<i>retrieval</i>); depois, um modelo de linguagem (o Gemini) usa esses trechos para <b>escrever</b> uma resposta "
                "(<i>generation</i>). Assim a resposta se apoia nos documentos reais, em vez de depender da memória do modelo.",
                "<b>Neste projeto, a fase 1 é só a busca (\"descoberta\").</b> A parte de escrever a resposta com o Gemini vem depois.")
    st += H2("O que funciona hoje e o que não funciona")
    st += tabela(["Já funciona", "Ainda não existe"],
                 [["Registrar PDFs, sem duplicar, com tratamento de erros", "Resumo em linguagem simples (etapa 6, depende da chave do Gemini)"],
                  ["Converter, limpar e separar a patente em resumo, descritivo e reivindicações", "Status da patente: concedida, pedido ou extinta (etapa 8, depende do boletim do INPI)"],
                  ["Cortar em trechos e criar dois índices de busca", "Resposta em texto corrido explicando o resultado"],
                  ["Buscar por palavras, por significado ou pelos dois juntos", "Avaliação com perguntas reais e mais patentes (etapa 9: só existe o plano)"]],
                 [0.5, 0.5])

    # ---------------- 2. Passo a passo
    st += H1("2. Passo a passo")
    st += [P("Cada etapa é um programa separado, em <font name='DVM'>src/</font>. Todos podem rodar de novo sem duplicar nada: "
             "só processam o que ainda não foi feito.")]
    st += tabela(["Etapa", "O que faz", "Programa", "Situação"],
                 [["Registro", "recebe o PDF e registra a patente", "gerar_lista_semente.py", "pronta"],
                  ["1. Metadados", "catálogo: número, título, datas, titulares", "db.py", "parcial"],
                  ["2. PDF → texto", "converte o PDF em texto", "s02_pdf_to_md.py", "pronta"],
                  ["3. Limpeza", "tira sujeira do texto", "s03_limpeza.py", "pronta"],
                  ["4. Seções", "separa resumo, descritivo, reivindicações", "s04_secoes.py", "pronta"],
                  ["5. Trechos", "corta em pedaços de ~300 palavras", "s05_chunks.py", "pronta"],
                  ["6. Resumo simples", "explica a patente para leigos (Gemini)", "—", "não iniciada"],
                  ["7. Índices e busca", "monta os índices e responde perguntas", "s07_indices.py, embeddings.py, buscar.py", "pronta*"],
                  ["8. Status (RPI)", "concedida, pedido ou extinta", "—", "não iniciada"],
                  ["9. Avaliação", "mede se o sistema acerta", "só o plano (docs/avaliacao.md)", "só o plano"]],
                 [0.19, 0.38, 0.27, 0.16])
    st += [P("* Pronta com o modelo B (BGE-M3). Falta comparar com o modelo A (embedding do Gemini), que depende da chave do grupo.", "peq"), Spacer(1, 6)]

    # ---- Registro
    st += H2("Passo 0 — Registro do PDF")
    st += caixa("leigo", "Em português claro",
                "É a <b>caixa de entrada</b> da biblioteca. Você deixa o PDF na pasta <font name='DVM'>pdf_nao_lido</font>. O sistema abre a "
                "capa, copia o <b>número do pedido</b> (o \"RG\" da patente), o título, as datas e os titulares, e coloca o PDF na pasta "
                "<font name='DVM'>pdf_lido</font>. Se algo estiver errado, o PDF vai para a pasta <font name='DVM'>pdf_erro</font>, com o motivo anotado.")
    st += figura(fig_capa_pdf(), 11.5, "Figura 2 — A parte de cima da primeira página de uma patente real (BR 10 2022 015282-9). Dela saem os campos numerados do INPI.")
    st += caixa("tec", "Por dentro (técnico)",
                "• A capa dos PDFs do INPI tem <b>campos numerados</b>: (21) número do pedido, (22) data de depósito, (54) título, (51) classificação IPC, "
                "(71) depositantes, (72) inventores, (57) resumo. O programa lê esses campos.",
                "• O número vem <b>do próprio PDF</b>, nunca do nome do arquivo (que pode estar errado), e é padronizado: "
                "<font name='DVM'>BR 10 2020 013081-1</font> vira <font name='DVM'>BR1020200130811</font>.",
                "• Para saber se um PDF <b>já foi registrado</b>, usa-se uma <b>impressão digital</b> (hash SHA-256): uma sequência de 64 caracteres que "
                "muda se qualquer byte do arquivo mudar. Dois arquivos iguais têm a mesma impressão, mesmo com nomes diferentes.",
                "• Tipos de erro que levam o PDF para <font name='DVM'>pdf_erro</font>: arquivo ilegível, sem texto (provável escaneado), sem número de pedido, "
                "sem título, sem data de depósito, sem titulares, nome divergente, nome em conflito e já registrado.",
                "• Trava de segurança: se a lista sumir mas houver PDFs em <font name='DVM'>pdf_lido</font>, o programa <b>para</b> em vez de registrar tudo de novo.")
    st += caixa("exemplo", "Exemplo real",
                "Num teste, 10 PDFs que já estavam registrados foram colocados de volta na caixa de entrada. O sistema reconheceu as 10 duplicatas "
                "e as mandou para <font name='DVM'>pdf_erro/ja_registrado</font>, sem criar nenhuma linha nova na lista.")

    # ---- Etapa 1
    st += H2("Etapa 1 — Metadados (o catálogo)")
    st += caixa("leigo", "Em português claro",
                "É a <b>ficha catalográfica</b> de cada livro: número, título, datas, quem criou. A ficha fica em um banco de dados, uma espécie de "
                "planilha organizada que vários programas consultam.")
    st += caixa("falta", "Ainda não existe",
                "A lista usada hoje é <b>provisória</b>: foi montada lendo a capa dos 10 PDFs. A lista oficial da InovaUFRJ (que define quais patentes "
                "entram) e os dados do INPI (data de concessão, link) ainda não chegaram.")

    # ---- Etapa 2
    st += H2("Etapa 2 — Do PDF ao texto")
    st += caixa("leigo", "Em português claro",
                "O PDF é como uma <b>foto da página</b>: o computador vê onde estão as letras, mas não sabe o que é título, parágrafo ou rodapé. "
                "Um programa \"lê\" a página e devolve um <b>texto organizado</b>, com títulos e parágrafos.")
    st += caixa("tec", "Por dentro (técnico)",
                "• Os PDFs destas patentes têm <b>texto de verdade</b> (não são imagens), então não é preciso OCR (leitura de letras em imagem).",
                "• Foram comparados dois conversores para o formato <b>Markdown</b> (texto simples com marcações de título): "
                "<b>pymupdf4llm</b> (rápido, baseado em regras) e <b>docling</b> (usa modelos de inteligência artificial para entender o layout, e a placa de vídeo).",
                "• O resultado precisa ser comparado, porque cada conversor erra de um jeito: um cola reivindicações vizinhas, outro cria numeração falsa.")
    st += tabela(["Medida (10 patentes)", "pymupdf4llm", "docling"],
                 [["Tempo médio por patente", "6,8 s", "9,1 s"], ["Rodapés \"Petição … pág.\" deixados no texto", "293", "0"],
                  ["Tags de quebra de linha &lt;br&gt; no texto", "350", "0"], ["Marcas de imagem (fáceis de remover)", "0", "127"],
                  ["Reivindicações recuperadas (de 118)", "118", "118"]], [0.5, 0.25, 0.25])
    st += caixa("cuidado", "Cuidado",
                "Depois da limpeza (etapa 3) a diferença quase some: 435.272 contra 429.888 caracteres, só 1,2%. Ainda <b>não dá para dizer qual conversor é o melhor</b>. "
                "O <font name='DVM'>docling</font> não conseguiu ler 11 fórmulas; nesses pontos o conteúdo falta no texto.")

    # ---- Etapa 3
    st += H2("Etapa 3 — Limpeza")
    st += caixa("leigo", "Em português claro",
                "Na conversão sobram \"sujeiras\": o mesmo rodapé repetido em cada página, marcas de imagem, espaços estranhos. Este passo <b>arruma a casa</b> "
                "sem jogar fora nada que seja conteúdo da patente.")
    st += caixa("tec", "Por dentro (técnico): as regras de limpeza",
                "1. Padronizar acentos (Unicode NFC) e trocar espaços \"especiais\" por espaço comum.<br/>"
                "2. Tirar as <b>marcas</b> de figura, mas <b>manter o texto</b> que o conversor colocou dentro dos blocos de \"figura\".<br/>"
                "3. Trocar &lt;br&gt; por espaço.<br/>"
                "4. Tirar rodapés de página e números de página soltos (\"7/10\").<br/>"
                "5. Tirar linhas curtas repetidas em metade das páginas (cabeçalhos).<br/>"
                "6. Hífen no fim da linha: <b>manter o hífen</b> (pode-se, pré-tratamento) e só colar a palavra se ela já existir inteira no documento.<br/>"
                "7. Arrumar espaços e linhas em branco, sem mexer no alinhamento das tabelas.",
                "<b>Regra de ouro:</b> a limpeza <b>nunca pode perder reivindicações</b>. O programa conta as reivindicações antes e depois e se recusa a gravar se o número cair.")
    st += caixa("exemplo", "Exemplo real: dois erros que a limpeza quase cometeu",
                "<b>1.</b> A primeira versão apagava os blocos de \"picture text\". Mas num deles estava o <b>início da reivindicação 6</b> de uma patente: "
                "as reivindicações caíram de 30 para 5, e a trava de segurança barrou a gravação.<br/>"
                "<b>2.</b> A primeira regra de hífen transformava <i>pode-se</i> em <i>podese</i> e <i>pré-tratamento</i> em <i>prétratamento</i> (8 casos, todos errados). "
                "Em português, o hífen no fim da linha costuma ser real.",
                "Resultado final: 118 reivindicações antes e depois, nenhuma palavra legítima perdida.")

    # ---- Etapa 4
    st += H2("Etapa 4 — Separar em seções")
    st += caixa("leigo", "Em português claro",
                "Toda patente tem a mesma estrutura, como um relatório: <b>capa</b>, <b>descrição</b> da invenção, <b>reivindicações</b> (a lista numerada do que a "
                "invenção protege) e <b>resumo</b>. O sistema separa essas partes e marca cada reivindicação como <b>independente</b> (define uma invenção por conta "
                "própria) ou <b>dependente</b> (apenas refina outra).")
    st += caixa("tec", "Por dentro (técnico)",
                "• Ordem encontrada nos PDFs: capa → descritivo → <b>REIVINDICAÇÕES</b> → legendas dos desenhos → <b>RESUMO</b> (última página).",
                "• Os títulos <b>dentro</b> do descritivo variam (\"ESTADO DA TÉCNICA\", \"CAMPO DE INVENÇÃO\", \"DESCRIÇÃO DETALHADA…\"). Por isso o descritivo é definido como "
                "<i>tudo entre o fim da capa e o título REIVINDICAÇÕES</i>, e não por uma lista de títulos.",
                "• As reivindicações são achadas procurando \"1.\", depois \"2.\", depois \"3.\"… <b>dentro do texto</b>, em ordem (os conversores colam ou separam linhas de forma inconsistente). "
                "O trecho termina nas legendas de figura (\"FIG. 1\", \"FIGURAS\").",
                "• <b>Independente</b>: não cita outra reivindicação <b>ou</b> abre uma categoria nova (ex.: \"Método… usando o sistema da reivindicação 1\" é independente, porque é um método, "
                "e não um sistema). Regra escolhida em 16/11/2026.",
                "• Tudo vai para o banco de dados <font name='DVM'>db/inova.sqlite</font>. O que a regra não conseguir resolver vai para uma <b>fila de revisão manual</b> (tabela de falhas).")
    st += caixa("exemplo", "Exemplo real",
                "10 patentes → 10 resumos, 10 descritivos e <b>118 reivindicações</b>, das quais <b>20 independentes</b>. Nenhuma falha. A mesma divisão aplicada ao texto do outro conversor deu as mesmas contagens.")
    st += caixa("cuidado", "Cuidado",
                "Imperfeições aceitas: o resumo de uma patente começa com \"UM VEÍCULO\" (resto do título, que já vem assim no texto), e a última reivindicação de outra termina com "
                "\"(a) (b)\" (restos de legenda). Uma regra baseada na primeira palavra da reivindicação trata \"processo\" e \"método\" como categorias diferentes.")

    # ---- Etapa 5
    st += H2("Etapa 5 — Cortar em trechos")
    st += caixa("leigo", "Em português claro",
                "Um livro inteiro é grande demais para comparar com uma pergunta. Então ele é <b>cortado em pedaços</b> de, no máximo, 300 palavras (cerca de meia página), "
                "sem partir parágrafos ao meio. Pedaços vizinhos <b>repetem</b> umas 50 palavras, para uma ideia não ficar cortada. Cada pedaço recebe uma <b>etiqueta</b> com o número do "
                "pedido, o título e a seção.")
    st += caixa("tec", "Por dentro (técnico)",
                "• Cada reivindicação vira <b>um</b> trecho (é a unidade jurídica). O resumo também é um trecho. O descritivo é cortado em blocos de até 300 palavras.",
                "• A repetição entre blocos usa <b>frases inteiras</b> do fim do bloco anterior, até 50 palavras. Um subtítulo do descritivo (\"ESTADO DA TÉCNICA\") inicia bloco novo, sem repetição.",
                "• O texto do trecho é guardado <b>sem</b> a etiqueta; a etapa 7 junta as duas quando cria o índice.",
                "• <b>300 e 50 são hipóteses</b> a testar na avaliação, não valores finais.",
                "• Se os trechos de uma patente não mudaram, o programa <b>não os regrava</b>. Regravar mudaria os identificadores e apagaria os vetores já calculados.")
    st += codigo("BR 10 2022 015282-9 | SISTEMA OSCILATÓRIO DE GERAÇÃO DE ENERGIA MOVIDO POR FLUXO DE FLUIDO |\n"
                 "Descritivo — BREVE DESCRIÇÃO DAS FIGURAS (parte 4/9)")
    st += [P("↑ Exemplo de <b>etiqueta</b> de um trecho do descritivo: pedido, título, seção e posição.", "peq"), Spacer(1, 6)]
    st += caixa("exemplo", "Exemplo real",
                "10 patentes → <b>385 trechos</b>: 10 de resumo, 118 de reivindicações e 257 do descritivo. Os trechos do descritivo têm mediana de 261 palavras e máximo de 300; "
                "nenhuma frase do descritivo ficou de fora.")

    # ---------------- 3. Passo 7
    st += H1("3. A etapa 7 em detalhe: índices e busca")
    st += [P("É o coração do sistema. Cada trecho entra em <b>dois índices</b> diferentes, e a busca usa um, o outro ou os dois.")]
    st += H2("7a. O índice de palavras")
    st += caixa("leigo", "Em português claro",
                "É o <b>índice remissivo</b> do final de um livro: para cada palavra, uma lista dos trechos onde ela aparece. Como o Ctrl+F, só que em todos os trechos de uma vez. "
                "Palavras raras valem mais que as comuns: \"invenção\" aparece em 119 dos 385 trechos e quase não ajuda; \"levitação\" aparece em 41 e ajuda mais.")
    st += caixa("tec", "Por dentro (técnico)",
                "• Usa o <b>FTS5</b>, o recurso de busca de texto do SQLite. Ignora maiúsculas e acentos (\"cancer\" acha \"câncer\").",
                "• O ranking é o <b>BM25</b>, que combina três ideias: (1) quantas vezes a palavra aparece no trecho (com ganho decrescente); (2) <b>quão rara</b> ela é no acervo inteiro; "
                "(3) trechos curtos pesam mais que longos para a mesma contagem.",
                "• Palavras no cabeçalho do trecho (título, seção) pesam <b>o dobro</b>. Palavras muito comuns (\"de\", \"para\", \"com\") são ignoradas.",
                "• <b>Limitação:</b> não reconhece variações. \"sensor\" (5 trechos) e \"sensores\" (8 trechos) são palavras diferentes. E não conhece sinônimos: \"flutua\" não acha \"levitação\".")
    st += H2("7b. O índice de significado (embeddings)")
    st += caixa("leigo", "Em português claro",
                "Um programa de inteligência artificial lê cada trecho e o transforma em uma <b>lista de 1.024 números</b>: uma espécie de \"endereço\" do <b>sentido</b> do texto. "
                "Trechos que falam de coisas parecidas recebem endereços próximos, <b>mesmo sem palavras em comum</b>. Quando você faz uma pergunta, ela também vira um endereço, "
                "e o sistema procura os trechos que moram mais perto dela.")
    st += figura(fig_mapa_conceitual(), 12.5, "Figura 3 — Ilustração da ideia (pontos inventados). Na realidade o \"mapa\" tem 1.024 dimensões, não 2.")
    st += [P("A seção 4 explica esse modelo, o <b>BGE-M3</b>, com mais detalhes.")]
    st += H2("7c. A busca: três modos")
    st += tabela(["Modo", "Como funciona", "Bom para", "Fraco em"],
                 [["Palavras", "procura as palavras da pergunta nos trechos (BM25)", "termos exatos: \"Inconel 718\", \"Soxhlet\", siglas", "sinônimos e linguagem leiga"],
                  ["Significado", "compara o \"endereço\" da pergunta com o de cada trecho", "linguagem leiga e outras palavras", "termos exatos, nomes, números"],
                  ["Híbrida", "junta as duas listas (fusão RRF)", "equilíbrio entre os dois", "não ganhou do significado nos testes"]],
                 [0.14, 0.34, 0.28, 0.24])
    st += caixa("tec", "Por dentro (técnico): a fusão RRF",
                "RRF significa <i>Reciprocal Rank Fusion</i>. Cada lista dá a cada trecho <b>1 ÷ (60 + posição)</b> pontos, e os pontos das duas listas são somados. "
                "Um trecho em 1º lugar nas duas listas recebe 1/61 + 1/61 = <b>0,0328</b>; em 1º lugar em só uma, <b>0,0164</b>.",
                "Depois, os trechos são agrupados por <b>patente</b>: cada patente recebe a nota do seu melhor trecho, e as melhores aparecem com os trechos que justificam o resultado.")
    st += caixa("cuidado", "Cuidado: a nota não diz se a resposta existe",
                "Como a nota da busca híbrida depende só das <b>posições</b>, uma pergunta sem resposta no acervo (\"remédio para câncer de pele\") recebeu a nota <b>máxima</b> (0,0328). "
                "Na busca por significado, \"receita de bolo de chocolate\" teve nota 0,408, quase igual à de uma pergunta legítima (0,407). "
                "Por isso, <b>não dá para dizer \"não encontrei\" apenas olhando a nota</b>: essa decisão precisará vir de quem lê os trechos (o Gemini).")

    # ---------------- 4. BGE-M3
    st += H1("4. A parte técnica a fundo: o modelo BGE-M3")
    st += H2("O que é")
    st += caixa("leigo", "Em português claro",
                "É um modelo de inteligência artificial com <b>uma única tarefa</b>: transformar um texto em uma lista de números que representa o seu sentido. "
                "Ele <b>não conversa e não escreve</b>. É um \"tradutor de texto para coordenadas\".")
    st += B(["<b>Origem:</b> criado pela BAAI (Beijing Academy of Artificial Intelligence). É aberto, gratuito e roda <b>no seu computador</b> (nenhum texto das patentes sai da máquina).",
             "<b>O nome:</b> <i>M3</i> = <b>M</b>ulti-lingual (mais de 100 idiomas, inclusive português), <b>M</b>ulti-granularity (aceita textos longos, até 8.192 \"pedaços de palavra\") e "
             "<b>M</b>ulti-functionality (tem vários modos de uso; aqui usamos só o principal, o de \"vetores densos\").",
             "<b>Treino:</b> viu milhões de pares de textos que combinam (pergunta e resposta, título e artigo) e foi ajustado para dar números parecidos a textos que combinam. "
             "<b>Nunca viu as patentes da UFRJ.</b>",
             "<b>Tamanho:</b> cerca de 2 GB, baixados uma vez. Cada trecho vira <b>1.024 números</b> (4.096 bytes). Os 385 trechos ocupam cerca de 1,5 MB."])
    st += H2("Como \"perto\" é medido")
    st += caixa("tec", "Por dentro (técnico)",
                "• Cada vetor é <b>normalizado</b>: tem comprimento 1. Medido no banco: 1,0004. Assim, a semelhança entre dois textos (o <b>cosseno</b>, de 0 a 1) é só "
                "<b>multiplicar os 1.024 números dois a dois e somar</b> (produto interno). O computador faz isso para os 385 trechos em fração de segundo.",
                "• Os números isolados <b>não significam nada</b>. O início do vetor de uma reivindicação de trilho magnético: "
                "<font name='DVM'>-0,032  -0,022  -0,031  0,002  -0,005  -0,089  -0,002  0,05 …</font>. O sentido está no <b>conjunto</b>.",
                "• O que vira vetor é <b>etiqueta + texto</b> do trecho, para o título da patente também influenciar o sentido.",
                "• Os vetores ficam na tabela <font name='DVM'>embeddings</font>, junto com o <b>nome do modelo</b> e uma impressão digital do texto: assim, dá para comparar modelos "
                "diferentes no mesmo banco e recalcular só os trechos que mudaram.")
    st += H2("Como ficou rodando no seu computador")
    st += tabela(["Problema", "O que aconteceu", "Solução"],
                 [["Placa de vídeo de 4 GB", "o modelo em precisão normal ocupa 3,5 GB, transborda para a memória comum e fica ~40× mais lento (95,6 s para 32 trechos)",
                   "carregar em <b>meia precisão</b> (números com menos casas decimais): 1,3 GB e 2,4 s. Os vetores ficam praticamente iguais (cosseno ≥ 0,9998)"],
                  ["O Python caía ao importar as bibliotecas", "importar <font name='DVM'>torch</font> antes de <font name='DVM'>sklearn</font> derruba o programa neste ambiente (Windows + Python 3.14)",
                   "importar <font name='DVM'>sklearn</font> primeiro. A correção de raiz seria usar Python 3.11 ou 3.12"],
                  ["Vetores recalculados à toa", "a etapa 5 regravava os trechos e apagava os vetores", "a etapa 5 só regrava o que mudou"]],
                 [0.2, 0.42, 0.38])
    st += caixa("exemplo", "Exemplo real: o que as medidas mostram",
                "• Entre trechos da <b>mesma patente</b>, a semelhança média é <b>0,75</b>; entre patentes <b>diferentes</b>, <b>0,50</b>. O modelo agrupa bem por patente.",
                "• Mas a escala <b>se sobrepõe</b>: entre patentes diferentes, vai de 0,28 a 0,82.",
                "• Um resultado que contraria a intuição: a reivindicação 1 de \"trilho magnético\" é mais parecida com a de \"veículo com esteiras\" (0,63) do que duas patentes de energia "
                "entre si, \"rio\" e \"eólica\" (0,59). O modelo compara a <b>forma do texto</b>, não entende de fato o assunto.",
                "<b>Conclusão:</b> uma semelhança de 0,5 não significa \"relevante\". Ela só serve para <b>ordenar</b>.")

    # ---------------- 5. Resultados
    st += H1("5. O que os testes mostraram")
    st += [P("Foram feitos três conjuntos de perguntas, com a patente certa conhecida. O gráfico mostra em quantas o sistema colocou a <b>patente certa em 1º lugar</b>.")]
    st += figura(fig_acertos(), 14.5, "Figura 4 — Acertos em 1º lugar, por tipo de pergunta e modo de busca.")
    st += B(["<b>O significado é indispensável para linguagem leiga.</b> Com outras palavras, a busca por palavras acertou 2 de 10, e a por significado, 9 de 10. "
             "Em três perguntas, a busca por palavras não achou nada.",
             "<b>As palavras ainda ajudam em termos exatos</b> (nomes de materiais, marcas, siglas, número de pedido).",
             "<b>A híbrida é a mais equilibrada</b>, mas ficou 1 acerto abaixo do significado puro em dois dos três conjuntos. Foi deixada como padrão sem prova forte de que seja a melhor."])
    st += caixa("cuidado", "Limites importantes",
                "• As perguntas foram <b>escritas pelo assistente que construiu o sistema</b>, não por usuários reais.",
                "• São só <b>10 patentes de assuntos bem diferentes</b>: com tão poucas, uma palavra em comum basta para acertar. Os testes mostram o comportamento de cada modo, "
                "mas <b>não provam</b> que o sistema funcionará com centenas de patentes parecidas.",
                "• Perguntas por <b>titular</b> (\"patentes da Vale\") não funcionam em nenhum modo: titulares e inventores ainda não estão nos trechos.")
    sr = fig_semelhanca_real()
    if sr:
        st += [CondPageBreak(9.5 * cm)]   # título, pergunta e gráfico ficam juntos
        st += [P("Um exemplo de busca, com cuidado ao ler", "h2"),
               P("Pergunta: <i>\"comboio suspenso no ar por magnetismo\"</i> (nenhuma dessas palavras está na patente certa).")]
        st += figura(sr, 15.0, "Figura 5 — Semelhança real (com os vetores completos) entre a pergunta e cada patente: a de trilho eletromagnético lidera.")
        st += caixa("cuidado", "Cuidado: mapas em 2 dimensões enganam",
                    "É tentador desenhar os vetores num mapa plano. Mas é só uma \"sombra\" de 1.024 dimensões. Neste mesmo exemplo, a pergunta apareceu <b>longe</b> da patente "
                    "que a busca de fato devolve em 1º lugar. O resultado confiável é o gráfico de barras acima, calculado com os vetores completos.")

    # ---------------- 6. Banco
    st += H1("6. Onde tudo fica guardado")
    st += [P("O banco de dados é um único arquivo, <font name='DVM'>db/inova.sqlite</font> (SQLite), que funciona como uma planilha com várias abas ligadas entre si:")]
    st += tabela(["Tabela", "O que guarda", "Criada pela etapa"],
                 [["patentes", "catálogo: pedido (a chave), título, datas, titulares, IPC", "1"],
                  ["secoes", "resumo, descritivo e reivindicações de cada patente", "4"],
                  ["reivindicacoes", "cada reivindicação, com o número e a marca de independente", "4"],
                  ["falhas", "fila de revisão manual: o que as regras não conseguiram resolver", "4"],
                  ["chunks", "os trechos, com etiqueta, seção e número de palavras", "5"],
                  ["chunks_fts", "índice de palavras (FTS5)", "7"],
                  ["embeddings", "vetores de 1.024 números, por trecho e por modelo", "7"]],
                 [0.2, 0.68, 0.12])
    st += caixa("tec", "Por dentro (técnico): por que rodar de novo não duplica",
                "Cada etapa é <b>idempotente</b>: rodar duas vezes dá o mesmo resultado. O registro usa a impressão digital do arquivo; a etapa 4 apaga e regrava só as linhas "
                "daquela patente numa transação; a etapa 5 não regrava trechos idênticos; a etapa 7 só calcula vetor de trecho novo ou alterado. Se uma regra mudar, refaz-se "
                "apenas aquela etapa (e as seguintes).")

    # ---------------- 7. Falta
    st += H1("7. O que falta")
    st += tabela(["Peça", "O que é", "Depende de"],
                 [["Etapa 6 — Resumo simples", "o Gemini explica cada patente em linguagem comum, sem inventar e sem opinar sobre proteção jurídica", "chave da API do grupo"],
                  ["Modelo A — embedding do Gemini", "comparar com o BGE-M3 e escolher no conjunto de avaliação", "chave da API do grupo"],
                  ["Etapa 8 — Status pela RPI", "concedida, pedido ou extinta, lida do boletim semanal do INPI (nunca de texto gerado por IA)", "acesso ao boletim"],
                  ["Lista-semente oficial", "define quais patentes entram no sistema", "InovaUFRJ"],
                  ["Etapa 9 — Avaliação", "plano em docs/avaliacao.md: ≥ 50 patentes, perguntas reais, conjuntos de ajuste e de teste, métricas como Recall@5 e MRR", "mais PDFs e perguntas reais"],
                  ["Resposta em texto + interface", "o Gemini escreve a resposta a partir dos trechos; tela do protótipo (design \"Encontra\")", "etapas anteriores"]],
                 [0.26, 0.5, 0.24])
    st += caixa("tec", "Por dentro (técnico): como será medido o sucesso",
                "O plano de avaliação separa o erro em camadas (dado, busca, geração) para saber <b>de quem é a culpa</b> quando uma resposta está errada. A métrica principal é o "
                "<b>Recall@5</b>: a patente certa está entre as 5 mostradas? O <b>MRR</b> mede quão alto, em média, ela aparece. O conjunto de perguntas é dividido em \"ajuste\" (70%) e "
                "\"teste\" (30%, usado uma única vez no fim), para os números finais não serem inflados por ajustes feitos olhando o resultado.")

    # ---------------- 8. Glossário
    st += H1("8. Glossário")
    gl = [["BM25", "fórmula clássica de busca por palavras: considera frequência, raridade e tamanho do trecho"],
          ["Chunk (trecho)", "pedaço do texto (até ~300 palavras) que a busca indexa"],
          ["Cosseno / semelhança", "medida de 0 a 1 de quão parecidos são dois vetores"],
          ["Descritivo", "a parte da patente que descreve a invenção em detalhe"],
          ["Embedding / vetor", "lista de números (aqui 1.024) que representa o sentido de um texto"],
          ["FTS5", "recurso de busca de texto do SQLite (o índice de palavras)"],
          ["Hash / sha256", "\"impressão digital\" de um arquivo: muda se qualquer byte mudar"],
          ["Idempotente", "que pode rodar várias vezes com o mesmo resultado, sem duplicar"],
          ["IPC", "classificação internacional de patentes (códigos como F03B 17/06)"],
          ["Lista-semente", "lista oficial das patentes que entram no sistema (da InovaUFRJ)"],
          ["Markdown", "formato de texto simples, com marcações de título e lista"],
          ["OCR", "leitura de letras a partir de imagens (não é necessário aqui)"],
          ["Pedido", "o número da patente (ex.: BR 10 2022 015282-9), a chave de cada uma"],
          ["RAG", "busca de trechos + geração de resposta pelo modelo de linguagem"],
          ["Reivindicação", "item numerado que define o que a invenção protege"],
          ["RPI", "Revista da Propriedade Industrial: boletim semanal do INPI"],
          ["RRF", "fusão de duas listas ordenadas somando 1/(60 + posição)"],
          ["SQLite", "banco de dados em um único arquivo"],
          ["Token", "\"pedaço de palavra\" que o modelo usa para ler texto"]]
    st += tabela(["Termo", "Significado"], gl, [0.24, 0.76])

    # ---------------- 9. Arquivos
    st += H1("9. Onde estão os arquivos")
    st += tabela(["O quê", "Onde"],
                 [["Código de cada etapa", "src/  (gerar_lista_semente.py, s02…s05, s07_indices.py, embeddings.py, buscar.py, db.py)"],
                  ["PDFs", "data/pdf_nao_lido/ (entrada), data/pdf_lido/ (registrados), data/pdf_erro/ (com problema)"],
                  ["Textos convertidos e limpos", "data/md/ e data/md_limpo/ (uma pasta por conversor)"],
                  ["Banco de dados", "db/inova.sqlite"],
                  ["Lista-semente", "lista_semente.csv"],
                  ["Painel de números e comparações", "notebooks/painel_inova.ipynb"],
                  ["Passo a passo de uma patente (com busca)", "notebooks/workflow.ipynb"],
                  ["Perguntas de teste", "tests/perguntas_rascunho.csv, tests/perguntas_parafrase.csv"],
                  ["Plano de avaliação", "docs/avaliacao.md"],
                  ["Decisões e lições do projeto", "CLAUDE.md"]],
                 [0.32, 0.68])
    st += [Spacer(1, 4), P("Os dois cadernos (<i>notebooks</i>) abrem no Jupyter e deixam você ver cada etapa funcionando e fazer perguntas ao sistema. "
                           "O <b>workflow</b> acompanha uma patente do começo ao fim; o <b>painel</b> mostra os números e as comparações.", "corpo")]
    return st


# ---------------------------------------------------------------- montagem
def rodape(canvas, doc):
    canvas.saveState()
    canvas.setFont("DV", 7.5); canvas.setFillColor(colors.HexColor("#777777"))
    canvas.drawString(2 * cm, 1.2 * cm, "INOVA-RAG — como o sistema funciona (guia para leigos)")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"página {doc.page}")
    canvas.setStrokeColor(colors.HexColor("#dddddd")); canvas.line(2 * cm, 1.55 * cm, A4[0] - 2 * cm, 1.55 * cm)
    canvas.restoreState()


def main():
    doc = SimpleDocTemplate(str(SAIDA), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2.0 * cm,
                            title="INOVA-RAG — como o sistema funciona (guia para leigos)", author="Grupo 4 — EEI005, UFRJ",
                            subject="Explicação passo a passo do pipeline de dados e da busca")
    doc.build(conteudo(), onFirstPage=lambda c, d: None, onLaterPages=rodape)
    print("ok", SAIDA)


if __name__ == "__main__":
    main()
