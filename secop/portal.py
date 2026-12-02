"""Lectura de contratos en el portal SECOP II (www.secop.gov.co) con Playwright y Microsoft Edge.

Recorrido por contrato:
  Contratos > Buscar (número de idContrato) > Detalle > pestañas
    1 Información general      -> id SECOP, estado, objeto, fechas, contratista, firma
    2 Condiciones              -> garantías (número de póliza en el detalle de cada una)
    6 Información presupuestal -> fuentes de recursos y BPIN (+ nombre del proyecto)
    7 Ejecución del contrato   -> anticipo
    8 Modificaciones           -> adiciones, prórrogas, suspensiones, liquidación

Solo lee: hace clic en las pestañas y abre los detalles; nunca guarda nada en SECOP.
"""

import random
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Error as PWError
from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

from . import config, lectura

URL_LISTA = "https://www.secop.gov.co/CO1ContractsManagement/Tendering/ProcurementContractManagement/Index"
URL_CONTRATO = (
    "https://www.secop.gov.co/CO1ContractsManagement/Tendering/ProcurementContractEdit/View?docUniqueIdentifier={}"
)
EXTRACTOR_JS = Path(__file__).with_name("extractor.js").read_text(encoding="utf-8")

# Pestaña del contrato -> elemento que confirma que cargó
PESTANAS = {
    1: "#spnContractUniqueIdentifier",
    2: "#rdbgWarrantiesField",
    6: "#cbxBudgetOriginTotalValue",
    7: "#cbxAdvancedPaymentValueField",
    8: "#grdContractVersionsGrid_tbl",
}
ESTADOS_DESCARTAR = {"CANCELADO", "BORRADOR", "EN EDICIÓN", "EN EDICION", "RECHAZADO"}


class ContratoBloqueado(Exception):
    """El contrato tiene pestañas con candado o SECOP lo abrió en modo edición: se omite."""


# ----------------------------------------------------------------------------
# Navegación
# ----------------------------------------------------------------------------
def js(page, metodo, arg=None):
    """Ejecuta un método de extractor.js en la página."""
    if arg is None:
        return page.evaluate(f"async () => ({EXTRACTOR_JS}).{metodo}()")
    return page.evaluate(f"async (a) => ({EXTRACTOR_JS}).{metodo}(a)", arg)


def esperar_red(page, ms=15_000):
    try:
        page.wait_for_load_state("networkidle", timeout=ms)
    except Exception:
        pass


def ir(page, url):
    """page.goto tolerante: SECOP a veces redirige (avisos de la plataforma, login) a mitad de la carga."""
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=90_000)
    except PWError as e:
        if "interrupted by another navigation" not in str(e):
            raise
        try:
            page.wait_for_load_state("domcontentloaded", timeout=60_000)
        except PWError:
            pass


def asegurar_sesion(page):
    """Deja la página en la lista de Contratos. Si no hay sesión o SECOP muestra un aviso, espera al usuario."""
    ir(page, URL_LISTA)
    while True:
        try:
            page.wait_for_selector("#txtAllWords2Search", timeout=15_000)
            return
        except PWTimeout:
            if "PlatformAlert" in page.url:
                input(
                    "\n>>> SECOP muestra un aviso de la plataforma en la ventana de Edge.\n"
                    "    Léelo y ciérralo (o continúa) tú mismo; luego vuelve aquí y presiona Enter... "
                )
            else:
                input(
                    "\n>>> Inicia sesión en SECOP II en la ventana de Edge (con tu usuario y contraseña).\n"
                    "    Cuando veas el escritorio de SECOP, vuelve aquí y presiona Enter... "
                )
            ir(page, URL_LISTA)


def buscar_id(page, ref):
    """Busca el número en Contratos y devuelve (id CO1.PCCNTR, nota)."""
    if not page.url.startswith(URL_LISTA) or not page.query_selector("#txtAllWords2Search"):
        asegurar_sesion(page)
    filas = [f for f in js(page, "buscar", ref) if f["id"]]
    buscado = ref.upper()

    def num_contrato(f):
        return f["referencia"].strip().upper()

    def num_proceso(f):
        return f.get("proceso", "").strip().upper()

    # 1) número del contrato idéntico; 2) número del proceso idéntico;
    # 3) número del contrato que contiene el número (ej. "0220 DE 2026 IDEA - 4600019620", "C26AS132D2915")
    nota = ""
    candidatos = [f for f in filas if num_contrato(f) == buscado]
    if not candidatos:
        candidatos = [f for f in filas if num_proceso(f) == buscado]
        if candidatos:
            nota = (
                f"Encontrado por el número del proceso; número del contrato en SECOP: '{candidatos[0]['referencia']}'"
            )
    if not candidatos:
        candidatos = [f for f in filas if buscado in num_contrato(f)]
        if candidatos:
            nota = f"Número del contrato en SECOP: '{candidatos[0]['referencia']}' (contiene {ref}): verificar"
    if not candidatos:
        return None, f"No aparece en Contratos ({len(filas)} resultados parecidos)"

    vigentes = [f for f in candidatos if f["estado"].upper() not in ESTADOS_DESCARTAR] or candidatos
    if len(vigentes) > 1:
        nota = (
            (nota + " | " if nota else "")
            + "Varios contratos posibles: "
            + ", ".join(f"{f['id']} '{f['referencia']}' ({f['estado']})" for f in vigentes)
        )
    return vigentes[0]["id"], nota


