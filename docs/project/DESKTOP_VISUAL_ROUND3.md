# Tercera revisión visual de Desktop

Actualizado: 2026-10-10. **IMPLEMENTADO LOCALMENTE / ACEPTACIÓN PENDIENTE**.
Las nueve capturas del usuario dirigen este corte. Reemplaza la distribución
de Inicio y la ubicación de utilidades de `DESKTOP_VISUAL_FOLLOWUP.md`;
las otras correcciones de ese documento permanecen.
Implementación: `e92020e` sobre `feature/db-v2`.

## Correcciones

- Inicio: seis tarjetas de sensores arriba, dos gráficas apiladas a la
  izquierda, cámara a la derecha y seis gauges en tarjetas independientes
  debajo de ella. Reflujo vertical y gauges en dos columnas en ancho reducido.
  El tamaño de cámara se acota por el viewport, no por el contenido ampliado,
  para evitar un ciclo de crecimiento que provocaba scroll en 1080p/125 %.
- Cámara: borde blanco cuadrado, sin franja «Abrir en pantalla completa».
  Clic/teclado sobre el propio recuadro conserva fullscreen y retorno.
- Actuadores, Sensores e Historial: eliminado el fondo celeste heredado de los
  textos/iconos. `QLabel` deriva de `QFrame`: los selectores locales de tarjeta
  `QFrame { ... }` ahora quedan ligados al propietario por ID, conservando el
  borde degradado de la tarjeta pero no pintándolo en sus descendientes.
- Hortalizas: viewport y contenido de scroll transparentes; el contenedor de
  detalles también es transparente. Solo las tarjetas individuales tienen
  fondo y borde; no existe otra tarjeta oscura debajo.
- Avisos y Preferencias: retirados de la tarjeta de navegación y anclados
  fuera del scroll en la esquina inferior izquierda. Botones outline con
  texto, iconos, hover y acceso existentes; no son vistas checkables.
- Correcciones compartidas por Administrador y Trabajador. Hortalizas conserva
  su acceso administrativo: no se ampliaron permisos.

## Verificación y límites

- **188/188 Python** con `verify-automation-repository.ps1`, fresh Core v7 en
  MariaDB temporal y cleanup confirmado. No se modificó SQL ni DB persistente.
- **23/23 focales** Windows/offscreen, incluidos tres nuevos tests: orden de
  paneles/gauges, utilidades fuera de navegación y color de píxel del texto.
- **23/23 focales Linux/offscreen** en contenedor desechable Python 3.10;
  capturas de ambos roles en 1536×864 con `QT_SCALE_FACTOR=1.25`. No equivale
  a una prueba física en Jetson ni en un compositor Linux con monitor.
- Compilación, `pip check` y `git diff --check` correctos.
- Renders Qt Windows de ambos roles en los cuatro viewports: 1920×1080,
  1536×864, 2048×1152 y 1707×960. Los manifests registran DPR efectivo del
  host (1.25); son capturas automatizadas, no cambios reales de escala del OS.
- Fixtures ampliadas a seis hortalizas/rangos y órdenes `sent`, sin ACK:
  ahora se captura también `hortalizas-detalle`. Esto cubre fondos antes
  ocultos por fixtures vacías. Los datos son sintéticos y nunca se persisten.
- Evidencia local fuera de Git: `.hydrobox-review-20261010/round3-windows/`
  y `round3-linux/` en la raíz del workspace. Reproducir con
  `scripts/render-visual-review.py`.

Fullscreen solo amplía el estado remoto presentado: **Desktop aún no reproduce
WHEP ni video físico**. No se fabricaron mediciones, ACK ni sesiones de cámara.
Web, Mobile, Edge, Firmware, secretos y bases persistentes permanecen intactos.
Las pruebas automatizadas no sustituyen aceptación en Windows/Linux/Jetson
con monitor. CI remota requiere push autorizado.

## Continuidad

### Ajuste final de tamaños — `22bc594`

La última captura del usuario pidió ampliar cámara, gauges y tarjetas de
sensores sin reorganizar las vistas. Inicio ahora reparte el ancho 1:1 entre
gráficas y monitor. La cámara llena la columna derecha y su altura ocupa el
espacio restante, sin el límite cuadrado de 440 px que dejaba grandes vacíos.
Conserva borde blanco, clic/teclado y retorno fullscreen.

Las tarjetas de gauges ganan ancho y tienen altura mínima de 132 px lógicos;
las de sensores pasan de 140 a 160 px mínimos (máximo 210). Las pruebas ya no
exigen cámara cuadrada: comprueban que llene su columna, dimensiones ampliadas,
gauges separados y ausencia de scroll extra en los perfiles normales.

Verificación nueva: **23/23 focales Windows/offscreen**, compilación y diff
check. Ocho capturas Qt Windows de Inicio en los cuatro viewports, ambos roles,
en `.hydrobox-review-20261010/home-sizing-windows/`. El renderer admite
`--home-only` junto con `--worker` para revisar solo esta vista. No se repitió
Linux ni MariaDB: 23/23 Linux y 188/188 Python arriba corresponden al corte
anterior. Los cambios siguen limitados a presentación; no hay SQL/contratos.

Detenerse para revisión del usuario; sin push ni cierre de HD-021/Desktop #26.
No iniciar otra fase. Edición de perfil y paletas arbitrarias siguen pendientes,
fuera de estas correcciones visuales.
