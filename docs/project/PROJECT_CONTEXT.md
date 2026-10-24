# HydroBox — Contexto de proyecto

Actualizado: 2026-10-21 (requisito offline #27; resto conserva su corte histórico).

## Propósito

**Aceptado, pendiente de implementar/validar:** Desktop estará en la propia
Jetson y debe mantener sensores en vivo, estado/control seguro de actuadores
y cámara local ante caída de Internet/servidor. Reglas/horarios siguen en Edge
sin la pantalla; SQLite local conserva evidencia y sincroniza sin replay.
Usuario maestro de recuperación exclusivo del equipo, contraseña hasheada,
permisos locales limitados e ingreso tras reiniciar offline, sin administración
central ni segundo login cotidiano. DEC-088 y
[requisitos offline](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md) son obligatorios
para cerrar #27, no funcionalidad ya entregada ni deuda de otra issue.

HydroBox es un ecosistema para supervisar y controlar un sistema hidropónico. El producto completo abarca clientes Desktop, Web y Mobile; persistencia MariaDB; un Edge en Jetson; un controlador Arduino; sensores, actuadores y cámara; automatización temporal; conectividad API/MQTT; y, mucho más adelante, reglas inteligentes e IA predictiva.

Este documento conserva contexto relativamente estable. El estado operativo y el siguiente paso viven en `CURRENT_STATE.md`; el inventario cross-repo de keys, estados y adaptaciones vive en `CONTRACTS.md`. Ante una contradicción, el código y Git reales describen el presente; la discrepancia debe documentarse y no resolverse en silencio.

## Repositorios principales comprobados

| Aplicación | Carpeta del workspace | Repositorio remoto | Responsabilidad actual |
|---|---|---|---|
| Desktop | `Desktop/` | `Valenciaadev/HydroponicSystem` | **IMPLEMENTADO / COORDINADOR ACTUAL** — cliente Python/PyQt5 y referencia más madura de DB v2 y contratos de dominio. |
| Web/Backend | `Web/` | `Luisgabrielmancillas/HydroBoxWeb` | **IMPLEMENTADO PARCIAL / TRANSITIONAL** — Laravel conserva vistas/API/MQTT legacy y añade API v1 publicada para catálogos, ciclos y telemetría. |
| Mobile | `Mobile/` | `Alexis-Dev3loper/HydroBox` | **IMPLEMENTADO, TRANSITIONAL** — Android Kotlin/Compose; auth, dominio y commands/dosing API publicados/verificados; MQTT directo retirado. |

`Firmware/` y `Legacy-Reference/` no son repositorios principales. Se mantienen como evidencia física e histórica.

## Capas y responsabilidades

### Desktop

**IMPLEMENTADO:** Python 3.10, PyQt5, repositorios DB v2 para telemetría, ciclos,
sensores/rangos, usuarios, actuadores/comandos, nutrientes/dosificación y
Automation & Scheduling. Automation incluye calendario durable, repository,
services, engine, UI administrativa, historial, misfire y deduplicación. La UI
conserva adaptadores de compatibilidad. Commands y telemetría cruzan gateways
Edge inyectables: Development puede simular y Production permanece fail-closed.

La base visual Desktop usa un tema global. Automation presenta reglas mediante
tarjetas y solo expone decisiones funcionales; instalaciones sin mediciones o
reglas muestran estados vacíos dentro de Inicio/Historial/Automation, no alertas
modales. Los modales solo muestran controles útiles; Historial oculta gráficas,
tabla y PDF cuando no hay datos; selects, rangos y layouts principales fueron
uniformados. La validación Responsive/HiDPI y el pulido multiplataforma siguen
siendo fases posteriores.

**LEGACY / INACTIVO:** `models/hardware_thread.py` conserva serial, lecturas,
PoolKit, dosing y GPIO/ultrasónico solo como referencia transicional. El flujo
Desktop activo ya no lo importa ni abre hardware físico.

**IMPLEMENTADO:** consolidación/hardening del Desktop y documentación verificable de los contratos existentes.

**IMPLEMENTADO:** baseline Desktop local verificable sobre Windows.

**IMPLEMENTADO / VERIFICADO / PUBLICADO:** distribución `.deb` Linux nativa
`amd64` y `arm64`, con launcher/menú, configuración/logs XDG, lifecycle y smoke
Qt/lock validados en CI. La validación JetPack y hardware físico sigue PENDIENTE
/ GATED.

### Web/Backend

**IMPLEMENTADO:** Laravel 12 sobre PHP 8.2; Blade, Tailwind, Alpine y Vite;
autenticación Web; Sanctum y Chatify; dashboard, historial, cultivos, sensores,
SCADA, usuarios y notificaciones; rutas/clientes legacy. WB-003 añade y publica
once rutas `/api/v1` para catálogos, ciclos y telemetría con keys/UUID/UTC,
cursor, idempotencia, roles/scopes/sitio y principal Edge separado.

**IMPLEMENTADO Y PUBLICADO:** WB-004 expone commands,
intenciones de dosis y Automation. Core v7 persiste la intención en ml y la
versión fuerte de reglas; Web no calcula calibración ni fabrica ACK. Edge/HD-012
siguen siendo propietarios de la conversión física y correlación posterior.

**IMPLEMENTADO Y PUBLICADO / NO DESPLEGADO:** HD-012 añade ingest/proyección de
los nueve eventos Sync v1 y un feed catch-up combinado de commands+dosing. El
feed reutiliza los envelopes MQTT v1, cursor HMAC scoped y un binding
fail-closed `HYDROBOX_CORE_DEVICE_KEY`; leerlo no cambia estado ni evidencia.
Edge ya hace converger sus páginas en el mismo inbox durable de MQTT y conserva
el cursor en SQLite solo después de completar la página. SQLite v5 conserva
retry/receipts, copia/runtime de Smart Rules y el mapper Edge produce batches de los nueve eventos canónicos,
incluida telemetría compuesta desde muestras durables. El transporte HTTPS Edge
existe detrás del port y valida TLS, credencial externa, timeouts y respuestas.
El coordinador aplica receipts terminales y backoff durable; upload y catch-up
comparten una sesión HTTPS supervisada y fail-closed. La reconciliación
cross-repo Edge↔Laravel está validada de forma aislada con SQLite temporal,
incluidos retry/restart/duplicate/conflict/partial/cursor. Deployment,
credenciales e infraestructura reales siguen pendientes.

**DISEÑO PUBLICADO / DEPLOYMENT PENDIENTE:** WB-005 define la
topología del servidor universidad, aislamiento de MariaDB, HTTPS/MQTTS,
identidades de mínimo privilegio, secretos externos, backup/restore,
observabilidad y operación reproducible. No existen todavía manifests
productivos ni evidencia de acceso, DNS, TLS o deployment institucional.

**IMPLEMENTADO Y PUBLICADO:** WB-006 migra pantallas por ports internos.
Landing, Dashboard, Comparación, Notificaciones, Historial/PDF y Gestión de
hortalizas usan Core por defecto y conservan una fuente legacy solo como rollback
configurado; no llaman a la API propia por HTTP ni cambian de origen
silenciosamente. Historial trabaja con `crop_key`, UTC, paginación estable y
cero/null. El cambio Web de cultivo transiciona el único ciclo Core activo;
SCADA lee Core, separa desired/reported/availability y registra commands/dosing
pendientes por UUID/keys. Web no publica MQTT, no calibra ni fabrica ACK; el
control anterior queda en rollback `legacy`. MB-003 retira y publica los
consumidores Mobile de dominio legacy con CI verde; la evidencia operacional de
cero uso sigue pendiente antes de retirar rutas Web.

WB-006 está **IMPLEMENTADO Y PUBLICADO**: su manifiesto
separa consumidores Mobile confirmados, rutas sin consumidor local demostrado y
controllers sin ruta. No convierte ausencia estática en autorización de borrado.

**TRANSITIONAL/LEGACY:** los modelos y migraciones históricas usan contratos
como `actuadores`, `sensores`, `config_sensores`, `registro_mediciones` y
`seleccion_hortalizas`. Esas rutas continúan side-by-side como rollback; el
source Mobile MB-003 ya no las consume, pero no se eliminan hasta comprobar
cero uso operacional. Seguridad operacional y
despliegue de API v1 siguen pendientes.

**TEMPORAL / FAIL-CLOSED:** Core v7 no es multi-sitio. La conexión API se liga a
un solo `HYDROBOX_CORE_SITE_KEY` hasta que exista un diseño explícito de tenancy;
esto evita exponer datos cross-site pero no constituye la solución final.

### Mobile

**IMPLEMENTADO:** aplicación Android nativa con Kotlin 2.0.21, Jetpack
Compose/Material 3, Room, DataStore y coroutines. Tiene pantallas de cuenta,
cultivos, historial, resumen, sensores, actuadores, notificaciones y configuración.

**IMPLEMENTADO / MB-001:** baseline reproducible con JDK 17/SDK 36 en CI,
configuración API/MQTT fuera del código fijo, placeholders inertes y tests de
caracterización. Ese fue el estado transicional previo al retiro MB-004.

**IMPLEMENTADO / MB-002:** autenticación humana API v1 con access/refresh
rotatorios, Room v4 sin `passwordPlain`, sesión cifrada mediante Android
Keystore y exclusión de backups; verificada y publicada.

**IMPLEMENTADO / VERIFICADO / PUBLICADO / MB-003:** catálogos, ciclos y telemetría consumen
API v1 con Bearer, `site_key`, Problem Details, UUID/UTC/cursor opaco y keys
canónicas. Resumen, Sensores, Historial y Cultivos ya no usan IDs/rutas legacy;
CI `35060435836` valida 40/40 tests, lint y assemble.

**IMPLEMENTADO / VERIFICADO / PUBLICADO / MB-004:** control/dosing usa intents
API y lifecycle real; se retiraron cliente, configuración y dependencia MQTT
sin reintroducir credenciales persistidas.

**IMPLEMENTADO / VERIFICADO / PUBLICADO / MB-005:** presentación de
cultivos/telemetría usa
duraciones, unidades y rangos del API, conserva cero/missing y convierte UTC a
zona local con freshness explícita. CI `35131675188` está verde y Mobile #6
está cerrada.

**IMPLEMENTADO / VERIFICADO / PUBLICADO / MB-006:** lecturas GET usan cache network-first
persistente y aislado por usuario/sitio, con freshness/max-age, retry cancelable,
invalidación y restore offline read-only. La UI muestra live/cache/stale/no
disponible; las mutaciones físicas nunca se encolan ni se satisfacen desde cache.
CI `35138093458` está verde y Mobile #7 está cerrada. El corte implementable de
MB-007 está publicado hasta `4bf12e6`: cliente y gestión Automation, editor
versionado e historial sin demos. CI `35814618710` pasa 66 tests, lint y
assemble. HD-014 ya implementa y publica la presentación Desktop de
health/freshness y lifecycle sobre evidencia existente. HD-015 está completado,
verificado y publicado en Desktop/Edge `60e545d` y Web `4c2e5bc`: correlación
por IDs de dominio, logs estructurados/redactados, métricas/health Edge y
trazas/runbook sin payloads. HD-016 está completado, verificado y publicado
sobre Core v7: productores/dedupe/lifecycle, UI Desktop, API Web y consumidor
Mobile con cache GET y ACK humano solo online. CI Desktop `36112737787` y
Mobile `36112739068` están verdes; Desktop #21 y Mobile #8 están cerradas. No
se fabrican alertas ni ACK físicos. CI Linux `36077207934` pasa amd64/arm64 y Desktop #20 está
cerrada. `18cceec` + `01019aa` y CI `35944146180` cierran Desktop #19. HD-020 /
distribución Linux Desktop está publicado en `3bbc5c3`–`86b9da4`; CI
`35835803417` valida `.deb` nativo `amd64`/`arm64`, integración con menú, XDG
config/logs, instalación, upgrade, desinstalación, runtime y segunda instancia.
Desktop #25 y Epic #35 están cerrados. Fase 23 / HD-027 también está publicada
con CI unificada. Fase 27 / HD-017 Seguridad integral está publicada y
verificada en los tres repos; CI ecosistema `36226692936` pasa sobre los heads
publicados. Fase 28 / HD-018 Cámara/streaming también está implementada,
verificada y publicada en los tres repositorios; CI Web `36290575986`, Mobile
`36290989457`, Linux `36290572707` y ecosistema `36290572717` están verdes.
Desktop #23, Web #9 y Mobile #9 están cerradas. Fase 29 / HD-019 Smart Rules
deterministas está implementada, verificada y publicada: Core v7, Edge SQLite
v5/runner/pull HTTPS, feed Web y UX Desktop administrativa. CI Web
`36348998650`, Linux `36348998846` e integración transversal `36349505082`
están verdes; Desktop #24 y Epic #37 están cerradas. La unidad activa es Fase
30 / HD-021 Responsive/HiDPI (Desktop #26). Su baseline software está validado
localmente en `880d745`, pero CI publicada y evidencia gráfica real
Windows/Linux/Jetson siguen pendientes; Smart Rules no es ML.
No se ejecutó legado ni se abrió un stream, relay, cámara o hardware real.
Mobile nunca accede directamente a MariaDB.

### DB

**IMPLEMENTADO:** HydroBox DB v2 usa MariaDB 10.6 y la base canónica `hydrobox`.
Es un fresh restart. El Core canónico actual contiene 31 tablas, una vista y
schema version 8: origen y recibo local inmutables, no nuevas ejecuciones. La
fuente de verdad está en `Desktop/database/`. La DB DEV
persistente puede permanecer en una versión anterior hasta una actualización
operacional explícita y verificada.

Principios aceptados:

- claves lógicas estables (`sensor_key`, `actuator_key`, `nutrient_key`);
- integridad por FK/CHECK y UUID donde corresponde;
- un solo crop cycle activo global, protegido por DB;
- configuración física fuera del Core;
- `desired_state` no equivale a `reported_state`;
- `sent` no equivale a ACK;
- `nutrient_applications` representa aplicaciones reales confirmadas;
- `sync_outbox` conserva intents backend→Edge; Core v7 contiene batches, event log
  y receipts separados para hechos Edge→servidor. Web ya implementa y publica
  el endpoint de ingestión/proyección; su deployment productivo sigue pendiente;
- `dosing_requests.command_uuid` conserva la correlación con el comando físico
  calibrado por Edge sin obligar a Web a fabricar duración o una orden central.
- `smart_rules` conserva definiciones deterministas versionadas; rechaza
  dosificación y deja la evaluación/ejecución física a Edge.

**LEGACY:** la base histórica `hydrophonic_sys` no se migra ni se destruye. Puede consultarse únicamente como referencia autorizada y nunca debe ser objetivo de pruebas destructivas.

### Edge

**LEGACY / READ-ONLY:** `Legacy-Reference/hydrobox-edge/` contiene código recuperado con MQTT, serial, PyMySQL, RPi.GPIO y cámara. No debe ejecutarse, no debe reutilizarse su entorno virtual y no debe asumirse seguro o reproducible. La copia declara que los valores sensibles fueron sanitizados; cualquier credencial histórica debe considerarse comprometida y rotarse si aún existe en servicios reales.

**IMPLEMENTADO A NIVEL REPOSITORIO:** `EDGE_LEGACY_AUDIT.md` inventaría la
referencia sin ejecutarla, registra superficies MQTT/DB/serial/GPIO/cámara,
prioriza riesgos y establece la prohibición de reutilizarla como runtime. No se
encontraron secretos concretos en la copia sanitizada mediante el scan estático,
pero la rotación/revocación operacional de credenciales históricas no pudo
confirmarse y sigue siendo una acción externa requerida.

**ACCEPTED / IMPLEMENTADO:** Edge, Firmware y el protocolo físico viven como
componentes aislados `edge/`, `firmware/` y `protocol/` en el repositorio
coordinador (`DEC-031`).

**ACCEPTED / PENDIENTE DE IMPLEMENTACIÓN:**
`EDGE_SYSTEM_ARCHITECTURE_DESIGN.md` asigna autoridad por clase de dato, un único
owner serial Edge, transporte MQTT seguro/no-retained y Automation headless en
el sitio (`DEC-032`–`DEC-035`). `EDGE_RUNTIME_DESIGN.md` define un proceso core
owner del serial, cámara aislada, SQLite durable local y runtime CPython 3.10
reproducible (`DEC-036`–`DEC-038`). **IMPLEMENTADO EN SIMULACIÓN:** `edge/`
contiene paquete moderno, SQLite durable v5, codec v1 tras un port,
coordinadores, composition root, MessageBus/API/Arduino fakes,
health/reconexión y failure injection. El transporte MQTT v1 ya dispone de
contrato compartido, outbox/worker/publisher Web e inbox/consumer/subscriber
Edge, con mTLS, QoS 1/no-retained, persistencia previa al handoff y dedupe.
Un harness local opt-in prueba publisher Web, broker efímero con PKI/ACL y
subscriber Edge hasta SQLite, incluidos redelivery y rechazos de seguridad.
HD-007/HD-010 cerraron con ingress Desktop y una instalación DEV Windows
aislada. La prueba no equivale a broker institucional ni deployment.
Serial/HTTPS reales, Linux/Jetson, systemd y la integración física siguen
pendientes; no hay hardware moderno confirmado.

### Arduino y firmware

`Firmware/arduino/current-candidate/Arduino_junto.ino` es **CURRENT CANDIDATE / BASELINE**, no firmware definitivo ni confirmación del binario actualmente flasheado. Implementa relés active-low, arranque OFF, sensores ambientales y el protocolo legacy, incluido `OK:<cmd>`.

`ARDUINO_IO_AUDIT.md` documenta la auditoría read-only `HD-005`: las seis keys
de sensores/actuadores tienen evidencia histórica, pero pH, ORP, temperatura de
agua y nivel todavía no están integrados en el candidate. El modelo de placa,
pinout, wiring, niveles, alimentación, calibraciones y binario cargado siguen
sin confirmar. Ningún alias o pin legacy es contrato objetivo.

`Firmware/arduino/legacy/atlas-poolkit/probe_code_default_sanitized.ino` es
**LEGACY / READ-ONLY**. Su contenido visible usa placeholders de credenciales.
No debe restaurarse ningún secreto ni incorporarse este sketch a la arquitectura
objetivo.

**IMPLEMENTADO EN HOST:** `firmware/` contiene un core C++17 independiente con
HAL para las doce keys, codec/parser v1, loop único, sesión, telemetría, commands
idempotentes, ACK accepted/completed, errores, dedupe, expiry, watchdog, max-on
y `all_off`. Se valida con fakes, GCC, sanitizers y el oráculo Python.

**PENDIENTE / HARDWARE GATED:** composición para la placa real, drivers,
pinout, buses, presupuesto de memoria, calibración, flash y HIL.

**ACCEPTED / IMPLEMENTADO EN HOST:** `protocol/v1/SPEC.md` y `DEC-039`–
`DEC-043` fijan el contrato v1 Edge↔Arduino. Referencia, Edge y Firmware tienen
codecs independientes conformes. Esto no equivale a implementación productiva;
serial real, pins, flash y hardware siguen fuera de alcance.

### Sensores, actuadores y nutrientes

Sensores lógicos actuales: `ph`, `water_temperature`, `orp`, `water_level`, `air_temperature`, `air_humidity`. Una lectura ausente no debe convertirse en cero; el diseño futuro necesita health, online/offline, freshness y timestamp de captura.

Actuadores lógicos actuales: `flora_grow_pump`, `flora_micro_pump`, `flora_bloom_pump`, `water_pump`, `led_lamp`, `fan`. El protocolo físico no debe convertirse en identidad de dominio.

Nutrientes canónicos: `flora_grow`, `flora_micro`, `flora_bloom`. La dosificación manual permanece. La calibración ml↔tiempo y el mapeo B1/B2/B3 actuales son **TEMPORALES** y pertenecen finalmente a Hardware/Edge.

### Cámara

**RETIRADO DEL CAMINO ACTIVO:** Desktop ya no abre Picamera2/OpenCV/V4L2 ni
configura cámara física; Web ya no usa una IP HTTP fija al MJPEG legacy. Desktop
integra localmente un receptor WHEP recvonly opcional y sesión API humana
separada (DEC-080), sin cambiar Core login. Web/Mobile consumen sesiones API
efímeras. Ver `DESKTOP_CAMERA_RECEIVER.md`: CI nueva y media física pendientes.

**LEGACY:** Edge recuperado contiene Flask MJPEG con bind público y sin
auth/TLS/cleanup visibles. No debe ejecutarse ni copiarse.

**ACCEPTED / IMPLEMENTADO / VERIFICADO / PUBLICADO:** `DEC-074` fija sesiones efímeras,
WebRTC cifrado, publicación WHIP, reproducción WHEP y relay/SFU/TURN
universitario, sin grabación. Edge tiene proceso aislado, lifecycle,
backpressure y demand adapter HTTPS; Web brokeriza sesiones/demanda y SCADA;
Mobile tiene pantalla/receptor con cleanup. Admin/Operator pueden solicitar
sesión y Viewer se deniega inicialmente. Captura/encoder/publicador físicos,
relay, Jetson, PKI, capacidad, secretos y deployment reales continúan gated.

## Arquitectura física histórica y objetivo

**HISTÓRICA / LEGACY:** Desktop → `HydroBoxHardwareThread` → Arduino para actuadores y sensores ambientales; PoolKit/ESP/Atlas para pH, ORP y temperatura de agua; Raspberry GPIO para nivel ultrasónico.

**OBJETIVO ACEPTADO / IMPLEMENTADO SOLO EN HOST-SIMULATION:** Jetson → Edge → un
único Arduino → todos los sensores, actuadores y el ultrasónico. Edge/Firmware y
el protocolo v1 ya prueban esta separación en host; board adapter, wiring,
Jetson/serial y hardware real siguen pendientes. La Jetson se reserva para
responsabilidades de alto nivel y no hereda por defecto la fragmentación GPIO
de Raspberry.

## Infraestructura y conectividad

### Local/Desktop

El Desktop puede ejecutarse localmente contra MariaDB. Development debe ser utilizable sin hardware y con cámara apagada. Los secretos se suministran por variables de entorno, por ejemplo `HYDROBOX_DB_PASSWORD=<secret>`.

### Sitio/Edge

La Jetson será el gateway de alto nivel: enlace con Arduino, conectividad, sincronización/offline, cámara, observabilidad y responsabilidades runtime que se asignen en el diseño definitivo.

### Servidor universidad

**PLANNED / PENDIENTE:** alojará Web, API, MariaDB central, broker MQTT y servicios asociados, con reverse proxy, TLS, firewall, backups, logs y deployment reproducible. No hay evidencia en los repositorios auditados de que este despliegue central ya exista.

### API y MQTT

**PLANNED / PENDIENTE:** API central versionada, pensada principalmente para Mobile y potencialmente reutilizable por Web/Desktop. Mobile no accede a MariaDB. MQTT transportará telemetría/órdenes según contratos todavía por diseñar. La topología, source of truth y lifecycle definitivo de comandos siguen pendientes.

## Principios arquitectónicos permanentes

- Correctitud, seguridad, trazabilidad y mantenibilidad antes que velocidad.
- Views presentan; repositories persisten; services aplican dominio; Hardware/Edge ejecuta lo físico.
- Hardware no decide calendarios y Arduino no contiene reglas de negocio temporales.
- Automation Engine no escribe serial directamente: crea intenciones/órdenes mediante servicios.
- No hay ACK ficticio: aceptación local, envío y confirmación física son estados distintos.
- Configuración física, GPIO, puertos, B1/B2/B3 y ms/ml no pertenecen al Core de dominio.
- Desktop se consolida antes de paralelizar masivamente el trabajo.
- Después de Automation y consolidación, el siguiente núcleo técnico es Edge + Arduino + Desktop.
- Smart Rules deterministas y ML/IA son fases distintas.
- ML/IA queda casi al final, después de operación real, observabilidad, históricos y calidad de datos confiable.

## Elementos temporales y legacy que no deben normalizarse

- **TEMPORAL RETIRADO:** los puertos `/dev/ttyUSB0` y `/dev/ttyUSB99` se
  eliminaron de `Desktop/main.py` al retirar el camino físico activo en HD-010.
- **TEMPORAL:** calibraciones ml↔ms y mapeo B1/B2/B3 del hardware actual.
- **LEGACY:** PoolKit/ESP, GPIO Raspberry para ultrasónico, tablas/contratos v1 y Edge recuperado. El scheduler histórico de `HydroBoxHardwareThread` fue retirado del código activo.
- **ACCEPTED / PENDIENTE DE IMPLEMENTACIÓN:** autoridad por clase de dato y
  Edge como árbitro de ejecución según `DEC-032`–`DEC-035`. Los contratos
  concretos API/MQTT/serial siguen pendientes.

## Discrepancias abiertas entre contexto y repositorios

- **RESUELTA EN WB-001:** el README Web histórico y la ausencia de
  `.env.example` fueron corregidos; el baseline sanitizado vive en Web
  `e4e03c2` y los contratos Mobile legacy en `1d42298`.
- El contexto histórico presenta la API central como futura; Web ya publica API
  v1 y Mobile MB-003 publica su dominio. No existe deployment real.
- **RESUELTA EN MB-003:** Mobile dejó los IDs 3/4 Rúcula/Acelga y
  usa `crop_key`; la publicación y CI están verificadas.
- Web legacy aún actualiza estado tras publicar MQTT. Mobile MB-004 ya separa
  intención, lifecycle y reported state y está verificado en CI.
