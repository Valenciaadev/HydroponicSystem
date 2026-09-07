# HydroBox — Estado actual

Actualizado: **2026-09-07**. Leer junto con `AGENTS.md`; Git/código tienen
prioridad.

## Git y protección

| Repo | Rama | Referencia confirmada | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | `feature/db-v2` | remoto `3a306c5` | continuidad WB-006 local pendiente de commit |
| Web — Luisgabrielmancillas/HydroBoxWeb | `feature-valencia` | remoto `e189852` | limpio; WB-006 Historial WIP preservado en `stash@{0}` |
| Mobile — Alexis-Dev3loper/HydroBox | `feature-valencia` | `ab4cc19` | limpio, publicado `0/0` |

`../Firmware/` y `../Legacy-Reference/` siguen READ-ONLY. No hardware, flash,
deployment, secretos ni DB destructiva. `hydrophonic_sys` no se modifica.

## Punto exacto

**Intervención temporal actual: corregir los modales Desktop reportados y
actualizar de forma segura la DB DEV local de Core v3 a v4. Después reanudar
WB-006 exactamente en el slice Historial/PDF preservado como WIP.**

- Domains 1–7, scheduler legacy, Hardening, baseline y backlog: completados.
- HD-001–HD-011 y Epic Desktop #5: cerrados con evidencia; integración física
  real, board adapter, calibración y HIL siguen pendientes/gated.
- `f27581a`: tema global, Automation mediante tarjetas, editor condicional y
  estados vacíos no modales en Inicio/Historial/Automation.
- `c23950c`: corrige controles de ventana modal, estados vacíos reales y PDF de
  Historial, escalas pH/ORP, layout de Automation, filtros/flechas, rangos y
  tamaños de modales. Cancelar registro ya no recarga ni acumula avisos.
- `99616b1`: unifica alertas sin icono/control `?`, centra contenido, evita
  compresión de registro/características/dosis y alinea la tarjeta, icono,
  márgenes, fondo interno y Cancelar de Automation con las demás vistas.
- `454cd50`: publica el checkpoint documental de esos refinamientos Desktop.
- `6f8c36b`: Desktop retira flags/puertos físicos obsoletos y documenta la
  preparación real de `.env`, Edge y firmware.
- Core canónico evolucionó a schema v4 en `8dbd67d`: versionado optimista de
  Automation, `dosing_requests` durable en ml y evidencia explícita de aplicación
  física. Fresh install, v2→v3 y v3→v4 se validaron en entornos temporales.
- La DB DEV local `hydrobox` sigue confirmada en Core v3 tras migration 003. No se
  aplicó migration 004 sobre esa DB persistente; la base legacy permaneció intacta.
- WB-001, WB-002 y WB-003 están publicados. WB-003 añade once rutas
  `/api/v1`: cinco catálogos, cuatro operaciones de ciclos y dos de telemetría.
  Usa Core v3 separado, keys/UUID/UTC, cursor firmado, idempotencia, principal
  Edge y autorización por scope/rol/sitio; `/api/*` legacy permanece intacto.
- `b0b2b4a` implementa y publica WB-004: commands, dosing requests,
  applications confirmadas, CRUD/versionado Automation e historial de
  ejecuciones. `DEC-053` está aceptada; Web no calibra ni fabrica command, ACK o
  `nutrient_application` para una intención de dosing.
- Core v4 no tiene dimensión multi-sitio: la implementación liga fail-closed
  cada conexión a `HYDROBOX_CORE_SITE_KEY`. Multi-tenancy real sigue pendiente.
- `97f1786` completa y publica WB-005: topología aislada Web/API/DB/MQTT,
  TLS/firewall, identidades y secretos, backups con restore drill,
  observabilidad, promoción inmutable y runbook. No crea manifests ni acredita
  acceso, DNS, certificados, credenciales o deployment real.
- `85826e7` audita consumidores Web legacy y fija una transición por verticales,
  sin HTTP loopback ni retirada temprana de contratos Mobile.
- `f59e4aa` migra Dashboard mediante `DashboardDataSource`: Core es el origen por
  defecto, `legacy` un rollback explícito y no existe fallback automático. Usa
  ciclo activo, keys lógicas y telemetría normalizada preservando cero/null.
- `e189852` migra Comparación y la fuente de Notificaciones mediante
  `CropStatusDataSource`, con keys/unidades Core y sin promover alertas de rango
  transicionales a Smart Rules.
