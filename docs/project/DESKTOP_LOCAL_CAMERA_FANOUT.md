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
