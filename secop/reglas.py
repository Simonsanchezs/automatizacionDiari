"""Reglas y códigos del formato CONTRATACION_AAAAMMDD (Estructura_Contratos_DIARI.xlsx).

Lógica pura: no lee archivos ni abre el navegador.
"""

import re

from .textos import sin_tildes, texto

# ----------------------------------------------------------------------------
# Valores por defecto que pide el formato
# ----------------------------------------------------------------------------
FECHA_SIN_PAGO_ANTICIPO = "1900-01-01"  # fechaPagoAnticipo
FECHA_SIN_TERMINACION = "1900-01-01"  # fechaTerminaContrato: "Si no existe usar 1900-01-01"
FECHA_SIN_LIQUIDACION = "1800-01-01"  # fechaActaLiquidacion: "Si no existe usar 1800-01-01"
SIN_PROYECTO = "NO APLICA"  # lineaProyecto: solo letras y espacios (no se admite "N/A")

# tipoContrato: textos tal como se usan en el formato
TC_CONVENIO = "CONVENIO DE ASOCIACION O COOPERACION"
TC_PRESTACION = "CONTRATO PRESTACIÓN DE SERVICIOS (BIENES Y SERVICIOS DE OPER"
TC_PERSONALES = "CONTRATO DE SERVICIOS PERSONALES"
TC_SUMINISTRO = "CONTRATO DE SUMINISTRO"
TC_COMPRAVENTA = "CONTRATO DE COMPRAVENTA"
TC_MANDATO = "CONTRATO DE MANDATO/ADMON.DELEGADA"

# estadoContrato: 1 Ejecución, 2 Suspendido, 3 Liquidado, 4 Adjudicado, 5 Reasignación, 6 Finalizado, 7 Suscrito
ESTADO_REGLA = {
    "EN EJECUCION": 1,
    "MODIFICADO": 1,
    "ACTIVO": 1,
    "SUSPENDIDO": 2,
    "SUSPENDIDOS": 2,
    "LIQUIDADO": 3,
    "ADJUDICADO": 4,
    "TERMINADO": 6,
    "CERRADO": 6,
    "FINALIZADO": 6,
    "FIRMADO": 7,
    "SUSCRITO": 7,
}

# ----------------------------------------------------------------------------
# Tipo de contratista según su nombre (en mayúsculas y sin tildes)
# ----------------------------------------------------------------------------
ENTIDAD_PUBLICA = re.compile(
    r"MUNICIPIO|ALCALDIA|ALCLADIA|\bDISTRITO\b|DEPARTAMENTO|GOBERNACION|E\.?\s?S\.?\s?E\b|HOSPITAL|"
    r"UNIVERSIDAD DE ANTIOQUIA|POLITECNICO|INSTITUTO|INSTITUCION UNIVERSITARIA|E\.?S\.?P\b|EMPRESAS PUBLICAS|"
    r"AREA METROPOLITANA|CORPORACION AUTONOMA|\bIDEA\b|INDEPORTES|TELEANTIOQUIA|TELEVISION DE ANTIOQUIA|SAVIA SALUD|"
    r"FABRICA DE LICORES|METROSALUD|PARQUES Y EVENTOS DE ANTIOQUIA|^VIVA$|\bNACIONAL\b|MINISTERIO"
)
# S.A.S., S.A. y E.S.P. solo como palabras sueltas: sin \b coincidían dentro de apellidos
# como MESA, SOSA o ESPINOSA y las personas naturales quedaban como empresa
EMPRESA = re.compile(
    r"\bS\.?A\.?S\b|\bS\.?A\b|LTDA|FUNDACION|CORPORACION|ASOCIACION|COOPERATIVA|UNIVERSIDAD|"
    r"CONSORCIO|UNION TEMPORAL|EMPRESA|\bE\.?S\.?P\b|COMPANIA|SOCIEDAD"
)

# ordenEntidadContratista: 1 Nacional, 2 Departamental, 3 Municipal, 4 No aplica
DEPARTAMENTAL = re.compile(
    r"DEPARTAMENTO DE ANTIOQUIA|GOBERNACION|INSTITUTO PARA EL DESARROLLO DE ANTIOQUIA|\bIDEA\b|FABRICA DE LICORES|"
    r"INDEPORTES|TELEANTIOQUIA|TELEVISION DE ANTIOQUIA|POLITECNICO COLOMBIANO JAIME ISAZA|UNIVERSIDAD DE ANTIOQUIA|"
    r"INSTITUCION UNIVERSITARIA DIGITAL DE ANTIOQUIA|TECNOLOGICO DE ANTIOQUIA|CULTURA Y PATRIMONIO DE ANTIOQUIA|"
    r"EMPRESA DE VIVIENDA DE ANTIOQUIA|^VIVA$|PARQUES Y EVENTOS DE ANTIOQUIA|\bACTIVA\b|SAVIA SALUD|"
    r"HOSPITAL MENTAL DE ANTIOQUIA|HOSPITAL LA MARIA|MARCO FIDEL SUAREZ|CESAR URIBE PIEDRAHITA|CARISMA|"
    r"BENEFICENCIA DE ANTIOQUIA|PENSIONES DE ANTIOQUIA|LOTERIA DE MEDELLIN|DEPARTAMENTAL"
)
NACIONAL = re.compile(
    r"\bNACIONAL(ES)?\b|MINISTERIO|\bSENA\b|ICBF|INSTITUTO COLOMBIANO|AGENCIA NACIONAL|SUPERINTENDENCIA|FINDETER|"
    r"ICETEX|COLPENSIONES|POLICIA|EJERCITO|ARMADA|FUERZA AEREA|FISCALIA|REGISTRADURIA|PROCURADURIA|"
    r"DEPARTAMENTO ADMINISTRATIVO"
)
MUNICIPAL = re.compile(
    r"MUNICIPIO|ALCALDIA|ALCLADIA|MUNICIPAL|\bDISTRITO\b|METROSALUD|EMPRESAS PUBLICAS DE MEDELLIN|\bEPM\b"
)
HOSPITAL_ESE = re.compile(r"E\.?\s?S\.?\s?E\b|HOSPITAL")


