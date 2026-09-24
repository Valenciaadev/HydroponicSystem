# HydroBox — Estado actual

Actualizado: **2026-09-23**. Leer junto con `AGENTS.md`; Git/código tienen
prioridad.

## Git y protección

| Repo | Rama | Referencia confirmada | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | `feature/db-v2` | `7945fa0` publicado; `8d5ead8` + este checkpoint locales | HD-015 publicado; tercera revalidación CI del lock Linux pendiente |
| Web — Luisgabrielmancillas/HydroBoxWeb | `feature-valencia` | `4c2e5bc` publicado | correlación API/MQTT de HD-015 publicada; artefactos Vite locales preservados |
| Mobile — Alexis-Dev3loper/HydroBox | `feature-valencia` | `0fa9ccd` publicado | manifiesto Mobile v1 verificado; #8 continúa abierto por dependencias posteriores |

`../Firmware/` y `../Legacy-Reference/` siguen READ-ONLY. No hardware, flash,
deployment, secretos ni DB destructiva. `hydrophonic_sys` no se modifica.

## Punto exacto

**WB-007 está COMPLETADO Y PUBLICADO. Web `1d1129b` y Desktop/Edge `eb2a273`
validan publisher → broker MQTT 3.1.1 mTLS/ACL → subscriber → SQLite: QoS 1,
no-retained, PUBACK separado, ACK manual posterior a persistencia, dedupe y
negativas de identidad/topic/certificado. Broker institucional, PKI real y
deployment continúan PENDIENTES/GATED. El refinamiento UI Desktop solicitado
fue validado por el usuario y publicado en `a72c380`. El diseño HD-012 quedó
aceptado en `8884ea7`; `e26eeb2` materializa el contrato canónico Sync v1 y su
validador Edge; `42aea37` alinea el schema con las seis sensor keys canónicas.
Web `ac28063` añade el validador PHP y especializa OpenAPI contra el mismo corpus
golden. Core v5 quedó implementado en `6df323e` con batches, events y receipts
durables; `3724aaa` conserva además el UUID del comando físico calibrado por
Edge sin fabricar un command central incompleto. Web `18e37bd` publica el
endpoint batch, la idempotencia y las proyecciones atómicas por evento;
`fc9a3ef` añade el feed catch-up firmado/scoped de commands+dosing sin mutar
estado. Edge `a37c903` hace converger ese feed con el inbox MQTT byte-idempotente
y solo avanza su cursor SQLite después de persistir la página completa. HD-012
está COMPLETADO LOCALMENTE / DEPLOYMENT GATED. `fb78dce` implementa
el transporte HTTPS estricto y `70383d5` añade SQLite v4 con retry, próxima
fecha, error y receipt terminal durable. `300ff0d` transforma la outbox interna
en batches canónicos de los nueve eventos, compone telemetría desde sus muestras
durables y distingue la recepción MQTT/HTTPS del ACK físico. `464f7f3` aplica
los receipts terminales a todos sus items cubiertos y persiste backoff/retry del
batch ante fallos transitorios. `ec99d8d` compone una sesión Central API
supervisada compartida por upload y catch-up, con backoff y lifecycle cancelable.
Web `aab53d0` y Edge `84d83cb` validan la matriz cross-repo mediante Laravel real
y SQLite temporal, sin listener ni red externa; `acdce82` añade health/logging
seguro para thresholds de retry, receipts rechazados y recuperación. Mobile
MB-001 quedó COMPLETADO/PUBLICADO en `9e4eef9`–`f4bb635`: configuración inerte
por entorno, contrato legacy caracterizado y CI Android reproducible. Fase 21 /
MB-002 está IMPLEMENTADA / VERIFICADA / PUBLICADA en Mobile
`86b7762`–`2e6cb0c`: Room v4 elimina el password, la sesión se cifra con
Android Keystore y cubre lifecycle, refresh, revocación, process death y backup.
La matriz Android MB-002 pasó en CI `35036523635` y Mobile #3 está cerrada.
MB-003 está IMPLEMENTADO / VERIFICADO / PUBLICADO en `b59726b`–`0b7f10c`:
cliente autenticado API v1, DTOs estrictos, catálogos/ciclos/telemetría por
`site_key`, UI sobre keys canónicas y retirada del singleton/rutas/IDs legacy.
La CI `35060435836` pasó 40/40 tests, `lintDebug` y `assembleDebug`; Mobile #4
está cerrada. Su dependencia Web está publicada en `9ab7ee3`–`2160cd1`, sin
credenciales ni deployment reales. MB-004 está IMPLEMENTADO / VERIFICADO /
PUBLICADO en `2f8907f`–`92c9862`: cliente API canónico de commands/dosing, UI con
desired/reported/availability/lifecycle separados y retiro completo de
HydroMqtt/HiveMQ/configuración MQTT. CI `35081160677` pasa test/lint/assemble y
Mobile #5 está cerrada. MB-005 está IMPLEMENTADO / VERIFICADO / PUBLICADO en
`64d5566`–`1a1c594`: catálogo API gobierna unidad/rango/duración, cero y missing
permanecen distintos, `captured_at` se presenta en hora local con freshness y
se retiraron fallbacks inventados. CI `35131675188` pasa test/lint/assemble y
Mobile #6 está cerrada. MB-006 está IMPLEMENTADO / VERIFICADO / PUBLICADO en
`b6e5be7`–`6700725`: cache GET network-first persistente y aislado por
usuario/sitio, restore offline read-only, retry/backoff cancelable,
freshness/max-age, invalidación y estados live/cache/stale visibles. Mutaciones
físicas nunca usan cache y quedan bloqueadas hasta confirmar una sesión online.
CI `35138093458` pasa test/lint/assemble y Mobile #7 está cerrada. El corte
implementable de MB-007 está IMPLEMENTADO / VERIFICADO / PUBLICADO en Mobile
`95f4e1a`–`4bf12e6`: cliente Automation tipado/idempotente/versionado, pantalla
de gestión, edición `If-Match`, historial de ejecuciones y eventos derivados
solo de commands/ejecuciones reales. Se retiraron eventos y notificaciones demo;
alertas quedan explícitamente no disponibles. CI `35814618710` pasa los **66
tests** del source, `lintDebug` y `assembleDebug`. Mobile #8 permanece OPEN y
bloqueado para su cierre integral hasta que HD-014–HD-016 provean health,
alertas y ACK reales; no se fabricarán sustitutos locales. HD-020 / Fase 22 está
COMPLETADO / VERIFICADO / PUBLICADO en `3bbc5c3`–`86b9da4`: paquetes `.deb`
nativos `amd64`/`arm64`, launcher/menú/icono, configuración y logs XDG, perfiles
Desktop/Jetson, lifecycle install→upgrade→remove y smoke Qt con lock de segunda
instancia. CI `35835803417` pasa ambos jobs y publica artefactos; Desktop #25 y
Epic #35 están cerrados. ARM64 no acredita JetPack, cámara o hardware físico.
Fase 23 / HD-027 está **COMPLETADA / VERIFICADA / PUBLICADA**. `DEC-068`
eliminó el ciclo histórico con MB-009. La CI unificada `35916704220` validó en
seis pasos y sobre refs explícitas Desktop `0ca56c9`, Web `6f986b8` y Mobile
`0fa9ccd`: manifiesto de 24 operaciones, mirrors byte-idénticos, Sync HTTPS,
MQTT mTLS/ACL, Desktop/Core temporal, Edge/Firmware C++ y Mobile
test/lint/assemble. El artifact `hydrobox-ecosystem-integration-evidence`
registra `outcome=passed`; Desktop #32 está cerrado y Epic #36 permanece abierto
para HD-013–HD-018. **Fase 24 / HD-014 está COMPLETADA / VERIFICADA /
PUBLICADA**: `18cceec` implementa la UX, `01019aa` cierra su continuidad y CI
`35944146180` pasa amd64/arm64. Desktop #19 está cerrada. **Fase 25 / HD-015
está COMPLETADA / VERIFICADA LOCALMENTE** en Desktop/Edge `60e545d` y Web
`4c2e5bc`, ambos publicados. La CI Linux `35957433997` confirmó arm64 pero se
bloqueó durante más de diez minutos al iniciar una segunda instancia amd64 y se
canceló para no consumir el runner hasta su timeout. `a696753` añade al launcher
instalado un lock temprano por usuario, conserva `QLockFile` como segunda capa
y acota el smoke test a 30 segundos. CI `36065159449` comprobó en amd64 y arm64
que el rechazo ya ocurre tras el probe de cinco segundos, pero falló porque la
aserción legacy exigía contenido que antes escribía la segunda instancia al
alcanzar Python. `0f8119b` verifica ahora el mensaje explícito del launcher y la
existencia del archivo de log. CI `36073905801` dejó amd64 completamente verde;
arm64 confirmó también el rechazo, pero su import más lento aún no había creado
el archivo de log al terminar el probe. `8d5ead8` valida en su lugar la ruta y
directorio XDG creados por el launcher; la creación/rotación/redacción del
archivo sigue cubierta por pruebas unitarias. Su push/revalidación y el cierre
de Desktop #20 siguen pendientes. La siguiente unidad es **Fase 26 / HD-016 —
alertas y notificaciones**, todavía sin implementar.

