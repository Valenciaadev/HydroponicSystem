# Cámara local: un owner y consumidores independientes

2026-11-03. DEC-088/090; unidad interna de software, no despliegue.

El runtime de cámara actual abre/cierra captura junto al grant remoto. El cambio
separa esa propiedad: la captura permanece abierta mientras exista demanda local
AUTENTICADA o un grant remoto vigente. Rotar/vencer un grant y cerrar un consumidor
solo retira ese consumidor. Sin demanda, la captura queda idle, sin grabación.

El mismo CameraRuntime recibe opcionalmente un port local en memoria: contador
de sesiones autorizadas, offer del último frame y clear. El port no realiza I/O
bloqueante, no acepta contraseñas ni concede acceso; su futura composición debe
probar autenticación/revocación en el canal correspondiente. No listener nuevo,
scopes/TTL nuevos ni token remoto fabricado. No transportar vídeo por SQLite.

Consulta de demanda remota y publicación se ejecutan como tareas acotadas del
mismo runtime: una consulta en vuelo y una tarea de publicación, un único frame
pendiente que reemplaza al anterior. HTTP/relay lento o fallido no bloquea preview.
El permiso remoto se comprueba antes de publicar, incluyendo después de open;
no se amplía su expiración. Una publicación ya iniciada no se puede deshacer.
El cierre drena/cancela sus tareas y libera ambos recursos antes de terminar.

La fuente de demanda local es un port sin exposición pública en este corte.
No hay aún preview local en Desktop, transporte/decoder elegido, captura real,
WHIP real ni servicio instalado. Elegir el perfil JetPack/cámara requiere
inspeccionar la Jetson; no abrir otra captura desde Desktop para suplirlo.
Cámara/calendarios/HIL y aceptación A13–A18 siguen pendientes dentro de #27.

## Verificación local

15 casos nuevos:14 de fan-out/cierre/expiración y uno de drenaje HTTP. Suite
final CPython3.10:584 enumeradas por plataforma, Windows529 PASS/55 skips68.996s;
Linux575 PASS/9 skips53.725s. Omisiones previas sin ampliar. Compile/diff y ocho
espejos canónicos PASS. Logs .artifacts/recovery-20261103/local-camera-*-final.txt.
Linux efímero sin red/fuentes readonly; captura, HTTP y relay simulados y SQLite
temporal. La UI no cambió, ni el contrato API/serial/MQTT, DB/esquemas, config o
CLI de activación. Runtime sigue sin componer captura/WHIP/preview reales.
La nueva prueba de rotación exige mantener captura abierta y renovar solo el
publisher; no es una relajación del TTL. El cierre bloquea nuevas publicaciones,
espera la captura ya iniciada y no entrega su frame tardío. La consulta HTTP
iniciada se drena al cancelar su wrapper; su respuesta no se convierte en grant.

## Perfil Jetson recibido — 2026-11-03

Evidencia aportada por el usuario, no inspección remota ni prueba de captura:
L4T R36 REVISION4.7 (36.4.7), EABI aarch64, kernel_variant oot;
GStreamer/gst-inspect1.20.3. NVIDIA identifica36.4.7 como actualización de la
rama JetPack6; esto no demuestra instalación completa del metapaquete JetPack.
La guía multimedia R36 documenta GStreamer1.20. No pedir reinstalación para
continuar el diseño ni cambiar versiones/OS por este inventario.

El equipo reportado es Orin Nano. NVIDIA especifica que no tiene NVENC: no
seleccionar nvv4l2h264enc como encoder obligatorio ni confundir decodificación
acelerada con codificación. Evaluar formato USB nativo y, si hace falta,
codificación software disponible; resolución/FPS/CPU reales siguen sin medir.
No asumir H.264 nativo porque la cámara sea4K ni prometer ese rendimiento.

Inventario posterior recibido del usuario: v4l2src, appsink, appsrc,
videoconvert, jpegdec, h264parse, x264enc, avdec_h264 y nvv4l2decoder disponibles
según gst-inspect. No se verificó captura/encode/decode ni rendimiento por ese
inventario. El usuario instaló después v4l-utils1.22.1-2build1/arm64 y
libv4l2rds0; la instalación terminó correctamente sin actualizar otros paquetes.
La ausencia inicial de nodos ocurrió con la cámara desconectada, confirmado
por el usuario; no fue evidencia de un fallo de driver. Tras conectarla por USB,
se identifica MX Brio705 for Business (corregir el nombre genérico anterior).
Aparecen /dev/video0, /dev/video1 y /dev/media1. En esa conexión /dev/video0
enumera formatos de captura; /dev/video1 no enumera formatos en la salida
aportada. No asumir su función sin consultar capacidades adicionales ni tratar
el índice0 como identificador estable tras reconexión/reinicio.

Formatos enumerados en /dev/video0: YUYV, MJPG y NV12; no se anuncia H.264 en
esta consulta. No confundir MJPEG de la cámara con H.264 ya listo para WHIP.

| Formato | 1280x720 | 1920x1080 | 2560x1440 | 3840x2160 |
|---|---|---|---|---|
| YUYV | hasta60fps | hasta60fps | hasta24fps | hasta15fps |
| MJPG | hasta60fps | hasta60fps | hasta30fps | hasta30fps |
| NV12 | hasta60fps | hasta60fps | hasta30fps | no enumerado |

Todos los límites son capacidades anunciadas, no FPS/USB/CPU/latencia medidos.
Perfil inicial candidato para la futura prueba: MJPG1280x720 a30fps,
explícitamente enumerado; ajustar calidad/coste con medidas antes de fijar
perfil de producto. Inventario suficiente para preparar el adapter; no pedir
más rondas de diagnóstico USB mientras no aparezca un fallo nuevo. La captura
real, grabación o streaming no se autorizaron al aportar esta enumeración.

Falta diseñar auth/transporte local/decoder y conectar captura/publicación
reales. Mantener un solo owner, sin vídeo en SQLite ni captura en Desktop;
no fijar NVENC ni suponer rendimiento de x264enc por tener el plugin instalado.
Registro V4L2 aportado por usuario, sin copia de su terminal completa en Git.
SHA256 de la evidencia: d1632dd4a064115324c15a01816d35319f095d36c1f8942f9947cbbe084a12b6.

Fuentes primarias consultadas:
- https://forums.developer.nvidia.com/t/jetpack-releases-with-security-fixes-cve-2025-33182-cve-2025-33177/347678
- https://docs.nvidia.com/jetson/archives/r36.4.4/DeveloperGuide/SD/Multimedia/AcceleratedGstreamer.html
- https://docs.nvidia.com/jetson/archives/r36.4.4/DeveloperGuide/SD/Multimedia/SoftwareEncodeInOrinNano.html

## Adaptador opcional preparado — 2026-11-05

MJPEG720p30→H264 software, apertura diferida, memoria/edad acotadas y cancelación
drenada. Once pruebas con encoder GStreamer1.20 real y fuente sintética PASS;
sin dispositivo ni integración CLI/auth/WHIP. Ver DESKTOP_GSTREAMER_CAPTURE.md
y CURRENT_STATE para suite completa/SHA/CI. No declarar A15 terminado.