# ----------------------------------------------------------------------------
# Contratista
# ----------------------------------------------------------------------------
def digito_verificacion(nit: str) -> int:
    """Dígito de verificación DIAN."""
    pesos = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71]
    s = sum(int(d) * p for d, p in zip(reversed(nit), pesos, strict=False))  # el NIT es más corto que los pesos
    r = s % 11
    return r if r < 2 else 11 - r


def nit_base(doc) -> str:
    """Quita el dígito de verificación si viene incluido (NIT de 10 dígitos)."""
    doc = re.sub(r"\D", "", texto(doc))
    if len(doc) == 10 and digito_verificacion(doc[:9]) == int(doc[9]):
        return doc[:9]
    return doc


def es_municipio(nombre: str) -> bool:
    n = sin_tildes(nombre)
    return "MUNICIPIO" in n or "ALCALDIA" in n or "MUNICIPAL" in n


def nombre_contratista(nombre_secop) -> str:
    """Nombre en mayúsculas; 'Alcaldía de X - Antioquia' -> 'MUNICIPIO DE X'."""
    n = texto(nombre_secop).upper()
    n = re.sub(r"^ALCALD[IÍ]A\s+(MUNICIPAL\s+DE|DEL?\s+MUNICIPIO\s+DE|MUNICIPIO\s+DE|DE)\s+", "MUNICIPIO DE ", n)
    n = re.sub(r"\s*-\s*ANTIOQUIA$", "", n)
    return n


def orden_territorial(nombre: str, nit: str, es_nit: bool, tablas: dict) -> tuple[int, str | None]:
    """ordenEntidadContratista y, si hubo que suponerlo, una nota para revisar."""
    if nit in tablas["orden"]:
        return tablas["orden"][nit], None
    n = sin_tildes(nombre)
    if not es_nit:
        return 4, None  # persona natural
    if DEPARTAMENTAL.search(n):
        return 2, None
    if NACIONAL.search(n):
        return 1, None
    if MUNICIPAL.search(n) or es_municipio(nombre):
        return 3, None
    if HOSPITAL_ESE.search(n):
        return 3, f"E.S.E. ({nombre}): se asumió municipal (3); verificar si es departamental"
    if EMPRESA.search(n):
        return 4, None  # privado
    return 4, f"{nombre}: se asumió No aplica (4); verificar si es entidad pública"


# ----------------------------------------------------------------------------
# Formato de los campos
# ----------------------------------------------------------------------------
def solo_letras(t) -> str:
    """lineaProyecto: solo letras y espacios."""
    t = "".join(ch if ch.isalpha() or ch == " " else " " for ch in texto(t))
    return re.sub(r"\s+", " ", t).strip()


def alfanumerico_guion(t) -> str:
    """idContrato / numeroContratoInternoConvenio: solo letras, números y guiones."""
    return re.sub(r"[^A-Za-z0-9-]", "", texto(t))


# ----------------------------------------------------------------------------
# Clasificación del contrato
# ----------------------------------------------------------------------------
def modalidad_regla(tipo_proceso: str) -> int:
    """modalidadContrato según el "Tipo de proceso" de SECOP.

    1 Licitación, 2 Concurso de méritos, 3 Selección abreviada, 6 Mínima cuantía,
    7 Directa, 10 Privada, 11 Régimen especial, 13 Otros.
    """
    t = sin_tildes(tipo_proceso)
    if "LICITACION" in t and "ACUERDO MARCO" not in t:
        return 1
    if "CONCURSO" in t:
        return 2
    if "SELECCION ABREVIADA" in t:
        return 3
    if "MINIMA CUANTIA" in t:
        return 6
    if "DIRECTA" in t:
        return 7
    if "PRIVADA" in t:
        return 10
    if "REGIMEN ESPECIAL" in t:
        return 11
    return 13


def clasificar(c: dict, nombre: str) -> tuple[str, str]:
    """Devuelve (tipoContrato, esConvenioInterAdministrativo).

    `c` trae: tipo_de_contrato, justificacion_modalidad_de, objeto_del_contrato y tipodocproveedor.
    """
    tipo = texto(c.get("tipo_de_contrato"))
    just = texto(c.get("justificacion_modalidad_de"))
    objeto = sin_tildes(texto(c.get("objeto_del_contrato")))
    persona = texto(c.get("tipodocproveedor")).upper() != "NIT"

    convenio_ia = "Interadministrativ" in just or just == "Regla aplicable"
    if convenio_ia and (es_municipio(nombre) or just == "Regla aplicable"):
        return TC_CONVENIO, "SI"
    if just == "Decreto 092 de 2017":
        return TC_CONVENIO, "NO"

    if "MANDATO" in objeto or "ADMINISTRACION DELEGADA" in objeto:
        tc = TC_MANDATO
    elif tipo == "Suministros":
        tc = TC_SUMINISTRO
    elif tipo == "Compraventa" and "Presupuesto inferior" in just:
        tc = TC_COMPRAVENTA
    elif tipo == "Compraventa":
        tc = TC_SUMINISTRO
    elif persona and "Servicios profesionales" in just:
        tc = TC_PERSONALES
    else:
        tc = TC_PRESTACION
    return tc, "NO"