- Domains 1–7, scheduler legacy, Hardening, baseline y backlog: completados.
- HD-001–HD-012 y Epic Desktop #5: cerrados con evidencia; integración física
  real, board adapter, calibración y HIL siguen pendientes/gated.
- HD-014 añade una proyección UX pura de evidencia operacional. Actuadores
  muestran gateway, disponibilidad, desired/reported y último lifecycle;
  Sensores e Inicio muestran freshness y distinguen cero de missing. Demoras de
  commands se advierten sin fabricar `expired`, ACK o fallo, y Operator queda en
  lectura. Diseño/evidencia: `OPERATIONAL_UX_DESIGN.md` y `DEC-069`.
- HD-015 reutiliza las identidades durables existentes como correlación
  (`command_uuid`, `execution_uuid`, `event_uuid`, `boot_id/batch_seq`) y deja
  `request_id` limitado al hop HTTP. Desktop emite eventos text/JSON acotados y
  redactados; Edge ofrece `--diagnostics` y `--trace-id` sobre health, métricas
  y metadata del journal sin payloads ni transports; Web correlaciona requests
  API v1 y lifecycle MQTT. Diseño y operación:
  `OBSERVABILITY_DESIGN.md`, `OBSERVABILITY_RUNBOOK.md` y `DEC-070`.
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
- Refinamiento visual local actual: elimina el scroll de Características de
  sensor/actuador y Agregar usuario; fija filas separadas y ventanas que muestran
  todo el formulario; compacta Gestionar dosis; unifica modales/alertas frameless
  cuadrados; expande el vacío de tabla en Historial y mejora contraste/contorno
  de acciones en tarjetas de Automation.
