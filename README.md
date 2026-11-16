# INOVA-RAG

Assistente em português para **encontrar e explicar patentes da UFRJ** (apoio: InovaUFRJ).
Projeto do Grupo 4 — disciplina de Inteligência Artificial (EEI005), UFRJ.

Este repositório tem o **pipeline de dados** (PDF → texto → seções → trechos → índices de busca), a **busca**
(por palavras, por significado e híbrida), os **notebooks** e o **protótipo da interface** (`frontend/`, ainda com dados fictícios).

> Decisões do projeto, lições aprendidas e o estado detalhado de cada etapa estão no **[`CLAUDE.md`](CLAUDE.md)**.
> Para entender o sistema sem ser da área: `docs/INOVA-RAG_explicacao_leigos.pdf`.

## Estado (16/11/2026)

| Etapa | Situação |
|---|---|
| Registro de PDFs, 2. PDF → texto, 3. Limpeza, 4. Seções, 5. Trechos | pronto |
| 7. Índices e busca (palavras + vetor BGE-M3) | pronto; falta comparar com embedding por API |
| 1. Metadados oficiais, 6. Resumo simples, 8. Status pela RPI | **não** feitos (dependem da lista da InovaUFRJ, de chave de API e do acesso à RPI) |
| 9. Avaliação | só o plano (`docs/avaliacao.md`) |

Tudo foi validado com **10 patentes de teste**. Os resultados mostram o comportamento, mas **não são uma avaliação final**.

## Como o sistema funciona (resumo)

```
PDF → registro → texto → limpeza → seções → trechos → índices (palavras + vetores) → busca
```
Cada etapa é um programa em `src/` e pode rodar de novo sem duplicar nada.

## Estrutura

```
src/                 etapas do pipeline, busca (buscar.py) e acesso ao banco (db.py)
sql/                 esquema do Supabase (tabelas, vetores, regras de segurança) e funções de leitura
colab/               notebooks do Colab (só leitura) e o gerador deles
notebooks/           gerar_painel.py, gerar_workflow.py (geram os notebooks) e limpar_saidas.py
tests/               perguntas de teste (escritas pelo assistente: servem só para ver o comportamento)
docs/                plano de avaliação e guia para leigos
frontend/            protótipo da interface "Encontra" (React + Vite)
data/, db/, logs/    DADOS locais: ficam FORA do git
```

## Primeiros passos

1. **Python.** Desenvolvido em Python 3.14 no Windows. Se for instalar o PyTorch do zero, Python 3.11 ou 3.12 costuma
   ser mais tranquilo (não testado por nós). Crie um ambiente virtual:
   ```bash
   python -m venv .venv
   ```
   Ative-o (`.venv\Scripts\activate` no Windows; `source .venv/bin/activate` no Linux/macOS).
2. **Dependências.**
   ```bash
   python -m pip install -r requirements.txt
   ```
   Para só consultar e fazer perguntas (sem processar PDFs): `requirements-leitura.txt`.
3. **Segredos.** Copie `env.exemplo` para `.env` e preencha o `DATABASE_URL` (instruções dentro do arquivo).
   O `.env` já está no `.gitignore`. **Nunca** o envie por chat, e-mail nem dentro de um `.zip`.
4. **Rodar o pipeline** (PDFs novos em `data/pdf_nao_lido/`):
   ```bash
   python src/gerar_lista_semente.py
   python src/s02_pdf_to_md.py
   python src/s03_limpeza.py --conversor todos
   python src/s04_secoes.py
   python src/s05_chunks.py
   python src/s07_indices.py --vetores
   ```
5. **Perguntar ao sistema:**
   ```bash
   python src/buscar.py "trem que flutua com ímãs"
   ```

## Banco de dados

O banco no **Supabase** (PostgreSQL + pgvector) é o destino dos dados. **Hoje** o pipeline ainda grava no SQLite local
(`db/inova.sqlite`, fora do git) e `src/s10_publicar_supabase.py` **copia** tudo para o Supabase (espelho de leitura).
A mudança para o Supabase como banco oficial está planejada (ver `CLAUDE.md`).

```bash
python src/s10_publicar_supabase.py --testar          # só confere a conexão
python src/s10_publicar_supabase.py                    # publica (apaga e recria o espelho)
```
Só **uma pessoa** deve publicar, porque cada publicação substitui todo o conteúdo do Supabase.

## Notebooks

- `notebooks/workflow.ipynb`: acompanha **uma patente** por todas as etapas e deixa fazer perguntas.
- `notebooks/painel_inova.ipynb`: painel com números e comparações.

- `colab/1_explorar.ipynb` e `colab/2_buscar.ipynb`: **somente leitura**, para rodar no Google Colab e ler do Supabase
  (explorar os dados; fazer perguntas). Passo a passo em [`colab/LEIAME.md`](colab/LEIAME.md). Gerados por `python colab/gerar_colab.py`.

Os notebooks são **gerados** (`python notebooks/gerar_painel.py`, `python notebooks/gerar_workflow.py`): **edite os geradores,
não o `.ipynb`**. Antes de commitar um notebook que você executou, remova as saídas (elas guardam caminhos do seu computador):
```bash
python notebooks/limpar_saidas.py
```

## Regras que valem para todo o projeto

- **O status da patente (pedido, concedida, extinta) só pode vir da RPI** (boletim semanal do INPI), nunca de texto gerado por IA.
- A limpeza do texto **nunca pode perder reivindicações** (o programa recusa gravar se perder).
- Tamanho e sobreposição dos trechos (300 e 50 palavras) são **hipóteses** a testar na avaliação.
- O LLM de geração será a **API da OpenAI** (decisão de 16/11/2026; o plano original citava o Gemini).

## Segurança

- Nunca coloque no git, em chat ou em arquivo compartilhado: senha do banco, chaves `sb_secret_…`, chaves de API, o `.env`.
- Colegas que só consultam devem receber **somente leitura** (endereço do projeto + chave `publishable`), nunca a senha do banco.
- Se uma senha vazar, **troque-a** no painel do Supabase e atualize o seu `.env`.

## Como contribuir

- Trabalhe em um **branch** (`git switch -c minha-mudanca`) e abra um *pull request*; mantenha a `main` estável.
- Commits pequenos, com mensagem que diga **o que** e **por quê**.
- Mudou o esquema do banco? Atualize `sql/` e avise o grupo.
- Dados, PDFs e bancos locais **não** são versionados.
