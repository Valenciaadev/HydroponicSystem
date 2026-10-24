# #27 — Provisión de recuperación local

2026-10-24. Canal/CLI implementados localmente; NO activados en Jetson.
Continúa DEC-091/092/093. Usuario acepta2026-10-24 exigir sudo en la Jetson para
instalar/cambiar contraseña, separado de Web/lectura y sin detener Edge.
No despliegue, cuenta real, reset por UI ni otro escritor
SQLite. La cuenta API online no participa en esta operación.

## Auditoría y unidad implementable

`LocalRecoveryAccess.install_credential_for_owner` ya instala un derivado y
audita en una transacción, conservando principal y cambiando generación al
rotar. Es un puerto interno confiable, NO autorización administrativa. Faltaba
conectar la creación del derivado al worker acotado existente y proteger la
operación contra una versión obsoleta, fallos/cancelación y cambio concurrente.

Preparación interna `provision_for_owner`: primera instalación exige versión
esperada nula; rotación exige generación exacta y conserva principal. Valida
frase antes de admitir; registra admisión sin secretos y deriva fuera del loop,
en EL MISMO worker/slot que verifica login, sin otra cola ni threadpool. Revisa
de nuevo generación antes de commit; credencial y comprobante de finalización
se confirman juntos. Fallo de DB/auditoría nunca se presenta como éxito.

La cancelación del solicitante no cancela una operación ya admitida ni libera
el slot; puede haber commit sin recibo. No repetir a ciegas: comprobar estado/
generación mediante futura herramienta autorizada. El cierre del owner espera
el trabajo iniciado; si se cerró antes del commit, no instala la credencial.
Rotación confirmada revoca solo sesiones de recuperación; no sesión API, Edge,
órdenes, captura/publicación ni viewers remotos. No ejecución física ni outbox.

No se conecta este método al protocolo de lectura. Solo puede llamarlo código
confiable del owner; los tests usan DB temporal y frases sintéticas.

## Contrato administrativo — implementación local, sin activar

- Herramienta local explícita y canal Unix administrativo separado, DENTRO
  del mismo Edge. No daemon, HTTP/TCP, conexión SQLite de CLI ni detener cultivo.
- Autoridad administrativa aceptada DEC-093: UID efectivo 0 verificado por kernel;
  contraseña de recuperación, rol API y grupo de lectores NO autorizan reset.
  Debe poder instalar la primera credencial sin que exista cuenta previa.
- Directorio administrativo privado separado del IPC de lectura, socket0600
  del servicio Edge; comprobar owner/ancestros/inode/peer del servidor ANTES
  de pedir o transmitir la frase. Rutas y UID esperados explícitos, sin defaults.
  Creación de directorios/grupos y habilitación reales conservarán su gate.
- CLI de alta/rotación y estado mínimo, frase oculta con confirmación en TTY;
  sin argumento/env/stdin ordinario, logs, export de hashes o reset Web.
- Un solo cambio admitido, sin cola/reintento automático. Estado/generación
  mínimos para precondición y aclarar respuesta perdida; no listar usuarios.
- Compartir `LocalRecoveryAccess`/worker/store con lecturas. El listener de
  lectura no debe aparecer automáticamente por crear la cuenta: conservar su
  configuración explícita, revisar activación/health en el mismo owner.
- Fallos administrativos aislados del control físico. Frase perdida se cambia
  con autoridad del SO, no borrando DB/historial ni debilitando KDF.

La autoridad sudo está aceptada; contrato/CLI implementados localmente, sin reset
administrativo Web/remoto. Antes de conectar el adapter se revisarán negativos de
peer no root, servidor falso, permisos, concurrencia, cierre y respuesta perdida.
Aceptación Jetson/RSS/heartbeat, provisión real, WRITE/cámara/calendario y A13–A18
siguen pendientes; este corte no cierra #27.

## Evidencia de la preparación interna

### Contrato del canal/CLI2026-10-24 (implementado localmente)

Opt-in independiente `HYDROBOX_EDGE_LOCAL_ADMIN_SOCKET`, sin default. Ruta
absoluta fuera de estado/DB y del árbol IPC de lectores. Parent0700 existente,
socket0600 del servicio; UID0 del kernel requerido, un cliente, frames4 KiB y
deadline I/O5s. Tras status se permiten hasta300s para escribir la frase en TTY.
No token administrativo, campos rol/UID del cliente, listener LAN ni reset Web.

En una conexión: status mínimo (generación nullable), luego como máximo una
provisión con password y generación esperada. Comparación antes/después del hash
y receipt existentes. EOF/cancelar no aborta cambio admitido; sin replay. Un
error de lectura posterior NO transforma un commit de contraseña en fallo.
El owner comparte acceso/worker con lectores aun antes de primera credencial;
tras alta confirmada inicia lectura SOLO si ya estaba configurada explícitamente.
Bind fallido no se reintenta ni repara permisos; stop evita bind tardío.

