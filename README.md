# SECOP II → formato de contratación

Llena el formato de contratación (`CONTRATACION_AAAAMMDD.xlsx`) leyendo cada contrato en el portal SECOP II con el usuario de la entidad.

## Instalación

Necesitas Windows con Microsoft Edge y Python 3.12.

```powershell
pip install -r requirements.txt
```

Ejecuta los comandos desde la carpeta del proyecto.

## Uso

### Archivo de entrada

- Es el Excel del formato de contratación. Guárdalo en la carpeta del proyecto.
- La fila 1 debe tener los encabezados del formato.
- La columna `idContrato` debe tener, en cada fila, el número del contrato en SECOP o su ID (`CO1.PCCNTR.…`).

### Primera vez

1. Haz una prueba con pocos contratos:
   ```powershell
   python secop_portal.py "MI_ARCHIVO.xlsx" --limite 5
   ```
2. En la ventana de Edge que se abre, inicia sesión en SECOP II.
3. Vuelve a la terminal y presiona **Enter**.

La sesión queda guardada en `perfil_edge_secop/`. Las siguientes veces normalmente no hay que volver a iniciar sesión.

### Comandos

```powershell
python secop_portal.py "MI_ARCHIVO.xlsx"
python secop_portal.py "MI_ARCHIVO.xlsx" --sin-corte
python secop_portal.py "MI_ARCHIVO.xlsx" --corte 2026-12-31
```

| Opción | Qué hace |
|---|---|
| `--limite N` | Lee solo N contratos (para probar). |
| `--corte AAAA-MM-DD` | Las modificaciones aprobadas después de esa fecha no se cuentan. |
| `--sin-corte` | Cuenta todas las modificaciones hasta hoy. |
| `--solo-excel` | No abre SECOP; vuelve a generar el Excel con lo que ya se leyó. |
| `--releer` | Vuelve a leer en SECOP todos los contratos, aunque ya se hayan leído. |
| `--todo` | Sobrescribe también las celdas que ya tienen valor (por defecto solo llena las vacías). |

Si el script se interrumpe, al volver a correrlo sigue donde iba.

### Resultado

- **`<archivo> - LLENADO PORTAL.xlsx`**: es el formato diligenciado. Revisa la hoja **Revisar**, donde están los datos que hay que verificar a mano.
- **`<archivo> - lectura SECOP.jsonl`**: es lo que se leyó en SECOP. Lo usan `--solo-excel` y las corridas siguientes.

## Configuración

Las variables están en [`secop/config.py`](secop/config.py).

| Variable | Qué es |
|---|---|
| `ARCHIVO_BASE` | Excel que se usa si no se indica uno en el comando. |
| `ARCHIVO_REFERENCIA` | Formato de un periodo anterior, ya diligenciado. De ahí se toman el sector, el orden territorial y el nombre de los contratistas que ya se conocen. |
| `FECHA_CORTE` | Fecha de corte por defecto (`AAAA-MM-DD`). Se usa cuando el comando no lleva `--corte` ni `--sin-corte`. |
| `PAUSA_SEG` | Pausa aleatoria entre contratos, en segundos. |
| `REINTENTOS` | Número de intentos por contrato si algo falla. |
| `CONVENIOS_MUNICIPIO_COMO_REGIMEN_ESPECIAL` | `True` para reportar los convenios con municipios con modalidad 11. |

## Estructura

```
secop_portal.py      Punto de entrada
secop/
  config.py          Configuración
  cli.py             Opciones de línea de comandos y flujo principal
  portal.py          Navegación en SECOP II (Playwright + Edge)
  extractor.js       Código que se ejecuta en la página de SECOP para leer cada pestaña
  lectura.py         Guarda y carga lo leído (.jsonl)
  calculo.py         Convierte lo leído en los campos del formato
  reglas.py          Códigos y reglas del formato
  textos.py          Limpieza de textos, montos y fechas
  excel.py           Lectura y escritura de los Excel
```

## instalacion

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id Git.Git
git clone https://github.com/Simonsanchezs/automatizacionDiari.git
cd automatizacionDiari
python -m pip install -r requirements.txt

python -m ruff check .
```
