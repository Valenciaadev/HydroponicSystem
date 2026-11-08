# Última lectura de sensores: índice SQLite 15

Unidad de #27, 2026-11-08. Base Desktop7173670, CI42348941792 SUCCESS
verificada por SHA. Auditoría previa en DESKTOP_RETENTION_AUDIT.md.

## Cambio y utilidad

latest_telemetry mantiene exactamente su SELECT y orden original:
sensor_key, observed_at DESC, boot_id DESC, batch_seq DESC, sample_index DESC.
Snapshots locales y SmartRuleRunner consultan esta lectura. SQLite14 hacía SCAN
más orden temporal; la fixture previa de30000 muestras midió344.382ms/24 lecturas
frente a0.492ms con el índice candidato. Es una medición sintética local,
no una promesa de latencia Jetson ni un benchmark del hardware desplegado.

Migration15 crea SOLO idx_telemetry_sensor_latest con ese orden. No reescribe,
borra ni cambia datos/JSON/hash, recibos, cola, permisos, contratos o Core12.
Sin tarea/servicio nuevo; no GC ni cambio de política de frescura. El índice
consume almacenamiento y se mantiene en cada INSERT de muestra. Su construcción
al abrir una DB antigua puede tardar según el volumen; no se ejecutó sobre una
DB persistente ni se acredita el tiempo de arranque de una Jetson cargada.

## Compatibilidad y recuperación

El migrador transaccional existente crea el índice y registra15 atómicamente.
Una falla revierte índice y registro; la siguiente apertura puede reintentar.
Fresh recorre1..15. Un lector que admite hasta14 rechaza explícitamente15 antes
de continuar: no prometer downgrade transparente. No borrar el registro ni
hacer DROP manual para eludir esa guarda. No cambio de Core/MariaDB.

## Verificación

Cuatro pruebas nuevas: fresh/vacío/reinicio; upgrade14 con filas/hash idénticos,
orden empatado y sensor ausente; fallo inyectado tras CREATE INDEX con rollback;
lector14 rechazado sin modificar la DB. EXPLAIN usa el índice sin SCAN ni TEMP
B-TREE sobre la consulta REAL trazada por latest_telemetry. Las aserciones de
versión actual en suites existentes usan SCHEMA_VERSION; los parches de versiones
históricas y verificaciones de rollback conservan sus números originales.

26 pruebas SQLite focales PASS1.278s y seis CLI PASS0.323s. Regresión final891
enumeradas/plataforma: Windows835 PASS/56 skips136.578s; Linux881 PASS/10 skips
55.435s. Primera pasada falló solo por CLI esperado14; corregida a versión actual,
sin relajar validación. Logs .artifacts/latest-index-*-final-20261108.log.
CI propia pendiente de publicación; no atribuir la CI de7173670 a esta unidad.

## Siguiente

Retención30d sigue sin implementar. Antes de borrar: selección read-only acotada
de lotes confirmados, preservar pendientes/últimas lecturas/marcadores de lotes y
evidencia causal activa. Misma DB/owner, sin limpieza al cerrar Desktop ni otra
arquitectura. Ver auditoría; la optimización de lectura no habilita purgas.
