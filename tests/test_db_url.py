"""Testes do conserto do DATABASE_URL e da proteção da senha (sem rede e sem credenciais reais).
Rodar:  python tests/test_db_url.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import db  # noqa: E402

CERTO = "postgresql://postgres.proj:SenhaFalsa%2399@host:5432/postgres"


def test_limpar_url():
    assert db.limpar_url(CERTO) == CERTO
    assert db.limpar_url("//postgres.proj:SenhaFalsa%2399@host:5432/postgres") == CERTO       # 'postgresql:' sumiu
    assert db.limpar_url("DATABASE_URL=" + CERTO) == CERTO                                      # nome colado junto
    assert db.limpar_url('  "' + CERTO + '"  ') == CERTO                                        # aspas e espaços
    assert db.limpar_url("DATABASE_URL = '" + CERTO + "'\n") == CERTO
    assert db.limpar_url("=" + CERTO) == CERTO                                                  # DATABASE_URL== no .env


def test_sem_senha_em_erro_de_sintaxe():
    msg = db.sem_senha('missing "=" after "//postgres.proj:SenhaFalsa%2399@host:5432/db"', "lixo")
    assert "SenhaFalsa" not in msg and "2399" not in msg and "***" in msg


def test_conexao_que_falha_nao_vaza_a_senha():
    try:
        db.PgConexao("postgresql://postgres.proj:SenhaFalsa%2399@host-que-nao-existe.invalid:5432/postgres")
    except RuntimeError as e:
        assert "SenhaFalsa" not in str(e) and "%2399" not in str(e)
    else:
        raise AssertionError("era para falhar")


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            f()
            print("OK  ", nome)
