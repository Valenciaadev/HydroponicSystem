# #27 — Diseño mínimo del acceso local Jetson

2026-10-24. **BASE/ARRANQUE PUBLICADOS; CANAL/CLI ADMINISTRATIVO LOCAL.**
Aplica DEC-032/033/035/036/037/088/090. El alcance funcional offline está
aceptado y el usuario aprobó el canal IPC descrito en sección2. No hay listener
desplegado en Jetson. Perfil aceptado DEC-092 y base
interna publicada8b83755. IPC read-only publicado95aeecf, cliente publicadoe116de8;
74f0d0b publicado conecta UI y polling read-only con opt-in explícito.
e8fa1e5 PUBLICADO conecta arranque opcional en el mismo owner Edge y drena recursos;
no crea cuenta ni directorio IPC. Provisión administrativa todavía pendiente.
93f959b PUBLICADO prepara alta/rotación;097d9a2 LOCAL implementa canal/CLI sudo
con permisos/peer/TTY, mismo owner/worker/store. Sin activación Jetson real;
detalle DESKTOP_LOCAL_PROVISIONING.md. WRITE/cámara/calendario siguen pendientes.
Contrato/pruebas en DESKTOP_LOCAL_READ_IPC.md; sin activar servicio real. Provisión,
WRITE/cámara y contratos adicionales siguen sujetos a diseño. No deployment/HIL.

## Resultado para la persona usuaria

La entrada normal sigue usando la misma cuenta API que Web y Mobile. Ante una
caída, la pantalla informa el estado y ofrece una entrada explícita de
recuperación local, con la contraseña propia de esa Jetson. No hay fallback
oculto a Core ni obligación de pulsar Actualizar para ver mediciones nuevas.

En recuperación solo se muestran sensores, estado/control manual seguro y
cámara local. Cuentas, cultivos, edición de reglas/horarios y administración
central no quedan habilitados. Una respuesta 401/403 no se transforma en permiso
local ni se trata como caída de Internet. Volver a online requiere login API
normal; una operación en curso nunca se copia/reintenta por el otro canal.

Cerrar Desktop o su sesión retira su visor y permisos humanos, no el proceso
Edge, las reglas/horarios ni la captura/publicación utilizada por otros visores.
La continuidad de vídeo remoto presupone red/API/relay funcionales; sin ellos
se exige previsualización local, no disponibilidad remota imposible.

## 1. Qué reutilizar y qué falta realmente

Auditoría estática sobre Desktop `0e48062` y Web `de771ea`:

| Capacidad | Base existente | Trabajo necesario para #27 |
|---|---|---|
| Persistencia local | `edge/.../adapters/sqlite/event_store.py`, WAL, journal/outbox/receipts; v6 publicado c4ce197, v7 publicado8b83755 | No otra DB. Credencial/intentos y cliente read-only implementados; falta activación del acceso. |
| Sensores/estado | `latest_telemetry`, `reported_state`, sesión física y health | Snapshot local autenticado que compare sesión/boot/freshness. El último valor persistido por sí solo no demuestra señal viva. |
| Control | `CommandCoordinator`, `PhysicalSession`, un writer serial y `DesktopCommandIngress` interno | Autorización humana local y admisión auditada; el ingress actual NO autentica y no debe exponerse directamente. |
| Reconexión | `SyncCoordinator`, mapper v1 e inbox compartido MQTT/catch-up | Registrar órdenes nacidas localmente antes de proyectar sus resultados centrales; no recrearlas como solicitudes de ejecución. |
| Reglas | `SmartRuleFeedCoordinator`, `SmartRuleRunner`, runtime/holds durables | Conservar umbrales existentes; completar calendario headless/versiones/ocurrencias, sin reutilizar el scheduler UI como segundo owner. |
| Cámara | Proceso opcional separado, `CameraRuntime`, captura/publicación por ports | Captura real, demanda local y fan-out local/remoto independientes. Actualmente `step()` consulta demanda central antes de abrir captura. |
| Seguridad | Validadores POSIX/lock, credencial/sesiones8b83755; adapter Unix95aeecf y cliente e116de8 con peer Linux comprobado en ambos sentidos | Provisión y activación pendientes. Un permiso de archivo no sustituye autorización humana. |

