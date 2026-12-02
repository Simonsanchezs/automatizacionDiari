"""Configuración que se puede ajustar sin tocar la lógica."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Excel que se usa si no se indica uno en el comando
ARCHIVO_BASE = "CONTRATACION_20260931_DIARI_PARA_REVISAR . cargado.xlsx"

# Formato de un periodo anterior, ya diligenciado: de ahí se aprenden el sector,
# el orden territorial y el nombre de los contratistas conocidos
ARCHIVO_REFERENCIA = "CONTRATACION_20260931_DIARI_PARA_REVISAR . cargado.xlsx"

# Fecha de corte por defecto (AAAA-MM-DD); se cambia con --corte o --sin-corte
FECHA_CORTE = "2026-09-30"

# Perfil de Edge: guarda la sesión de SECOP entre corridas
PERFIL_EDGE = RAIZ / "perfil_edge_secop"

PAUSA_SEG = (1.0, 2.5)  # pausa aleatoria entre contratos, en segundos
REINTENTOS = 2  # intentos por contrato si algo falla

# Si quieren seguir reportando los convenios con municipios con modalidad 11
# (como se hacía antes), poner True
CONVENIOS_MUNICIPIO_COMO_REGIMEN_ESPECIAL = False
