# Composición del proceso de cámara

Preparada y probada en entorno aislado el 2026-11-08. No instala servicios ni abre
dispositivos. El CLI sigue ofreciendo únicamente check-config/self-test; no se
ha habilitado un modo de ejecución física ni desplegado configuración en Jetson.

## Un proceso, la misma captura

`CameraAssembly` recibe configuración y los ports explícitos de captura, control
remoto, publicador y reloj. Su constructor no lee boot, crea sockets ni selecciona
hardware. Al ejecutar configura opcionalmente el servidor MEDIA y su cliente
auth, y los pasa al `CameraRuntime` existente. No añade otra captura, DB,
identidad, scheduler ni daemon. No elige por sí solo GStreamer o WHIP.

`CameraConfig.local_preview` requiere el conjunto completo de socket MEDIA,
allowlist de viewers, socket auth y UID esperado de Core. Las rutas deben ser
absolutas/acotadas y pertenecer a directorios separados. El site/device debe ser
canónico y la cámara estar habilitada explícitamente. Defaults vacíos mantienen
el preview desactivado. Los templates no contienen secretos ni asignan roles
reales del sistema.

El servidor autentica el UID del visor antes de consumir su ticket y el cliente
comprueba Core. Se mantiene el framing/boot/scope/deadline ya probado. Todos deben
compartir host, boot y namespace monotónico; esto aún debe validarse en el
despliegue real. No se descubre automáticamente un puerto o dispositivo.

## Fallos y limpieza

Un error esperado al abrir el endpoint/leer boot deja un diagnóstico estático
`LOCAL_PREVIEW_UNAVAILABLE`. Solo después de limpiar ese intento continúa el
runtime remoto sin preview. No se absorben errores arbitrarios del runtime ni
fallos de cleanup. Core desconectado no impide publicar a un espectador remoto;
la autorización local se intenta cuando hay un ticket y se mantiene separada.

Una parada previa no abre recursos. Si llega mientras arranca MEDIA no se abre
después captura/publicador. La cancelación drena runtime nativo y servidor/auth
en un owner protegido, incluso si vuelve a cancelarse. Un error al cerrar el
runtime no omite la limpieza de MEDIA. El cierre es del proceso cámara explícito;
cerrar Desktop únicamente retira a ese espectador y no solicita este cierre.

## Pruebas ejecutadas

- Doce casos nuevos de configuración/composición: defaults sin I/O, pares
  incompletos/roles/rutas, ports/scope compartidos, fallo local aislado, boot
  fallido, cancelación durante start, cancelación repetida y errores de limpieza.
- Suite completa Edge:1124 casos enumerados en Windows y Linux, con omisiones
  previstas; resultados exactos en CURRENT_STATE.
- Cinco recorridos nativos Linux con PyAV/Qt, sockets y UIDs reales. El nuevo
  fixture ejecuta Core compuesto con serial simulada, otro proceso de cámara con
  UID10001 y H264 sintético, y Desktop con su sesión de recuperación original.
  Después de cerrar Desktop, el contador de publicación remota sigue creciendo,
  las aperturas/cierres no cambian, otra sesión lee sensores y Core sigue activo
  sin órdenes físicas pendientes. La publicación remota es un port simulado,
  no una transmisión real Web/Mobile o relay.
- 39 verificaciones de empaquetado. El workflow incorpora el recorrido compuesto
  también en AMD64/ARM64 y dispara ante cambios en Core/cámara/fixtures relevantes.

No se accedió a cámara, Nano, GPIO, Jetson, red o DB real. La captura sintética
usa el fixture H264 existente; el proceso de cámara no puede leer el directorio
SQLite privado del Core. No hay evidencia nueva de rendimiento físico30fps.

## Aceptación adicional de arranque y reinicio (2026-11-09)

Siete recorridos nativos finales PASS en 13.507 s, incluyendo dos nuevos casos:

- Main sin configuración API abre recuperación local con el servidor remoto
  indisponible. Muestra vídeo y una medición nueva de valor cero, sin construir
  identidad API. SQLite conserva telemetría pendiente; salir no detiene Core.
- Reiniciar Core sobre el mismo SQLite conserva la credencial, pero invalida
  sesiones y permisos efímeros. Desktop limpia la imagen y la contraseña; solo
  un nuevo ingreso explícito recupera acceso. Una lectura antigua no aparece
  como viva. La captura y el publicador remoto simulado continúan sin reaperturas
  ni órdenes físicas.

Son pruebas de aceptación con H264 sintético, procesos/UIDs y sockets Linux
reales; no verifican una cámara física, red remota ni calidad/rendimiento Jetson.
No cambian código de producto ni los contratos. Evidencia exacta en CURRENT_STATE.

## Fuente sintética viva GStreamer (2026-11-09)

Se verificó además el recorrido completo con `videotestsrc`: conserva el pipeline
MJPEG720p30 → jpegdec → x264 → h264parse → appsink del adaptador existente y
sustituye únicamente la fuente V4L2 en el proceso desechable. Un path inexistente
se intercepta antes de usarlo. El proceso mantiene su UID independiente y envía
por Unix MEDIA al receptor PyAV/Qt de Main sin configuración API.

La prueba comprueba imagen1280×720 que se actualiza, una sola apertura/pipeline,
ningún publicador remoto abierto estando offline y limpieza al salir sin parar
Core. Se ejecutaron19 pruebas finales en Linux/Ubuntu22.04, Python3.10,
GStreamer1.20 y PyAV16.1.0: PASS11.865s; también39 guards de empaquetado PASS0.206s.
Snapshot, manifiesto y log camera-gst-preview-*-20261109 en .artifacts.

El workflow de paquete habilita esta prueba en AMD64 y ARM64 con dependencias de
verificación instaladas en el runner; el .deb no incorpora captura/GStreamer/GI.
El resto de plataformas omite solo el caso opt-in. La CI del nuevo commit debe
confirmarse por su propio SHA. No se midió rendimiento ni cámara real en Jetson.

## Arranque frío del fixture (2026-11-09)

El paquete0f20947 pasó el chequeo del receptor instalado en ambas arquitecturas,
pero la prueba ARM64 de GStreamer agotó3s antes de READY. El fixture inicializaba
GI síncronamente antes del bucle, mientras el adaptador productivo lo hace en su
worker. La corrección mueve únicamente esa inicialización del fixture al backend
real sustituido; no cambia código de producto ni el límite READY3s.

Una barrera determinista mantiene bloqueada la carga nativa mientras Core/Qt
reciben una lectura nueva de cero. Al liberarla llega1280x720. El primer cuadro
tiene presupuesto de arranque frío10s (el adapter permite5s en get_state); la
caducidad de permisos/imagen<=1s y el timeout global CI permanecen intactos.
Diecinueve casos finales locales PASS14.637s. Ver CURRENT_STATE para CI propia;
no se afirma que ese verde local sea aceptación ARM64 ni prueba física.

## Límites restantes

Validar inventario, permisos/usuarios Linux, unidades de servicio, namespace y
perfil físico en Jetson; resolver contrato/topología del publicador WHIP/relay y
probar caída/retorno de red reales, además de HIL/calibración de sensores y Nano.
La preparación software no termina #27/A17 ni autoriza activar hardware. El
timeout previo de CI sigue registrado aparte; no se atribuye a este componente
ni se declara corregido sin evidencia.
