# #27 — Provisión de recuperación local

2026-10-24. Preparación del owner; NO herramienta administrativa activa.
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

## Siguiente contrato administrativo — propuesta, sin activar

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

La autoridad sudo está aceptada; contrato/CLI aún no implementados, sin reset
administrativo Web/remoto. Antes de conectar el adapter se revisarán negativos de
peer no root, servidor falso, permisos, concurrencia, cierre y respuesta perdida.
Aceptación Jetson/RSS/heartbeat, provisión real, WRITE/cámara/calendario y A13–A18
siguen pendientes; este corte no cierra #27.

## Evidencia de la preparación interna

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
