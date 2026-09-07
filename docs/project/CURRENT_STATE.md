# HydroBox — Estado actual

Actualizado: **2026-09-07**. Leer junto con `AGENTS.md`; Git/código tienen
prioridad.

## Git y protección

| Repo | Rama | Referencia confirmada | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | `feature/db-v2` | `454cd50`; UX `99616b1` | limpio, publicado `0/0` antes de este checkpoint documental |
| Web — Luisgabrielmancillas/HydroBoxWeb | `feature-valencia` | local `97f1786`; remoto `50e4248` | WB-005 completo y probado localmente; 1 commit pendiente de push |
| Mobile — Alexis-Dev3loper/HydroBox | `feature-valencia` | `ab4cc19` | limpio, publicado `0/0` |

`../Firmware/` y `../Legacy-Reference/` siguen READ-ONLY. No hardware, flash,
deployment, secretos ni DB destructiva. `hydrophonic_sys` no se modifica.

## Punto exacto

**WB-005 — diseño de infraestructura del servidor universidad — está completo y
probado localmente. El gate actual es publicar `97f1786`, cerrar Web #4 con
evidencia y después iniciar la auditoría WB-006 de migración Web legacy.**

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
- `97f1786` completa localmente WB-005: topología aislada Web/API/DB/MQTT,
  TLS/firewall, identidades y secretos, backups con restore drill,
  observabilidad, promoción inmutable y runbook. No crea manifests ni acredita
  acceso, DNS, certificados, credenciales o deployment real.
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
- Web: verificación reproducible WB-005 completa: **103/103 Pest** (**1056
  assertions**), **226 PHP** con sintaxis válida, Composer/lock/plataforma y
  build Vite correctos. El Pint global conserva deuda legacy preexistente.
- Mobile no se revalidó en este checkpoint.

## Siguiente acción EXACTA

1. Con autorización explícita, publicar Web `97f1786` y este checkpoint Desktop;
   confirmar ambos remotos sincronizados, sin deployment.
2. Cerrar Web #4/WB-005 con la evidencia publicada y actualizar el Epic Web #1.
3. Iniciar WB-006 auditando qué Views/controladores Web aún dependen del esquema,
   procedures, IDs y MQTT legacy antes de diseñar la migración a dominio v1.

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
- `Desktop/.venv` conserva dependencias pero su launcher apunta a un Python
  3.10 ausente. Este checkpoint usó Python 3.10.11 oficial temporal + sus
  site-packages sin modificar el entorno; reparar el runtime local es pendiente.
- Smart Rules es determinista y posterior; ML/IA permanece casi al final tras
  operación real y dataset evaluado/confiable.
