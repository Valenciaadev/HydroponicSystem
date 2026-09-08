# HydroBox — Estado actual

Actualizado: **2026-09-07**. Leer junto con `AGENTS.md`; Git/código tienen
prioridad.

## Git y protección

| Repo | Rama | Referencia confirmada | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | `feature/db-v2` | `HEAD`; remoto `2214dfd` | continuidad Web actualizada localmente; pendiente de push |
| Web — Luisgabrielmancillas/HydroBoxWeb | `feature-valencia` | local `95d80d2`; remoto `8b57ba4` | SCADA Core de lectura terminado; 4 commits locales listos para publicar |
| Mobile — Alexis-Dev3loper/HydroBox | `feature-valencia` | `ab4cc19` | limpio, publicado `0/0` |

`../Firmware/` y `../Legacy-Reference/` siguen READ-ONLY. No hardware, flash,
deployment, secretos ni DB destructiva. `hydrophonic_sys` no se modifica.

## Punto exacto

**WB-006 continúa en Web. SCADA de lectura quedó migrado a Core, probado y
documentado en `8e12a19` + `95d80d2`. Punto exacto: sustituir las mutaciones
SCADA legacy por commands/dosing v1 sin publicar MQTT ni fabricar ACK.**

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
- `a46d281`: evita compresión de campos en Características/Registro, centra la
  `X` de las barras frameless y restaura las dimensiones previas de Gestionar
  dosis sin cambiar su lógica.
- `6f8c36b`: Desktop retira flags/puertos físicos obsoletos y documenta la
  preparación real de `.env`, Edge y firmware.
- Core canónico evolucionó a schema v4 en `8dbd67d`: versionado optimista de
  Automation, `dosing_requests` durable en ml y evidencia explícita de aplicación
  física. Fresh install, v2→v3 y v3→v4 se validaron en entornos temporales.
- La DB DEV local `hydrobox` fue respaldada y actualizada explícitamente de Core
  v3 a v4 mediante migration 004. Conservó 5 ciclos, 8 reglas y 146 comandos;
  las reglas quedaron en versión 1. `hydrophonic_sys` no fue tocada.
- WB-001, WB-002 y WB-003 están publicados. WB-003 añade once rutas
  `/api/v1`: cinco catálogos, cuatro operaciones de ciclos y dos de telemetría.
  Usa Core v4 separado, keys/UUID/UTC, cursor firmado, idempotencia, principal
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
- `bca19e8` migra Historial/PDF mediante `HistoryDataSource`: usa `crop_key`,
  ventanas UTC, orden/paginación estables, estados vacíos y diferencia cero/null.
  Conserva rollback legacy explícito y una única exportación protegida por
  `chat.desktop`; `8b57ba4` actualiza su continuidad. Ambos commits están
  publicados y el stash redundante de esa unidad fue retirado tras verificarlo.
- `c3d763e` migra Landing y Gestión de hortalizas mediante
  `CropManagementDataSource`. Usa catálogo/rangos Core y `crop_key`; el cambio
  exige administrador, es idempotente para la selección actual y cierra/inicia
  el ciclo activo atómicamente con el mismo timestamp UTC. El polling está
  autenticado; API y modelos Mobile legacy permanecen intactos. `9f28504`
  documenta el slice.
- `8e12a19` migra SCADA de lectura mediante `ScadaDataSource`: sensores y
  actuadores usan Core/keys lógicas, y la UI separa desired, reported y
  disponibilidad sin convertir `null` en apagado. Con fuente Core, UI y POST
  directos legacy fallan cerrados antes de DB/MQTT; `legacy` conserva rollback.
  `95d80d2` documenta el slice.
- HD-012 tiene auditoría completa y quedó desbloqueado por WB-002; los schemas
  sync específicos continúan bajo su ownership.
- El roadmap completo está materializado en **56 issues**: Desktop #5–#40, Web
  #1–#10 y Mobile #1–#10. Las 37 nuevas issues tienen guías detalladas y ningún
  assignee; HD-028 quedó cerrado con evidencia, el resto conserva su estado real.
- No existen adapters productivos serial/MQTT/HTTPS, servicios Jetson, wiring o
  pinout aceptado.

## Verificación vigente

- Desktop: **101/101 Python**; regresión modal focalizada **9/9**, compilación
  sintáctica y previews deterministas de registro, características y dosis con
  las nuevas geometrías.
- Core DB v4: **25/25 SQL**, fresh install, upgrade v2→v3 y upgrade v3→v4
  correctos; cleanup temporal OK.
- DB DEV local: schema version 4; `automation_rules` y `dosing_requests` pasan
  `mariadb-check`, conteos preservados y `AutomationRepository.list_due` OK.
- Edge: **101/101** (99 pass + 2 omitidos sin peer); harness Edge↔Firmware 2/2.
- Firmware host: golden valid/invalid, soak y sanitizers correctos en última
  ejecución.
- Web: verificación tras SCADA de lectura WB-006: **130/130 Pest**
  (**1232 assertions**), **248 PHP** con sintaxis válida, Pint focalizado,
  Composer/lock/plataforma, build Vite y seis rutas SCADA correctos. La única
  corrida inicialmente fallida coincidió con el reemplazo paralelo del manifest
  Vite; repetida secuencialmente quedó verde. El Pint global mantiene deuda
  legacy.
- Mobile no se revalidó en este checkpoint.

## Siguiente acción EXACTA

1. Auditar `ControlRepository`, controllers v1, idempotencia y JavaScript SCADA
   para diseñar el port interno de commands/dosing sin HTTP loopback.
2. Sustituir toggle/dosis Web bajo fuente Core por intents v1, mostrar lifecycle
   real y conservar control MQTT directo solo en rollback `legacy` hasta su
   retirada coordinada con WB-007/Mobile.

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
- `HYDROBOX_WEB_DOMAIN_SOURCE=core` gobierna Dashboard, Comparación,
  Notificaciones, Historial/PDF, Landing y Gestión de hortalizas. `legacy` es
  rollback manual temporal, no fallback ante errores Core; ambas conexiones
  siguen necesarias mientras Mobile consuma `/api/*` legacy.
- SCADA Core es solo lectura en este checkpoint. Sus controles directos están
  deshabilitados y los POST legacy responden 409 antes de DB/MQTT hasta que el
  siguiente slice use commands/dosing v1.
- El backup previo a migration 004 está fuera de Git en
  `../.artifacts/db-backups/hydrobox-pre-v4-20260907.sql`; no contiene configuración
  ni debe versionarse. El error `Unknown column 'r.version'` quedó resuelto.
- `Desktop/.venv` conserva dependencias pero su launcher apunta a un Python
  3.10 ausente. Este checkpoint usó Python 3.10.11 oficial temporal + sus
  site-packages sin modificar el entorno; reparar el runtime local es pendiente.
- Smart Rules es determinista y posterior; ML/IA permanece casi al final tras
  operación real y dataset evaluado/confiable.