- El slice Historial/PDF se inició pero no alcanzó validación antes del cambio de
  prioridad; quedó preservado, sin commit, en Web `stash@{0}` con nombre
  `wip: WB-006 history Core slice before Desktop UX hotfix`.
- HD-012 tiene auditoría completa y quedó desbloqueado por WB-002; los schemas
  sync específicos continúan bajo su ownership.
- El roadmap completo está materializado en **56 issues**: Desktop #5–#40, Web
  #1–#10 y Mobile #1–#10. Las 37 nuevas issues tienen guías detalladas y ningún
  assignee; HD-028 quedó cerrado con evidencia, el resto conserva su estado real.
- No existen adapters productivos serial/MQTT/HTTPS, servicios Jetson, wiring o
  pinout aceptado.

## Verificación vigente

- Desktop: **101/101 Python**; regresiones UX focalizadas **19/19** y previews
  deterministas de Automation, registro, alertas, características y dosis
  revisadas, además de las vistas ya cubiertas.
- Core DB v4: **25/25 SQL**, fresh install, upgrade v2→v3 y upgrade v3→v4
  correctos; cleanup temporal OK.
- DB DEV local: schema version 3, cuatro tablas `automation_*` íntegras y
  `AutomationRepository` OK con 0 reglas.
- Edge: **101/101** (99 pass + 2 omitidos sin peer); harness Edge↔Firmware 2/2.
- Firmware host: golden valid/invalid, soak y sanitizers correctos en última
  ejecución.
- Web: verificación reproducible tras Comparación/Notificaciones WB-006:
  **113/113 Pest** (**1108 assertions**), **231 PHP** con sintaxis válida, Pint focalizado,
  Composer/lock/plataforma y build Vite correctos. El Pint global conserva deuda
  legacy preexistente.
- Mobile no se revalidó en este checkpoint.

## Siguiente acción EXACTA

1. Corregir espaciado/alto de los modales Características de actuadores y
   sensores, Agregar usuario y el centrado vertical de todos los botones `X`;
   restaurar el layout anterior de Gestionar dosis.
2. Validar la migration Core 004 y aplicarla únicamente a la DB DEV local
   `hydrobox`, actualmente v3, para resolver la columna `automation_rules.version`.
3. Probar, revisar, commitear y publicar Desktop con autorización vigente.
4. Recuperar Web `stash@{0}` y terminar Historial/PDF por `crop_key`, UTC,
   paginación/filtros y estados vacíos, sin tocar Mobile legacy.

## Pendientes que NO deben perderse

- `models/hardware_thread.py` es LEGACY/inactivo; no reintroducir I/O físico en
  Desktop.
- `.env` Desktop solo configura aplicación/Core/cámara/timezone; pins y serial
  productivo pertenecen a Edge/Firmware futuros. Ver `HARDWARE_READINESS.md`.
- La outbox SQLite Edge, Core `sync_outbox` y futura API central son stores
  distintos; HD-012 debe definir su relación.
- Arduino_junto.ino = CURRENT CANDIDATE / BASELINE; sketch probe sanitizado =
  LEGACY. Wiring, niveles y calibración son TBD/GATED.
- Web/Mobile conservan riesgos legacy, incluido `passwordPlain` en Mobile.
- WB-004 no ejecutó migration sobre MariaDB compartida ni desplegó servicios;
  token issuance/refresh, bootstrap Edge, rate limiting y TLS siguen pendientes.
- WB-005 es diseño, no infraestructura operativa: runtime institucional,
  FQDN/DNS/TLS, firewall real, secretos, recursos, RPO/RTO y destino de backup
  deben confirmarse antes de manifests productivos o deployment.
- `HYDROBOX_WEB_DOMAIN_SOURCE=core` gobierna las pantallas ya migradas. `legacy`
  es rollback manual temporal, no fallback ante errores Core; ambas conexiones
  siguen necesarias mientras Mobile consuma `/api/*` legacy.
- Ejecutar código Core v4 contra la DB DEV v3 produce `Unknown column
  'r.version'`; es incompatibilidad de schema esperada, no corrupción. Migration
  004 debe aplicarse mediante el instalador versionado y verificarse después.
- `Desktop/.venv` conserva dependencias pero su launcher apunta a un Python
  3.10 ausente. Este checkpoint usó Python 3.10.11 oficial temporal + sus
  site-packages sin modificar el entorno; reparar el runtime local es pendiente.
- Smart Rules es determinista y posterior; ML/IA permanece casi al final tras
  operación real y dataset evaluado/confiable.