- Corrección local posterior a la revisión visual: Características de sensor y
  actuador y Agregar usuario usan una pila vertical explícita, sin `QFormLayout`
  ni scroll; los campos reservan 48 px para que Qt/Windows pinte completo el
  borde inferior y neutralizan el `min-height` heredado del tema que expandía la
  caja QSS y recortaba ese borde; el stylesheet de superficie también queda
  limitado al diálogo. La barra común hereda la superficie de cada modal, las
  cinco acciones de Automation tienen feedback de borde en hover/pressed y el
  botón primario de alertas conserva texto blanco sobre fondo visible. El
  usuario validó el resultado y se publicó en `a72c380`.
- `6f8c36b`: Desktop retira flags/puertos físicos obsoletos y documenta la
  preparación real de `.env`, Edge y firmware.
- Core canónico evolucionó a schema v5 en `6df323e` + `3724aaa`: conserva el dominio v4 y
  agrega batches idempotentes, event log aceptado y receipts terminales Sync v1.
  `dosing_requests.command_uuid` correlaciona la orden física producida por Edge
  con la intención y su evidencia real, aun sin una fila central incompleta.
  Fresh install, 33 pruebas de integridad y upgrades v2→v3→v4→v5 se validaron
  exclusivamente en contenedores temporales.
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
- Core v5 no tiene dimensión multi-sitio de dominio: la implementación liga fail-closed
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
- Web `1cc1bf6` añade el probe del publisher real y `1d1129b` cierra su
  continuidad WB-007. Desktop/Edge `eb2a273` añade un broker MQTT 3.1.1 mínimo
  exclusivamente de test, PKI temporal y harness cross-repo. Verifica entrega
  byte-exacta, persistencia previa al PUBACK, redelivery idempotente y rechazos
  de ACL/topic/certificado sin Docker, secretos ni conexiones externas.
- HD-012 tiene auditoría completa y quedó desbloqueado por WB-002; los schemas
  sync específicos continúan bajo su ownership.
