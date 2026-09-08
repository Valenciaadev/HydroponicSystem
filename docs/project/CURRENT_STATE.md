# HydroBox — Estado actual

Actualizado: **2026-09-08**. Leer junto con `AGENTS.md`; Git/código tienen
prioridad.

## Git y protección

| Repo | Rama | Referencia confirmada | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | `feature/db-v2` | `0b75883`; remoto `2214dfd` | subscriber MQTT v1 Paho+mTLS implementado localmente; 10 commits sin push |
| Web — Luisgabrielmancillas/HydroBoxWeb | `feature-valencia` | `d8e4cf0`; remoto `8b57ba4` | publisher MQTT v1 mTLS/PUBACK implementado; 12 commits locales sin push |
| Mobile — Alexis-Dev3loper/HydroBox | `feature-valencia` | `ab4cc19` | limpio, publicado `0/0` |

`../Firmware/` y `../Legacy-Reference/` siguen READ-ONLY. No hardware, flash,
deployment, secretos ni DB destructiva. `hydrophonic_sys` no se modifica.

## Punto exacto

**WB-007 tiene contrato, outbox/worker y publisher Web, además de inbox/consumer
y subscriber Edge implementados localmente. Web `d8e4cf0` publica con
MQTT 3.1.1, mTLS, QoS 1/no-retained y espera PUBACK; Edge `0b75883` usa Paho,
sesión persistente, topics exactos y ACK manual solo tras persistencia durable.
Punto exacto: construir y ejecutar un harness de broker efímero con certificados
y ACL exclusivamente de test antes de declarar operativo el transporte.**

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
  disponibilidad sin convertir `null` en apagado. El corte bloqueó temporalmente
  mutaciones directas antes de DB/MQTT; `legacy` conserva rollback.
  `95d80d2` documenta el slice.
- `45480fa` añade `ScadaControlGateway`: los toggles Core persisten commands
  `set_state` por UUID/key y las dosis persisten intenciones durables en ml. La
  UI responde 202/`pending`, mantiene reported separado y no publica MQTT,
  calibra ni fabrica ACK/aplicación física. El adapter legacy encapsula el
  control anterior sólo para rollback; `153bb06` documenta el slice.
- `8c76f22` retira la última lectura hidropónica legacy de una pantalla Web
  activa: Gestión de usuarios obtiene el cultivo por `CropManagementDataSource`.
  `1df6039` clasifica rutas Mobile, rollback, procedures y candidatos sin ruta;
  no elimina contratos sin evidencia operacional.
- `2684419` audita WB-007 y propone MQTT 3.1.1/TLS aditivo solo para intents
  backend→Edge: topics por sitio/dispositivo, QoS 1 no-retained, outbox Core
  transaccional, expiry, dedupe y ACL. Receipts/evidencia durable permanecen en
  el sync HTTPS de HD-012.
- El usuario aceptó el contrato MQTT v1 el 2026-09-08 (`DEC-060`). Web `4eda953`
  implementa schema, fixtures, builder/validator PHP y 7 pruebas (39 aserciones);
  Desktop/Edge `8a79340` conserva el bundle canónico y un decoder/validator
  Python estricto con 3 pruebas. Ambos corpus son semánticamente idénticos.
- Web `9e25510` implementa opt-in `MqttIntentOutbox`, claim con lease,
  metadata/bytes inmutables, retry/backoff y worker mediante port. PUBACK solo
  marca outbox `synced`/command `sent`; dosing continúa `pending`. Configuración
  incompleta falla cerrada.
- Web `d8e4cf0` conecta ese port a `php-mqtt/client` 2.3.0 con MQTT 3.1.1,
  mTLS verificado, QoS 1/no-retained, espera de PUBACK y worker aislado/inactivo
  por defecto. No acredita broker, PKI ni deployment real.
