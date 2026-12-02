"""Convierte lo leído en SECOP (un registro del .jsonl) en los campos del formato."""

import re
from datetime import datetime

from . import config, reglas
from .textos import fecha_txt, num, sin_tildes, texto


def cambio(cambios: str, campo: str) -> tuple[str, str] | None:
    """(desde, hasta) del texto 'El campo de la modificación <campo> fue cambiado desde X hasta Y'."""
    for seg in re.split(r"(?=El campo )", cambios or ""):
        if campo in seg and "cambiado desde" in seg:
            resto = seg.split("cambiado desde", 1)[1]
            if " hasta " in resto:
                desde, hasta = resto.split(" hasta ", 1)
                return desde, hasta
    return None


def analizar_modificaciones(mods: list[dict], corte: datetime) -> tuple[dict, datetime | None]:
    """Adiciones, prórrogas, suspensiones y liquidación hasta la fecha de corte.

    Devuelve (campos del formato, fecha fin vigente al corte si una modificación posterior la cambió).
    """
    validas = []
    for m in mods:
        f = fecha_txt(m.get("fecha_aprobacion"))
        if m.get("estado") == "Publicado" and f:
            validas.append((f, m))
    validas.sort(key=lambda x: x[0])

    r = {
        "numeroAdiciones": 0,
        "valorTotalAdiciones": 0,
        "numeroProrrogas": 0,
        "tiempoProrrogas": 0,
        "numeroSuspenciones": 0,
        "tiempoSuspenciones": 0,
        "fechaActaLiquidacion": reglas.FECHA_SIN_LIQUIDACION,
    }
    fin_al_corte = None
    susp_inicio = None
    for f, m in validas:
        tipo = sin_tildes(m.get("tipo", ""))
        cambios = m.get("cambios", "")
        if f > corte:
            # Si una modificación posterior al corte cambió la fecha fin, la fecha al corte es su "desde"
            c = cambio(cambios, "Fecha fin del contrato")
            if c and fin_al_corte is None:
                fin_al_corte = fecha_txt(c[0])
            continue

        c = cambio(cambios, "Fuente de los recursos Total") or cambio(cambios, "Valor del contrato")
        if c:
            antes, despues = num(c[0]), num(c[1])
            if despues > antes:
                r["numeroAdiciones"] += 1
                r["valorTotalAdiciones"] += despues - antes

        c = cambio(cambios, "Fecha fin del contrato")
        if c:
            a, d = fecha_txt(c[0]), fecha_txt(c[1])
            if a and d and (d - a).days > 0:
                r["numeroProrrogas"] += 1
                r["tiempoProrrogas"] += (d - a).days

        if tipo.startswith("SUSPENDER") and susp_inicio is None:
            r["numeroSuspenciones"] += 1
            susp_inicio = f
        elif (tipo.startswith("REACTIVAR") or tipo.startswith("REANUDAR")) and susp_inicio is not None:
            r["tiempoSuspenciones"] += (f.date() - susp_inicio.date()).days
            susp_inicio = None
        if "LIQUID" in tipo:
            r["fechaActaLiquidacion"] = f.replace(hour=0, minute=0)
    if susp_inicio is not None:
        r["tiempoSuspenciones"] += (corte.date() - susp_inicio.date()).days
    return r, fin_al_corte