### Dependencia concreta de sincronización

Auditoría detallada2026-10-24 y propuesta del siguiente tramo:
[órdenes locales y registro sin replay](DESKTOP_LOCAL_COMMAND_SYNC_AUDIT.md).
Incluye regresión reproducida/corregida de recibos rechazados al repetir batch;
no habilita control ni da por aceptado un contrato nuevo de registro.

`Web/app/Repositories/Core/SyncIngestRepository.php::command()` rechaza UUIDs
ausentes en `actuator_commands`. `command.received/accepted/completed/failed`
actuales actualizan órdenes preexistentes; no crean una intención local. El
schema/mapper tampoco proporciona hoy una identidad humana de recuperación.
Esto afecta al diseño de control local y al registro central de órdenes
generadas por reglas Edge; no invalida las pruebas de sincronización de órdenes
centrales ya existentes. Hallazgo de código, no una prueba nueva end-to-end.

Antes de habilitar WRITE local se necesita un contrato aditivo de registro de
intención Edge: sitio/dispositivo autenticado, UUID original, origen, acción,
identidad local inequívoca y evidencia temporal. Su ingestión registra hechos,
**no publica MQTT ni vuelve a ejecutar**. No inventar API user/Core ID, no
introducir un evento desconocido en la outbox v1 y no marcar rechazo como éxito.
Forma/versionado y migraciones Core se revisarán como contrato separado antes
de implementarlos. También deben probarse orden de llegada, retries y restart.
Confirmar primero el registro central de la intención antes de enviar resultados
que dependan de ella: un receipt `rejected` actual es terminal, no un retry
pendiente que se arreglará solo después. No regenerar UUIDs para sortearlo.

## 2. Canal aceptado: IPC solo dentro de la Jetson

Preferir un socket Unix de filesystem para control/lecturas, servido como
componente del **mismo Edge core**, no otro backend HTTP, proceso coordinador,
MariaDB ni listener TCP. Desktop solicita DTOs y Edge accede a su propio store;
la pantalla no recibe acceso directo al SQLite ni al serial.

El directorio IPC será distinto del directorio privado de DB. Su acceso mínimo
para el usuario/grupo UI se provisionará explícitamente; validar también las
credenciales del proceso peer y el propietario del endpoint. No aceptar UID,
sitio o rol declarados por el cliente como autoridad. No socket abstracto ni
puerto abierto a LAN. El administrador root del SO queda fuera de esta barrera.
No cambiar permisos reales durante esta fase.

Contrato local pequeño y versionado, con correlación, mensajes y conexiones
acotados y deadline; operaciones desconocidas fallan cerradas. No transferir
objetos Python, SQL, paths arbitrarios ni ejecutar código recibido. La caída de
un cliente no debe terminar el worker físico. Hash/verificación costosa y media
no bloquearán el event loop de comandos.