- `SYNC_OFFLINE_DESIGN.md` cierra el diseño funcional HD-012: nueve eventos v1,
  receipts terminales `accepted|duplicate|rejected`, secuencia local por device,
  cursor durable posterior al journal, backoff sin descarte y retención mínima
  de 90 días (`DEC-061`–`DEC-063`). La implementación contractual es la subfase
  actual; HTTPS real, credenciales y deployment siguen gated.
- `e26eeb2` publica `protocol/sync/v1`: JSON Schema, especificación y un batch
  golden que cubre los nueve eventos más once negativas. El validador Python
  Edge aplica identidad, orden, UUIDs deterministas, aggregates/payloads
  especializados, UTC, zero/missing y evidencia sin convertir transporte en
  ACK físico. `42aea37` corrige el schema para admitir explícitamente las seis
  sensor keys, incluida `ph`; `ac28063` implementa en Web el validador PHP y los
  nueve eventos OpenAPI especializados contra el corpus byte-equivalente.
- `18e37bd` publica `POST /api/v1/sites/{site_key}/sync/events`: verifica que
  `Idempotency-Key` coincida con el batch UUID, persiste batches/eventos/receipts
  Core v5, devuelve receipts parciales y proyecta de forma atómica telemetría,
  lifecycle de commands, estado reportado y dosing confirmado. Duplicados no se
  reproyectan, conflictos no sobrescriben evidencia y la ventana máxima es 30
  días. MQTT permanece opt-in y no hubo deployment.
- `fc9a3ef` publica `GET /api/v1/sites/{site_key}/sync/commands`: combina
  commands `pending|sent` y dosing `pending` vigentes usando los mismos envelopes
  MQTT v1, orden estable y cursor HMAC ligado a endpoint/sitio/dispositivo. La
  lectura no cambia estado ni evidencia. `HYDROBOX_CORE_DEVICE_KEY` restringe
  fail-closed el Core actual al único Edge mientras no exista routing
  multi-device (`DEC-066`).
- `84d83cb` + Web `aab53d0` cierran la reconciliación HD-012 contra backend
  Laravel real y SQLite temporal: catch-up, response perdida tras commit remoto,
  retry/backoff, restart, duplicate, conflicto, receipts mixtos y cursor durable.
  `acdce82` cumple los thresholds operativos de 10/100 intentos y registra
  rechazos/recuperación sin payloads ni secretos. Operación:
  `SYNC_OFFLINE_OPERATIONS.md`. La retención mínima se satisface sin pruning
  automático en v1; el pruning acotado para control de espacio queda separado.
- Mobile `9e4eef9`–`f4bb635` completa MB-001: base API y MQTT legacy salen del
  código fijo hacia configuración local sanitizada; defaults no conectan
  infraestructura, release fuerza MQTT off y 10 tests caracterizan configuración
  y payloads legacy. CI `35002475731` y `35003103537` pasan unit, lint y assemble
  con JDK 17/SDK 36; Mobile #2 está CLOSED. El host local sigue sin JDK/SDK.
- Web `9ab7ee3` implementa la frontera humana API v1 que desbloquea MB-002:
  access opaco de 15 minutos, refresh rotatorio de 30 días, reuse que revoca la
  familia, logout/`me`, UUID público, scopes y rate limit. Password, rol,
  suspensión y baja revocan todas las familias; servidor solo persiste hashes.
  `3f5e712` actualiza su continuidad y `2160cd1` registra el consumidor Mobile.
  Todo está publicado, pero no desplegado, y ninguna migration se ejecutó sobre
  una DB compartida.
- Mobile `86b7762` implementa MB-002 contra esa frontera: migration Room 3→4
  elimina `passwordPlain`, seed y fallback destructivo; AES-GCM/Android Keystore
  protege access/refresh, DataStore deja de representar sesión y las reglas de
  backup excluyen DB/preferencias. Login, `/me`, refresh, revocación, logout,
  fallos transitorios y process death tienen tests sintéticos. `e860d7c`
  documenta amenazas/rollout; `1d410a5` y `54f28c3` corrigen la compilación y
  aíslan el contrato HTTP de módulos JDK ajenos a Android. `2e6cb0c` cierra la
  continuidad; todos están publicados y Mobile #3 está CLOSED.
