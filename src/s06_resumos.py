"""Etapa 6 - Resumo em linguagem simples (LLM), 1 por patente.

Lê o RESUMO e a 1ª REIVINDICAÇÃO de cada patente (já no banco, etapas 4 e 5) e pede ao Claude Haiku um texto
curto para quem não é da área. Grava em `resumos` com o modelo e a versão do prompt, para a InovaUFRJ
revisar uma amostra e para regerar só o que ficou desatualizado.

Regras (CLAUDE.md): sem inventar; sem opinar sobre alcance jurídico; status (concedida/pedido/extinta)
NUNCA vem daqui, só da RPI (etapa 8). Por isso o texto gerado é rejeitado se mencionar status.

Idempotente: pula a patente se já existe resumo com o mesmo modelo, a mesma versão do prompt e a mesma
entrada. `--forcar` regera tudo. Falhas vão para a tabela `falhas` (etapa "s06") e o programa segue.
Gasta a API: use `--dry-run` (só mostra o que faria) ou INOVA_LLM=falso para testar sem custo.
O prompt vem do notebook (única fonte): variáveis INOVA_PROMPT_RESUMO e INOVA_PROMPT_RESUMO_VERSAO.

Uso:  python src/s06_resumos.py [--pedido BR...] [--limite 3] [--forcar] [--dry-run]
"""
import argparse
import hashlib
import os
import re
import sys

import db
import llm      # também lê o .env (INOVA_BANCO, ANTHROPIC_API_KEY)

MAX_RESUMO, MAX_REIVINDICACAO = 3000, 1500          # caracteres enviados ao LLM (limita custo e ruído)
PALAVRAS_MIN, PALAVRAS_MAX = 15, 110

# O PROMPT NÃO MORA AQUI: a única fonte é a célula "Prompt do resumo" do colab/3_pipeline.ipynb (passo 9b), que
# entrega o texto e a versão por duas variáveis de ambiente. Sem elas, o programa para (nunca usa um prompt "reserva").
SISTEMA = None          # preenchidos por carregar_prompt()
VERSAO_PROMPT = None
VAR_PROMPT, VAR_VERSAO = "INOVA_PROMPT_RESUMO", "INOVA_PROMPT_RESUMO_VERSAO"


def carregar_prompt() -> None:
    """Lê o prompt (e a versão) que o notebook colocou no ambiente. Para o programa se faltar."""
    global SISTEMA, VERSAO_PROMPT
    SISTEMA = (os.environ.get(VAR_PROMPT) or "").strip()
    VERSAO_PROMPT = (os.environ.get(VAR_VERSAO) or "").strip()
    if not SISTEMA or not VERSAO_PROMPT:
        sys.exit("O prompt do resumo não foi definido. Rode antes a célula \"Prompt do resumo\" do passo 9b do "
                 f"colab/3_pipeline.ipynb (ela preenche {VAR_PROMPT} e {VAR_VERSAO}).")

RE_STATUS = re.compile(r"\b(concedid[ao]s?|indeferid[ao]s?|arquivad[ao]s?|extint[ao]s?|em (?:análise|exame))\b", re.I)


def tabela_existe(con) -> bool:
    try:
        con.execute("SELECT 1 FROM resumos LIMIT 0")
        return True
    except Exception:
        con.rollback()      # no PostgreSQL um erro "estraga" a transação até o rollback
        return False


def montar_mensagem(titulo: str, resumo: str, reivindicacao: str) -> str:
    partes = [f"TÍTULO: {titulo}", f"RESUMO DO DOCUMENTO:\n{resumo[:MAX_RESUMO]}"]
    if reivindicacao:
        partes.append(f"1ª REIVINDICAÇÃO:\n{reivindicacao[:MAX_REIVINDICACAO]}")
    return "\n\n".join(partes)


def validar(texto: str) -> str:
    """Confere o texto do LLM; devolve limpo ou levanta ValueError (vira linha em `falhas`)."""
    t = " ".join(texto.split()).strip('"“” ')
    n = len(t.split())
    if not PALAVRAS_MIN <= n <= PALAVRAS_MAX:
        raise ValueError(f"resumo com {n} palavras (esperado {PALAVRAS_MIN}-{PALAVRAS_MAX})")
    achou = RE_STATUS.search(t)
    if achou:
        raise ValueError(f'menciona status ("{achou.group(0)}"): status só vem da RPI')
    return t


def entradas(con, pedido: str | None):
    sql = """SELECT p.pedido, p.titulo, s.texto AS resumo,
                    (SELECT r.texto FROM reivindicacoes r WHERE r.pedido = p.pedido AND r.numero = 1) AS reiv1
             FROM patentes p JOIN secoes s ON s.pedido = p.pedido AND s.tipo = 'resumo'"""
    if pedido:
        return con.execute(sql + " WHERE p.pedido = ?", (pedido,)).fetchall()
    return con.execute(sql + " ORDER BY p.pedido").fetchall()


def gravar(con, pedido: str, texto: str, modelo: str, entrada_hash: str) -> None:
    with con:
        con.execute(
            """INSERT INTO resumos (pedido, texto, modelo, versao_prompt, entrada_hash, data) VALUES (?,?,?,?,?,?)
               ON CONFLICT (pedido) DO UPDATE SET texto = excluded.texto, modelo = excluded.modelo,
                   versao_prompt = excluded.versao_prompt, entrada_hash = excluded.entrada_hash,
                   revisado = FALSE, data = excluded.data""",
            (pedido, texto, modelo, VERSAO_PROMPT, entrada_hash, db.agora()))


