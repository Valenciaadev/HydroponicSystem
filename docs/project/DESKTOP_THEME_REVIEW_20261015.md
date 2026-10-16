# Desktop — seguimiento de temas y apertura de editores

2026-10-15, HD-022 / Desktop #27, Fase 31. Publicado con `4bb4512`,
CI propia `38697424027` SUCCESS ambos jobs. Fuente: once capturas del usuario y
solicitud adicional de conservar la paleta en selección, clave y login.

## Correcciones

- `c51fc54`: Nueva automatización y Nueva regla conectaban `clicked(bool)`
  directamente con un método decorado que reenviaba todos los argumentos.
  Las capturas muestran el TypeError en `rule_reads.py:34`; una prueba de clic
  real reprodujo la excepción no controlada antes del fix. Un adaptador de
  señal descarta únicamente `checked`. No se relajan las guardas de sesión,
  epoch, single-flight, cancelación ni autorización; no se añade catch-all.
  Dos regresiones pulsan ambos botones con lectura normal/diferida; la segunda
  carga catálogos, construye el editor real y cancela sin WRITE.
- `01b9d5b`: acentos legacy `#30EACE`/`#25C9B0` pasan a primary/hover de la
  paleta; la recomendación de dosis usa muted. Los contornos de dosis,
  Características de sensores/actuadores, registro y filtro de usuarios ya no
  quedan fijados en turquesa al cambiar a Océano o Grafito.
- Las variantes explícitas primary/outline se resuelven también sobre el
  botón, porque una regla legacy del padre o un estilo local gana al stylesheet
  global. Se conservan hover/pressed/disabled y el texto blanco especial del
  toggle Automation; no se cambian los significados danger/warning/success.
- Actualizar en Sensores, Historial, Usuarios y Cultivos usa outline: fondo
  transparente y contorno del acento activo. Sensores ya declaraba la variante,
  pero su regla local heredada ganaba al estilo global.
- El cultivo actual sigue resaltado y separado del desplegable abierto. Su
  distintivo ahora es una etiqueta compacta centrada verticalmente, transparente
  y con contorno/acento del tema; no parece un botón sólido ni llena el alto.
- Registro conserva validación, campos y submit, pero Cancelar/Aceptar no se
  expanden y quedan juntos a la derecha en una y dos columnas.
- Selección de rol, confirmación de trabajador y clave administrativa tienen
  acciones outline del tema. Ambos logins usan contornos del tema en campos y
  acciones. La paleta continúa cargándose desde QSettings antes de construir
  la autenticación y se aplica también a widgets ya abiertos. No se escribe
  identidad, contraseña o clave administrativa en las preferencias.

## Verificación

Ocho métodos nuevos: seis en `test_theme_compatibility`, uno en cada suite de
modales/catálogos. Sin heredar TestCase importados ni duplicar discovery.

- Suite oficial: **724/724**, fresh Core v7/MariaDB 10.6 temporal. Contenedor
  `hydrobox-automation-repository-test-20261015004151-c613c3` eliminado por el
  verificador. No SQL nuevo ni migration de una base persistente.
- **99/99** focales Windows nativo, **99/99** Linux vendor y **99/99** Linux
  venv system-site-packages. Docker local sin red, fuente archivada y copias
  explícitas de archivos modificados; sin montar `.env` ni todo el workspace.
- Tras explicitar el mock de nutrientes de la nueva fixture: **6/6 finales**
  Windows nativo y **6/6** en cada perfil Linux. La suite oficial no se repitió
  entera por este ajuste exclusivo de fixture; el código productivo no cambió.
- Compilación, `pip check`, diff/staging check PASS. Ambos jobs Linux incluyen
  el nuevo módulo y su guarda comprueba los comandos ejecutados, no solo paths.
- 18 capturas sintéticas por pasada de QA: tres paletas, registro/dosis,
  Usuarios/Cultivos y selección/login. Se usaron las capturas Qt **windows**
  finales para revisar textos, contornos, distintivo y alineación; la pasada
  offscreen Windows omitía glifos y no acredita legibilidad. QA fuera del repo
  en `.hydrobox-review-20261015/theme-fixes`, no imágenes personales en Git.

Trazabilidad de fallos de la comprobación: el primer test de contorno tomó el
estado disabled durante una READ diferida y obtuvo correctamente el color
border, no primary. Se espera explícitamente enabled, manteniendo los asserts
de color/fondo. Una ejecución del segundo perfil Linux se cortó al editar un
helper montado mientras bash aún lo leía; se repitió con script independiente
estable y pasó. No son causas de los cierres de editores ni evidencia contra Qt.
La fixture final sustituye el servicio de nutrientes antes de mostrar dosis;
no usa una consulta real para comprobar colores.

## Límites y continuidad

No se modifican DB persistente, configuración del usuario, control físico,
timestamps, permisos, servicios de dominio o contratos compartidos. Revisión
automatizada no equivale a aceptación humana de todos los tamaños/estados, ni
a HIL/cámara/JetPack. Los warnings sip preexistentes no motivan un upgrade.

Push autorizado de `2e5aab1`/`549caa6` (Mi cuenta), `c51fc54`, `01b9d5b` y
`4bb4512` cumplido a `origin/feature/db-v2`. CI `38697424027` SUCCESS ambos jobs
intento 1, SHA4bb4512: 585/540 UI/API (1 skip cada uno), 15 scripts y ambos
27 media/controller/renders/runtime/upgrade/remove/artifacts. Logs confirman
cinco perfil y ocho temas/clics en ambas arquitecturas. Sin rerun/SIGSEGV nuevo.
El sucesor `15fd367` libera buffers PDF antes de entregar el temporal;
publicado con51f118f, CI38699565376 SUCCESS ambos intento1:
DESKTOP_HISTORY_PDF_STAGE_RETENTION.md. Input JSON worker posterior publicado
cona9186cc/CI38825858316 SUCCESS ambos intento1:
DESKTOP_HISTORY_PDF_INPUT_STREAM.md.
#27/PERF-01 permanecen abiertos, sin avanzar a otro issue por este seguimiento.
