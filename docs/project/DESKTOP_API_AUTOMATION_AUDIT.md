# Desktop B — Automatizaciones, ejecuciones y Reglas: auditoría contractual

2026-10-20. Desktop #27/Fase31 OPEN. Web auditado en874339c, Desktop sobre
a58ef69; lector posterior7e309aa LOCAL. No cambio de Main, backend, esquema,
contrato compartido, scheduler o hardware por este bloque.

## Resultado y diferencias que sí impiden un wiring correcto

| Frontera | Contrato real | Consecuencia mínima para Desktop |
|---|---|---|
| Automatizaciones humanas | GET/POST `automations`, GET/PATCH/DELETE `automations/{rule_uuid}`, scopes `automation:read/write`, sitio y administrador para WRITE. | Consumir la API existente, sin actor/ID Core ni otro login. Crear siempre pausada. |
| Concurrencia | POST exige otra `Idempotency-Key`; UUID conserva intención. GET/PATCH devuelven ETag entero fuerte; PATCH/DELETE exigen `If-Match: "<version>"`, obsoleto412. | Conservar versión de la definición leída. No sobrescribir ni reintentar una mutación tras412/timeout. APIClient actual clasifica412 como unavailable: distinguirlo antes de implementar WRITE. No hace falta otro sistema de versiones. |
| Definiciones | API anida `action` y `schedule`; Desktop actual consume filas planas/datetime e IDs Core. Acciones set_state/run_for/nutrient_dose y horarios once/daily/weekdays. | Adaptación explícita por claves/UUID y unidades. No pasar DTO directamente a AutomationService Core, ni convertir dosis ml a duración. |
| Próxima ejecución | Repositorio API crea/actualiza `next_run_at=null`, incluso al habilitar. Desktop Core actual calcula cursor al habilitar. | `is_enabled=true` no demuestra un horario ejecutable. Lector conserva null, no inventa próxima ejecución en UI ni activa otro scheduler. |
| Listado | Páginas `limit`1..100/cursor firmado, descendentes por created_at/UUID; no total agregado ni snapshot fijo entre páginas. | Una página no es toda la lista: no usar25 filas como total/activas globales. Sin cache/spool/pager UI por este slice. Resolver completitud/agregados antes del wiring. |
| Ejecuciones | GET global `automation-executions`, sin filtro `rule_uuid`; devuelve UUIDs, scheduled_for UTC, estado y command_uuid nullable, no nombre/snapshot de acción. | No filtrar solo una página y decir «no hay ejecuciones de esta regla». No reconstruir una acción histórica a partir de una definición actual/editada. Extensión aditiva de filtro y proyección, con contrato/tests, antes de mantener el modal actual completo. |
| Reglas inteligentes humanas | No existe CRUD humano en routes/api.php ni OpenAPI. `sync/smart-rules` exige identidad Edge/device, entrega solo activas y omite nombre/deleted para gestión. | No usar credencial/feed de dispositivo desde Desktop ni equiparar Automatizaciones con umbrales. Falta API humana aditiva de gestión versionada con validaciones del dominio v7. |
| Ejecución autónoma | DEC-035/036 ya sitúan dominio headless en Edge; composición actual tiene SmartRuleRunner/feed, no runner/feed de calendarios. Web tampoco instala un scheduler de horarios en routes/console.php. | Sin feed versionado de horarios, dedupe de ocurrencias, equivalencia/rollback no hay prueba de autonomía programada. Mantener esa deuda/gate; no duplicar engine en cliente ni prometer operación física. |

La API humana actual utiliza Core central ligado a un sitio, no un Core
multi-tenant general. No inferir infraestructura SaaS ya desplegada. Read success,
`dispatched`, `command_uuid` y `is_enabled` no son ACK físico ni autonomía demostrada.

## Fuentes revisadas

- Web `routes/api.php`, `AutomationController`, requests Create/PatchAutomation,
  `Repositories/Core/AutomationRepository`, `SmartRuleFeedRepository`,
  `docs/api/openapi.json`, `API_V1_DESIGN.md`, `WB_004_IMPLEMENTATION.md`.
- Desktop `automation_view.py`, `rule_history.py`, `smart_rule_view.py`, servicios
  Automation/SmartRule, repositorio SmartRule, ScheduleCalculator y APIClient.
- Edge `ports/central_api.py`, `composition.py`, `runtime.py`, README.
- DEC-035/036/082/086 y DESKTOP_CONTROL_TRANSPORT_PROPOSAL.md. No se cambian
  autoridad OFF/logout, scheduler/offline ni calibración por inferencia.

## Unidad segura implementada:7e309aa LOCAL

