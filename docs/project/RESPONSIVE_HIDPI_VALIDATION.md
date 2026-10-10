# HydroBox Desktop — Validación Responsive / HiDPI

Actualizado: **2026-10-10**. Este documento define la evidencia de HD-021;
no convierte una simulación offscreen en validación física.

## Alcance y criterio

**Cambio de alcance aceptado el 2026-10-10 (DEC-079):** el usuario excluye
1366×768 porque no se usará y 4K porque no tiene monitor. La aceptación de esta
entrega se centra en 1080p 100/125 % y 2K 125/150 %, y su revisión Windows/Linux
reportada. Conservamos abajo la matriz original como referencia/regresión;
1366/4K no son perfiles físicamente validados ni soportados por este cierre.
No afirmar backend/JetPack o sesiones hardware nuevas a partir de offscreen.

HydroBox usa **píxeles lógicos de Qt**. La escala del sistema se aplica antes de
crear `QApplication`; la aplicación no fuerza un DPI ni sustituye la preferencia
del sistema operativo.

Una combinación se acepta cuando:

- navegación, texto, controles y acciones permanecen accesibles;
- no hay superposición ni recorte de labels, inputs, botones o tablas;
- los formularios de características y registro muestran todo su contenido sin
  scroll interno;
- Inicio reorganiza tarjetas y paneles según el ancho lógico disponible;
- el contenido principal y la barra lateral conservan una ruta de scroll cuando
  la altura disponible no basta;
- foco de teclado, estados hover/pressed y textos en español siguen visibles;
- la evidencia identifica plataforma, resolución física, escala y viewport
  lógico, sin presentar offscreen como sesión gráfica real.

## Matriz canónica

| Perfil | Resolución física | Escala | Viewport lógico de referencia | Evidencia automatizada | Evidencia gráfica real |
|---|---:|---:|---:|---|---|
| Compacto | 1366×768 | 100 % | 1366×768 | Windows local + Linux CI: PASS | Windows/Linux: PENDIENTE |
| Full HD | 1920×1080 | 125 % | 1536×864 | Windows local + Linux CI: PASS | Windows/Linux: PENDIENTE |
| 2K | 2560×1440 | 150 % | 1707×960 | Windows local + Linux CI: PASS | Windows/Linux: PENDIENTE |
| 4K | 3840×2160 | 200 % | 1920×1080 | Windows local + Linux CI: PASS | Windows/Linux: PENDIENTE |
| Jetson | pantalla real por inventariar | escala real por inventariar | no asumir | arm64 package CI: PASS | **HARDWARE GATE / PENDIENTE** |

`PASS` automatizado significa geometría/estructura comprobada; no acredita la
calidad tipográfica de un monitor real. La matriz no combina 1366×768 con 200 %
como perfil normal de producto, aunque las pruebas de estrés también acotan el
formulario a ese viewport lógico extremo.

## Diseño implementado

- `views/display.py` configura HiDPI antes de `QApplication`, calcula geometría
  lógica disponible, centra ventanas y elige columnas/tamaño de formularios.
- Características de actuador, características de sensor y registro distribuyen
  campos en una cuadrícula estática según la altura disponible; no usan
  `QScrollArea`.
- Inicio ya no fuerza un logo de 462 px ni una única fila de seis tarjetas. Las
  tarjetas usan 1/2/3/6 columnas y los paneles usan 1/2/3 columnas según el
  ancho lógico detectado al construir la sesión fullscreen.
- La cámara remota, gráficas y tarjetas usan mínimos flexibles. La barra lateral
  y el contenido principal tienen contenedores desplazables para alturas
  reducidas y textos localizados largos.
- Login se centra en la pantalla disponible; Home toma la pantalla de la sesión
  de autenticación cuando Qt la expone.

## Reproducción automatizada