CLI `hydrobox-edge-recovery` con status/init/rotate, ruta/UID servidor explícitos;
Linux+sudo y peer/path/inode servidor verificados antes de pedir secreto. Init
rechaza cuenta existente y rotate cuenta ausente. Frase oculta/confirmada en
TTY real, sin fallback con eco, argumento/env/stdin ordinario ni errores que
impriman argumentos. Ningún acceso SQLite, hash, daemon o segundo Edge desde CLI.
Pruebas usarán root solo DENTRO del contenedor desechable, nunca sudo/credenciales
reales de la Jetson. Este diseño no activa servicios/directorios/grupos reales.

### Implementación y evidencia del canal/CLI

`UnixLocalAdminServer`, `LocalAdminClient` y `recovery_main` implementan ese
contrato. Entry point declarado en pyproject, sin instalar servicios/editar env
real. Se reutiliza el lifecycle filesystem/drain del servidor de lectura;
protocolos separados. Un mismo LocalRecoveryAccess/worker/store; la lectura se
inicia tras alta solo por configuración previa explícita y una sola vez. Error
de bind de lectura conserva receipt confirmado de contraseña y health visible.
Sin arranque/permiso/credencial implícitos. Producción/pyserial siguen fail-closed.

23 pruebas nuevas:14 unitarias/config/CLI/cliente y9 de integración Linux. Suite
Edge353 enumerados: Windows312 PASS/41 skips19.262s; Linux root349 PASS/4 opt-in
skips64.644s. Windows omite37 Linux-only además de4 opt-in; Linux no-root conserva
los2 skips UID históricos. Focal no-root36/36 PASS16.173s: solo identidad OS
autorizada de casos positivos simulada; rechazo a peer real no-root no se simula.
Container root comprueba positivos sin suplantar identidad y child UID65534 real
rechazado aun con acceso filesystem deliberadamente relajado SOLO en fixture.

Fixtures cubren owner/permiso/servidor/correlación falsos antes de secreto,
framing estricto, no echo por argv ni fallback getpass, TTY/confirmación, versión,
disconnect/respuesta perdida sin replay, revocación de lector al rotar, error de
bind sin fingir fallo del commit y stop/drenaje sin bind tardío. La prueba de
cierre se sincronizó con el inicio real del drenaje en vez de inferirlo de un
sleep; no timeout producto ampliado. Un fixture Windows necesitaba AF_UNIX
simulado además de SO_PEERCRED; corregido, sin cambio producto/skip adicional.

CLI real→socket real→scrypt real→SQLite privado temporal PASS Linux root aislado:
init, lectura autenticada y rotate conservan identidad; sesión anterior rechazada,
serial simulado continúa y cero commands. Entrada TTY/getpass simulada con frases
sintéticas; NO prueba manual de terminal Jetson, RSS/serial/cámara físicos ni
provisión persistente. Regresiones Desktop34: Windows33 PASS/1 skip2.591s y
Linux34 PASS4.185s. Compileall/pip check/diff PASS. Sin dependencia nueva ni schema.

Siguiente tras publicación/CI propia: auditar registro aditivo de intenciones
nacidas localmente y sync de sus resultados sin volver a ejecutar. WRITE aún no
expuesto al acceso local. Provisión real/servicios Jetson conservan sus gates.

17 casos nuevos. Focales48/48 PASS Windows2.754s y Linux4.657s; incluyen alta,
rotación sin perder identidad, versión obsoleta y carrera durante hash, un solo
slot compartido con login, lecturas existentes mientras deriva y ausencia de
transacción abierta en el worker. Cancelar solicitante conserva slot/commit;
stop del owner drena y rechaza instalación tardía. Fallos de admisión, auditoría
final, formato/provider y estado corrupto no crean/reparan credencial ni emiten
éxito. Rollback conserva guard y sesión anterior; rotación confirmada los revoca.
Recibo/journal sin password, salt o derivado; ningún command/outbox. El protocolo
read-only sigue rechazando provision/rotate/reset/admin.status.

Suite Edge330 enumerados: Windows298 PASS/32 skips16.076s y Linux root sin red
326 PASS/4 opt-in skips49.812s. No nuevas omisiones: Windows omite28 Linux-only;
Linux no-root omite además2 fixtures UID históricos. Cliente/UI/fronteras34:
Windows33 PASS/1 skip2.699s, Linux34 PASS3.829s. Compileall/pip check/diff PASS.
Un primer comando focal usó namespace desde Desktop, no Edge, y no cargó pruebas;
se corrigió cwd/módulo. No fallo de producto, omisiones nuevas ni timeout ampliado.

Control opt-in manual: scrypt REAL64 MiB + servicio + SQLite privado temporal
PASS Windows y Linux. Alta, login, rotación, contraseña/sesión anteriores
rechazadas, login nuevo y cero comandos/outbox. Solo dos frases sintéticas;
sin credenciales persistentes, nuevo perfil KDF ni medición de RSS/aceptación
Jetson. Tests habituales usan KDF sintético, sin hacer costosa cada CI.
