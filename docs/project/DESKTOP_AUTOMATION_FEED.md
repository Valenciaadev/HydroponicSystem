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

ESTADO: feed y consumidor preparados, NO compuestos ni activos en runtime.
No persistencia de calendarios, ledger/ejecutor de ocurrencias ni admisión física
por esa lectura. No cambio de SQLite9/Core10, DB real o credenciales reales.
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

El pin Ecosystem referencia el commit Web de esta unidad: publicar Web primero,
Desktop después, y comprobar CI propia. El siguiente trabajo útil es instalar
un snapshot versionado de calendarios de forma atómica en SQLite existente,
conservando la última copia buena ante fallo/página parcial y sin accionar nada.
Luego ledger/admisión de ocurrencias en mismo coordinador; tratar activación,
misfire/reloj/DST, prioridad local y conflictos sin repetir lo vencido. Cámara
local real y A13–A18 siguen pendientes; A19–A21 después de Desktop. #27 OPEN.