def registrar_falha(con, pedido: str, erro: str) -> None:
    with con:
        con.execute("INSERT INTO falhas (pedido, etapa, erro, data) VALUES (?,?,?,?)",
                    (pedido, "s06", erro[:500], db.agora()))


def criar_tabela() -> int:
    """Cria a tabela `resumos` no Supabase a partir de sql/resumos.sql (idempotente). No SQLite ela já nasce sozinha."""
    con = db.conectar()
    if not db.eh_postgres(con):
        print("Banco local (SQLite): a tabela `resumos` é criada automaticamente. Nada a fazer.")
        return 0
    con.executar_script((db.lista.RAIZ / "sql" / "resumos.sql").read_text(encoding="utf-8"))
    con.close()
    con = db.conectar()                 # confere numa conexão NOVA (a que gravou pode enganar)
    ok = tabela_existe(con)
    con.close()
    print("Tabela `resumos` pronta no Supabase." if ok else "Rodei o SQL, mas a tabela não apareceu: confira os privilégios.")
    return 0 if ok else 1


def mostrar_prompt(con, pedido: str | None) -> int:
    """Mostra o prompt completo (instruções + a mensagem de uma patente de exemplo). Não chama o LLM."""
    print(f"=== INSTRUÇÕES FIXAS (SISTEMA) - versão do prompt: {VERSAO_PROMPT} ===\n")
    print(SISTEMA)
    print(f"\n=== REGRAS DO VALIDADOR (aplicadas ao texto que o modelo devolver) ===")
    print(f"- de {PALAVRAS_MIN} a {PALAVRAS_MAX} palavras\n- não pode mencionar status (concedida, indeferida, arquivada, extinta, em análise/exame)")
    print(f"\n=== LIMITES DE ENTRADA === resumo até {MAX_RESUMO} caracteres; 1ª reivindicação até {MAX_REIVINDICACAO}")
    exemplo = entradas(con, pedido)[:1]
    if exemplo:
        r = exemplo[0]
        print(f"\n=== MENSAGEM DE EXEMPLO (patente {r['pedido']}) ===\n")
        print(montar_mensagem(r["titulo"] or r["pedido"], r["resumo"], r["reiv1"] or ""))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pedido", help="processa só este pedido")
    ap.add_argument("--limite", type=int, help="gera no máximo N resumos nesta execução (controla o gasto)")
    ap.add_argument("--forcar", action="store_true", help="regera mesmo os que estão em dia")
    ap.add_argument("--dry-run", action="store_true", help="não chama o LLM nem grava; mostra o que faria")
    ap.add_argument("--criar-tabela", action="store_true", help="cria a tabela `resumos` no Supabase (uma vez) e sai")
    ap.add_argument("--mostrar-prompt", action="store_true", help="mostra o prompt completo e sai (não chama o LLM)")
    args = ap.parse_args(argv)

    if args.criar_tabela:
        return criar_tabela()
    carregar_prompt()
    con = db.conectar()
    if args.mostrar_prompt:
        return mostrar_prompt(con, args.pedido)
    if not tabela_existe(con):
        print("A tabela `resumos` não existe neste banco. Crie com:  python src/s06_resumos.py --criar-tabela\n"
              "(no Colab: célula \"Criar a tabela resumos\" do passo 9b).")
        return 1
    modelo = llm.modelo_ativo()
    existentes = {r["pedido"]: (r["modelo"], r["versao_prompt"], r["entrada_hash"])
                  for r in con.execute("SELECT pedido, modelo, versao_prompt, entrada_hash FROM resumos")}
    linhas = entradas(con, args.pedido)
    if not linhas:
        print("Nenhuma patente com resumo no banco (rode as etapas 4 e 5 antes).")
        return 1

    gerados = pulados = falhas = 0
    for r in linhas:
        msg = montar_mensagem(r["titulo"] or r["pedido"], r["resumo"], r["reiv1"] or "")
        h = hashlib.sha256(msg.encode("utf-8")).hexdigest()
        if not args.forcar and existentes.get(r["pedido"]) == (modelo, VERSAO_PROMPT, h):
            pulados += 1
            continue
        if args.limite is not None and gerados + falhas >= args.limite:
            break
        if args.dry_run:
            print(f"  [dry-run] {r['pedido']}: enviaria {len(msg)} caracteres a {modelo} (prompt {VERSAO_PROMPT})")
            gerados += 1
            continue
        try:
            texto = validar(llm.completar(SISTEMA, msg))
            gravar(con, r["pedido"], texto, modelo, h)
            gerados += 1
            print(f"  {r['pedido']}  ok: {texto[:110]}...")
        except Exception as e:
            falhas += 1
            registrar_falha(con, r["pedido"], f"{type(e).__name__}: {e}")
            print(f"  {r['pedido']}  FALHOU: {e}")
    verbo = "a gerar" if args.dry_run else "gerado(s)"
    print(f"{gerados} {verbo}, {pulados} já em dia, {falhas} falha(s)  [{modelo}, prompt {VERSAO_PROMPT}]")
    return 0 if falhas == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
