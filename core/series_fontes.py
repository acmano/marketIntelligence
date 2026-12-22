"""
Leitores das series gratuitas e sem chave (MKI-34): World Bank Pink Sheet (xlsx), FRED (CSV),
BCB SGS (JSON) e Comex Stat (JSON). Cada leitor devolve {codigo: [(data, valor)]} para os codigos
pedidos; codigo que o provedor nao traz fica de fora. Sem banco aqui. Compativel com Python 3.8+
"""

import csv
import io
import re
import zipfile
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple
from xml.etree import ElementTree

Valores = List[Tuple[date, float]]

TIMEOUT = 90
DESDE = date(2015, 1, 1)
PINK_PAGINA = "https://www.worldbank.org/en/research/commodity-markets"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"
BCB_SGS = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.%s/dados"
COMEX = "https://api-comexstat.mdic.gov.br/general"
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _numero(texto):
    # type: (Optional[str]) -> Optional[float]
    try:
        return float(texto)
    except (TypeError, ValueError):
        return None  # "...", "." ou vazio = sem dado no mes


def _celulas(linha, textos):
    celulas = {}
    for c in linha.findall(_NS + "c"):
        v = c.find(_NS + "v")
        if v is not None:
            coluna = re.match("[A-Z]+", c.get("r")).group()
            celulas[coluna] = textos[int(v.text)] if c.get("t") == "s" else v.text
    return celulas


def ler_pink_sheet(conteudo, codigos, desde=DESDE):
    # type: (bytes, List[str], date) -> Dict[str, Valores]
    """Aba 'Monthly Prices': o codigo e o cabecalho da coluna; a linha e 'AAAAMmm'."""
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        textos = ["".join(t.text or "" for t in si.iter(_NS + "t"))
                  for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml"))]
        livro = z.read("xl/workbook.xml").decode("utf-8")
        rid = re.search(r'name="Monthly Prices"[^>]*r:id="([^"]+)"', livro).group(1)
        rels = ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        alvo = next(r.get("Target") for r in rels if r.get("Id") == rid)
        folha = ElementTree.fromstring(z.read("xl/" + alvo.lstrip("/").replace("xl/", "")))
    colunas = {}  # type: Dict[str, str]
    saida = {}  # type: Dict[str, Valores]
    for linha in folha.iter(_NS + "row"):
        celulas = _celulas(linha, textos)
        mes = re.match(r"^(\d{4})M(\d{2})$", celulas.get("A", ""))
        if not mes:
            if not colunas:
                colunas = {k: v.strip() for k, v in celulas.items() if v.strip() in codigos}
            continue
        data = date(int(mes.group(1)), int(mes.group(2)), 1)
        if data < desde:
            continue
        for coluna, codigo in colunas.items():
            valor = _numero(celulas.get(coluna))
            if valor is not None:
                saida.setdefault(codigo, []).append((data, valor))
    return saida


def url_pink_sheet(html):
    # type: (str) -> str
    """O endereco do xlsx muda todo ano: vem da pagina de commodities do Banco Mundial."""
    achado = re.search(r'https://[^"\']*CMO-Historical-Data-Monthly\.xlsx', html)
    if not achado:
        raise ValueError("Link do Pink Sheet nao encontrado na pagina do Banco Mundial")
    return achado.group(0)


def ler_fred(texto, desde=DESDE):
    # type: (str, date) -> Valores
    linhas = list(csv.reader(io.StringIO(texto)))
    if not linhas or linhas[0][0] != "observation_date":
        raise ValueError("Resposta do FRED nao e o CSV esperado")
    pares = [(datetime.strptime(l[0], "%Y-%m-%d").date(), _numero(l[1])) for l in linhas[1:] if l]
    return [(d, v) for d, v in pares if v is not None and d >= desde]


def ler_bcb(itens):
    # type: (List[dict]) -> Valores
    pares = [(datetime.strptime(i["data"], "%d/%m/%Y").date(), _numero(i["valor"])) for i in itens]
    return [(d, v) for d, v in pares if v is not None]


def ler_comex(resposta):
    # type: (dict) -> Dict[str, Valores]
    """Preco medio por NCM e mes: FOB (US$) / peso (kg)."""
    saida = {}  # type: Dict[str, Valores]
    for i in resposta["data"]["list"]:
        fob, kg = _numero(i.get("metricFOB")), _numero(i.get("metricKG"))
        if fob and kg:
            data = date(int(i["year"]), int(i["monthNumber"]), 1)
            saida.setdefault(i["coNcm"], []).append((data, round(fob / kg, 6)))
    return {k: sorted(v) for k, v in saida.items()}


def _get(sessao, url, **params):
    r = sessao.get(url, params=params or None, timeout=TIMEOUT)
    r.raise_for_status()
    return r


def buscar_pinksheet(sessao, codigos, hoje):
    url = url_pink_sheet(_get(sessao, PINK_PAGINA).text)
    return ler_pink_sheet(_get(sessao, url).content, codigos)


def buscar_fred(sessao, codigos, hoje):
    return {c: ler_fred(_get(sessao, FRED_CSV, id=c).text) for c in codigos}


def buscar_bcb(sessao, codigos, hoje):
    # series diarias do SGS aceitam no maximo 10 anos por consulta
    inicio = date(hoje.year - 9, 1, 1).strftime("%d/%m/%Y")
    return {c: ler_bcb(_get(sessao, BCB_SGS % c, formato="json", dataInicial=inicio,
                            dataFinal=hoje.strftime("%d/%m/%Y")).json()) for c in codigos}


def buscar_comexstat(sessao, codigos, hoje):
    corpo = {"flow": "import", "monthDetail": True,
             "period": {"from": DESDE.strftime("%Y-%m"), "to": hoje.strftime("%Y-%m")},
             "filters": [{"filter": "ncm", "values": list(codigos)}],
             "details": ["ncm"], "metrics": ["metricFOB", "metricKG"]}
    r = sessao.post(COMEX, json=corpo, timeout=TIMEOUT)
    r.raise_for_status()
    return ler_comex(r.json())


BUSCADORES = {"pinksheet": buscar_pinksheet, "fred": buscar_fred,
              "bcb": buscar_bcb, "comexstat": buscar_comexstat}
