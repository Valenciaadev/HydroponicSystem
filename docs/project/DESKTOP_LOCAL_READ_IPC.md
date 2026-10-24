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
si alguien reemplazó el path, conservarlo. El cliente Desktop deberá comprobar
también endpoint/servidor antes de transmitir la contraseña: aún no se implementa
un cliente UI ni se declara esa dirección de la autenticación ya resuelta.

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

Siguiente slice tras push/CI propia: cliente local Desktop que compruebe path/
servidor antes de enviar la contraseña y respete correlación, límites y sesión
no transferible. Después entrada explícita de recuperación/lecturas automáticas.
No WRITE, cámara local ni provisión administrativa reales implícitos.
