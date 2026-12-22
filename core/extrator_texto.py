"""
Extrai o corpo de uma materia a partir do HTML da pagina (sem menu, rodape nem propaganda) e
reconhece paywall / bloqueio anti-robo. So BeautifulSoup + lxml (ja instalados). Estrategia:
  1. JSON-LD (schema.org NewsArticle.articleBody), quando o site publica o corpo completo;
  2. DOM: remove o que e ruido, escolhe o menor container (article, main, itemprop=articleBody,
     classes de corpo) que concentra os paragrafos e junta os <p> de texto real.
Fica com o mais longo dos dois. Compativel com Python 3.8+
"""

import json
import re
from typing import Any, Dict, List, NamedTuple, Optional

from bs4 import BeautifulSoup

MIN_CHARS = 600          # abaixo disso nao e uma materia completa
MAX_CHARS = 30000        # teto guardado por materia
MIN_PARAGRAFO = 40       # <p> menores que isso sao legenda/menu

_RUIDO_TAGS = ["script", "style", "noscript", "nav", "header", "footer", "aside", "form",
               "iframe", "svg", "button", "figcaption", "template", "select"]
_RUIDO_CLASSE = re.compile(
    r"(^|[-_ ])(comment|comments|share|social|newsletter|related|recommend|promo|advert|ad|ads|"
    r"cookie|banner|sidebar|menu|footer|subscribe|subscription|breadcrumb|tags|toolbar|"
    r"paywall|signup|outbrain|taboola|byline-share|author-bio|more-stories)([-_ ]|$)", re.I)
_CORPO_CLASSE = re.compile(
    r"(article[-_ ]?(body|content|text)|story[-_ ]?(body|content|text)|post[-_ ]?(content|body)|"
    r"entry[-_ ]?content|materia|conteudo|noticia[-_ ]?(texto|corpo))", re.I)
_LINHA_RUIDO = re.compile(
    r"^(advertisement|publicidade|leia (tamb[eé]m|mais)|read more|sign up|subscribe|"
    r"\(?reuters\)? - ?$|share this|follow us|copyright|all rights reserved|"
    r"©)", re.I)
_PAYWALL = re.compile(
    r"(subscribe to (continue|read|unlock)|to continue reading|already a subscriber|"
    r"subscribers? only|this article is for subscribers|sign in to read|"
    r"assine (para|e) (continuar|ler|ter acesso)|conte[uú]do exclusivo para assinantes|"
    r"exclusivo para assinantes|become a (member|subscriber)|unlock this article|"
    r"register (now )?to (read|continue)|create a free account to (read|continue))", re.I)
_ANTIROBO = re.compile(
    r"(captcha-delivery|datadome|cf-challenge|cf-browser-verification|just a moment\.\.\.|"
    r"attention required|access denied|verify you are (a )?human|unusual traffic|"
    r"enable javascript and cookies)", re.I)


class Extracao(NamedTuple):
    texto: str
    status: str            # "ok" | "paywall" | "erro"
    motivo: Optional[str]


def _limpar(t):
    # type: (str) -> str
    return re.sub(r"\s+", " ", (t or "").replace("\xa0", " ")).strip()


def _jsonld_corpo(soup):
    # type: (BeautifulSoup) -> str
    melhor = ""

    def varrer(no):
        nonlocal melhor
        if isinstance(no, dict):
            corpo = no.get("articleBody")
            if isinstance(corpo, str) and len(corpo) > len(melhor):
                melhor = corpo
            for v in no.values():
                varrer(v)
        elif isinstance(no, list):
            for v in no:
                varrer(v)

    for s in soup.find_all("script", attrs={"type": re.compile("ld\\+json", re.I)}):
        try:
            varrer(json.loads(s.string or s.get_text() or ""))
        except Exception:
            continue
    return BeautifulSoup(melhor, "lxml").get_text("\n") if "<" in melhor else melhor


def _remover_ruido(soup):
    # type: (BeautifulSoup) -> None
    for t in soup.find_all(_RUIDO_TAGS):
        t.decompose()
    for t in soup.find_all(True):
        if t.attrs is None or t.name in ("html", "body", "article", "main"):
            continue
        marcas = " ".join(t.get("class") or []) + " " + (t.get("id") or "")
        if marcas.strip() and _RUIDO_CLASSE.search(marcas) and not _CORPO_CLASSE.search(marcas):
            t.decompose()


def _paragrafos(no):
    # type: (Any) -> List[str]
    saida = []  # type: List[str]
    for p in no.find_all(["p", "h2", "h3", "li"]):
        txt = _limpar(p.get_text(" "))
        if p.name == "li" and len(txt) < 80:
            continue
        if p.name in ("h2", "h3"):
            if len(txt) >= 15:
                saida.append(txt)
            continue
        if len(txt) >= MIN_PARAGRAFO and not _LINHA_RUIDO.match(txt):
            if not saida or saida[-1] != txt:
                saida.append(txt)
    return saida


def _corpo_dom(soup):
    # type: (BeautifulSoup) -> str
    _remover_ruido(soup)
    candidatos = list(soup.find_all(["article", "main"]))
    candidatos += soup.find_all(attrs={"itemprop": "articleBody"})
    candidatos += [t for t in soup.find_all(["div", "section"])
                   if _CORPO_CLASSE.search(" ".join(t.get("class") or []) + " " + (t.get("id") or ""))]
    candidatos.append(soup.body or soup)
    pontuados = []
    for c in candidatos:
        paragrafos = [p for p in _paragrafos(c) if len(p) >= MIN_PARAGRAFO]
        pontuados.append((sum(len(p) for p in paragrafos), paragrafos))
    maximo = max(p[0] for p in pontuados)
    if maximo == 0:
        return ""
    escolhidos = [p for p in pontuados if p[0] >= 0.9 * maximo]
    escolhidos.sort(key=lambda p: p[0])  # entre os bons, o mais enxuto (menos ruido)
    return "\n\n".join(escolhidos[0][1])


def _classificar_falha(html, texto):
    # type: (str, str) -> Extracao
    if _ANTIROBO.search(html[:20000]) and len(texto) < MIN_CHARS:
        return Extracao("", "paywall", "bloqueio_anti_robo")
    if _PAYWALL.search(html) and len(texto) < MIN_CHARS * 2:
        return Extracao("", "paywall", "paywall_assinatura")
    if re.search(r'"isAccessibleForFree"\s*:\s*(false|"False"|"false")', html) and len(texto) < MIN_CHARS * 2:
        return Extracao("", "paywall", "paywall_assinatura")
    return Extracao("", "erro", "texto_curto" if texto else "sem_texto")


def extrair(html):
    # type: (str) -> Extracao
    """Corpo da materia + status. `status` = ok so quando ha texto de verdade."""
    if not html or not html.strip():
        return Extracao("", "erro", "pagina_vazia")
    soup = BeautifulSoup(html, "lxml")
    jsonld = _limpar_blocos(_jsonld_corpo(soup))
    dom = _corpo_dom(soup)
    texto = max([jsonld, dom], key=len)
    if len(texto) >= MIN_CHARS:
        precisa_assinatura = _PAYWALL.search(html) and len(texto) < MIN_CHARS * 2
        if not precisa_assinatura:
            return Extracao(texto[:MAX_CHARS], "ok", None)
    return _classificar_falha(html, texto)


def _limpar_blocos(t):
    # type: (str) -> str
    linhas = [_limpar(x) for x in re.split(r"\n+", t or "")]
    return "\n\n".join(x for x in linhas if x)