`services/api_automations.py` prepara solo tres lecturas humanas existentes:
rules, rule(UUID), executions. Misma APIHumanSession/cliente/config/sitio y
`automation:read` revalidados. Generación obligatoria antes de worker, guardas
antes/después de I/O. No Qt/DB/fallback, cálculo de horarios, mutaciones, loop
de paginación, polling/cache o wiring Main/vistas.

DTO frozen anidados, estados/versión/fechas UTC/IANA/días ISO y segundos/ml
preservados. No IDs Core. Validación discriminada de acción/horario, dosis
decimal(10,3), bool no es entero, duplicados/página inválida/repetición de cursor
fallan sin lista parcial. Página incluye has_more/next_cursor, no se declara
snapshot completo. Ejecución `dispatched` se conserva sin ACK; diagnóstico libre
validado pero no retenido. No se expone un filtro que el servidor no admite.

25 nuevas +1 guarda CI ambos jobs/paths.345 focalizadas PASS Windows8.520s y
Linux8.305s sin skips locales, compile3/pip check/diff PASS. Linux efímero sin
red/workspace readonly, HTTPS sintético con transporte/sesión reales.6 tests
Laravel AutomationApiTest/33 aserciones PASS1.86s, SQLite en memoria con entorno
testing sanitizado. No aceptación contra servidor/Jetson ni prueba de ejecución
real. El test OpenAPI se omite explícitamente en checkout Desktop sin repo Web.

## CI del bloque publicado anterior y almacenamiento: bloqueo externo

Push autorizado73a23fc/a58ef69 cumplido, remoto exacto
a58ef694d8417701e55cebd07563ddf799218f32. Run39490648627 intento1 FAILURE
amd64 y ARM64 **por cuota del uploader**, no por fallo de las suites principales:

- UI/API1621 amd64 y1576 ARM64 PASS,5 skips OpenAPI por checkout standalone;
  26 APIControlViewTests por job confirmadas, scripts25 amd64 PASS.
- Build/runtime/lifecycle/renders ejecutados PASS. Media27 ARM64 PASS.
  Prueba opcional media amd64 y subida de paquete posterior SKIPPED porque
  el uploader anterior falló. No atribuirles resultado verde ni borrar el run.
- Mensaje exacto: `Artifact storage quota has been hit`. El log indica
  recálculo cada6–12h; no garantiza disponibilidad inmediata tras limpieza.

Inventario read-only:189 artifacts,8154530311 bytes (~8.15GB). Ningún borrado,
rerun ciego, cambio de plan/cuenta ni `continue-on-error` aplicado. No reducir
cobertura ni desactivar uploader para obtener una CI aparentemente verde.

**Propuesta de limpieza, NO autorizada ni ejecutada:** únicamente95 artifacts
binarios con nombres `hydrobox-desktop-amd64-deb` / `hydrobox-desktop-arm64-deb`
de rama feature/db-v2, excluyendo todos los de los tres últimos runs verdes
39397734807,39396289732,39394992650. Candidatos6724048363 bytes (~6.72GB).
Conservar sus seis paquetes, todas las84 matrices/capturas y las4 evidencias
ecosistema;94 artifacts quedarían intactos. No borrar código, commits, runs ni
logs. Los binarios eliminados dejarán de descargarse de GitHub; recompilar desde
un commit no garantiza recuperar bytes idénticos. Revalidar inventario/targets
antes de cualquier borrado y detenerse si el conjunto cambia inesperadamente.

## Orden siguiente, sin arquitectura nueva

1. Con autorización específica, limpiar ese conjunto de binarios antiguos;
   comprobar cuota/recálculo antes de repetir jobs fallidos sobre a58ef69.
   No afirmar CI propia verde mientras siga bloqueada.
2. Publicar lector/continuidad solo con nueva autorización y verificar su
   propia CI; el run anterior no cubre7e309aa.
3. Preparar consumidor de escritura Automation sobre CRUD existente:
   pausada al crear/duplicar, versión leída/If-Match,412 explícito y resultado
   incierto con consulta sin retry. No habilitar ejecución ni tocar Main.
4. Cubrir filtro/proyección de ejecuciones y CRUD humano Smart Rules con
   extensiones aditivas diseñadas/probadas, conservando feed Edge existente.
   Wiring UI conserva refresco automático y no presenta páginas parciales
   como totales ni errores como ausencia. No registrar esto como implementado.
5. Completar ports/cuentas/root/cámara; sincronización/runner de horarios y
   autoridad OFF/offline siguen con sus gates y evidencia separada antes de
   habilitar control productivo. #27/Fase31 no se cierra con este lector.