- Mobile `b59726b`–`0b7f10c` completa y publica MB-003: diseño explícito,
  `HydroDomainApi`/`HttpHydroDomainApi`, Bearer y site scoping fail-closed,
  Problem Details, UUID/UTC/cursor opaco y migración de Resumen, Sensores,
  Historial y Cultivos. Se eliminó `HydroApi.kt`, `remote_id`, IDs/rutas legacy
  y el fallback de telemetría demo. Los 11 tests nuevos dejan 40 en source;
  CI `35060435836` pasa tests/lint/assemble y Mobile #4 está cerrada.
- Mobile `2f8907f`–`92c9862` completa y publica MB-004: commands y dosing
  usan API v1 idempotente, HTTP `202` no se presenta como ACK, la UI no cambia
  reported state de forma optimista y no quedan cliente/dependencia/config MQTT.
  CI `35081160677` pasa tests/lint/assemble; Mobile #5 está cerrada.
- Mobile `64d5566`–`1a1c594` completa y publica MB-005: modelo puro de
  unidad/precisión/freshness/series, rechazo de catálogos desconocidos y vistas
  Inicio/Historial/Cultivos sin duraciones/unidades/rangos inventados. Mantiene
  46 tests en source; CI `35131675188` pasa test/lint/assemble y Mobile #6 está
  cerrada.
- El roadmap completo está materializado en **56 issues**: Desktop #5–#40, Web
  #1–#10 y Mobile #1–#10. Las 37 nuevas issues tienen guías detalladas y ningún
  assignee; HD-028 quedó cerrado con evidencia, el resto conserva su estado real.
- No existe adapter serial productivo, servicio Jetson, wiring o pinout
  aceptado. El adapter HTTPS estricto está compuesto y validado localmente, pero
  no se ha conectado a un endpoint desplegado. Los adapters MQTT sí están validados
  localmente contra un broker efímero; esto no acredita el broker institucional.

## Verificación vigente

- Desktop: **101/101 Python**; regresión modal focalizada **9/9**, compilación
  sintáctica y previews deterministas de registro, características y dosis con
  las geometrías publicadas. Refinamiento UI local: **20/20 focalizadas**,
  **102/102 suite completa**, `py_compile` y previews deterministas con exit 0.
- Core DB v5: **33/33 SQL**, fresh install, upgrades v2→v3, v3→v4 y v4→v5
  correctos; `mariadb-check` y cleanup temporal OK.
- DB DEV local: schema version 4; `automation_rules` y `dosing_requests` pasan
  `mariadb-check`, conteos preservados y `AutomationRepository.list_due` OK.
- Edge: suite vigente **148 tests** (**144 pass + 4 omitidos por defecto**) y
  compileall; regresión focalizada adapter/inbox/runtime MQTT **20/20** y harness
  MQTT explícito **1/1**; el harness Sync v1 cross-repo pasa **1/1**. Los 5
  tests Sync v1 validan fixtures/schema. Dos skips son HIL y los otros dos son
  harnesses opt-in. El lock Paho se
  instaló offline con hashes en un target temporal; el Python embebido disponible
  no incluye `venv`, por lo que no revalidó la creación completa del venv.
- Firmware host: golden valid/invalid, soak y sanitizers correctos en última
  ejecución.
- Web: suite vigente tras HD-015: **182/182 Pest**
  (**2,173 assertions**); auth **9/9** (**158 assertions**), Sync endpoints **11/11**,
  contrato focalizado **3/3**, ejemplos OpenAPI **8/8** y Pint focal correcto.
  Pint global conserva 44 archivos legacy fuera del slice. Los
  locks no cambiaron; MQTT sigue opt-in y nada fue desplegado.