Desde el repo Desktop en Windows:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
& .\.venv\Scripts\python.exe -m unittest -v `
  tests.test_desktop_ux_regressions `
  tests.test_home_view_smoke `
  tests.test_responsive_hidpi

& .\.venv\Scripts\python.exe scripts\render-desktop-ux.py `
  "$env:TEMP\hydrobox-responsive-matrix" responsive
```

El renderer genera PNG y `responsive-matrix.json`, todos clasificados
`AUTOMATED_OFFSCREEN`. En este host Windows el plugin Qt offscreen no rasteriza
texto, aunque sí geometría, bordes y controles; por eso sus PNG no son evidencia
tipográfica. La CI Linux genera y publica el mismo artifact para inspección.

La ejecución oficial Linux `36376725105` sobre Desktop `24d5607` pasó los jobs
amd64 y arm64. En amd64 ejecutó los 16 tests UI contra el paquete instalado y
publicó `hydrobox-responsive-matrix-linux-amd64`: ocho PNG y el manifiesto de
los cuatro perfiles. La inspección offscreen confirmó texto legible, contenido
completo, separación positiva y ausencia de cortes/superposiciones. Esta
evidencia automatizada no acredita compositor, monitor ni escala física real.

## Checklist manual antes de cerrar Desktop #26

El reporte real del 2026-10-10 y sus correcciones locales en `89bdb2d` se trazan
en `DESKTOP_VISUAL_REVIEW_20261010.md`. Los perfiles recibidos agregan 1080p
100 % y 2K 125 % a la revisión. La matriz original conserva el resto como
criterios pendientes: las capturas anteriores describen defectos, no acreditan
la aceptación de la versión corregida. Pruebas actuales: 178/178 Python,
42/42 SQL, 43 focales Windows y 22 Linux, con renders revisados.
El usuario pidió detenerse ahora para una revisión general del nuevo bloque.

La segunda revisión queda en `0f9c026` y `DESKTOP_VISUAL_FOLLOWUP.md`: regresiones
de las 13 imágenes, prueba común Admin/Trabajador, fuentes 90–120 %, retorno de
cámara fullscreen, centrado y consultas UI en segundo plano. Suite actual
185/185 Python; revisión física del usuario sigue pendiente.

En cada plataforma real:

1. registrar SO, backend (`Windows`, `X11` o `Wayland`), resolución y escala;
2. abrir login Admin y Operator; comprobar error, foco, cierre y centrado;
3. abrir Inicio, Actuadores, Sensores, Historial, Usuarios, Hortalizas,
   Automatización, Smart Rules y Alertas;
4. abrir características de actuador/sensor, gestionar dosis, agregar usuario,
   nueva automatización, nueva Smart Rule y alertas de validación;
5. recorrer acciones con teclado y comprobar hover/pressed con puntero;
6. usar datos vacíos y registros con textos largos; verificar tabla/gráfica;
7. guardar capturas sin datos sensibles y anotar cualquier excepción.

Checkpoint operativo del 2026-10-10: se recibió el `.docx` y el zip de evidencia;
las correcciones están listas localmente. El desarrollo queda detenido para la
revisión general del usuario. Para esta revisión de interfaz no es
necesario conectar Arduino, sensores, actuadores ni cámara, y no debe iniciarse
el runtime Edge que controla hardware físico.

Linux offscreen y un runner arm64 **no equivalen** a Jetson con monitor real.
La aceptación de #26 fue modificada explícitamente por el usuario en DEC-079:
se usa su revisión visual Windows/Linux de los perfiles operativos y evidencia
automatizada, sin cerrar gates de hardware ni afirmar HIL/JetPack productivos.
`f61704e` completa las Preferencias autorizadas (199/199 Python, 31/31 focales
Windows/Linux); `DESKTOP_PREFERENCES.md` detalla límites y reproducción.
`76f3302` publicado y CI `38085836723` SUCCESS en amd64/arm64;
43/43 UI del paquete instalado y runtime arm64. 200/200 Python local en DB
temporal. Desktop #26 CLOSED / COMPLETED; HIL/JetPack y perfiles físicos
excluidos quedan fuera de este cierre.
