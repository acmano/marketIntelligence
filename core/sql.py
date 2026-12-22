"""
Carregador de arquivos .sql de core/queries (nunca SQL dentro de .py).

Cada consulta e dividida em dois arquivos: <nome>-projecao.sql (SELECT ... FROM / INSERT ...)
e <nome>-filtro.sql (WHERE / GROUP BY / ON CONFLICT ...). `consulta(nome)` concatena os dois;
`arquivo(nome)` le um arquivo unico. Compativel com Python 3.8+
"""

import os
from typing import Dict

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "queries")
_cache = {}  # type: Dict[str, str]


def arquivo(nome):
    # type: (str) -> str
    """Conteudo de queries/<nome>.sql (em cache)."""
    if nome not in _cache:
        with open(os.path.join(PASTA, nome + ".sql"), encoding="utf-8") as f:
            _cache[nome] = f.read().strip()
    return _cache[nome]


def consulta(nome):
    # type: (str) -> str
    """queries/<nome>-projecao.sql + queries/<nome>-filtro.sql."""
    return arquivo(nome + "-projecao") + "\n" + arquivo(nome + "-filtro")
