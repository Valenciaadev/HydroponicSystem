# #27 — Canal local de lectura v1

2026-10-23. Diseño del slice autorizado por el usuario al publicar94b6ba8.
Continúa DEC-091/092. Sin HTTP/TCP, daemon adicional, UI conectada, provisión real
o control físico. Implementación/pruebas y CI se registran al final del documento.

## Contrato mínimo

Socket Unix de filesystem dentro del mismo Edge owner. El adapter recibe el
servicio LocalRecoveryAccess y una fuente que reutiliza store/sesión/enlace
existentes. No crea otro SQLite, reader serial, scheduler o coordinador físico.
No se activa desde Main, variables de entorno o servicios instalados en este slice.

JSON UTF-8, un objeto por línea terminada en LF. Sobre cada conexión: una
petición y su respuesta antes de la siguiente; no lotes ni multiplexación.
Peticiones exactas, sin campos extra ni claves repetidas:

| Operación | Campos obligatorios además de v/id/op | Resultado |
|---|---|---|
| login | password | token opaco y principal/scopes locales, nunca identidad API |
| snapshot | token | seis sensores y seis estados reportados con evidencia/antigüedad |
| logout | token | cierra exclusivamente el canal/sesiones del solicitante |

`v` es el entero1, no boolean. `id` es una correlación ASCII de 1–64 caracteres
alfanuméricos, guion o guion bajo; no es clave de idempotencia ni concede permisos.
El token se liga al objeto de conexión emitido por el servidor, no a UID/rol
declarados por el cliente. La contraseña solo aparece en login y no se registra.
No operaciones de WRITE/control, configuración, archivos, SQL, evaluación de
código, media o reset administrativo. No fallback de un POST online ambiguo.

Respuesta: `v,id,ok` más `data` o `error.code`; throttled incluye retry_after_ms.
Errores limitados a invalid_request/denied/busy/throttled/unavailable/timeout;
no mensajes de excepción, payload recibido, paths o credenciales en errores/logs.
Un snapshot actual no implica ACK y no convierte missing/error en cero.

## Recursos y ciclo de vida

- Petición máxima4 KiB con LF y respuesta máxima32 KiB; JSON inválido, NaN,
  recursión excesiva, versión/op desconocida o campos extra rechazan y cierran.
- Hasta cuatro conexiones atendidas y backlog4. Exceso se cierra sin crear otra
  tarea; el hash conserva el único slot sin cola de DEC-092.
- Cinco segundos para el primer byte previo al login, terminar una línea iniciada,
  verificar login o drenar respuesta. La espera entre peticiones autenticadas
  respeta idle30min; el límite absoluto8h permanece en el servicio. No polling
  del servidor ni renovación al abrir conexión, recibir basura o fallar auth.
- Perder el cliente/cancelar/verificar fuera de plazo retira su permiso antes de
  entregar resultado tardío. El hash ya iniciado termina sin liberar antes el
  slot. Cerrar listener no apaga Edge/cultivo ni fuente de cámara/otros visores.
- Errores del cliente/fuente se contienen en su conexión. El owner será quien
  drene el servicio de hash antes de cerrar su store al salir de Edge.

Son límites internos conservadores y verificables, no una garantía de rendimiento
Jetson. No cambian tiempos funcionales aceptados. No añadir otro framework RPC.

## Permisos y frontera del SO

Solo Linux con SO_PEERCRED: UID/PID/GID proceden del kernel. Allowlist explícita
de UID del proceso UI, sin aceptar UID/rol enviados en JSON. El grupo habilita
alcanzar el socket; pertenecer al grupo no sustituye el UID permitido ni la
autenticación humana. Root o una cuenta ya comprometida del servicio quedan
fuera de la barrera; no se promete aislamiento de procesos con el mismo UID.

