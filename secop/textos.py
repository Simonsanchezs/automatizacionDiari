"""Limpieza de textos, montos y fechas tal como vienen de SECOP o del Excel."""

import re
import unicodedata
from datetime import datetime


def texto(v) -> str:
    """Convierte a texto y limpia espacios, tabulaciones y espacios duros."""
    if v is None:
        return ""
    return str(v).replace("\xa0", " ").replace("\t", " ").strip()


def vacio(v) -> bool:
    return texto(v) == ""


def entero(v) -> int:
    try:
        return int(round(float(texto(v))))
    except ValueError:
        return 0


def sin_tildes(t: str) -> str:
    """Mayúsculas sin tildes, para comparar textos."""
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").upper()


def num(s) -> int:
    """Valor en pesos de SECOP a entero: '1.159.902.544,10 COP' -> 1159902544."""
    s = texto(s).replace("COP", "").strip()
    if not s or s == "-":
        return 0
    s = s.replace(".", "").replace(",", ".")
    try:
        return int(round(float(s)))
    except ValueError:
        return 0


def fecha_txt(s) -> datetime | None:
    """Primera fecha d/m/aaaa que aparezca en el texto."""
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", s or "")
    return datetime(int(m[3]), int(m[2]), int(m[1])) if m else None
