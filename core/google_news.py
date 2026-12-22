"""
Resolve o link do Google Noticias (news.google.com/rss/articles/<id>) para o endereco real da
materia no site da fonte.

O link do feed RSS e um identificador codificado. Estrategias, da mais barata a mais cara:
  1. Links antigos (id em base64 que carrega a URL) sao decodificados offline.
  2. Links novos ("AU_yqL...") exigem perguntar ao proprio Google: a pagina da materia traz
     uma assinatura e um carimbo de tempo (data-n-a-sg / data-n-a-ts) que, enviados ao endpoint
     batchexecute (rpc Fbv4je), devolvem a URL real. E o mesmo que o navegador faz.
  3. Se isso falhar, segue os redirecionamentos HTTP do link (funciona em alguns casos).
Sem dependencias novas: so requests. Compativel com Python 3.8+
"""

import base64
import json
import re
from typing import Optional
from urllib.parse import urlparse

import requests

HOST_GOOGLE = "news.google.com"
URL_BATCH = "https://news.google.com/_/DotsSplashUi/data/batchexecute"
_RE_ID = re.compile(r"/(?:rss/)?(?:read/|articles/)([^/?#]+)")
_RE_SG = re.compile(r'data-n-a-sg="([^"]+)"')
_RE_TS = re.compile(r'data-n-a-ts="([^"]+)"')


class ResolucaoErro(Exception):
    """Nao foi possivel descobrir a URL real; `motivo` e um codigo curto para o banco."""

    def __init__(self, motivo, detalhe=""):
        super().__init__("%s %s" % (motivo, detalhe))
        self.motivo = motivo


def eh_link_google(url):
    # type: (str) -> bool
    return (urlparse(url or "").hostname or "") == HOST_GOOGLE


def extrair_id(url):
    # type: (str) -> Optional[str]
    m = _RE_ID.search(urlparse(url).path)
    return m.group(1) if m else None


def decodificar_offline(artigo_id):
    # type: (str) -> Optional[str]
    """Formato antigo: o id e base64 de bytes que contem a URL. Devolve None se nao for o caso."""
    try:
        bruto = base64.urlsafe_b64decode(artigo_id + "=" * (-len(artigo_id) % 4))
    except Exception:
        return None
    if bruto.startswith(b"\x08\x13\x22"):
        bruto = bruto[3:]
    m = re.search(rb"https?://[\x21-\x7e]+", bruto)
    if not m or b"AU_yqL" in bruto:
        return None
    url = m.group(0).decode("ascii", "ignore")
    return url if urlparse(url).hostname else None


def _parametros_google(sessao, artigo_id, timeout):
    for caminho in ("rss/articles", "articles"):
        r = sessao.get("https://%s/%s/%s" % (HOST_GOOGLE, caminho, artigo_id), timeout=timeout)
        sg, ts = _RE_SG.search(r.text), _RE_TS.search(r.text)
        if sg and ts:
            return sg.group(1), ts.group(1)
    raise ResolucaoErro("google_sem_assinatura")


def resolver_via_batchexecute(sessao, artigo_id, timeout=20):
    # type: (requests.Session, str, int) -> str
    sg, ts = _parametros_google(sessao, artigo_id, timeout)
    interno = json.dumps([
        "garturlreq",
        [["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None, None,
          None, 0, 1], "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0],
        artigo_id, int(ts), sg,
    ])
    corpo = {"f.req": json.dumps([[["Fbv4je", interno, None, "generic"]]])}
    r = sessao.post(URL_BATCH, data=corpo, timeout=timeout,
                    headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
    if r.status_code != 200:
        raise ResolucaoErro("google_http_%d" % r.status_code)
    try:
        envelope = json.loads(r.text.split("\n\n", 1)[1])
        url = json.loads(envelope[0][2])[1]
    except Exception:
        raise ResolucaoErro("google_resposta_invalida")
    if not isinstance(url, str) or not url.startswith("http"):
        raise ResolucaoErro("google_resposta_invalida")
    return url


def resolver_via_redirecionamento(sessao, url, timeout=20):
    # type: (requests.Session, str, int) -> str
    r = sessao.get(url, timeout=timeout, allow_redirects=True)
    host = urlparse(r.url).hostname or ""
    if host and "google." not in host:
        return r.url
    raise ResolucaoErro("redirecionamento_sem_destino")


def resolver_url(url, sessao, timeout=20):
    # type: (str, requests.Session, int) -> str
    """URL real da materia. Links que nao sao do Google voltam como vieram."""
    if not eh_link_google(url):
        return url
    artigo_id = extrair_id(url)
    if not artigo_id:
        raise ResolucaoErro("link_google_invalido")
    offline = decodificar_offline(artigo_id)
    if offline:
        return offline
    try:
        return resolver_via_batchexecute(sessao, artigo_id, timeout)
    except (ResolucaoErro, requests.RequestException) as primeiro:
        try:
            return resolver_via_redirecionamento(sessao, url, timeout)
        except (ResolucaoErro, requests.RequestException):
            if isinstance(primeiro, ResolucaoErro):
                raise primeiro
            raise ResolucaoErro("google_rede", str(primeiro)[:80])