def abrir_pestana(page, n):
    page.click(f"#stepDiv_{n}")
    esperar_red(page)
    page.wait_for_selector(PESTANAS[n], state="attached", timeout=60_000)
    time.sleep(0.5)


def leer_contrato(page, id_secop):
    """Abre el contrato y lee sus pestañas. Lanza ContratoBloqueado si no se debe tocar."""
    ir(page, URL_CONTRATO.format(id_secop))
    esperar_red(page)
    if "PlatformAlert" in page.url:
        raise RuntimeError("SECOP mostró un aviso de la plataforma")
    if "AccessErrorPage" in page.url:
        raise RuntimeError("El usuario no tiene acceso a este contrato")
    if not page.query_selector("#stepDiv_1"):
        raise RuntimeError("No cargó la página del contrato (¿se cerró la sesión?)")
    candado = js(page, "pestanasBloqueadas", list(PESTANAS))
    if candado["bloqueadas"]:
        raise ContratoBloqueado(f"Pestañas bloqueadas {candado['bloqueadas']}: {candado['detalle']}")
    if "/ProcurementContractEdit/Update" in page.url:
        # SECOP abrió el contrato en modo edición: cambiar de pestaña envía el formulario, así que no se toca.
        raise ContratoBloqueado("SECOP abrió el contrato en modo edición; se omite para no modificar nada")
    datos = {}
    for n in PESTANAS:
        abrir_pestana(page, n)
        if n == 1:
            # La tarjeta del contratista carga aparte: esperar a que aparezca su número de documento
            try:
                page.wait_for_function(
                    "() => /Número de documento\\s*\\d/.test("
                    "(document.getElementById('stphStepsPlaceHolder') || {}).innerText || '')",
                    timeout=20_000,
                )
            except Exception:
                pass
        if n == 2:
            datos["garantias"] = js(page, "garantias")
        elif n == 8:
            datos["modificaciones"] = js(page, "modificaciones")
        else:
            datos[f"paso{n}"] = js(page, "paso", n)
    return datos


# ----------------------------------------------------------------------------
# Recorrido de todos los contratos
# ----------------------------------------------------------------------------
def leer_en_secop(refs: list[str], ruta_lectura: Path, releer: bool = False, limite: int | None = None) -> None:
    """Lee en SECOP los contratos pendientes y guarda cada lectura en ruta_lectura (.jsonl)."""
    pendientes = _pendientes(refs, lectura.cargar(ruta_lectura), releer)
    if limite:
        pendientes = pendientes[:limite]
    print(f"Por leer en SECOP: {len(pendientes)} (ya leídos: {len(refs) - len(pendientes)})")
    if not pendientes:
        return

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(config.PERFIL_EDGE), channel="msedge", headless=False, viewport={"width": 1400, "height": 900}
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        # Si SECOP pregunta "¿salir sin guardar?" al dejar una página, se sale SIN guardar.
        page.on("dialog", lambda d: d.accept())
        asegurar_sesion(page)
        for n, ref in enumerate(pendientes, 1):
            print(f"[{n}/{len(pendientes)}] {ref}", end=" ", flush=True)
            reg = _leer_uno(page, ref)
            if reg.get("bloqueado"):
                print("->", reg["id"], "BLOQUEADO (se omite)")
            else:
                print("->", reg.get("id") or ("NO ENCONTRADO" if reg["ok"] else "ERROR"))
            lectura.guardar(ruta_lectura, reg)
            time.sleep(random.uniform(*config.PAUSA_SEG))
        ctx.close()


def _pendientes(refs, hechos, releer):
    """Contratos por leer. Se vuelven a intentar los errores, los no encontrados (la búsqueda es rápida)
    y las lecturas incompletas (sin documento del contratista). Los bloqueados, solo con --releer."""

    def incompleto(reg):
        d = reg.get("datos")
        return bool(d) and not d.get("paso1", {}).get("documento")

    return [
        r
        for r in refs
        if releer
        or not hechos.get(r, {}).get("ok")
        or not hechos.get(r, {}).get("encontrado")
        or incompleto(hechos.get(r, {}))
    ]


def _leer_uno(page, ref):
    """Busca y lee un contrato, con reintentos. Devuelve el registro que se guarda en el .jsonl."""
    reg = {"ref": ref, "ok": False}
    for intento in range(1, config.REINTENTOS + 1):
        id_secop = ""
        try:
            if ref.upper().startswith("CO1.PCCNTR."):
                id_secop, nota = ref, ""
            else:
                id_secop, nota = buscar_id(page, ref)
            if not id_secop:
                return {"ref": ref, "ok": True, "encontrado": False, "nota": nota}
            return {
                "ref": ref,
                "ok": True,
                "encontrado": True,
                "id": id_secop,
                "nota": nota,
                "leido": _ahora(),
                "datos": leer_contrato(page, id_secop),
            }
        except ContratoBloqueado as e:
            return {
                "ref": ref,
                "ok": True,
                "encontrado": True,
                "bloqueado": True,
                "id": id_secop,
                "nota": str(e)[:300],
                "leido": _ahora(),
            }
        except Exception as e:
            reg = {"ref": ref, "ok": False, "error": f"{type(e).__name__}: {e}"[:300]}
            print(f"\n   intento {intento} falló: {reg['error'][:120]}", end=" ")
            time.sleep(3)
            try:
                asegurar_sesion(page)
            except Exception:
                pass
    return reg


def _ahora():
    return datetime.now().isoformat(timespec="seconds")
