# Cliente de autorización de cámara local preparado

2026-11-08, #27/DEC-102. Sin composición, captura, media o UI activadas.
Complementa DESKTOP_LOCAL_CAMERA_AUTH_IPC.md y el modelo de sesión original.

UnixLocalCameraAuthClient vive en el proceso de cámara, no en Qt ni Core. Usa
asyncio y la librería estándar, sin password, SQLite, PyAV/GStreamer o nuevas
dependencias. Endpoint absoluto explícito, propietario/directorios/socket660 e
inode comprobados antes/después de conectar; SO_PEERCRED verifica servidor
antes de transmitir ticket. No crea carpetas, usuarios ni permisos reales.

Cada RPC tiene límite TOTAL250ms, incluida conexión si hace falta; no hay
reintentos ni reenvío de ticket/lease tras respuesta perdida. JSON cerrado4KiB,
correlación/scope/kind/TTL validados. Deadline de lease = inicio de solicitud +
valid_for_ms (1–1000), nunca recepción + TTL. Una respuesta que ya consumió su
presupuesto se rechaza, incluso si el transporte la entregó como éxito.

Una sola consulta en vuelo, sin cola de espera. Hasta4 leases activos en memoria,
opacos en repr y ligados al objeto de conexión actual. `authorized(lease)` exige
identidad exacta de la última versión aceptada y deadline monotónico vigente.
Renew no acepta lease expirado, de otro canal o versión previa; no lo revive con
una conexión nueva. Cambio de reloj hacia atrás invalida, nunca rejuvenece.

Rechazo válido al renovar elimina solo ese lease; no desconecta a otro viewer.
Fallo de transporte/protocolo desconecta e invalida todos los leases de ESA
conexión de cámara, sin afectar los grants remotos ni las sesiones humanas.
Release invalida localmente antes de esperar I/O. Close invalida inmediatamente,
cancela/drena la consulta propia y cierra el stream: no ticket/conexión/permiso
tardíos tras cierre. No hay tareas persistentes ni captura en este cliente.

## Evidencia y pendiente

19 casos unitarios nuevos cubren deadline conservador, resto absoluto corto,
respuesta tardía, timeout real, renovación/caducidad, rechazo selectivo, release
antes de respuesta, cierre durante consulta/open, busy sin cola, corrupción,
reloj regresivo, nueva conexión, máximo4 y peer/inode incorrectos sin enviar
ticket. Windows focal19 PASS0.902s; casos Unix ampliados verifican el cliente
REAL bajo UID distinto contra el adapter Core, incluido servidor incorrecto.
Resultados de suites finales y CI propia en CURRENT_STATE.md.

Falta el adapter MEDIA/renovador500ms/receiver Desktop3 y su composición. El
caller deberá comprobar authorized ANTES de cada oferta/entrega de cuadro y
limpiar la imagen al vencer. Este cliente solo NO acredita todavía la suspensión
de imagen en1s ni preview offline,30fps, hardware o continuidad remota real.
La renovación se coordinará fuera del bucle de captura; un Core lento no debe
bloquear captura/publicación de otros viewers. No inventar sesiones ni copiar
bearer humano al proceso de cámara para saltarse ese paso.

Suite final1061 enumeradas/plataforma: Windows974 PASS/87 skips143.181s,
Linux1051 PASS/10 skips61.621s.12 casos Unix de UIDs reales distintos ejecutados.
Fuente congelada en fixture3.50MB con manifiesto de3 hashes; sin source cambios
tras suites. Logs exactos y publicación/CI propias en CURRENT_STATE.md.

CI4558236/42534556367 FAILURE solo en fixture: UID reducido no podía importar
source del checkout bajo home privado. Corregido sin chmod del runner: se copian
exactamente cliente+codec reales a temp de la fixture y su PYTHONPATH apunta
allí. Checkout de prueba inaccesible al UID hijo (700 dentro de contenedor):
13 casos Unix PASS2.387s, incluido cliente real y servidor incorrecto. Producto
sin cambios; no sustituir por stub ni relajar SO_PEERCRED/propietarios.
