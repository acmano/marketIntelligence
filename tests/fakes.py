"""Banco falso para testar os repositorios sem PostgreSQL: registra o SQL e devolve linhas prontas."""

from contextlib import contextmanager


class Cursor:
    def __init__(self, banco):
        self.banco = banco
        self.description = None
        self._linhas = []
        self.rowcount = 0

    def execute(self, sql, params=None):
        self.banco.execucoes.append((sql, params))
        if self.banco.respostas:
            cols, linhas = self.banco.respostas.pop(0)
            self.description = [(c,) for c in cols]
            self._linhas = list(linhas)
        else:
            self.description = None
            self._linhas = []

    def fetchall(self):
        return self._linhas

    def fetchone(self):
        return self._linhas[0] if self._linhas else None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Conexao:
    def __init__(self, banco):
        self.banco = banco

    def cursor(self):
        return Cursor(self.banco)

    def commit(self):
        self.banco.commits += 1

    def rollback(self):
        pass


class Banco:
    """`respostas`: lista de (colunas, linhas), consumida uma por execute() na ordem."""

    def __init__(self, respostas=None):
        self.respostas = list(respostas or [])
        self.execucoes = []
        self.commits = 0

    @contextmanager
    def get_conn(self):
        yield Conexao(self)

    @property
    def sqls(self):
        return [" ".join(s.split()) for s, _ in self.execucoes]
