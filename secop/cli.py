"""Línea de comandos: lee los contratos del Excel en SECOP II y genera el formato diligenciado."""

import argparse
import os
from datetime import datetime

from . import config, excel, lectura, portal


def _argumentos(argv=None):
    ap = argparse.ArgumentParser(description="Llena el formato de contratación leyendo SECOP II con usuario.")
    ap.add_argument("archivo", nargs="?", default=config.ARCHIVO_BASE)
    ap.add_argument("--limite", type=int, help="leer solo N contratos (para probar)")
    ap.add_argument("--solo-excel", action="store_true", help="no abrir SECOP; usar lo ya leído")
    ap.add_argument("--releer", action="store_true", help="volver a leer todo en SECOP")
    ap.add_argument("--todo", action="store_true", help="sobrescribir también celdas con valor")
    ap.add_argument(
        "--corte",
        default=config.FECHA_CORTE,
        help=f"fecha de corte AAAA-MM-DD (por defecto {config.FECHA_CORTE}); "
        "modificaciones aprobadas después no cuentan",
    )
    ap.add_argument(
        "--sin-corte",
        action="store_true",
        help="no usar fecha de corte: cuentan todas las modificaciones hasta hoy",
    )
    return ap.parse_args(argv)


def main(argv=None):
    args = _argumentos(argv)
    if args.sin_corte:
        corte = datetime.now().replace(hour=23, minute=59, second=59, microsecond=0)
        texto_corte = f"ninguna (todo hasta hoy, {corte:%Y-%m-%d})"
    else:
        corte = datetime.strptime(args.corte, "%Y-%m-%d")
        texto_corte = f"{corte:%Y-%m-%d}"

    ruta_lectura = lectura.ruta_para(args.archivo)
    print(f"Archivo: {args.archivo}\nFecha de corte: {texto_corte}\nLectura guardada en: {ruta_lectura.name}")

    refs_por_fila = excel.leer_ids(args.archivo)
    refs = list(dict.fromkeys(refs_por_fila.values()))
    print(f"Contratos en el archivo: {len(refs)}")

    if not args.solo_excel:
        portal.leer_en_secop(refs, ruta_lectura, releer=args.releer, limite=args.limite)

    salida = os.path.splitext(args.archivo)[0] + " - LLENADO PORTAL.xlsx"
    guardado, revisar = excel.llenar_excel(
        args.archivo,
        salida,
        refs_por_fila,
        lectura.cargar(ruta_lectura),
        corte,
        solo_vacias=not args.todo,
        ruta_referencia=config.ARCHIVO_REFERENCIA,
    )
    if guardado != salida:
        print("\n(El archivo de salida está abierto en Excel; se guarda como copia nueva)")
    print(f"\nArchivo generado: {os.path.abspath(guardado)}")
    print(f"Puntos para revisar: {len(revisar)} (hoja 'Revisar')")