- Mobile baseline: **10/10 unit tests**, `lintDebug` y `assembleDebug` pasan en
  CI `35002475731` y `35003103537` con JDK 17/SDK 36. MB-002 eleva el source tree
  a **29 tests**. La matriz `testDebugUnitTest`, `lintDebug` y `assembleDebug`
  pasó sobre `54f28c3` en CI `35036523635` con JDK 17/SDK 36. El host local
  sigue sin JDK/SDK. MB-003 pasa **40/40 tests**, `lintDebug` y `assembleDebug`
  en CI `35060435836`; el escaneo estático no encuentra las rutas/IDs legacy de
  dominio retirados. MB-004 conserva **40 tests en source**, pasa
  `testDebugUnitTest`, `lintDebug` y `assembleDebug` en CI `35081160677`, y no
  contiene referencias activas a MQTT/HiveMQ/aliases. MB-005 suma **46 tests en
  source**, pasa escaneos de regresión, `git diff --check`, `testDebugUnitTest`,
  `lintDebug` y `assembleDebug` en CI `35131675188`. MB-006 eleva el source a
  **55 tests** y `git diff --check` pasa. CI `35138093458`, job `104935431777`,
  ejecuta `testDebugUnitTest`, `lintDebug` y `assembleDebug`: `BUILD SUCCESSFUL`
  con 58 tareas. Persisten únicamente avisos no bloqueantes de Actions sobre
  Node 20 y `setup-java@v4`.
- MB-007 Slice A eleva el source a **58 tests**; CI `35811253177` pasa
  `testDebugUnitTest`, `lintDebug` y `assembleDebug` sobre `16fbf50`.
- MB-007 Slice B base eleva el source a **62 tests**; CI `35813115448` pasa
  test/lint/assemble sobre `e61abdc`.
- Los cierres Mobile `47fd766`, `907af45` y `4bf12e6` están publicados y elevan
  el source a **66 tests**: edición round-trip/versionada, ejecución
  `dispatched != ACK`, historia solo desde commands/ejecuciones reales y
  `sent != acknowledged`. CI `35814618710` pasa `testDebugUnitTest`, `lintDebug`
  y `assembleDebug`; persisten solo avisos no bloqueantes de mantenimiento de
  GitHub Actions (Node 20, `setup-java@v4` y futura imagen Ubuntu).
- HD-020: **10/10** tests focalizados, sintaxis/shellcheck/desktop entry,
  lifecycle install→upgrade→remove, build completo y runtime/lock pasan en CI
  `35835803417` sobre `ubuntu-22.04` `amd64` y `arm64`. `86b9da4` aisló HOME/XDG
  del verificador tras el fallo reproducible de la primera ejecución. Los dos
  artefactos `.deb` fueron publicados por la CI con retención temporal.
- HD-027: CI unificada `35916704220` pasa los seis pasos acotados. Incluye
  **114 tests Desktop/Core**, **83 tests Web / 1,560 assertions**, firmware host
  (15 frames válidos + 7 inválidos y trace de 39 frames), Sync HTTPS, MQTT
  mTLS/ACL y Mobile `testDebugUnitTest` + `lintDebug` + `assembleDebug`
  (`BUILD SUCCESSFUL`). Artifact de evidencia schema v1: `outcome=passed`.
- HD-014: **126/126** pruebas Desktop, `pip check` y `compileall` pasan
  localmente. CI `35944146180` pasa los jobs nativos amd64 y arm64, incluidos
  build de paquete, lifecycle, runtime/lock y artefactos. El aviso de Node 20 en
  `actions/upload-artifact@v4` es no bloqueante; Desktop #19 está **CLOSED**.
- HD-015 local: **130/130** pruebas Desktop, `pip check` y `compileall`; Edge
  **148/148** (**144 pass + 4 skips esperados**) mediante su verificador
  oficial; Web **182/182** (**2,173 assertions**) y Pint focal de cuatro archivos
  pasan. Pint global detecta 44 archivos legacy ya existentes fuera del slice.
  No se ejecutó Vite para preservar `public/build`: continúan únicamente el
  borrado/modificación/archivo nuevo preexistentes y no están en `4c2e5bc`.
- Revalidación de publicación HD-015: CI Linux `35957433997` pasó arm64
  completo, pero amd64 quedó bloqueado en `Verify packaged runtime and instance
  lock` y fue cancelado. La corrección `a696753` pasa **11/11** pruebas
  focalizadas, sintaxis Bash con Git Bash y `git diff --check`; fue publicada
  en `d32eeff` para revalidación.
- CI `36065159449` confirmó que el lock temprano elimina el bloqueo en ambos
  perfiles. Ambos jobs fallaron únicamente en el último `test -s`: el log se
  crea al configurar logging, pero ya no recibe la advertencia de la segunda
  instancia porque esta termina en el launcher. `0f8119b` sustituye esa
  dependencia accidental por `grep` del mensaje de rechazo y `test -f`; las
  **11/11** pruebas focalizadas, sintaxis Bash y `git diff --check` pasan.
