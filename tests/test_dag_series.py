import ast
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_dag_diaria_e_mensal():
    with open(os.path.join(RAIZ, "dags", "mi_series.py"), encoding="utf-8") as f:
        s = f.read()
    ast.parse(s)
    assert '("series_diarias", "D", "15 12 * * 1-5")' in s
    assert '("series_mensais", "M", "30 12 5,10,15 * *")' in s
    assert "coletar_series(frequencia)" in s and "catchup=False" in s