- Edge `b7587e1` eleva su store local a schema v3 y añade inbox MQTT v1
  byte-idempotente, validación de identidad/expiry, consumer supervisado y
  recovery. Commands pasan al coordinator físico simulado solo después de
  persistirse; handoff no equivale a ACK. Dosing queda `pending_calibration` y
  los casos físicos ambiguos permanecen recibidos sin replay entre sesiones.
- Edge `0b75883` añade `paho-mqtt` 2.1.0 fijado con hash, subscriber MQTT 3.1.1
  con mTLS/hostname verification, sesión persistente, SUBACK QoS 1, cola acotada
  y ACK manual después del journal/inbox. El runtime sigue fail-closed para
  operación física porque pyserial/HTTPS y HIL no existen.
- HD-012 tiene auditoría completa y quedó desbloqueado por WB-002; los schemas
  sync específicos continúan bajo su ownership.
- El roadmap completo está materializado en **56 issues**: Desktop #5–#40, Web
  #1–#10 y Mobile #1–#10. Las 37 nuevas issues tienen guías detalladas y ningún
  assignee; HD-028 quedó cerrado con evidencia, el resto conserva su estado real.
- No existen adapters productivos serial/HTTPS, servicios Jetson, wiring o
  pinout aceptado. Los adapters MQTT existen localmente, pero el broker TLS/ACL
  efímero aún no los ha validado end-to-end.

## Verificación vigente

- Desktop: **101/101 Python**; regresión modal focalizada **9/9**, compilación
  sintáctica y previews deterministas de registro, características y dosis con
  las nuevas geometrías.
- Core DB v4: **25/25 SQL**, fresh install, upgrade v2→v3 y upgrade v3→v4
  correctos; cleanup temporal OK.
- DB DEV local: schema version 4; `automation_rules` y `dosing_requests` pasan
  `mariadb-check`, conteos preservados y `AutomationRepository.list_due` OK.
- Edge: suite vigente **118 tests** (**116 pass + 2 HIL omitidos**) y compileall;
  regresión focalizada adapter/inbox/runtime MQTT **20/20**. El lock Paho se
  instaló offline con hashes en un target temporal; el Python embebido disponible
  no incluye `venv`, por lo que no revalidó la creación completa del venv.
- Firmware host: golden valid/invalid, soak y sanitizers correctos en última
  ejecución.
- Web: verificación canónica tras publisher MQTT v1: **152/152 Pest**
  (**1442 assertions**); regresión focalizada **11/11**, sintaxis de archivos
  modificados, Pint y Composer/lock/plataforma correctos. Los locks no cambiaron;
  el transporte permanece opt-in y no desplegado.
- Mobile no se revalidó en este checkpoint.

## Siguiente acción EXACTA

1. Implementar un harness reproducible con broker MQTT efímero, CA/certificados
   desechables y ACL por identidad, sin auto-pull ni secretos reales.
2. Probar Web publisher → broker → Edge subscriber → SQLite: QoS 1,
   no-retained, PUBACK/ACK manual posterior a persistencia, dedupe y cleanup.
3. Probar negativas de certificado/ACL/topic y dejar evidencia antes de cerrar
   WB-007. Mantener fuera de alcance deployment, MQTT legacy y hardware físico.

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
- SCADA Core acepta intents, no ejecución física: commands y dosing permanecen
  `pending`. MQTT/IDs legacy sólo existen bajo rollback; transporte seguro,
  calibración Edge y evidencia real siguen pendientes.
- El backup previo a migration 004 está fuera de Git en
  `../.artifacts/db-backups/hydrobox-pre-v4-20260907.sql`; no contiene configuración
  ni debe versionarse. El error `Unknown column 'r.version'` quedó resuelto.
- `Desktop/.venv` conserva dependencias pero su launcher apunta a un Python
  3.10 ausente. Este checkpoint usó Python 3.10.11 oficial temporal + sus
  site-packages sin modificar el entorno; reparar el runtime local es pendiente.
- Smart Rules es determinista y posterior; ML/IA permanece casi al final tras
  operación real y dataset evaluado/confiable.