El futuro composer debe separar el directorio IPC del privado de DB. El adapter
exige directorio preexistente, del UID de Edge y sin
escritura de grupo/otros ni acceso de otros. Ancestros sin symlinks ni permisos
de escritura ajenos; se admite /tmp sticky de root para pruebas aisladas.
Socket0660 del UID Edge/grupo del directorio, comprobado antes de aceptar.
No se crea/chmod/chown el directorio del usuario ni se configura un grupo real.

Ruta absoluta normalizada, no abstracta, menor que sun_path108 bytes. Si ya hay
archivo/socket/symlink, rechazar: no borrar un socket "viejo" por suposición.
Al cerrar se elimina únicamente el inode de socket creado por esta instancia;
si alguien reemplazó el path, conservarlo. El cliente Desktop e116de8 comprueba
también endpoint/servidor antes de transmitir la contraseña (sección siguiente).
No hay entrada UI ni configuración/provisión real activa todavía.

Referencias primarias: [Python3.10 asyncio streams](https://docs.python.org/3.10/library/asyncio-stream.html#asyncio.start_unix_server)
y [Linux unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html).

## Aceptación de este slice

Windows: parser/serialización y fuente/puertos simulados. Linux: socket real,
credenciales de procesos y restricciones filesystem con paths/DB temporales,
incluido cliente de otro UID. Sin credenciales, socket o permisos reales en la
Jetson. Probar sesión ligada al canal, desconexión durante login, error de fuente,
timeout, límite de conexiones, reemplazo/preexistencia del path y cierre limpio.
No sustituye aceptación física/offline A13–A18 ni cierra #27.

## Implementación y evidencia local95aeecf

`domain/local_read_protocol.py` valida solo las tres formas anteriores y serializa
DTOs explícitos; no objetos Python, NaN o excepciones recibidas. La fuente
`application/local_snapshot_source.py` lee el store/sesión/enlace inyectados,
sin I/O físico ni persistir/refrescar tiempos. `adapters/unix_local_read.py`
conecta esas lecturas con LocalRecoveryAccess, admite únicamente UID del kernel
en allowlist y retira el canal antes de una entrega de login tardía. Sin cliente
Desktop/composición de arranque ni configuración real; el listener solo se abrió
en tests con paths temporales. No se instala como otro servicio.

27 casos nuevos:290 enumerados. Windows268 PASS/22 skips en14.879s; cuatro
opt-in históricos y18 casos exclusivos Linux. Linux aislado sin red, UID0 en
contenedor desechable:286 PASS/4 skips en54.438s. Incluye hijo UID65534/GID0
que alcanza filesystem por grupo pero no supera SO_PEERCRED/allowlist; ninguna
credencial llega al hasher. En Linux sin privilegio para crear ese hijo hay un
skip adicional explícito, no se da ese escenario por probado en la CI no-root.

Los casos incluyen socket+login+store+router/reader serial simulado existentes,
expiry current→stale, logout conservando link y máximo un reader, sin COMMAND;
robo de token entre canales, EOF/timeout/pipelining durante hash, entrada/salida
excesiva, error de fuente, límite de conexiones, permisos/symlinks, path previo/
inode reemplazado y cancelación al abrir. KDF simulado en esta suite; scrypt real
ya probado en el corte8b83755, no se reclama prueba criptográfica nueva aquí.

El primer focal17 tuvo un error de cleanup al rechazar NUL en path y un fallo
del test que agotaba también el watchdog físico al probar caducidad. Cleanup
ya no inspecciona rutas que no creó; la prueba usa freshness menor que watchdog,
sin ampliar el timeout de producto. Focal17 posterior PASS6.246s y suite final
anterior PASS. No reintentos/omisión para ocultar fallos. Compileall/4 py_compile/
pip check/diff PASS. No cambio SQL/API/MQTT ni DB/permisos persistentes del usuario.

Publicados95aeecf/ed088f2. CI40061647996: verificación ecosystem PASS; global/job
FAILURE solo uploader/cuota. Edge290 enumerados/5 skips Linux no-root4.694s;
Desktop2321/9 skips140.486s; Protocol18, peer2, Web131/2152 aserciones y Android
BUILD SUCCESSFUL6min. Sin rerun/borrado/pago. No prueba el cliente local posterior.

## Cliente Desktop e116de8 — implementado local, aún sin UI

`services/local_read_client.py` no importa Edge, Qt, DB o cliente API. El cliente
es síncrono para BackgroundCall existente: no crea worker/timer/cola propios.
Una operación admitida por vez, una conexión y token privado en memoria; login
devuelve solo principal/scopes locales. Ningún token API ni identidad Core se
utiliza como recuperación. No retiene el password después de la llamada; como
otras strings Python, no promete borrado criptográfico de memoria.

Antes de escribir login valida ruta absoluta filesystem, sin NUL/.., longitud,
ancestros sin symlinks/escritura ajena (excepción root sticky para tests), parent
del UID Edge sin acceso de otros ni escritura de grupo. Socket0660, UID Edge y
GID del directorio. Captura inode/dev antes y después de conectar y exige PID
positivo/UID kernel esperado por SO_PEERCRED. El UID esperado es parámetro
confiable explícito: NO se deduce del propietario del endpoint recibido ni de
JSON remoto. Sin TCP/HTTP/Windows fallback, chmod/chown/unlink del cliente.
Root o proceso comprometido del mismo UID siguen fuera de la barrera.

Conexión hasta5s; envío+lectura de cada intercambio comparten deadline monotónico
de hasta5s, no renovado por fragmentos. Límites4/32 KiB, framing/correlación,
claves únicas y validación estricta de respuesta v1. DTOs inmutables6+6, keys y
unidades canónicas, UUID/scopes fijos, UTC, números finitos/no boolean, evidencia
actual con timestamp no futuro. Missing/error no se convierten en cero; estado
reportado no es desired ni ACK. Errores públicos estáticos, sin cuerpos/path/
password/token. Un error invalida la conexión: no retry/relogin/replay oculto.
Una nueva conexión exige otra acción explícita de login, no otra pulsación para
cada lectura; el polling de lecturas se integrará en el controlador UI existente.

close no espera el slot ocupado: desprende token/cierra socket para cancelar una
lectura/login ya conectado. Durante connect, el worker termina dentro de su
timeout y comprueba cierre ANTES del password. Una respuesta tardía no admite
sesión ni lectura después del cierre. Logout/EOF solo retiran SU canal humano,
no envían COMMAND/OFF ni cierran owner físico/cámara/otros visores.

17 tests Desktop nuevos +2 fronteras existentes:19/19 Windows0.086s y Linux0.165s.
Cinco casos IPC nuevos;295 Edge enumerados: Windows268 PASS/27 skips15.796s
(4 opt-in previos+23 Linux-only), Linux root aislado291 PASS/4 skips36.946s;
Linux no-root omite dos fixtures privilegiados adicionales. IPC focal final23/23
PASS7.747s. Un servidor real UID65534 con socket cambiado a owner confiable por
el fixture privilegiado recibe CERO bytes: la comprobación kernel es efectiva
y no se sustituye por stat. Rechazo de permisos/symlinks/UID incorrecto sin hash,
EOF durante hash sin grant tardío, pérdida de servidor sin reconexión y otro
visor intacto tras logout. Sin nuevos hashes reales/credenciales/hardware.

Primeros focales corrigieron fixtures Windows Path/AF_UNIX y un nombre privado
de servicio incorrecto; no cambio de límites ni skips para ocultar fallos.
Windows asyncio bloqueado en sandbox: dos procesos de prueba identificados y
detenidos por PID exacto; ejecución con permisos adecuados PASS. Compileall/
3 py_compile/pip check/diff PASS. No migración/dependencia/configuración nueva.

Siguiente slice tras push/CI propia: entrada/formulario explícito de recuperación
y controlador con BackgroundCall existente, refresco automático de lecturas y
cierre coordinado, sin dependencia de botones Actualizar. Runtime/provisión
reales, WRITE, cámara local, calendario/headless y aceptación física siguen
pendientes. No cierra B/#27/Fase31 ni sustituye A13–A18.
