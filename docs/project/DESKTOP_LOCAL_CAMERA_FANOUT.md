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

Faltan inventario de plugins y nodos/formatos V4L2 antes de fijar captura,
codec/decoder y transporte local. Consultar gst-inspect por plugin y
v4l2-ctl --list-devices (si está instalado); no ejecutar gst-launch, STREAMON,
abrir captura, instalar paquetes o modificar servicios por esta comprobación.
El transporte local también requiere el diseño de autorización entre los
procesos existentes: las versiones por sí solas no acreditan preview operativo.

Fuentes primarias consultadas:
- https://forums.developer.nvidia.com/t/jetpack-releases-with-security-fixes-cve-2025-33182-cve-2025-33177/347678
- https://docs.nvidia.com/jetson/archives/r36.4.4/DeveloperGuide/SD/Multimedia/AcceleratedGstreamer.html
- https://docs.nvidia.com/jetson/archives/r36.4.4/DeveloperGuide/SD/Multimedia/SoftwareEncodeInOrinNano.html
