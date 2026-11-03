# Calendarios Edge: feed y lector de definiciones

2026-11-03. #27/Fase31, DEC-088. API existente, sin cuarto backend ni otro
scheduler. Contrato aditivo en protocol/automation/v1/SPEC.md, espejo Web
sync/automation/v1. Misma identidad Edge sync:read y binding Core sitio/device.

GET sync/automations sirve únicamente habilitadas/no eliminadas con UUID,
versión, nombre, acción, calendario y updated_at. Excluye IDs Core, creador y
next_run_at del ejecutor anterior. Un SELECT incluye días ordenados, por lo que
no mezcla una definición con weekdays leídos después de una edición. Snapshot
hasta10000 definiciones, páginas1..100, hash/ETag completo y cursor ligado a
scope/sitio/device/revisión. Un cambio entre páginas se informa como409; sin
merge silencioso. Pausa/baja cambia el conjunto; primera página puede dar304.

Edge HTTPS valida envelope/ETag/tipos/campos/catálogo/UTC/IANA/orden/días/volumen
antes de devolver datos; 304 exige primera página/revisión conocida/ETag correcto.
GET único, sin retry interno ni POST. Preserva categorías de fallo existentes.
Se añade pytz2026.5, misma versión ya fijada por Desktop, con rueda universal y
hash en ambos locks Edge; evita validar zonas según datos ausentes en Windows.
No modifica el cálculo actual de horarios/DST ni exige paquetes compilados.

ESTADO2026-11-03: feed, consumidor y copia SQLite preparados, NO compuestos ni
activos en runtime. Registro de ocurrencias preparado después en SQLite11,
sin planner/ejecutor ni admisión física: DESKTOP_AUTOMATION_OCCURRENCES.md.
La copia usa SQLite10 aditivo; Core10 sin cambios. No DB real o credenciales reales.
run_for/dosis aparecen como definiciones existentes, nunca acciones habilitadas
por este feed. La procedencia de esas futuras órdenes debe diseñarse; no usar
smart_rule/external para eludir contrato/autoridad, safety o calibración.

Evidencia local:625 Laravel PASS/5074 aserciones36.05s;20 AutomationAPI y21
OpenAPI focales. Tres MariaDB Core10 canónico por Windows1.73s/Linux18.74s
PASS, con10 aserciones en cada plataforma: definición exacta, SELECT único y
cursor obsoleto sin cambiar comandos/cursor anterior. Linux readonly informó
solo imposibilidad de escribir cache de resultados Pest al terminar, sin fallos.
Edge CPython3.10:593 enumeradas por plataforma, Windows538 PASS/55 skips66.853s,
Linux584 PASS/9 skips50.665s; omisiones previas.27 HTTPS/Automation focales PASS;
9 tests de espejos/pins y9 verificaciones canónicas PASS; Mobile mantiene28
operaciones. Compile/diff/Pint PASS. Logs del workspace
.artifacts/recovery-20261103/automation-feed-*.txt. No HIL ni preview físico nuevo.

## Copia local transaccional preparada

AutomationFeedCoordinator descarga hasta100 páginas de100 definiciones en orden
UUID global, con una revisión común y cursores sin ciclos. Valida todo antes
de instalar. Error HTTP, definición inválida, revisión cambiante o cancelación
conservan la última copia completa. 304 exige revisión conocida idéntica, primera
página sin contenido/continuación; no modifica el journal. Lock de pull serializa
llamadas de esa instancia. La revisión esperada se comprueba de nuevo bajo la
transacción SQLite, evitando que otro pull terminado sea sobrescrito en vuelo.
DEC-097 fija recepción al completar/validar la descarga, con seis decimales UTC.
Igual versión conserva su installed_at aunque otro calendario cambie la revisión;
versión nueva recibe una fecha nueva. No reinicializar cursor por polling/reinicio.

Migración10 del SQLite EventStore existente crea automation_definitions_local;
no crea DB, worker, daemon o outbox alternativos. Última definición/versión/hash
por UUID, marca de presencia y fecha de instalación. Reemplazo del conjunto
activo, revisión sync.automations.revision.v1 y automations.snapshot_applied van
en una transacción. Fallar al guardar el journal revierte también datos/revisión.
Reinstalar igual revisión/contenido no duplica el journal; reutilizar revisión
con otro contenido falla. No comparte cursor con Smart Rules ni next_run_at Core.

La ausencia por pausa/baja desactiva la definición conservando su última versión;
no distingue los dos motivos porque el feed omite ambos. No admite versión menor,
contenido distinto con igual versión o reaparición de versión ya retirada.
Rehabilitar legítimamente incrementa versión en la API existente. Una versión
nueva válida puede volver a activarse. Sin conexión no se pueden conocer cambios
centrales aún no descargados. La lectura valida JSON/hash/identidad/versión antes
de entregar cualquier definición; corrupción falla explícitamente.

Fresh install y upgrade9→10 con inbox/journal/outbox previos preservados,
rollback de migración10 fallida y rechazo de esquema futuro11 probados sobre
bases temporales. No se ejecutó una migración persistente ni se propone downgrade:
la versión anterior rechaza schema10. La copia prepara autonomía; no demuestra
todavía que los calendarios se ejecuten offline ni concede permiso de actuación.

El pin Ecosystem debe incorporar la corrección Web del test MariaDB combinado:
comparar todos los registros anteriores/después, no exigir tabla vacía después de
otros escenarios. CI Web41653406661 SUCCESS sobre07d34fa; Ecosystem41653424695
FAILED sobreb6a7261 por esa aserción. No atribuir verde previo a esta unidad local.

Corrección Web LOCALddb5347, pin Ecosystem actualizado a su SHA completo.33
MariaDB PASS/194 aserciones por plataforma: Windows14.41s yLinux102.19s, sin
ampliar timeouts. Primera verificación local combinada tuvo dos timeouts Windows
al coincidir con otras suites; corrida secuencial final pasó con los mismos
límites. Se corrigió también una columna id supuesta en el propio ajuste del
test, usando UUID canónicos. No se modificó el receptor ni el runtime Web.

Persistencia:16 nuevas pruebas Edge; suite609 enumeradas por plataforma,
Windows554 PASS/55 skips76.783s, Linux600 PASS/9 skips59.248s (omisiones previas).
Primera pasada señaló el fixture de esquema futuro10, ahora11 porque10 ya es
vigente; segunda suite completa PASS en ambos. No se retiró esa protección.
Nueve tests de contratos/pins y nueve verificaciones canónicas PASS; compile,
diff y Pint PASS. Linux sin red, fuentes readonly, SQLite temporal y peers fake.
Logs .artifacts/recovery-20261103/automation-snapshot-*.txt en el workspace.

Siguiente: publicar Web primero y Desktop después, comprobar CI propia. Después
ledger/admisión de ocurrencias en mismo coordinador; tratar activación,
misfire/reloj/DST, prioridad local y conflictos sin repetir lo vencido. Cámara
local real y A13–A18 siguen pendientes; A19–A21 después de Desktop. #27 OPEN.
