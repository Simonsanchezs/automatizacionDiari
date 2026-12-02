"""Lo leído en SECOP se guarda en un .jsonl junto al Excel, un registro por contrato.

Así una corrida interrumpida sigue donde iba, y --solo-excel puede rehacer el Excel sin abrir SECOP.
"""

import json
import os
from pathlib import Path


def ruta_para(archivo_excel) -> Path:
    """'<archivo> - lectura SECOP.jsonl': uno por cada Excel, para no mezclar reportes."""
    return Path(os.path.splitext(archivo_excel)[0] + " - lectura SECOP.jsonl")


def cargar(ruta: Path) -> dict:
    """{idContrato: último registro leído}."""
    hechos = {}
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            if linea.strip():
                reg = json.loads(linea)
                hechos[reg["ref"]] = reg
    return hechos


def guardar(ruta: Path, reg: dict) -> None:
    with ruta.open("a", encoding="utf-8") as f:
        f.write(json.dumps(reg, ensure_ascii=False) + "\n")
