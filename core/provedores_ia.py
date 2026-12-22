"""
Cadeia de provedores de IA (classificação, chat do agente e PowerPoint).

Espelha a cadeia do Nexus (nexusApi/src/shared/ia): tenta cada provedor na ordem
configurada; em 429, 5xx, timeout, rede, resposta vazia ou JSON inválido passa ao
próximo. Provedor sem chave é ignorado.

Variáveis de ambiente (apenas nomes; valores só no .env do servidor):
- MI_IA_PROVEDORES        ordem da cadeia (padrão "groq,openrouter", ambos gratuitos; "anthropic" só se pedido explicitamente, é pago)
- MI_IA_MODELO            modelo dos provedores OpenAI-compatíveis (padrão "openai/gpt-oss-120b", o mesmo do Nexus)
- MI_IA_INTERVALO_MIN_MS  intervalo mínimo entre chamadas aos provedores gratuitos (padrão 2500)
- MI_IA_TIMEOUT_MS        timeout por chamada HTTP (padrão 30000)
- MI_IA_MAX_TOKENS        limite de tokens de saída dos provedores OpenAI-compatíveis (padrão 2048)
- GROQ_API_KEY, OPENROUTER_API_KEY, ANTHROPIC_API_KEY, ANTHROPIC_MODEL, ANTHROPIC_MAX_TOKENS

Compatível com Python 3.8+
"""

import json
import os
import re
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

PROVEDORES_PADRAO = "groq,openrouter"
MODELO_PADRAO = "openai/gpt-oss-120b"
MODELO_ANTHROPIC_PADRAO = "claude-sonnet-5-5"
INTERVALO_PADRAO_MS = 2500
TIMEOUT_PADRAO_MS = 30000
MAX_TOKENS_PADRAO = 2048

_COMPATIVEIS = {
    "groq": {
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "env_chave": "GROQ_API_KEY",
        "campo_max_tokens": "max_completion_tokens",
    },
    "openrouter": {
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "env_chave": "OPENROUTER_API_KEY",
        "campo_max_tokens": "max_tokens",
    },
}


class ErroProvedor(Exception):
    """Falha de uma chamada a provedor. `status` é o HTTP, quando houver; `espera_s` é o tempo
    que o provedor pediu para esperar (só em 429, quando informado)."""

    def __init__(self, mensagem: str, status: Optional[int] = None, espera_s: Optional[float] = None):
        super().__init__(mensagem)
        self.status = status
        self.espera_s = espera_s


class CotaEsgotada(Exception):
    """Todos os provedores tentados devolveram 429 (cota do dia/minuto). `espera_s` é a menor
    espera pedida entre eles: curta = limite por minuto; longa ou None = cota do dia."""

    def __init__(self, mensagem: str, espera_s: Optional[float] = None):
        super().__init__(mensagem)
        self.espera_s = espera_s


_ESPERA_NO_TEXTO = re.compile(r"try again in (?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)(ms|s))?", re.I)


def ler_espera(cabecalho: Optional[str], texto: str) -> Optional[float]:
    """Segundos a esperar após um 429: cabeçalho Retry-After ou "try again in 7m12.5s"."""
    try:
        return max(0.0, float(str(cabecalho).strip()))
    except (TypeError, ValueError):
        pass
    m = _ESPERA_NO_TEXTO.search(texto or "")
    if not m or not any(m.group(i) for i in (1, 2, 3)):
        return None
    valor = float(m.group(3) or 0)
    segundos = valor / 1000.0 if (m.group(4) or "").lower() == "ms" else valor
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + segundos


_ultima_chamada = 0.0
_client_anthropic: Any = None


def _inteiro(valor: Optional[str], padrao: int, minimo: int = 1) -> int:
    try:
        n = int(str(valor).strip())
    except (TypeError, ValueError):
        return padrao
    return n if n >= minimo else padrao


def ler_nomes(env: Mapping[str, str]) -> List[str]:
    """Nomes de provedores da cadeia, na ordem, sem repetição."""
    bruto = (env.get("MI_IA_PROVEDORES") or "").strip() or PROVEDORES_PADRAO
    nomes: List[str] = []
    for n in bruto.split(","):
        n = n.strip().lower()
        if n and n not in nomes:
            nomes.append(n)
    return nomes


def _corpo_extra(nome: str, modelo: str) -> Dict[str, Any]:
    # gpt-oss gasta os tokens raciocinando e devolve conteúdo vazio sem esforço baixo.
    if "gpt-oss" not in modelo:
        return {}
    return {"reasoning_effort": "low"} if nome == "groq" else {"reasoning": {"effort": "low"}}


def _aguardar_intervalo(intervalo_ms: int) -> None:
    global _ultima_chamada
    espera = _ultima_chamada + intervalo_ms / 1000.0 - time.monotonic()
    if espera > 0:
        time.sleep(espera)
    _ultima_chamada = time.monotonic()


def limpar_json(conteudo: str) -> Dict[str, Any]:
    """Remove bloco ```json se o modelo o incluir e converte para dict."""
    conteudo = (conteudo or "").strip()
    if conteudo.startswith("```"):
        conteudo = conteudo.split("```")[1]
        if conteudo.startswith("json"):
            conteudo = conteudo[4:]
    return json.loads(conteudo)


