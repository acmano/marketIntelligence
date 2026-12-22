"""
Scrapers para fontes baseadas em RSS feed.

RssGenericScraper: scraper dinamico que funciona para qualquer fonte
com tipo='rss' e url_rss preenchida no banco. Novas fontes RSS podem
ser adicionadas via INSERT no banco sem alterar codigo Python.

Classes legadas (Reuters, ICIS, etc.) mantidas por compatibilidade
mas todas delegam para a mesma logica generica.
Compativel com Python 3.8+
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Optional

import feedparser
import requests
from loguru import logger

from core.baixador_texto import USER_AGENT
from .base_scraper import ArtigoColetado, BaseScraper
from .filtros_fontes import passa_filtro, termos_da_fonte

TIMEOUT_FEED = 30


def _baixar_feed(nome, rss_url, usuario=None, senha=None):
    # type: (str, str, Optional[str], Optional[str]) -> bytes
    """GET do feed identificando o leitor (varios sites bloqueiam o agente padrao do feedparser)."""
    kwargs = {"timeout": TIMEOUT_FEED, "headers": {"User-Agent": USER_AGENT}}
    if usuario and senha:
        logger.debug(f"[{nome}] Usando HTTP Basic Auth (usuario: {usuario})")
        kwargs["auth"] = (usuario, senha)
    resp = requests.get(rss_url, **kwargs)
    resp.raise_for_status()
    return resp.content


def _data_da_entrada(entry):
    # type: (...) -> Optional[datetime]
    """Data em UTC. RSS traz published; Atom e RDF costumam trazer so updated/dc:date."""
    for campo in ("published_parsed", "updated_parsed"):
        t = entry.get(campo)
        if t:
            return datetime(*t[:6], tzinfo=timezone.utc)
    return None


def _parse_feed(slug, nome, rss_url, usuario=None, senha=None, termos=None):
    # type: (str, str, str, Optional[str], Optional[str], Optional[Iterable[str]]) -> list
    """Helper generico: parseia um feed (RSS, Atom ou RDF) e retorna lista de ArtigoColetado.
    Com `termos`, so ficam as materias que os citam (scrapers/filtros_fontes.py)."""
    if not rss_url:
        logger.warning(f"[{nome}] url_rss nao configurada no banco. Pulando.")
        return []

    logger.debug(f"[{nome}] Buscando RSS: {rss_url}")
    feed = feedparser.parse(_baixar_feed(nome, rss_url, usuario, senha))

    if feed.bozo:
        logger.warning(f"[{nome}] Aviso no parsing do feed: {feed.bozo_exception}")

    artigos = []
    descartados = 0
    for entry in feed.entries:
        try:
            titulo = entry.get("title", "").strip()
            url = entry.get("link", "").strip()
            resumo = entry.get("summary") or entry.get("description")
            if not titulo or not url:
                continue
            if not passa_filtro(termos, titulo, resumo):
                descartados += 1
                continue
            artigos.append(ArtigoColetado(
                titulo=titulo, url=url, texto_bruto=resumo,
                data_publicacao=_data_da_entrada(entry),
            ))
        except Exception as e:
            logger.warning(f"[{nome}] Entrada ignorada: {e}")

    if descartados:
        logger.info(f"[{nome}] {descartados} entradas fora do filtro de palavras-chave.")
    return artigos


class RssGenericScraper(BaseScraper):
    """
    Scraper generico para qualquer fonte com tipo='rss'.

    Nao requer subclasse: basta que a fonte tenha url_rss
    preenchida na tabela mi.fontes. Usado automaticamente
    pela DAG mi_coleta para fontes RSS sem scraper customizado.
    Suporta HTTP Basic Auth via campos rss_usuario/rss_senha.
    """

    def __init__(self, slug):
        # type: (str) -> None
        super().__init__(slug=slug)

    def coletar(self):
        # type: () -> list
        return _parse_feed(
            self._slug, self.nome, self.fonte.url_rss,
            usuario=self.fonte.rss_usuario, senha=self.fonte.rss_senha,
            termos=termos_da_fonte(self._slug),
        )


# ---------------------------------------------------------------------------
# Scrapers legados — mantidos por compatibilidade, todos delegam para
# _parse_feed(). Novas fontes RSS NAO precisam de classe propria.
# ---------------------------------------------------------------------------

class ReutersScraper(BaseScraper):
    def __init__(self):
        # type: () -> None
        super().__init__(slug="reuters-commodities")

    def coletar(self):
        # type: () -> list
        return _parse_feed(
            self._slug, self.nome,
            self.fonte.url_rss or "https://feeds.reuters.com/reuters/businessNews",
        )


class IcisScraper(BaseScraper):
    def __init__(self):
        # type: () -> None
        super().__init__(slug="icis")

    def coletar(self):
        # type: () -> list
        return _parse_feed(
            self._slug, self.nome,
            self.fonte.url_rss or "https://www.icis.com/explore/resources/news/feed",
        )


class PlasticsNewsScraper(BaseScraper):
    def __init__(self):
        # type: () -> None
        super().__init__(slug="plastics-news")

    def coletar(self):
        # type: () -> list
        return _parse_feed(self._slug, self.nome, self.fonte.url_rss)


class BloombergScraper(BaseScraper):
    def __init__(self):
        # type: () -> None
        super().__init__(slug="bloomberg")

    def coletar(self):
        # type: () -> list
        return _parse_feed(self._slug, self.nome, self.fonte.url_rss)


class FinancialTimesScraper(BaseScraper):
    def __init__(self):
        # type: () -> None
        super().__init__(slug="financial-times")

    def coletar(self):
        # type: () -> list
        return _parse_feed(self._slug, self.nome, self.fonte.url_rss)
