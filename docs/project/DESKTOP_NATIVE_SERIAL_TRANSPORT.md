# Transporte serial Linux preparado bajo el port existente

Diseño de siguiente unidad #27, 2026-11-08. No implementar otra API/worker ni
activar pyserial en compose_simulated_runtime todavía. Hardware real requiere
HIL/puerto/baud/líneas y autorización de conexión; no se abrirá ningún ttyUSB/ACM.
Pruebas solo PTY propios efímeros y dobles locales.

## Auditoría previa

Retención de telemetría0275e15 publicada, CI42462452512 IN_PROGRESS por SHA.
UTC Jetson solicitado, pendiente. Metadatos de comandos/autoridad/omisiones son
prueba original usada por dedupe/recovery y no tienen todavía retiro seguro;
conservarlos. Health tiene mapper/fixtures, sin productor periódico compuesto:
no introducir health GC/otro servicio por volumen hipotético.

SerialTransport ya define connect/handshake/send/events/wait_until_disconnected/
close. PhysicalLink posee lector único, framing/HELLO/READY, lock de escritura,
TTL/autoridad+commit inmediatamente antes de send. CLI permite selección pyserial
en config, pero composición actual la rechaza. Preparar adaptador sin cambiar
esa guarda ni default fake/disabled.

pySerial3.5 ya está fijado en Desktop y disponible en venv. Wheel universal pública
90kB, SHA256 c4451db6ba391ca6ca299fb3ec7bae67a5c55dde170964c7a14ceefec02f2cf0,
obtenida en .artifacts/serial-deps sin instalar nada en Jetson. Fijar misma versión
en locks Edge, sin actualizar otras dependencias.

## Frontera de escritura

Antes de I/O no debe aparecer otra cola/await entre guarda y primer byte ofrecido.
El backend POSIX3.5 de Serial.write retorna al primer write exitoso con timeout0,
pero su camino EAGAIN puede iterar; no usar ese bucle ni offload de COMMAND a una
cola de threads después de la admisión. Usar UN os.write sobre FD verificado
O_NONBLOCK en la misma llamada async sin suspensión. Completo significa solo
bytes ofrecidos al kernel, no ACK. Parcial/EAGAIN/error es ambiguo: desconectar,
no reintentar fragmento/COMMAND ni refrescar TTL. PhysicalLink/recovery existentes
se encargan del resultado/QUERY posterior. No flush/drain/ALL_OFF al cerrar.

Lectura: un async generator con add_reader sobre FD no bloqueante y chunk<=512;
sin tarea/cola adicional, framing sigue en PhysicalLink. Close despierta y retira
reader, invalida generación y drena operaciones propias. Abrir/configurar/cerrar
puede ir a thread con cancelación drenada (patrón existente en captura); nunca
abandonar una apertura que publique un handle después de cancelar.

## Dispositivo/seguridad

Linux únicamente. Puerto explícito /dev/, sin URLs, búsqueda automática ni chmod.
Verificar character device y descriptor no bloqueante; ruta/symlink estable según
operador, no seleccionarlo automáticamente. Baud explícito dentro de rango ya
aceptado por config. DTR/RTS deben recibirse explícitos; no elegir perfil físico
ni prometer ausencia de pulsos/reset del driver. Ningún constructor/import abre
un dispositivo. Exclusividad POSIX solicitada; no presentarla como seguridad
frente a root o procesos que ignoren el bloqueo cooperativo.

## Verificación prevista

PTY Linux real con backend3.5: lectura fragmentada, stream único, envío exacto,
close/reopen sin datos tardíos, exclusividad, unplug, partial/EAGAIN sin replay,
cancelación repetida durante apertura/close y fallo de cleanup. Verificar ventana
de guarda sin suspensión (concurrente y TTL) junto a PhysicalLink existente.
No HIL/flash ni autoconexión. La composición seguirá rechazando pyserial hasta
que esa siguiente unidad se revise/pruebe con autorización física separada.

Fuentes primarias consultadas: API oficial
https://pyserial.readthedocs.io/en/stable/pyserial_api.html y backend exacto3.5
https://github.com/pyserial/pyserial/blob/v3.5/serial/serialposix.py (también fuente
instalada). Advertencia documentada DTR/RTS al abrir: configuración previa no
garantiza que el driver no pulse las líneas. Resultado/CI en CURRENT_STATE.

## Implementación y verificación — 2026-11-08

PySerialTransport implementa el port existente, sin modificarlo ni importarlo en
composición. Usa pySerial solo para configurar/poseer el FD; lectura/escritura
son os.read/os.write no bloqueantes, con framing/protocolo en PhysicalLink.
Un token por generación impide que un iterador viejo libere el lector nuevo.
Cierre/cancelación veto a apertura aún no iniciada; operación nativa iniciada se
drena y se cierra, nunca se publica conexión tardía. Failed close conserva handle
para cleanup explícito; no es éxito simulado. Constructor/close sin open no I/O.
No flushing, retransmisión, fake ACK ni ALL_OFF de cleanup.

22 focales Linux PTY PASS0.344s. Cuatro integraciones usan PhysicalLink +coordinador
+SQLite reales y peer DEV por PTY: handshake fragmentado, intento durable antes
del syscall y sin suspensión tras guarda (call_soon no interviene), false sin
bytes, TTL vencido esperando writer sin oferta, parcial incierto sin completar.
Peer solo emite handshake/heartbeat, no inventa ACK para dar por ejecutada orden.
13 casos iniciales PTY +2 adicionales cubren exclusividad, límites, un lector,
cancelación repetida/open/close tardíos, error y cleanup retenido.3 casos config
son portables. Ningún /dev/ttyUSB o /dev/ttyACM se abrió en estas verificaciones.

Primer puente de prueba no configuró scope y pasó por legado no-guarded; también
usó TTL100 sin margen. Se corrigieron fixtures a scope explícito y TTL500, sin
alterar política/autoridad/TTL del producto. Ese resultado inicial NO fue PASS.
Final950 enumeradas/plataforma: Windows875 PASS/75 skips132.615s y Linux940 PASS/
10 skips51.872s.19 skips adicionales Windows son PTY Linux.37 packaging PASS0.048s.
Instalación de wheel en target temporal Linux con require-hashes verificada;
Jetson/aarch64/HIL no validados. Logs native-serial-*-final-20261108.log.

## Pendientes antes de conexión real

No seleccionar un puerto, baud ni DTR/RTS físico por inferencia. Necesitamos
inventario de placa/USB, firmware instalado y validación de arranque/reset/
watchdog/cable/permissions. Compose actual sigue rechazando pyserial: este bloque
prepara transporte, no autoriza conexión/flash/actuadores ni completa A17/HIL.
Lectura/handshake puede modificar líneas de módem o armar watchdog; HIL requiere
plan concreto y autorización física separada, con equipo en condición de prueba.
Cierre de Desktop no cierra este futuro servicio Edge independiente.
