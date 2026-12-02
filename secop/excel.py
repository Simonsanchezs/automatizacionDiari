"""Lectura y escritura de los Excel del formato."""

import os
import re
from collections import Counter, defaultdict
from datetime import datetime

import openpyxl

from . import reglas
from .calculo import calcular
from .textos import entero, texto, vacio

FORMATO_FECHA = "yyyy\\-mm\\-dd;@"


def leer_ids(ruta) -> dict[int, str]:
    """{fila: idContrato} de las filas que tienen idContrato."""
    wb = openpyxl.load_workbook(ruta, read_only=True)
    ws = wb.active
    encabezado = [texto(c.value) for c in next(ws.iter_rows(min_row=1, max_row=1))]
    i = encabezado.index("idContrato")
    refs_por_fila = {}
    for r, fila in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if fila[i] is not None and not vacio(fila[i]):
            refs_por_fila[r] = texto(fila[i])
    wb.close()
    return refs_por_fila


def aprender(ruta) -> dict[str, dict]:
    """Tablas aprendidas de un formato ya diligenciado, con el valor más frecuente:

    sector {BPIN: código}, sector_nit {NIT: código}, orden {NIT: código} y nombre {NIT: nombre}.
    """
    tablas = {k: defaultdict(Counter) for k in ("sector", "sector_nit", "orden", "nombre")}
    if not ruta or not os.path.exists(ruta):
        return {k: {} for k in tablas}
    ws = openpyxl.load_workbook(ruta, data_only=True).active
    col = {texto(c.value): c.column for c in ws[1]}
    for r in range(2, ws.max_row + 1):
        fila = {nombre: ws.cell(r, c).value for nombre, c in col.items()}
        bpin = texto(fila["proyectos"])
        sector = texto(fila["sectorContrato"])
        if bpin and bpin != "0" and sector:
            tablas["sector"][bpin][entero(sector)] += 1
        nit = _identificacion(fila)
        if nit:
            if sector:
                tablas["sector_nit"][nit][entero(sector)] += 1
            if texto(fila["ordenEntidadContratista"]):
                tablas["orden"][nit][entero(fila["ordenEntidadContratista"])] += 1
            if texto(fila["nombreContratista"]):
                tablas["nombre"][nit][texto(fila["nombreContratista"])] += 1
    return {k: {clave: c.most_common(1)[0][0] for clave, c in t.items()} for k, t in tablas.items()}


def _identificacion(fila) -> str:
    """Documento del contratista, solo dígitos. Al NIT (tipo 7) se le quita el dígito de verificación;
    a la cédula y demás documentos no. Si la fila no indica el tipo, se trata como NIT."""
    tipo = texto(fila.get("tipoIdentificacionContratista"))
    if tipo and entero(tipo) != 7:
        return re.sub(r"\D", "", texto(fila["identificacionContratista"]))
    return reglas.nit_base(fila["identificacionContratista"])


def llenar_excel(ruta_base, ruta_salida, refs_por_fila, hechos, corte, solo_vacias, ruta_referencia):
    """Llena el formato con lo leído en SECOP y agrega la hoja "Revisar".

    Devuelve (ruta donde quedó guardado, filas de la hoja Revisar).
    """
    tablas = aprender(ruta_referencia)
    wb = openpyxl.load_workbook(ruta_base)
    ws = wb.active
    col = {texto(c.value): c.column for c in ws[1]}
    revisar = []

    for r, ref in refs_por_fila.items():
        reg = hechos.get(ref)
        if not reg or not reg.get("ok"):
            motivo = reg.get("error", "") if reg else "No se ha leído todavía"
            revisar.append((r, ref, "-", f"Sin datos de SECOP: {motivo}"))
            continue
        if reg.get("bloqueado"):
            motivo = (
                "SECOP lo abrió en modo edición"
                if "modo edición" in reg.get("nota", "")
                else "pestañas bloqueadas (aún no está en ejecución)"
            )
            revisar.append((r, ref, "-", f"Omitido: contrato {reg.get('id')} con {motivo}. Fila sin llenar."))
            continue
        valores, notas = calcular(reg, tablas, corte)
        for campo, valor in valores.items():
            if campo not in col:
                continue
            celda = ws.cell(r, col[campo])
            if solo_vacias and not vacio(celda.value):
                continue
            celda.value = valor
            if isinstance(valor, datetime) or campo.startswith("fecha"):
                celda.number_format = FORMATO_FECHA
            elif isinstance(valor, (int, float)):
                celda.number_format = "General"
        revisar += [(r, ref, campo, motivo) for campo, motivo in notas]

    _hoja_revisar(wb, revisar)
    return _guardar(wb, ruta_salida), revisar


def _hoja_revisar(wb, revisar):
    if "Revisar" in wb.sheetnames:
        del wb["Revisar"]
    hoja = wb.create_sheet("Revisar")
    hoja.append(["fila", "idContrato", "columna", "motivo"])
    for fila in revisar:
        hoja.append(list(fila))
    for letra, ancho in zip("ABCD", (8, 22, 30, 100), strict=True):
        hoja.column_dimensions[letra].width = ancho


def _guardar(wb, ruta):
    """Guarda el libro. Si el archivo está abierto en Excel, guarda una copia con la hora en el nombre."""
    try:
        wb.save(ruta)
        return ruta
    except PermissionError:
        base, ext = os.path.splitext(ruta)
        ruta = f"{base} {datetime.now():%H%M%S}{ext}"
        wb.save(ruta)
        return ruta