def calcular(reg: dict, tablas: dict, corte: datetime) -> tuple[dict, list[tuple[str, str]]]:
    """Devuelve ({campo: valor}, [(campo, motivo para revisar)]) para una fila del formato."""
    v, notas = {}, []
    ref = reg["ref"]
    if not re.fullmatch(r"[A-Za-z0-9-]+", ref):
        notas.append(("idContrato", "Solo se admiten letras, números y guiones (sin espacios ni otros símbolos)"))
    v["numeroContratoInternoConvenio"] = reglas.alfanumerico_guion(ref)
    v["interventoria"] = "0"
    v["valorPagadoAnticipo"] = 0
    v["fechaPagoAnticipo"] = reglas.FECHA_SIN_PAGO_ANTICIPO
    v["compromisos"] = 0
    v["observaciones"] = "N/A"

    if not reg.get("encontrado"):
        v.update(publicaSecop="NO", idContratoSecop="N/A", anticipoContrato="NO")
        notas.append(("publicaSecop", f"No se encontró en Contratos de SECOP II: {reg.get('nota', '')}"))
        return v, notas

    d = reg["datos"]
    p1, p6, p7 = d.get("paso1", {}), d.get("paso6", {}), d.get("paso7", {})
    garantias, mods = d.get("garantias", []), d.get("modificaciones", [])
    if reg.get("nota"):
        notas.append(("idContratoSecop", reg["nota"]))

    v["publicaSecop"] = "SI"
    v["idContratoSecop"] = p1.get("id_secop") or reg["id"]
    if ref.upper().startswith("CO1.") and p1.get("referencia"):
        # En idContrato vino el ID de SECOP: se usa el número del contrato que muestra SECOP
        interno = reglas.alfanumerico_guion(p1["referencia"])
        v["numeroContratoInternoConvenio"] = interno
        notas.append(
            (
                "idContrato",
                f"Trae el ID de SECOP; el número del contrato en SECOP es '{p1['referencia']}' (usar {interno})",
            )
        )

    # Contratista: nombre completo desde la póliza si existe (la ficha a veces muestra la sigla)
    nombre_ficha = p1.get("proveedor", "")
    nombre_poliza = next((g["asegurado"] for g in garantias if g.get("asegurado")), "")
    doc = re.sub(r"\D", "", p1.get("documento", ""))
    nombre_base = sin_tildes(nombre_poliza or nombre_ficha)
    es_nit = bool(reglas.ENTIDAD_PUBLICA.search(nombre_base) or reglas.EMPRESA.search(nombre_base)) or (
        len(doc) in (9, 10) and doc[:1] in "89"
    )
    nit = reglas.nit_base(doc) if es_nit else doc
    nombre = tablas["nombre"].get(nit) or reglas.nombre_contratista(nombre_poliza or nombre_ficha)
    v["tipoIdentificacionContratista"] = 7 if es_nit else 1
    v["identificacionContratista"] = nit  # regla: sin dígito de verificación
    v["nombreContratista"] = nombre[:255]
    if not nit:
        notas.append(("identificacionContratista", "SECOP no mostró el número de documento del contratista"))
    if not nombre_poliza and len(nombre_ficha) <= 8 and nit not in tablas["nombre"]:
        notas.append(
            ("nombreContratista", f"SECOP muestra solo la sigla '{nombre_ficha}': escribir el nombre completo")
        )

    orden, nota_orden = reglas.orden_territorial(nombre, nit, es_nit, tablas)
    v["ordenEntidadContratista"] = orden
    if nota_orden:
        notas.append(("ordenEntidadContratista", nota_orden))

    # Clasificación. La justificación de la modalidad no aparece en la ficha del contrato,
    # así que se infiere del tipo de contratista.
    publico = bool(reglas.ENTIDAD_PUBLICA.search(sin_tildes(nombre)))
    if publico:
        just = "Contratos o convenios Interadministrativos"
    elif not es_nit:
        just = "Servicios profesionales y apoyo a la gestión"
    else:
        just = ""
    if p1.get("tipo_contrato", "").startswith("Decreto 092"):
        just = "Decreto 092 de 2017"
    c = {
        "tipo_de_contrato": p1.get("tipo_contrato", ""),
        "justificacion_modalidad_de": just,
        "objeto_del_contrato": p1.get("objeto", ""),
        "tipodocproveedor": "NIT" if es_nit else "Cédula de Ciudadanía",
    }
    tc, convenio = reglas.clasificar(c, nombre)
    v["tipoContrato"] = tc
    if p1.get("tipo_contrato") == "Obra" and tc != reglas.TC_CONVENIO:
        notas.append(("tipoContrato", f"En SECOP el tipo es 'Obra' y quedó como '{tc}': verificar"))
    if publico and not reglas.es_municipio(nombre):
        notas.append(("tipoContrato", f"Contratista público no municipal ({nombre}): verificar tipo y convenio"))

    # Modalidad según el "Tipo de proceso" de SECOP
    modalidad = reglas.modalidad_regla(p1.get("tipo_proceso", ""))
    if config.CONVENIOS_MUNICIPIO_COMO_REGIMEN_ESPECIAL and convenio == "SI":
        modalidad = 11
    v["modalidad"] = modalidad
    if modalidad == 13:
        notas.append(
            ("modalidad", f"Tipo de proceso '{p1.get('tipo_proceso', '')}' sin código propio: se puso 13 (Otros)")
        )

    # Convenio: SI / NO / DERIVADO (actas de ejecución o contratos derivados de un convenio)
    ref_secop = texto(p1.get("referencia"))
    txt = sin_tildes(ref_secop + " " + p1.get("objeto", ""))
    if "CONVENIO" in txt and re.search(r"ACTA DE EJECUCION|DERIVAD|CONTRATO ESPECIFICO", txt):
        convenio = "DERIVADO"
        m = re.search(
            r"CONVENIO(?:\s+INTERADMINISTRATIVO|\s+MARCO)?(?:\s+N[O°º]\.?)?\s+([A-Z0-9]+(?:-[A-Z0-9]+)+)",
            sin_tildes(ref_secop),
        )
        if m:
            v["numeroContratoInternoConvenio"] = m[1]
        notas.append(
            (
                "esConvenioInterAdministrativo",
                f"Derivado de convenio ('{ref_secop[:80]}'): número de convenio asociado "
                f"{v['numeroContratoInternoConvenio']}; verificar",
            )
        )
    v["esConvenioInterAdministrativo"] = convenio

    # Proyecto (BPIN)
    bpin = [b for b in p6.get("bpin", []) if texto(b.get("codigo")) not in ("", "No Definido", "No definido")]
    codigos = sorted({b["codigo"] for b in bpin})
    if not codigos:
        v["proyectos"] = 0
        v["lineaProyecto"] = reglas.SIN_PROYECTO
    else:
        # regla: varios BPIN separados por comas sin espacios
        v["proyectos"] = int(codigos[0]) if len(codigos) == 1 and codigos[0].isdigit() else ",".join(codigos)
        proyectos = list(dict.fromkeys(reglas.solo_letras(b["proyecto"]) for b in bpin if b.get("proyecto")))
        # regla: solo letras y espacios -> se usa el nombre del primer proyecto
        v["lineaProyecto"] = proyectos[0] if proyectos else reglas.SIN_PROYECTO
        if not proyectos:
            notas.append(("lineaProyecto", f"BPIN {','.join(codigos)} sin nombre de proyecto en SECOP"))
        elif len(proyectos) > 1:
            notas.append(("lineaProyecto", f"{len(proyectos)} proyectos BPIN distintos; se usó el primero"))
    sector = next((tablas["sector"][b] for b in codigos if b in tablas["sector"]), None)
    if sector is None:
        sector = tablas["sector_nit"].get(nit)
    v["sectorContrato"] = sector if sector is not None else ""
    if sector is None:
        notas.append(("sectorContrato", "Sin sector conocido (ni por BPIN ni por contratista): llenar a mano"))

    # Fechas, plazo y objeto
    datos_mod, fin_al_corte = analizar_modificaciones(mods, corte)
    firma, inicio, fin = fecha_txt(p1.get("firma_entidad")), fecha_txt(p1.get("inicio")), fecha_txt(p1.get("fin"))
    if fin_al_corte:
        notas.append(
            (
                "fechaTerminaContrato",
                f"Fecha fin cambiada después del corte ({fin:%Y-%m-%d}); se usó la vigente al corte",
            )
        )
        fin = fin_al_corte
    v["fechaFirmaContrato"] = firma
    v["fechaInicioContrato"] = inicio
    v["fechaTerminaContrato"] = fin or reglas.FECHA_SIN_TERMINACION
    v["plazoContrato"] = (fin - inicio).days if inicio and fin else ""
    if not (inicio and fin):
        notas.append(("plazoContrato", "Falta fecha de inicio o de terminación en SECOP"))
    v["objetoContrato"] = texto(p1.get("objeto")).upper()[:3000]

    # Anticipo
    anticipo = num(p7.get("anticipo"))
    v["anticipoContrato"] = "SI" if anticipo > 0 else "NO"
    if anticipo > 0:
        notas.append(("valorPagadoAnticipo", f"Tiene anticipo de {anticipo}: llenar valor y fecha de pago"))

    # Modificaciones
    v.update(datos_mod)
    liquidado = sin_tildes(p1.get("estado", "")).startswith("LIQUIDADO")
    if liquidado and datos_mod["fechaActaLiquidacion"] == reglas.FECHA_SIN_LIQUIDACION:
        notas.append(
            ("fechaActaLiquidacion", "Contrato liquidado sin fecha de liquidación en Modificaciones: verificar")
        )

    # Estado
    estado = reglas.ESTADO_REGLA.get(sin_tildes(p1.get("estado", "")))
    v["estadoContrato"] = estado if estado is not None else ""
    if estado is None:
        notas.append(("estadoContrato", f"Estado sin código: {p1.get('estado', '')}"))

    # Fuentes de recursos
    v["valorTotalSGP"] = num(p6.get("sgp"))
    v["valorTotalSGR"] = num(p6.get("sgr"))
    v["valorTotalPropios"] = num(p6.get("propios"))
    v["valorTotalPgn"] = num(p6.get("pgn"))
    v["valorTotalOtros"] = num(p6.get("credito")) + num(p6.get("otros"))

    # Pólizas (sin rechazadas/canceladas, sin repetir; regla: separadas por comas)
    rechazadas = ("RECHAZADO", "RECHAZADA", "CANCELADO", "CANCELADA")
    polizas = [g["poliza"] for g in garantias if g.get("poliza") and sin_tildes(g.get("estado", "")) not in rechazadas]
    v["nroPoliza"] = ",".join(dict.fromkeys(polizas)) if polizas else 0
    return v, notas
