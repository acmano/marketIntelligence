"""
Baixa o texto completo de uma materia: resolve o link do Google Noticias, respeita o limite de
taxa POR SITE, baixa a pagina e extrai o corpo. Nao toca no banco (persistencia em
core/texto_repo.py). Compativel com Python 3.8+
"""

import os
import re
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, Iterator, List, NamedTuple, Optional, Tuple
from urllib.parse import urlparse

import requests

from core import extrator_texto, google_news

USER_AGENT = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36 LorenzettiNewsReader/1.0 (leitor corporativo de noticias)")
TIMEOUT = 25
MAX_BYTES = 3 * 1024 * 1024
STATUS_PAYWALL_HTTP = (401, 402, 403, 451)


class Resultado(NamedTuple):
    status: str                 # ok | paywall | erro
    motivo: Optional[str]
    url_real: Optional[str]
    dominio: Optional[str]
    texto: Optional[str]


def _numero_env(nome, padrao):
    try:
        return float(os.getenv(nome, padrao))
    except (TypeError, ValueError):
        return float(padrao)


class LimitadorDominio:
    """Garante um intervalo minimo entre chamadas ao mesmo site, mesmo com varias threads."""

    def __init__(self, intervalo_padrao=3.0, intervalos=None, relogio=time.monotonic,
                 dormir=time.sleep):
        # type: (float, Optional[Dict[str, float]], Callable, Callable) -> None
        self.intervalo_padrao = intervalo_padrao
        self.intervalos = intervalos or {}
        self._proximo = defaultdict(float)  # type: Dict[str, float]
        self._trava = threading.Lock()
        self._relogio, self._dormir = relogio, dormir

    def aguardar(self, dominio):
        # type: (str) -> float
        """Bloqueia ate a vez do dominio. Retorna quanto esperou (segundos)."""
        intervalo = self.intervalos.get(dominio, self.intervalo_padrao)
        with self._trava:
            agora = self._relogio()
            inicio = max(agora, self._proximo[dominio])
            self._proximo[dominio] = inicio + intervalo
        espera = inicio - agora
        if espera > 0:
            self._dormir(espera)
        return max(espera, 0.0)


class DisjuntorDominio:
    """Depois de `limite` respostas 401/403 SEGUIDAS de um site, para de bater nele nesta execucao
    (o site fechou a porta; insistir so gera carga e bloqueio). Um sucesso zera a conta."""

    def __init__(self, limite=5):
        self.limite = limite
        self._negados = defaultdict(int)  # type: Dict[str, int]
        self._trava = threading.Lock()

    def aberto(self, dominio):
        with self._trava:
            return self._negados[dominio] >= self.limite

    def negado(self, dominio):
        with self._trava:
            self._negados[dominio] += 1

    def liberado(self, dominio):
        with self._trava:
            self._negados[dominio] = 0


def criar_limitador():
    # type: () -> LimitadorDominio
    return LimitadorDominio(
        intervalo_padrao=_numero_env("MI_TEXTO_INTERVALO_DOMINIO", 3.0),
        intervalos={google_news.HOST_GOOGLE: _numero_env("MI_TEXTO_INTERVALO_GOOGLE", 0.7)})


def criar_sessao():
    # type: () -> requests.Session
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.8,pt-BR;q=0.7",
                      "Accept": "text/html,application/xhtml+xml"})
    return s


def _dominio(url):
    # type: (str) -> str
    return (urlparse(url).hostname or "").lower()


