# Composición de calendarios en Edge — 2026-11-07

Alcance autorizado #27/A17 después del historial central. Proveedor Web8e1dc41
CI42344026226 SUCCESS; consumidor bca92c5 publicado y CI42344923599 en curso.
No activación real: composición sigue serial fake/disabled y rechaza selección
real no implementada. No VM, DB persistente, cámara/Jetson ni hardware en pruebas.

## Dos ciclos existentes, sin proceso/cola/scheduler nuevos

La tarea actual smart-rule-feed conserva su CatchUpWorker y descarga ambos
catálogos con coordinadores existentes. Una envoltura pequeña intenta ambos
cuando un endpoint falla transitoriamente y conserva Retry-After mayor. No
mezcla sus revisiones ni transacciones. Calendarios toman hora UTC DESPUÉS de
la última página, con Clock inyectado; no reutilizar hora al inicio del polling.
Edición/primera recepción DEC-097 conservan esa frontera y caché anterior.

CommandRecoveryWorker conserva recuperación/expiración de prioridad local. Con
link listo y recuperación terminada llama al AutomationRunner ya preparado,
como máximo un tick por segundo contado al finalizar el anterior. No tarea nueva
ni scans solapados; no recuperar periodos de polling atrasados. Tick coopera cada
32 definiciones y la copia validada está cacheada. El benchmark extremo10k previo
medía4.265s/idle tick: NO interpretarlo como garantía de latencia en Jetson.
Sin link no se admiten órdenes nuevas; al volver se evalúa margen original.
UTC incierta pausa solo los nuevos calendarios con diagnóstico sin revelar datos;
StoreError no se absorbe. Parada no inicia otro tick y drena el comenzado dentro
del ciclo/supervisor existente. No emitir OFF al salir de Desktop/Edge por UI.

## Verificación requerida y límites

Pruebas simuladas: runtime descarga/instala/ejecuta una vez, conserva caché durante
caída API, reinicia sin replay, respeta recibos y prioridad ya verificados. Feed
paginado lento toma hora final; errores transitorios independientes/Retry-After,
reloj atrasado y stop entre recovery/tick, no tick sin link ni después del stop.
Conservar conteo de tareas runtime y frontend/Desktop desconectados no detienen
Edge/cámara. No ensayar con hardware ni credenciales reales.

Hallazgo para auditoría de continuidad antes del cierre: AdapterSupervisor ante
PermanentAdapterError retorna y EdgeRuntime trata final inesperado como fallo
completo; Sync/CatchUp también propagan autenticación/contrato permanentes.
Las caídas transitorias ya tienen backoff, pero revocación/contrato remoto merece
separación explícita de fallo remoto frente a corrupción local antes de aceptar
la continuidad final. No ocultarlo ni afirmar #27 terminada por esta composición.
HIL/serial real/cámara/dosificación/retención30d y A19–A21 conservan sus pendientes.

## Verificación local completada — 2026-11-07

869 Edge enumeradas por plataforma: Windows813 PASS/56 skips120.242s; Linux859
PASS/10 skips47.997s. Trece casos nuevos: diez runtime/feed puros, dos recepción
final/invalidez UTC y un flujo completo de lifecycle con pérdida API y reinicio.
No tasks nuevos (ocho componentes originales comprobados). No dispositivo real.
El simulador de arranque NO emite ACK de comando: el test conserva received y
verifica intento/COMMAND único, nunca finge completed. Reinicio con API disabled
usa la caché y no repite COMMAND; consulta sin replay de actuación.
Focales37 PASS3.681s y11 PASS4.545s; logs .artifacts/calendar-*20261107.log.
Core12/SQLite14/contratos/locks intactos; compile/diff y pins siguen sin cambios.

Nuevo paso posterior: aislar errores permanentes autenticación/configuración de
los componentes remotos; no absorber StoreError, fallos inesperados ni conflictos
idempotentes. Detallar/verificar primero esa frontera; mantener #27 abierta.