def _chamar_compativel(nome: str, modelo: str, system: str, user: Any,
                       env: Mapping[str, str], json_mode: bool = True) -> Any:
    """
    Chama um provedor OpenAI-compatível. `user` é um texto ou uma lista de mensagens
    ({"role","content"}, histórico do chat). Modo JSON devolve dict; modo texto, str.
    """
    cfg = _COMPATIVEIS[nome]
    _aguardar_intervalo(_inteiro(env.get("MI_IA_INTERVALO_MIN_MS"), INTERVALO_PADRAO_MS, 0))
    corpo: Dict[str, Any] = {
        "model": modelo,
        "messages": [{"role": "system", "content": system}] + _mensagens(user),
        cfg["campo_max_tokens"]: _inteiro(env.get("MI_IA_MAX_TOKENS"), MAX_TOKENS_PADRAO),
    }
    if json_mode:
        corpo["response_format"] = {"type": "json_object"}
    corpo.update(_corpo_extra(nome, modelo))
    timeout = _inteiro(env.get("MI_IA_TIMEOUT_MS"), TIMEOUT_PADRAO_MS) / 1000.0
    try:
        resp = requests.post(
            cfg["url"],
            headers={"Authorization": "Bearer " + env[cfg["env_chave"]].strip()},
            json=corpo,
            timeout=timeout,
        )
    except requests.RequestException as e:
        raise ErroProvedor("%s: falha de rede/timeout (%s)" % (nome, type(e).__name__))
    if resp.status_code != 200:
        raise ErroProvedor("%s: HTTP %s %s" % (nome, resp.status_code, (resp.text or "")[:200]),
                           resp.status_code,
                           ler_espera(resp.headers.get("Retry-After"), resp.text)
                           if resp.status_code == 429 else None)
    try:
        conteudo = resp.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise ErroProvedor("%s: resposta fora do formato esperado" % nome)
    if not conteudo or not str(conteudo).strip():
        raise ErroProvedor("%s: conteúdo vazio" % nome)
    return limpar_json(conteudo) if json_mode else str(conteudo).strip()


def _mensagens(user: Any) -> List[Dict[str, str]]:
    if isinstance(user, str):
        return [{"role": "user", "content": user}]
    return [{"role": m["role"], "content": m["content"]} for m in user]


def _get_client_anthropic() -> Any:
    global _client_anthropic
    if _client_anthropic is None:
        import anthropic
        _client_anthropic = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    return _client_anthropic


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=30), reraise=True)
def _chamar_anthropic(modelo: str, system: str, user: Any, env: Mapping[str, str],
                      json_mode: bool = True) -> Any:
    msg = _get_client_anthropic().messages.create(
        model=modelo,
        max_tokens=_inteiro(env.get("ANTHROPIC_MAX_TOKENS"), 1024),
        system=system,
        messages=_mensagens(user),
    )
    texto = msg.content[0].text
    return limpar_json(texto) if json_mode else str(texto).strip()


def _percorrer(system: str, user: Any, validar: Optional[Callable[[Any], None]],
               env: Optional[Mapping[str, str]], json_mode: bool) -> Tuple[Any, str]:
    env = os.environ if env is None else env
    erros: List[Exception] = []
    for nome in ler_nomes(env):
        if nome == "anthropic":
            if not (env.get("ANTHROPIC_API_KEY") or "").strip():
                continue
            modelo = (env.get("ANTHROPIC_MODEL") or "").strip() or MODELO_ANTHROPIC_PADRAO
            chamada = lambda m=modelo: _chamar_anthropic(m, system, user, env, json_mode)  # noqa: E731
        elif nome in _COMPATIVEIS:
            if not (env.get(_COMPATIVEIS[nome]["env_chave"]) or "").strip():
                continue
            modelo = (env.get("MI_IA_MODELO") or "").strip() or MODELO_PADRAO
            chamada = lambda n=nome, m=modelo: _chamar_compativel(n, m, system, user, env, json_mode)  # noqa: E731
        else:
            continue
        try:
            dados = chamada()
            if validar:
                validar(dados)
            return dados, "%s:%s" % (nome, modelo)
        except Exception as e:  # passa ao próximo provedor
            erros.append(e if isinstance(e, ErroProvedor) else
                         ErroProvedor("%s: %s: %s" % (nome, type(e).__name__, str(e)[:200])))
    if not erros:
        raise ErroProvedor("Nenhum provedor de IA configurado (verifique MI_IA_PROVEDORES e as chaves)")
    if all(e.status == 429 for e in erros):
        esperas = [e.espera_s for e in erros if e.espera_s is not None]
        raise CotaEsgotada("; ".join(str(e) for e in erros), min(esperas) if esperas else None)
    raise ErroProvedor("; ".join(str(e) for e in erros))


def chamar_cadeia(system: str, user: str,
                  validar: Optional[Callable[[Dict[str, Any]], None]] = None,
                  env: Optional[Mapping[str, str]] = None) -> Tuple[Dict[str, Any], str]:
    """
    Modo JSON: percorre a cadeia e devolve (json, "provedor:modelo") de quem respondeu.
    `validar` (opcional) levanta exceção se o JSON não tiver os campos exigidos;
    nesse caso passa ao próximo provedor. Se todos falharem com 429 levanta
    CotaEsgotada; nos demais casos, ErroProvedor.
    """
    return _percorrer(system, user, validar, env, True)


def chamar_cadeia_texto(system: str, user: Any,
                        env: Optional[Mapping[str, str]] = None) -> Tuple[str, str]:
    """
    Modo texto livre (chat, PowerPoint): mesma cadeia, mesmos fallbacks e intervalo,
    sem exigir JSON. `user` é um texto ou a lista de mensagens do histórico.
    Devolve (texto, "provedor:modelo").
    """
    return _percorrer(system, user, None, env, False)