def baixar_texto(url, limitador, sessao=None, disjuntor=None):
    # type: (str, LimitadorDominio, Optional[requests.Session], Optional[DisjuntorDominio]) -> Resultado
    """Texto completo de uma materia a partir do link do feed (Google Noticias ou direto)."""
    sessao = sessao or criar_sessao()
    disjuntor = disjuntor or DisjuntorDominio()
    url_real, dominio = None, None  # type: Optional[str], Optional[str]
    try:
        if google_news.eh_link_google(url):
            limitador.aguardar(google_news.HOST_GOOGLE)
        url_real = google_news.resolver_url(url, _SessaoLimitada(sessao, limitador))
        dominio = _dominio(url_real)
        if disjuntor.aberto(dominio):
            return Resultado("paywall", "acesso_negado_dominio", url_real, dominio, None)
        limitador.aguardar(dominio)
        r = sessao.get(url_real, timeout=TIMEOUT, allow_redirects=True)
        if r.status_code in STATUS_PAYWALL_HTTP:
            disjuntor.negado(dominio)
            return Resultado("paywall", "acesso_negado_http_%d" % r.status_code, url_real, dominio, None)
        if r.status_code >= 400:
            return Resultado("erro", "http_%d" % r.status_code, url_real, dominio, None)
        r.encoding = r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else r.apparent_encoding
        tipo = (r.headers.get("Content-Type") or "text/html").lower()
        if "html" not in tipo and "xml" not in tipo and "text/plain" not in tipo:
            return Resultado("erro", "conteudo_nao_html", url_real, dominio, None)
        disjuntor.liberado(dominio)
        if _foi_para_login(url_real, r.url):
            return Resultado("paywall", "redirecionou_login", url_real, dominio, None)
        ext = extrator_texto.extrair(r.text[:MAX_BYTES])
        return Resultado(ext.status, ext.motivo, url_real, dominio, ext.texto or None)
    except google_news.ResolucaoErro as e:
        return Resultado("erro", "resolucao_" + e.motivo, url_real, dominio, None)
    except requests.Timeout:
        return Resultado("erro", "timeout", url_real, dominio, None)
    except requests.RequestException as e:
        return Resultado("erro", "rede_" + type(e).__name__, url_real, dominio, None)
    except Exception as e:  # nunca derruba o lote por causa de uma pagina estranha
        return Resultado("erro", "extracao_" + type(e).__name__, url_real, dominio, None)


_RE_LOGIN = re.compile(r"(^|[./_-])(login|signin|sign-in|sso|subscribe|assine|paywall)([./_?-]|$)", re.I)


def _foi_para_login(url_pedida, url_final):
    # type: (str, str) -> bool
    """True se o site redirecionou a materia para uma tela de login/assinatura."""
    if url_pedida == url_final:
        return False
    p = urlparse(url_final)
    return bool(_RE_LOGIN.search((p.hostname or "") + p.path) and not _RE_LOGIN.search(urlparse(url_pedida).path))


class _SessaoLimitada:
    """Embrulha a sessao para que cada chamada ao Google passe pelo limitador."""

    def __init__(self, sessao, limitador):
        self._s, self._l = sessao, limitador
        self._primeira = True

    def _esperar(self):
        if self._primeira:  # a primeira espera ja foi feita por baixar_texto
            self._primeira = False
        else:
            self._l.aguardar(google_news.HOST_GOOGLE)

    def get(self, *a, **k):
        self._esperar()
        return self._s.get(*a, **k)

    def post(self, *a, **k):
        self._esperar()
        return self._s.post(*a, **k)


def baixar_lote(artigos, limitador=None, trabalhadores=None, disjuntor=None):
    # type: (List[Dict[str, Any]], Optional[LimitadorDominio], Optional[int], Optional[DisjuntorDominio]) -> Iterator[Tuple[Dict[str, Any], Resultado]]
    """Baixa varios artigos em paralelo (limite de taxa por site) e devolve (artigo, resultado)
    conforme terminam, para o chamador gravar no banco na propria thread."""
    limitador = limitador or criar_limitador()
    disjuntor = disjuntor or DisjuntorDominio()
    n = trabalhadores or int(_numero_env("MI_TEXTO_TRABALHADORES", 4))
    local = threading.local()

    def tarefa(artigo):
        if not hasattr(local, "sessao"):
            local.sessao = criar_sessao()
        return artigo, baixar_texto(artigo["url"], limitador, local.sessao, disjuntor)

    with ThreadPoolExecutor(max_workers=max(1, n)) as pool:
        for par in pool.map(tarefa, artigos):
            yield par
