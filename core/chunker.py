"""
Divide o texto completo em trechos para vetorizar. O e5 le no maximo 512 tokens (~1.800
caracteres em portugues/ingles); trechos de ~1.000 caracteres com sobreposicao de 150 cabem
com folga e mantem o contexto entre um trecho e o seguinte. Corta em fim de paragrafo ou de
frase, nunca no meio de uma palavra. Compativel com Python 3.8+
"""

import re
from typing import List

ALVO = 1000
SOBREPOSICAO = 150
MAX_TRECHOS = 12
_FRASE = re.compile(r"(?<=[.!?])\s+")


def _unidades(texto):
    # type: (str) -> List[str]
    """Paragrafos; paragrafos maiores que o alvo viram frases (e frases gigantes, palavras)."""
    saida = []  # type: List[str]
    for par in re.split(r"\n\s*\n", texto):
        par = par.strip()
        if not par:
            continue
        if len(par) <= ALVO:
            saida.append(par)
            continue
        for frase in _FRASE.split(par):
            while len(frase) > ALVO:
                corte = frase.rfind(" ", 0, ALVO)
                corte = corte if corte > 0 else ALVO
                saida.append(frase[:corte].strip())
                frase = frase[corte:].strip()
            if frase:
                saida.append(frase)
    return saida


def dividir_trechos(texto, alvo=ALVO, sobreposicao=SOBREPOSICAO, max_trechos=MAX_TRECHOS):
    # type: (str, int, int, int) -> List[str]
    """Trechos de ate ~`alvo` caracteres; o final de cada um se repete no comeco do proximo."""
    texto = (texto or "").strip()
    if not texto:
        return []
    trechos = []  # type: List[str]
    atual = ""
    for u in _unidades(texto):
        if atual and len(atual) + len(u) + 2 > alvo:
            trechos.append(atual)
            cauda = atual[-sobreposicao:]
            cauda = cauda[cauda.find(" ") + 1:] if sobreposicao and " " in cauda else ""
            atual = (cauda + " " + u).strip() if cauda else u
        else:
            atual = (atual + "\n\n" + u) if atual else u
    if atual:
        trechos.append(atual)
    return trechos[:max_trechos]