La elección está ajustada al equipo objetivo Linux. `asyncio` 3.10 documenta
`open_unix_connection/start_unix_server` como Unix-only: [documentación oficial](https://docs.python.org/3.10/library/asyncio-stream.html#unix-sockets).
Windows verificará dominio/DTOs con ports simulados; la implementación IPC y
permisos deberán probarse en Linux real. No prometer soporte Windows del socket
ni cambiar baseline Python/dependencias por esta auditoría.

## 3. Recuperación limitada

Perfil concreto propuesto, medición sintética y gates: [perfil de recuperación](DESKTOP_LOCAL_RECOVERY_PROFILE.md),
DEC-092 Accepted (perfil funcional), base publicada8b83755/adapter95aeecf y cliente local e116de8.
Aún sin activación runtime/UI/provisión real; no cambia las restricciones siguientes.

- Provisión/rotación mediante herramienta administrativa local explícita, no
  botón sin autenticar ni alta automática desde correo/token API. Sin password
  universal; hash con salt/parámetros versionados y sin texto plano en DB/logs.
- El algoritmo/coste, límites de intento y TTL absoluto/inactividad se fijan
  con perfil y pruebas de recursos antes del slice de autenticación. No adoptar
  valores mágicos ni cambiar el hasher online Laravel. La provisión real requiere
  permiso, pero los tests usarán solo credenciales sintéticas.
- Permisos fijos: leer sensores/estado y autorizar visor/control local seguro.
  No `admin` central, gestión de cuentas, dosing/calibración implícitos ni
  edición de reglas compartidas. Registrar principal local, no API user inventado.
- Sesión local opaca, solo memoria y vinculada al peer/canal; cierre, reinicio
  de Edge o rotación la invalidan. La DB no persiste tokens humanos centrales.
  Limitar intentos/recursos sin bloquear indefinidamente al operador legítimo.
- Intentos y acciones quedan auditados sin secretos. Si no puede persistirse
  la admisión de una mutación, no se despacha. Disco lleno/lectura fallida deben
  mostrarse; no eludir el store por estar en emergencia.

## 4. Lecturas y control sin trabajo manual innecesario

Un snapshot pequeño incluye health de Edge/Arduino/cámara/remoto por separado,
boot/sesión actuales, seis lecturas canónicas, observado/freshness, estado
reportado y solicitudes pendientes. Missing/error/zero siguen distintos. Una
muestra de otra sesión o tiempo futuro no se etiqueta como live.

Desktop actualiza automáticamente mientras la pantalla está visible, con una
sola lectura pendiente y sin acumular polling. Puede reconectar/releer; nunca
reenvía una mutación por haber perdido la respuesta. Ocultar/cerrar cancela solo
presentación/lecturas no iniciadas, no una escritura admitida por Edge.

Las órdenes manuales entran al coordinador actual una vez, con UUID estable y
huella del payload; ante respuesta perdida se consulta el UUID. Edge verifica
autorización/estado físico/safety antes de admisión y persiste auditoría antes
de I/O. `sent`, aceptación, ACK y `reported` continúan separados. No pasar al
canal local automáticamente un POST online ambiguo.

Arbitraje local/remoto requiere especificación y casos de reconexión antes de
WRITE: los holds existentes no demuestran que una orden remota antigua jamás
pueda desplazar una local más reciente. Deben definirse precondiciones/orden de
autoridad y rechazo visible, sin replay tardío ni prioridades implícitas nuevas.
El botón explícito de apagado seguro es una acción autorizada separada, no
efecto de logout; no queda implementado por disponer de `ALL_OFF` en el dominio.

## 5. Cámara y autonomía: no atajos

Mantener un solo owner de captura en el proceso cámara separado. Proponer dos
consumidores aislados: preview local autenticado y publicación remota WHIP con
sus grants vigentes. Un fallo/ausencia de API, relay o grant remoto no cierra
preview local. Terminar preview local tampoco cierra publicación remota con
demanda válida. Sin consumidores puede quedar idle; no grabación automática.

No fabricar un `CameraDemand` remoto ni saltarse su TTL para simular demanda
local. Hace falta separar esas políticas y elegir el transporte/decoder local
compatible con JetPack/cámara; no fijarlo sin inspeccionar el equipo. Nunca
transportar vídeo dentro del journal/SQLite ni bloquear control con frames.

Umbrales usan el runner ya existente. Calendarios necesitan copia activa
versionada, zona horaria, ledger durable de ocurrencias y autoridad del mismo
coordinador. Feed y recuperación temporal deben probar reloj atrasado/DST,
reinicio, reglas modificadas y ocurrencias vencidas; no ejecutar todo lo perdido
al reconectar ni duplicar con un scheduler Desktop/API. Eliminar el owner
transicional solo tras equivalencia y rollback comprobados.

## 6. Secuencia finita y gates

1. Canal IPC aprobado y proyección pura publicada774f3e0. Identidad/antigüedad
   de STATE completadas y publicadas en c4ce197, sin abrir endpoint ni habilitar
   control. Falta autenticación/conexión UI; no pantalla offline ya operativa.
2. Concretar perfil de recuperación, provisión de test y autenticación/canal;
   conectar vistas esenciales con actualización automática y permisos negativos.
3. Revisar contrato aditivo de intención local y arbitraje; solo después admitir
   control manual en simulación y probar sync/restart sin ejecución duplicada.
4. Completar calendario headless/feed y pruebas de coexistencia con umbrales.
5. Completar captura/fan-out/preview local con perfil Jetson autorizado.
6. Hacer aceptación conjunta A13–A18 y A10: API/broker/Internet caídos por separado,
   reinicio offline, Desktop cerrado, viewer Web/Mobile abierto desde otro cliente,
   respuesta perdida, disco lleno y credenciales inválidas. HIL solo autorizado.

No son seis nuevas issues ni otro framework. Todo sigue dentro de #27. No se
declara B/#27 cerrado por aprobar este diseño o pasar tests simulados. Deployment,
secretos, serial físico, servicios y cargas reales conservan sus gates.

## 7. Evidencia de esta auditoría

CI propia [40037547116](https://github.com/Valenciaadev/HydroponicSystem/actions/runs/40037547116)
de `0e48062`: ejecución/build/lifecycle PASS en AMD64/ARM64; 2136/2083 tests
enumerados, 11 omitidos por job; 40 scripts y 36 media ARM64 PASS. Resultado global
FAILURE solo por cuota de upload-artifact. Media opcional AMD64 SKIPPED después
de uploader; sin reintentos, pago, borrado ni aceptación física nuevos.

Base Edge sin cambios: `./edge/scripts/verify.ps1 -PythonPath ./.venv/Scripts/python.exe`
pasa 184 enumerados/180 PASS/4 skips en Windows, 20.570 s.
Los cuatro opt-in son dos peer firmware, MQTT y Sync cross-repo;
no son cuatro pruebas físicas omitidas que podamos dar por aprobadas. La
primera ejecución restringida se detuvo antes de los casos async; se verificaron
y terminaron solo sus PID propios. El mismo comando fuera de la restricción
pasó sin parche, sin afirmar una causa interna de asyncio no diagnosticada.

Linux aislado: imagen local `hydrobox-camera-verify:local`, sin red, código
readonly y SQLite temporal; `PYTHONPATH=/app/edge/src:/runtime`, Paho del lock
montado readonly, `python -X faulthandler -m unittest discover -q -s tests -t .`
desde `/app/edge`: 184 enumerados/180 PASS/4 skips, 20.418 s. No prueba IPC nuevo,
recuperación, calendario, serial, cámara local ni Jetson. No hay cambios runtime,
SQL, dependencias, permisos reales o configuración por este documento.

## 8. Primer bloque de lecturas — PUBLICADO774f3e0

`edge/src/hydrobox_edge/domain/local_snapshot.py` convierte copias del owner
Edge en DTOs inmutables de seis sensores y seis actuadores. Sin I/O, SQL, Qt,
timers, sockets, WRITE ni cambios a composition. No se añade al paquete Desktop.
No es una API nueva ni una pantalla offline ya disponible.

Sensor live exige identidad boot/sesión física, conexión física observada,
timestamp UTC no futuro y evidencia monotónica coincidente del coordinador
existente; ambas edades deben estar dentro de la política recibida, sin inventar
otro threshold. Ausencia, error, cero y caché siguen distintos. Leer o recibir
un duplicado no refresca el instante de medición; reiniciar no recupera liveness
solo desde la DB. Sin referencia a salud API/broker para decidir enlace físico.

Hallazgo de ese corte, confirmado con STATE canónico→router→SQLite temporal: v5
descarta boot_id/edge_session de reported_states. Se conserva el valor y basis
(`output_applied/feedback_verified/safe_state_applied`) como **unverified**;
nunca se deduce estado de desired ni se crea ACK. Antes de conectarlo a UI falta
preservar identidad/antigüedad del reporte con compatibilidad de datos anteriores.

24 pruebas nuevas, incluidas seis SQLite/routers existentes. Suite completa
Edge final208 enumerados/204 PASS/4 opt-in skips en Windows9.871s y Linux sin
red19.875s; mismos cuatro skips históricos. Compileall/verificador Windows,
3 py_compile, pip check y diff PASS. Publicado con9bab172, propia CI40052978170;
estado vigente en CURRENT_STATE. El spine ya ejecuta verify-contract-simulation→
edge/scripts/verify.ps1 por edge/**, sin añadir otro workflow. Esa CI no cubre
los commits posteriores c4ce197/479f2a1.

## 9. Estado reportado local y arranque — PUBLICADOS c4ce197 / 479f2a1

c4ce197 añade cuatro columnas nullable a reported_states (SQLite v6): boot_id,
edge_session, uptime_ms y frame_seq. Instalación fresh, upgrade desde v1/v5,
reapertura y rollback de DDL fallido están probados con SQLite temporal. Filas
anteriores conservan estado/basis/timestamp y quedan sin identidad inventada.
No se migró ninguna DB persistente del usuario ni se cambió Core MariaDB.

El router admite STATE en la transacción existente con su outbox y solo publica
evidencia monotónica en memoria después del commit. La edad parte de la recepción,
incluido tiempo de guardado. Duplicados/reordenados no renuevan timestamp/cache;
identidad contradictoria se rechaza. Contadores uint32 admiten wrap y progreso
distinto en el mismo milisegundo. Disconnect/cambio de sesión/restart impiden
resucitar liveness desde DB o un duplicado; hace falta un nuevo reporte válido.
El snapshot exige correlación exacta de identidad, valor/basis, timestamp y edad;
un reporte actual sigue sin equivaler a ACK. Payload Sync v1 queda intacto:
frame_seq es metadata local, no se inyecta en su envelope ni crea un evento nuevo.

En Linux apareció una carrera preexistente del coordinador: durante handshake
incompleto validaba capabilities aún vacías y levantaba ProtocolViolation,
que el ingress no difiere. La prueba negativa reproduce las cuatro fases previas
a ACTIVE.479f2a1 exige primero sesión activa: devuelve el error transitorio ya
admitido por el ingress, sin persistir/enviar comando ni ampliar timeout/retries.
La activación conserva validación real de actuador/capacidades/safety. No se
atribuyó el fallo a Linux ni se omitió/reintentó CI para ocultarlo.

19 pruebas nuevas respecto a208 (18 de metadata y1 de negociación). Verificación
final227 enumerados/223 PASS/4 opt-in skips Windows13.362s y Linux sin red33.053s.
34 focales de coordinador/ingress/runtime y15 fronteras Desktop↔Edge PASS;
harness Sync v1 existente contra
Laravel/SQLite temporal1/1 PASS2.970s, bridge por stdin, sin servidor productivo.
Compileall/6 py_compile/pip check/diff PASS. Aserción CLI se actualizó para exigir
schema6; el fallo inicial schema5 y la carrera Linux no son resultados verdes.
Publicados con2cbdb28; CI propia40054742928. Resultado en CURRENT_STATE;
no atribuirles la CI anterior40052978170. El probe local72d6ee2 aún no está
incluido en esa ejecución remota.

La aplicación real de v6 requiere respaldo SQLite consistente antes de upgrade.
Un binario v5 rechaza v6 por diseño: rollback no es simplemente bajar el paquete;
requiere restaurar un respaldo compatible, preservando evidencia más reciente.
No se autoriza borrar columnas/DB para volver atrás. No hay listener local,
provisión real, credenciales humanas nuevas, cámara física ni UI offline activa.