- CI `36073905801` pasa amd64 completo, incluido artefacto. arm64 confirma el
  mensaje de rechazo pero falla porque el primer proceso todavía importa cuando
  se comprueba el archivo de log. `8d5ead8` elimina esa dependencia temporal y
  verifica ruta/directorio XDG; pasan **18/18** pruebas de packaging, entorno y
  logging, sintaxis Bash y `git diff --check`.

## Siguiente acción EXACTA

1. Publicar con aprobación explícita Desktop `8d5ead8` + este checkpoint.
2. Confirmar los jobs Linux amd64/arm64 del nuevo HEAD y cerrar Desktop #20 solo
   con evidencia verde. Web no tiene workflow Actions; su evidencia publicada
   es la suite local 182/182. HD-015 no acredita deployment, collector central
   ni HIL.
3. Iniciar Fase 26 / HD-016 con auditoría read-only de casos out-of-range,
   stale/offline, timeout, Automation/dosing y requisitos de dedupe/severidad/
   ACK de usuario antes de diseñar alertas.
4. Mantener Mobile #8 abierto hasta que HD-016 provea contratos reales; no
   fabricar endpoints, alertas ni ACK locales. Hardware, deployment y secretos
   siguen gated.

## Pendientes que NO deben perderse

- `models/hardware_thread.py` es LEGACY/inactivo; no reintroducir I/O físico en
  Desktop.
- `.env` Desktop solo configura aplicación/Core/cámara/timezone; pins y serial
  productivo pertenecen a Edge/Firmware futuros. Ver `HARDWARE_READINESS.md`.
- La outbox SQLite Edge, Core `sync_outbox` y los stores centrales de ingestión
  son distintos; su ownership y relación están fijados en Sync v1 y no deben
  fusionarse.
- Arduino_junto.ino = CURRENT CANDIDATE / BASELINE; sketch probe sanitizado =
  LEGACY. Wiring, niveles y calibración son TBD/GATED.
- Mobile ya elimina `passwordPlain`; MB-002 está verificado/publicado. MB-003
  retiró y publicó endpoints/IDs legacy del cliente de dominio con CI verde.
  MQTT directo fue retirado y verificado en MB-004; Web rollback no se elimina
  todavía sin evidencia operacional de cero consumidores.
- La auth humana Web está publicada, pero su migration no se ejecutó sobre
  MariaDB compartida. Bootstrap Edge, TLS e infraestructura real siguen
  pendientes.
- WB-005 es diseño, no infraestructura operativa: runtime institucional,
  FQDN/DNS/TLS, firewall real, secretos, recursos, RPO/RTO y destino de backup
  deben confirmarse antes de manifests productivos o deployment.
- `HYDROBOX_WEB_DOMAIN_SOURCE=core` gobierna Dashboard, Comparación,
  Notificaciones, Historial/PDF, Landing y Gestión de hortalizas. `legacy` es
  rollback manual temporal, no fallback ante errores Core; ambas conexiones
  siguen necesarias hasta demostrar cero consumo operacional Mobile de
  `/api/*` legacy.
- SCADA Core acepta intents, no ejecución física: commands y dosing permanecen
  `pending`. MQTT/IDs legacy sólo existen bajo rollback; transporte seguro,
  calibración Edge y evidencia real siguen pendientes.
- El backup previo a migration 004 está fuera de Git en
  `../.artifacts/db-backups/hydrobox-pre-v4-20260907.sql`; no contiene configuración
  ni debe versionarse. El error `Unknown column 'r.version'` quedó resuelto.
- `Desktop/.venv` fue recreado con el runtime oficial NuGet CPython 3.10.11 y
  `requirements/desktop.txt`; `pip check`, `compileall` y 130/130 pruebas pasan.
  El venv roto se movió de forma recuperable fuera del repo a
  `../.artifacts/venv-backups/`. El host sigue sin JDK/SDK Android; Mobile se
  valida en CI.
- Smart Rules es determinista y posterior; ML/IA permanece casi al final tras
  operación real y dataset evaluado/confiable.
- La DB DEV local `hydrobox` permanece deliberadamente en schema v4; migration
  005 solo se probó en DBs temporales y no debe aplicarse a una DB persistente
  sin solicitud operacional explícita y verificación previa.
