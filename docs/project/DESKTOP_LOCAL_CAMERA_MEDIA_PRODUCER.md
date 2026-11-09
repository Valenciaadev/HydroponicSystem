# Productor de vídeo local preparado en el proceso cámara

2026-11-08, #27/DEC-102. Adapter interno; CLI/config/runtime productivos NO lo
construyen todavía. Sin captura física, Jetson, DB persistente ni despliegue.

UnixLocalMediaServer implementa el port LocalPreview existente. Reutiliza
UnixLocalEndpoint (filesystem, SO_PEERCRED,4 conexiones y retirada de su inode)
en el proceso cámara separado. No crea cuenta/DB/proceso ni contiene captura,
decoder, control de actuadores o login. Posee su cliente auth y sus streams;
no posee ni cierra la captura/publicación remota de CameraRuntime.

## Ingreso y entrega

Handshake ASCII JSON+newline<=512B, claves exactas v entero1, op watch y ticket
`lcam-ticket-1.<64hex>`. No admite bearer humano, lease privado, password, UID,
site o control enviados por el viewer. El UID se toma del peer kernel validado.
Core consume ese ticket una vez contra sesión/canal/UID/scope originales por
su socket auth separado. Input/rechazo/timeout cierra solo ese stream; no hay
ack/error ficticio ni secreto en respuesta/log. La primera respuesta válida
es un cuadro con header acotado del formato local ya preparado.

Un AU pendiente por viewer; burst sobrescribe, nunca encola. offer y conteo de
sesiones son operaciones locales sin await/socket/auth RPC, como exige el port
existente. EncodedFrame H264/bytes<=2MiB; todos comparten referencia al frame.
Cada stream envía prefix+header y payload con drenado<=250ms y deadline original.
Permiso se comprueba antes/después del envío; el receptor deberá volver a
comprobar el deadline tras recibir y decodificar. Bytes ya enviados no reviven
por llegar tarde. Flush de lector atascado se aborta si no drena durante cierre;
no dejar socket/buffer sin owner tras finalizar su tarea.

Renovación debida500ms desde inicio conservador del permiso, fuera del bucle de
captura. Un único stream auth compartido, serializado por los cuatro owners
admitidos; espera TOTAL<=250ms incluido lock. Si no alcanza a renovar, expira y
cierra: jamás extiende por cola/retry ni bloquea captura. Presupuesto absoluto
corto vence sin bucle de renovaciones inmediatas. No nuevo scheduler/cola durable.

EOF/input extra/revocación/expiry retiran el viewer y su pending AU. Release
intenta cerrar solo su lease; detener el adapter drena streams y cliente auth,
incluso si se cancela el caller. No manda OFF, no afecta sesiones humanas ni
grants remotos. Limpieza usa tarea transitoria propia, no daemon/thread nuevo.

## Verificación inicial

31 focales Linux PASS4.407s. Incluyen11 del framing/watch,14 Unix de media con
autoridad fake,2 puras de configuración/drain y4 de roles completos. Estas últimas
usan Core/root y cámara UID10001 en DOS procesos y sockets REALES dentro de un
contenedor desechable. El código real de Edge se copia a temp traversable, sin
aflojar home/checkout del runner. Cámara no recibe SQLite ni password/hash.

La fuente es H264 sintético de GStreamer1.20 ya versionado para el decoder;
se comprueba identidad exacta de payload, no solo un contador. Cubren ticket de
sesión original, replay, logout selectivo, outage/reinicio del endpoint auth y
reconexión con ticket fresco sin nueva contraseña. No hay cámara física, broker,
relay o red externa. El paso root CI existente incorpora estos4 casos; la suite
normal no root omite exclusivamente los escenarios que exigen cambiar UID.

Con autoridad fake se comprueban burst1000→un pendiente, lector real atascado
con2MiB mientras otro sigue leyendo, deadline exacto/renovación500ms, API lenta,
captura/publicación remota simuladas que continúan al irse el viewer, cierre y
cancelación drenados. Primer test de conteo final esperaba active_sessions y
observó cleanup aún en curso: ahora espera final de cleanup, sin cambiar límites
del producto. Resultados finales completos y CI propia en CURRENT_STATE.

## Pendientes

Receiver Desktop3/autenticación de su servidor/boot, decoder+mailbox y borrado
de imagen independiente del decode, reconexión automática de la misma sesión,
composición de servicios/permisos/configuración y E2E visual. No atribuir cota
de IMAGEN1s al productor solo. Autorización máxima1s se conserva en headers y
tests; deben respetarla todos los consumidores. HIL/Jetson/WHIP/relay continúan
pendientes; cerrar UI nunca debe apagar cultivo/captura remota.

Suite final1092 enumeradas por plataforma: Windows987 PASS/105 skips127.990s;
Linux1082 PASS/10 skips58.712s,23 casos nuevos. Snapshot final3.58MB con283
hashes fuente/contratos/locks; las6 fuentes de esta unidad coinciden. Sin source
cambios después de estas suites. Publicación/CI propias en CURRENT_STATE.md.
