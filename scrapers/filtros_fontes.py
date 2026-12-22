"""
Filtro por palavras-chave para fontes de RSS generalista (MKI-34).

Algumas fontes abertas cobrem a economia inteira (Agencia Brasil, InfoMoney). Para elas o
coletor so guarda a materia cujo titulo ou resumo cita um dos termos abaixo (sem acento e sem
diferenca de maiuscula). Fonte que nao esta em FILTROS entra inteira. Compativel com Python 3.8+
"""

import re
import unicodedata
from typing import Dict, Iterable, Optional, Tuple

_TERMOS_INSUMOS_BR = (
    "cobre", "aluminio", "zinco", "latao", "aco ", "siderurg", "minerio", "metal", "metais",
    "petroquimic", "polipropileno", "polietileno", "pvc", "resina", "plastic", "embalagem",
    "nafta", "petroleo", "brent", "commodit", "cambio", "dolar", "real desvaloriz",
    "exportac", "importac", "tarifa", "balanca comercial", "antidumping", "industria",
    "componentes eletron", "semicondutor", "china", "mercosul",
)

FILTROS = {
    "agencia-brasil-economia": _TERMOS_INSUMOS_BR,
    "infomoney-mercados": _TERMOS_INSUMOS_BR,
}  # type: Dict[str, Tuple[str, ...]]


def _normalizar(texto):
    # type: (Optional[str]) -> str
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", sem_acento.lower()) + " "


def termos_da_fonte(slug):
    # type: (str) -> Optional[Tuple[str, ...]]
    """Termos da fonte, ou None quando ela entra sem filtro."""
    return FILTROS.get(slug)


def passa_filtro(termos, titulo, resumo=None):
    # type: (Optional[Iterable[str]], str, Optional[str]) -> bool
    """True se nao ha filtro ou se titulo/resumo citam algum termo."""
    if not termos:
        return True
    texto = _normalizar(titulo) + _normalizar(re.sub(r"<[^>]+>", " ", resumo or ""))
    return any(t in texto for t in termos)
