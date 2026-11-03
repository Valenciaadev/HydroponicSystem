# Calendarios Edge v1 — snapshot de solo lectura

2026-11-03, #27/DEC-088. Endpoint aditivo GET
/api/v1/sites/{site_key}/sync/automations en la API Web existente. Exige principal
Edge activo, sync:read y binding de sitio/dispositivo Core; no sesión humana.
No modifica CRUD humano, permisos de escritura, tablas ni contratos v1 existentes.

Solo definiciones habilitadas/no eliminadas, por rule_uuid ascendente. Cada item
conserva rule_uuid/version/name/action/schedule/is_enabled/updated_at; action y
schedule conservan semántica del CRUD actual (once/daily/weekdays, ISO1..7,
misfire1..3600). Fechas UTC con seis decimales. No expone IDs Core, creador,
credenciales ni next_run_at: ese cursor pertenece al ejecutor anterior.

Límite1..100 (default50), snapshot completo hasta10000 definiciones. Un SELECT
con joins/weekdays obtiene la definición consistente, sin consultas por regla.
SHA256 del JSON canónico del conjunto completo como revisión/ETag. Cursor ligado
a scope sync.automations.v1, sitio, dispositivo, revisión y último UUID; revisión
cambiada→409 sync.snapshot_changed, cursor ajeno/malformado→422. Primera página
If-None-Match exacto→304; vacío conserva revisión, no retiene definiciones borradas.

Esta unidad prepara feed/contrato y consumidor de lectura, SIN persistencia,
runner, registro de ocurrencias o activación. Descargar no equivale a ejecutar.
No hacer pasar calendario por actor smart_rule/external: la procedencia actual
solo admite dos actores y SET_STATE reversible. La futura integración necesita
contrato compatible/ocurrencia original y ledger durable antes del único writer.
No ejecutar run_for/dosis ni ampliar safety por incluirlos en un snapshot.

Política existente auditada: cursor estrictamente posterior; día ISO; DST ambiguo
elige horario estándar, hueco avanza al primer minuto válido hasta180min. El
motor actual omite una ocurrencia que supera misfire y avanza desde now, sin
reproducir todo el backlog. No cambiar esa política ni decidir activación inicial/
conflictos entre horarios y umbrales sin diseño antes del runner. Todo dentro de
#27; A19–A21 posteriores a Desktop. No DB real, hardware o deployment autorizados.
