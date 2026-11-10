# HydroBox — Decision log

## DEC-103 — Cámara local bajo identidad API normal

Status: Accepted (2026-11-10; comportamiento funcional confirmado por el dueño).

Desktop/Jetson usará reproducción local con su login API normal, sin contraseña
de recuperación adicional. Si el servidor deja de verificar el permiso, pausar
solo ese visor y ofrecer recuperación local explícita. No cambiar identidad en
silencio ni afectar cultivo/captura necesaria por otros espectadores. Recovery
conserva su operación sin API. No promete revocación central sin conexión.

La implementación técnica de DESKTOP_NORMAL_LOCAL_CAMERA_DESIGN.md fue aprobada
después explícitamente para trabajo local, pruebas y pushes ordinarios. No
incluye despliegue, secretos ni ampliación real de red/permisos en Jetson/servidor.

Revisable: Yes

Actualizado: 2026-10-10

`Accepted` significa decisión vigente, no necesariamente implementación terminada. `Proposed` requiere cierre explícito de diseño.

## DEC-001 — DB v2 es fresh restart

Status: Accepted

Decision: La base canónica es `hydrobox`; DB v2 comienza sin migrar datos operativos legacy.

Reason: Evitar heredar inconsistencias y contratos obsoletos.

Consequences: Instalación reproducible desde `Desktop/database/`; adaptadores se migran por dominio.

Revisable: No

## DEC-002 — No migrar historial legacy

Status: Accepted

Decision: No migrar mediciones, usuarios, ciclos, mensajes, estados, comandos ni nutrientes históricos.

Reason: Fresh restart deliberado.

Consequences: Los históricos nuevos comienzan en DB v2.

Revisable: No

## DEC-003 — Preservar DB legacy

Status: Accepted

Decision: `hydrophonic_sys` no se destruye ni se usa como nuevo modelo.

Reason: Mantener referencia histórica sin contaminar el Core.

Consequences: Ninguna prueba destructiva puede apuntarle.

Revisable: No

## DEC-004 — Un solo crop cycle activo global

Status: Accepted

Decision: HydroBox permite como máximo un ciclo activo, protegido por DB.

Reason: Evitar estados globales ambiguos.

Consequences: `crop_cycles.active_guard` + UNIQUE en schema version 2.

Revisable: Yes


## DEC-005 — Identidad por keys lógicas

Status: Accepted

Decision: Usar `sensor_key`, `actuator_key` y `nutrient_key`, no IDs autoincrementales ni nombres físicos.

Reason: Contratos estables entre repos y hardware.

Consequences: No inventar alias como `pump1`, `B1` o `floraMicro` en dominio.

Revisable: No

## DEC-006 — Configuración física fuera del Core

Status: Accepted

Decision: GPIO, serial, puertos, pines y calibraciones pertenecen a Edge/Hardware.

Reason: Separar dominio lógico de instalación física.

Consequences: Views y DB Core no conocen B1/B2/B3 ni ms/ml.

Revisable: No

## DEC-007 — Desired state no es reported state

Status: Accepted

Decision: La intención solicitada y el estado físico confirmado son datos distintos.

Reason: Una orden puede no llegar o no ejecutarse.

Consequences: Se requiere reconciliación y confirmación física futura.

Revisable: No

## DEC-008 — Sent no es ACK y no habrá fake ACK

Status: Accepted

Decision: `sent` solo confirma aceptación/transmisión del canal actual; `acknowledged` requiere evidencia física.

Reason: Preservar trazabilidad real.

Consequences: Desktop/Edge no promocionan órdenes sin confirmación.

Revisable: No

## DEC-009 — PoolKit fuera de la arquitectura final

Status: Accepted

Decision: PoolKit/ESP es legacy y se retirará.

Reason: El hardware ya no existe y fragmenta la arquitectura.

Consequences: Su código actual solo sirve como referencia.

Revisable: No

## DEC-010 — Un Arduino consolida sensores y actuadores

Status: Accepted

Decision: El controlador Arduino objetivo recibe todos los sensores y maneja todos los actuadores.

Reason: Simplificar ownership físico y evitar múltiples caminos de bajo nivel.

Consequences: Jetson concentra Edge de alto nivel.

Revisable: Yes

## DEC-011 — Ultrasónico migra de Raspberry GPIO a Arduino

Status: Accepted

Decision: El nivel ultrasónico histórico no se conecta por defecto al GPIO de Jetson.

Reason: Evitar reproducir la fragmentación Raspberry/Arduino/ESP.

Consequences: Wiring y compatibilidad eléctrica deben auditarse antes de implementar.

Revisable: Yes

## DEC-012 — Dosificación manual permanece

Status: Accepted

Decision: “Suministrar ahora” sigue siendo una capacidad del producto.

Reason: Automation complementa, no elimina, el control manual autorizado.

Consequences: El servicio común conserva la vía manual y admite invocación desde Automation sin crear confirmaciones físicas ficticias.

Revisable: No

## DEC-013 — Automation no reemplaza manual dosing

Status: Accepted

Decision: Automation genera ocurrencias programadas mediante los mismos servicios de dominio, sin borrar la vía manual.

Reason: Coherencia y reutilización de validaciones.

Consequences: No llamar desde Automation a una API semánticamente solo manual.

Revisable: No

## DEC-014 — Nutrient applications exige confirmación real

Status: Accepted

Decision: El clic, request o estado `sent` no crea `nutrient_applications`.

Reason: La tabla representa dosis realmente aplicadas.

Consequences: Su escritura espera ACK/ejecución física robusta.

Revisable: No

## DEC-015 — Mobile consume API, no MariaDB

Status: Accepted

Decision: Mobile accede a dominio central mediante API y nunca directamente a MariaDB.

Reason: Seguridad, autorización y desacoplamiento.

Consequences: Los contratos API deben versionarse.

Revisable: No

## DEC-016 — API en servidor universidad

Status: Accepted

Decision: La API central se desplegará en la infraestructura universitaria.

Reason: Centralizar acceso del ecosistema.

Consequences: Requiere TLS, auth, operación y deployment; aún está PENDIENTE.

Revisable: Yes

## DEC-017 — Web/API/DB/MQTT en infraestructura universidad

Status: Accepted

Decision: El servidor planeado alojará Web, API, MariaDB central, broker MQTT y servicios asociados.

Reason: Plataforma central común.

Consequences: DB no pública, MQTT autenticado/TLS, backups y observabilidad.

Revisable: Yes

## DEC-018 — Desktop tendrá distribución Linux instalable

Status: Accepted

Decision: HydroBox Desktop se instalará y abrirá desde el menú como aplicación normal.

Reason: No exigir Python/venv manual al usuario final.

Consequences: Empaquetado, icono, launcher, configuración, logs y desinstalación quedan en una fase formal.

Revisable: Yes

## DEC-019 — Hardware no decide calendario

Status: Accepted

Decision: HardwareThread/Arduino ejecutan solicitudes; no deciden “lunes a las 10”.

Reason: Separación de responsabilidades y testabilidad.

Consequences: El scheduler legacy fue retirado del código activo tras Domain 7; `HardwareThread` solo acepta y ejecuta solicitudes.

Revisable: No

## DEC-020 — Automation Engine no escribe serial

Status: Accepted

Decision: Automation → Services → `actuator_commands` → Hardware/Edge → Arduino.

Reason: Seguridad, persistencia y trazabilidad.

Consequences: Toda ejecución crea una orden concreta auditable.

Revisable: No

## DEC-021 — Consolidar Desktop antes de paralelizar

Status: Accepted

Decision: Terminar Automation, retirar scheduler, hacer hardening, congelar baseline y crear issues antes de repartir grandes tracks.

Reason: Evitar que cada repo invente contratos incompatibles.

Consequences: API/Web/Mobile no son la prioridad inmediata.

Revisable: No

## DEC-022 — Edge + Arduino + Desktop es el siguiente núcleo

Status: Accepted

Decision: Después de Automation y consolidación, priorizar la integración física moderna.

Reason: Telemetría y comandos confiables son prerequisito del ecosistema.

Consequences: API/servidor/Web/Mobile se paralelizan cuando haya contratos suficientes.

Revisable: Yes

## DEC-023 — Smart Rules y ML son fases distintas

Status: Accepted

Decision: Reglas deterministas con umbral/hysteresis/debounce no se clasifican como ML.

Reason: Son verificables y pueden implementarse antes.

Consequences: Domain 7 v1 no incluye sensor rules; Smart Rules tiene fase propia.

Revisable: No

## DEC-024 — ML/IA casi al final

Status: Accepted

Decision: No iniciar ML serio antes de plataforma estable, operación real y dataset evaluado.

Reason: Telemetría abundante no garantiza calidad, procedencia ni cobertura.

Consequences: Primero freshness, históricos, observabilidad, API/ecosistema y calidad de datos. IA nunca escribe serial directamente.

Revisable: No

## DEC-025 — Modelo relacional de Automation v1

Status: Accepted

Decision: Usar `automation_rules`, `automation_schedules`, `automation_schedule_weekdays` y `automation_executions`, con snapshot de acción y deduplicación por regla/ocurrencia.

Reason: Separar definición, calendario y ejecución durable sin reescribir el historial cuando una regla cambia.

Consequences: Fresh install y upgrade v2→v3 deben crear el mismo modelo. Los invariantes completos están en `AUTOMATION_DESIGN.md`.

Revisable: Yes

## DEC-026 — API dentro del repo Web por defecto

Status: Accepted

Decision: Evolucionar el backend Laravel existente en vez de crear un cuarto repo, salvo justificación posterior.

Reason: Evitar fragmentación innecesaria.

Consequences: Antes debe auditarse y diseñarse la migración de sus contratos legacy.

Revisable: Yes

## DEC-027 — Source of truth central/distribuido

Status: Superseded

Decision: MariaDB del servidor es candidata a fuente central, con Edge offline y outbox/retry local.

Reason: Los clientes deben converger sin perder operación local.

Consequences: `DEC-032` reemplaza esta hipótesis general con autoridad explícita
por clase de dato, Edge offline y evidencia física Arduino.

Revisable: Yes

## DEC-028 — Estado de ejecución Automation no es ACK físico

Status: Accepted

Decision: `automation_executions.dispatched` significa que el adaptador aceptó una orden vinculada; la confirmación física permanece en `actuator_commands`.

Reason: Evitar fake ACK y mantener separados scheduler y hardware.

Consequences: Una ejecución puede estar dispatched mientras su command está `sent`, no `acknowledged`.

Revisable: No

## DEC-029 — Recurrencias locales con cursor UTC

Status: Accepted

Decision: Guardar hora local + timezone IANA para recurrencias y mantener `next_run_at`/ejecuciones en UTC.

Reason: Preservar la experiencia de alarma local sin depender del timezone del proceso o de MariaDB.

Consequences: El Service calcula DST de forma determinista y la DB opera en UTC.

Revisable: Yes

## DEC-030 — Misfire conservador y eliminación lógica

Status: Accepted

Decision: Fuera de la ventana de gracia una ocurrencia se registra `skipped`; reglas eliminadas se deshabilitan y conservan historial.

Reason: Evitar acciones tardías peligrosas, especialmente dosificación, y mantener auditoría.

Consequences: Grace default 30 s para nutrientes y 300 s para otras acciones; el schedule permite 1–3600 s.

Revisable: Yes

## DEC-031 — Ownership versionado de Edge y Firmware

Status: Accepted

Decision: Alojar el runtime Edge moderno, el firmware Arduino y sus contratos
físicos en componentes aislados dentro del repositorio coordinador
`Valenciaadev/HydroponicSystem`.

Reason: Mantener atómicos los cambios Edge↔Arduino, evitar mezclar hardware del
sitio con Web/API central y conservar tres repositorios principales.

Consequences: Desktop, Edge y Firmware compartirán historia Git, pero tendrán
manifests, dependencias, entrypoints, CI y releases separados. El import futuro
preservará provenance, no reutilizará secretos ni copiará el runtime legacy. La
comparación completa está en `EDGE_FIRMWARE_OWNERSHIP_OPTIONS.md`.

Revisable: Yes

## DEC-032 — Autoridad por clase de dato

Status: Accepted

Decision: Usar API/MariaDB central como autoridad de identidad, configuración y
dominio compartido; Edge como autoridad del journal/orden efectivo de ejecución
del sitio durante operación y offline; Arduino como origen de evidencia física.
MQTT y caches son transporte/proyecciones, nunca source of truth.

Reason: Ninguna base puede observar por sí sola el estado físico ni garantizar
operación offline sin crear autoridades contradictorias.

Consequences: La DB Desktop actual queda transicional; sincronización usa UUIDs,
versiones y proyecciones. El detalle está en `EDGE_SYSTEM_ARCHITECTURE_DESIGN.md`.

Revisable: Yes

## DEC-033 — Edge es único owner serial y árbitro de comandos del sitio

Status: Accepted

Decision: Solo Edge abre el serial Arduino y ordena entregas físicas. Clientes
usan API online; un Desktop local podrá usar un endpoint Edge autenticado cuando
el servidor esté offline, entrando siempre al mismo journal durable.

Reason: Evitar competencia por el puerto, bypass de autorización, doble
ejecución y diferencias entre comandos locales/remotos.

Consequences: Desktop retirará serial/GPIO/PoolKit en HD-010. Web/Mobile dejan
MQTT directo. El endpoint local, identidad offline y store se diseñan antes de
implementar.

Revisable: Yes

## DEC-034 — MQTT seguro, no-retained e idempotente para comandos

Status: Accepted

Decision: MQTT será transporte TLS con identidad/ACL por sitio. Solo
backend/Edge intercambian comandos; cada orden usa UUID, expiración y dedupe, y
nunca se publica retained.

Reason: QoS por sí solo no evita duplicados y un comando retenido puede activar
hardware al reconectar.

Consequences: Topics/envelopes legacy no se promueven. El contrato exacto se
versiona en HD-006 y requiere compatibilidad coordinada.

Revisable: Yes

## DEC-035 — Automation headless en el sitio para tolerancia offline

Status: Accepted

Decision: Mantener reglas publicadas/versionadas en API/DB central y ejecutar
una copia activa mediante un componente de dominio headless en Edge. Arduino y
el adaptador físico no deciden calendario.

Reason: La automatización segura debe continuar cuando Internet falla sin
depender de que la UI Desktop permanezca abierta.

Consequences: El engine Desktop actual permanece durante la transición. Migrar
requiere sync de reglas, dedupe de ocurrencias, equivalencia de tests y rollback
antes de retirar su ownership.

Revisable: Yes

## DEC-036 — Un proceso Edge core y cámara aislada

Status: Accepted

Decision: Ejecutar command, telemetry, Automation, sync y health como
componentes internos de un único proceso `hydrobox-edge-core`, owner exclusivo
del serial. Ejecutar cámara como proceso opcional independiente.

Reason: El serial full-duplex requiere un solo owner; cámara tiene dependencias
nativas y fallos que no deben comprometer control físico.

Consequences: La concurrencia core usa event loop/cola serial única. Los
componentes se aíslan por ports y tests, no mediante daemons que compitan por el
puerto.

Revisable: Yes

## DEC-037 — SQLite como store durable local inicial de Edge

Status: Accepted

Decision: Usar SQLite transaccional detrás de `EventStore` para inbox, journal,
outbox, reglas activas y cursors locales.

Reason: Proporciona durabilidad offline y recuperación tras crash sin operar un
servidor DB en Jetson.

Consequences: No sustituye MariaDB central ni replica todo Core v3. Schema,
migrations, WAL/backups y límites se implementan/probarán en HD-007.

Revisable: Yes

## DEC-038 — Runtime Edge Python reproducible y aislado

Status: Accepted

Decision: Basar Edge en CPython 3.10, paquete PEP 621, venv independiente y
locks con hashes por plataforma para DEV y Linux aarch64.

Reason: Aislar Edge de Desktop/legacy y hacer instalaciones repetibles sin
arrastrar dependencias nativas innecesarias.

Consequences: JetPack/Ubuntu real debe validarse antes de release. Cámara usa
runtime/manifiesto separado; core no depende de PyQt/OpenCV/RPi.GPIO.

Revisable: Yes

## DEC-039 — Framing físico v1 acotado y verificable

Status: Accepted

Decision: Usar frames ASCII canónicos terminados en LF, máximo 512 bytes, con
marker/version, fields ordenados y CRC16-CCITT-FALSE.

Reason: Permitir parsers deterministas y resynchronizables tanto en Edge como en
un MCU sin conservar strings ambiguos legacy.

Consequences: UTF-8 libre y JSON no forman parte del wire v1. Cambiar framing,
CRC o límites incompatiblemente requiere una nueva major.

Revisable: Yes

## DEC-040 — Handshake físico con sesión, boot y capabilities

Status: Accepted

Decision: No aceptar comandos hasta negociar versión, `edge_session`,
`boot_id`, heartbeat/watchdog y catálogo de sensores/actuadores.

Reason: Detectar reconnect/reboot y evitar ejecutar contra firmware, keys o
límites físicos incompatibles.

Consequences: Mismatch deja el hardware safe/degraded. Generación de `boot_id`
y valores físicos se validan después de elegir placa.

Revisable: Yes

## DEC-041 — ACK físico por etapas y evidencia explícita

Status: Accepted

Decision: Separar `ACK stage=accepted` de `ACK stage=completed`; completed debe
declarar `basis=output_applied|feedback_verified|safe_state_applied` y producir
estado reportado coherente.

Reason: Una escritura serial o un `digitalWrite` no prueban automáticamente que
una bomba movió fluido o que una carga actuó.

Consequences: Edge/clientes conservan la calidad de evidencia y no fabrican
reported state. Feedback físico puede añadirse sin cambiar el significado.

Revisable: Yes

## DEC-042 — Commands idempotentes y no replay tras reboot

Status: Accepted

Decision: Identificar cada orden por `command_uuid`, deadline
`expires_uptime_ms` y payload canónico; deduplicar dentro de capacidad/ventana
declaradas y no reejecutar automáticamente órdenes ambiguas cuando cambie
`boot_id`.

Reason: Retries, pérdida de ACK y reset no deben duplicar dosis o activaciones.

Consequences: Edge consulta resultados cached y reconcilia tras reboot. La
persistencia MCU de dedupe no es obligatoria hasta validar desgaste/recursos.

Revisable: Yes

## DEC-043 — Safety físico local independiente de Edge

Status: Accepted

Decision: Exigir safe boot, watchdog de heartbeat, límites `max_on_ms` y
`all_off` lógico preemptivo dentro del firmware.

Reason: Una caída de Edge/serial no debe dejar bombas o relés activos
indefinidamente.

Consequences: Polaridad active-low queda en HAL, no en protocolo. Valores por
actuador, simultaneidad, wiring y pruebas reales siguen bajo HARDWARE GATE.

Revisable: Yes

## DEC-044 — ACK terminal y STATE se proyectan por separado

Status: Accepted

Decision: `ACK stage=accepted` permanece como evidencia durable Edge y Core
conserva el comando en `sent`. Solo `ACK stage=completed` con basis físico se
proyecta como `actuator_commands.acknowledged`. `actuator_states.reported_state`
se actualiza exclusivamente desde un frame `STATE` válido, nunca infiriendo el
target del comando.

Reason: La aceptación del MCU, la terminación de la orden y el estado observado
son evidencias distintas. Fusionarlas fabrica confirmaciones y pierde estados
intermedios de `run_for`.

Consequences: Core v3 no requiere migration para HD-009; Edge conserva
`accepted/completed/error/expired` y `PhysicalEvidenceService` proyecta
terminales y STATE idempotentemente. El envelope API/MQTT que transporte esos
eventos sigue pendiente y deberá preservar este significado.

Revisable: No

## DEC-045 — Desktop opera mediante una frontera Edge fail-closed

Status: Accepted

Decision: Retirar del flujo activo Desktop todo acceso serial, PoolKit, GPIO y
`HydroBoxHardwareThread`. Commands y telemetría cruzan ports Edge inyectables:
DEV puede usar simulación explícita y Production permanece deshabilitado hasta
existir un transporte local/remoto autenticado.

Reason: Cumplir el ownership serial único de Edge sin fingir que un fake o una
escritura local constituyen ACK físico, reported state o transporte productivo.

Consequences: Automation, dosing manual y Views usan Services/Core; los UUID de
comando se conservan hasta Edge. Telemetría Edge se ingiere idempotentemente con
UTC, identidad de origen y distinción zero/missing. El archivo
`models/hardware_thread.py` queda LEGACY/inactivo. El bridge in-process solo es
evidencia de test y no fija HTTP/MQTT, identidad offline ni deployment.

Revisable: Yes

## DEC-046 — Superficie central API v1 aditiva

Status: Accepted

Decision: Versionar la API central dentro del repo Web bajo `/api/v1`, usando
keys lógicas, UUIDs, timestamps RFC 3339 UTC `Z`, envelopes de éxito y Problem
Details. Mantener `/api/*` legacy en paralelo durante la migración.

Reason: Mobile, Web y Edge necesitan un contrato común sin romper consumidores
legacy ni publicar IDs internos.

Consequences: El OpenAPI de Web `a740fc5` y su cierre `c8d7c5b` fijaron el
diseño. Implementaciones posteriores materializan la superficie por unidades;
auth humana existe localmente desde `9ab7ee3`. Esto no autoriza retirar legacy
ni desplegar.

Revisable: Yes

## DEC-047 — Identidades humanas y Edge separadas

Status: Accepted

Decision: Usar access token humano opaco de 15 minutos con refresh rotatorio de
30 días, detección de reuse y revocación de familia. Edge usa un principal de
servicio separado ligado a `site_key`/`device_key` con scopes mínimos.

Reason: Edge no debe suplantar usuarios y Mobile no debe persistir passwords.

Consequences: El bootstrap/rotación concreta de Edge se diseña en seguridad del
servidor; no se introducen secretos provisionales. Logout, cambio de password y
suspensión revocan las familias humanas correspondientes. Web `9ab7ee3`
implementa esta frontera humana localmente; migration y deployment reales
siguen separados.

Revisable: Yes

## DEC-048 — Autorización v1 conservadora por rol y scope

Status: Accepted

Decision: Operator tendría lectura y ACK de alertas; Administrator además
mutaciones físicas, dosing, ciclos y Automation; Edge solo telemetry/sync de su
sitio.

Reason: Es la intersección fail-closed de permisos legacy contradictorios.

Consequences: Restringe control físico a Administrator hasta que producto
apruebe otra matriz. Cambiarla es una decisión funcional, no un detalle técnico.

Revisable: Yes

## DEC-049 — Idempotencia y concurrencia explícitas en API v1

Status: Accepted

Decision: Exigir `Idempotency-Key` para creaciones, comparar hash canónico y
respuesta, usar cursor opaco y proteger recursos versionados con `If-Match`.
Conservar idempotencia/receipts al menos 90 días y soportar inicialmente una
ventana offline de 30 días.

Reason: Retries/offline no deben duplicar comandos, dosis ni eventos, y la
configuración no admite last-write-wins silencioso.

Consequences: Una intención más antigua requiere reconciliación explícita y no
se reejecuta automáticamente. HD-012 debe preservar estos mínimos.

Revisable: Yes

## DEC-050 — Envelope sync mínimo y payloads especializados

Status: Accepted

Decision: Mantener en OpenAPI la frontera batch/receipt/cursor y versionar los
schemas particulares de cada `event_type` durante HD-012, referenciándolos desde
el contrato API.

Reason: WB-002 fija transporte HTTP y semántica común; HD-012 posee conflictos,
retry, receipts y contenido durable por evento.

Consequences: `SyncEvent.payload` permanece genérico en WB-002; HD-012 define el
catálogo versionado y OpenAPI lo referencia. Esto no implementa todavía un
consumidor productivo.

Revisable: Yes

## DEC-051 — Estados vacíos y complejidad interna no interrumpen la UX

Status: Accepted

Decision: Ausencia normal de mediciones, historial o automatizaciones se muestra
como estado vacío dentro de la pantalla, no como alerta modal. El formulario de
Automation expone solo nombre, acción, objetivo y calendario; timezone,
misfire/retry y estado inicial se gestionan internamente.

Reason: Un usuario no debe recibir un error por una instalación nueva ni
necesitar conocer detalles del motor para crear una regla segura.

Consequences: Las automatizaciones nuevas quedan pausadas hasta activación
explícita; edición conserva estado y parámetros internos. Los fallos accionables
siguen visibles mediante feedback inline o diálogos coherentes con el tema.

Revisable: Yes

## DEC-052 — Core se liga a un único sitio hasta diseñar multi-tenancy

Status: Accepted

Decision: Mientras el Core actual no tenga una dimensión de sitio, cada conexión API
`hydrobox_core` debe ligarse explícitamente a un solo `site_key` y fallar cerrada
si falta esa configuración o la ruta solicita otro sitio.

Reason: Autorizar el path por membresía no basta para aislar datos cuando las
tablas Core carecen de `site_id`/`site_key`; devolver todos los datos sería una
fuga cross-site.

Consequences: WB-003 exige `HYDROBOX_CORE_SITE_KEY`; ausencia devuelve 503 y
otro sitio 404. Una API multi-sitio real requerirá un diseño posterior de
particionado/conexiones o evolución de esquema y su correspondiente HARD GATE
si cambia contratos o autoridad.

Revisable: Yes

## DEC-053 — Persistir intención de dosing antes de aplicar calibración Edge

Status: Accepted

Decision: Modelar la solicitud manual en ml como una intención durable separada;
Edge aplica la calibración física del sitio y la correlaciona posteriormente con
el `actuator_command` ejecutable. La intención usa identidad y lifecycle propios;
no es un alias de `actuator_commands` ni una aplicación física confirmada.

Reason: El OpenAPI expresa `amount_ml`, pero Core v3 solo persiste
`run_for(duration_ms)` y `DEC-006` asigna calibración a Edge/Hardware. Convertir
en Web con constantes temporales Desktop sería inseguro.

Consequences: Core evoluciona a v4 y el OpenAPI devuelve una entidad específica
de dosing. Web no convierte ml a tiempo ni crea `nutrient_applications`; Edge
realiza calibración, crea/correlaciona el comando físico y solo registra la
aplicación tras evidencia real. HD-012 deberá transportar este lifecycle sin
inventar ACK, duración ni estado reportado.

Revisable: Yes

## DEC-054 — Aislar servicios de datos y autenticar el ingreso institucional

Status: Accepted

Decision: En la infraestructura universidad, los clientes usan HTTPS 443 y los
Edge remotos MQTTS 8883 con identidad y ACL por dispositivo. MariaDB, HTTP
interno, métricas y listeners MQTT internos permanecen en redes privadas; DB,
aplicación, migrations y backups usan identidades separadas de mínimo privilegio.

Reason: La API es la frontera de autorización y un servicio de datos expuesto o
una identidad compartida ampliaría innecesariamente el impacto de una intrusión.

Consequences: No se publica 3306 ni se admite MQTT anónimo. Secretos, TLS,
firewall y rotación deben configurarse fuera de Git; el deployment requiere
validar estos controles y ejecutar backup/restore antes de producción.

Revisable: No

## DEC-055 — Runtime productivo del servidor universidad

Status: Proposed

Decision: Seleccionar Docker Compose, Podman u otro runtime reproducible solo
después de conocer las restricciones y soporte operativo de Universidad.

Reason: Los repositorios no confirman sistema operativo, arquitectura, recursos,
políticas institucionales ni runtime autorizado.

Consequences: WB-005 define topología, invariantes y runbook parametrizado, pero
no debe inventar manifests productivos ni asumir comandos de operación.

Revisable: Yes

## DEC-056 — Migrar presentación Web por ports y rollback explícito

Status: Accepted

Decision: Cada vertical Web migrada depende de un port interno con adapter Core;
no llama a su propia API por HTTP. `HYDROBOX_WEB_DOMAIN_SOURCE=core` es el valor
por defecto y `legacy` existe temporalmente como rollback manual. Un error Core
no activa fallback automático.

Reason: Separar presentación de persistencia permite migrar por slices sin usar
IDs legacy, y evita mezclar silenciosamente dos fuentes con freshness o
autoridad distintas.

Consequences: Los adapters mantienen temporalmente el shape de cada vista, pero
usan keys/UUID/UTC hacia Core. Las rutas Mobile legacy continúan side-by-side
hasta migrar consumidores y probar cero uso; configuración inválida falla
cerrada.

Revisable: Yes

## DEC-057 — El cambio Web de cultivo transiciona el ciclo Core

Status: Accepted

Decision: Gestión de hortalizas identifica cultivos mediante `crop_key`. Solo
una key habilitada puede seleccionarse y la mutación requiere administrador. Si
la key ya corresponde al ciclo activo, la operación es idempotente; si cambia,
una transacción cierra el ciclo anterior e inicia el nuevo con un mismo timestamp
UTC y la duración predeterminada del catálogo.

Reason: El estado de cultivo en Core está representado por el único ciclo activo,
no por el flag legacy `seleccion_hortalizas.seleccion`. Esta semántica ya es la
frontera usada por Desktop y preserva DEC-004 y DEC-005.

Consequences: Landing, polling y formularios Web usan keys/UUID canónicos. No se
modifica todavía el contrato Mobile legacy; el adapter legacy sigue disponible
solo como rollback explícito durante WB-006.

Revisable: Yes

## DEC-058 — SCADA Core no reutiliza control MQTT legacy

Status: Accepted

Decision: La fuente SCADA Core presenta `desired_state`, `reported_state` y
disponibilidad sin fusionarlos. Hasta que las mutaciones Web usen commands y
dosing v1, sus controles quedan deshabilitados y los endpoints directos legacy
fallan con 409 antes de acceder a DB legacy o publicar MQTT. El control anterior
solo permanece bajo rollback explícito `HYDROBOX_WEB_DOMAIN_SOURCE=legacy`.

Reason: Un publish MQTT o una escritura optimista no son ACK ni estado físico
reportado. Mezclar lectura Core con mutación legacy produciría dos autoridades y
podría presentar éxito inexistente.

Consequences: El modo Core permaneció temporalmente de solo lectura hasta cerrar
el adapter de intents en `DEC-059`. WB-007 y Edge siguen siendo responsables del
transporte y la evidencia física.

Revisable: Yes

## DEC-059 — Las mutaciones SCADA Web crean intents Core pendientes

Status: Accepted

Decision: Bajo `HYDROBOX_WEB_DOMAIN_SOURCE=core`, cada toggle SCADA usa un
`command_uuid` y `actuator_key` para persistir `set_state`; cada dosis usa
`request_uuid`, `nutrient_key` y mililitros para persistir una intención durable.
La aceptación HTTP 202 conserva lifecycle `pending`. Web no publica MQTT, no
calibra ml, no crea la aplicación física y no presenta aceptación como envío o
ACK. El control numérico/MQTT anterior queda aislado en el adapter `legacy`.

Reason: La UI Web debe usar el mismo dominio e idempotencia que API v1 sin HTTP
loopback ni una segunda autoridad de estado. `DEC-002`, `DEC-003` y `DEC-053`
prohíben inferir evidencia física a partir de una escritura o publicación.

Consequences: `desired_state` puede cambiar al registrar el command, pero los
indicadores físicos continúan basados en `reported_state`. Edge/WB-007/HD-012
siguen siendo responsables de transporte, calibración, correlación y evidencia.
El endpoint stop MQTT no cancela una intención Core; retirar el adapter legacy
requiere migrar Mobile y probar cero consumidores.

Revisable: Yes

## DEC-060 — MQTT v1 entrega intents y HD-012 sincroniza evidencia durable

Status: Accepted

Decision: Usar MQTT 3.1.1/TLS como fast path aditivo backend→Edge para commands
y dosing requests, con topics por `site_key`/`device_key`, QoS 1 no-retained,
expiry, outbox transaccional y dedupe. Los receipts, telemetría, reported state,
health y catch-up durables Edge→servidor usarían la frontera HTTPS de HD-012.

Reason: El cliente PHP actual emite PUBACK de mensajes entrantes antes de que el
callback persista el hecho. Separar el transporte de intents del sync durable
evita presentar el broker como source of truth o perder evidencia en esa ventana.

Consequences: Esta decisión fija por primera vez topics/payloads MQTT
v1 y requiere implementación coordinada Web↔Edge con golden fixtures. PUBACK
solo permite `sent`/transport accepted; nunca ACK físico. Legacy continúa
aislado hasta migrar Mobile y demostrar cero consumidores. Broker, PKI,
credenciales y deployment permanecen gated.

Revisable: Yes

## DEC-061 — Sync HTTPS v1 usa events especializados y receipts terminales

Status: Accepted

Decision: Especializar la frontera WB-002 con nueve event types versionados y
payloads cerrados. Cada respuesta contiene `accepted`, `duplicate` o `rejected`
por evento; los fallos transitorios usan HTTP/timeout y no inventan un cuarto
receipt `deferred`.

Reason: Mantiene compatibilidad con el OpenAPI aceptado, permite aceptación
parcial explícita y evita confundir indisponibilidad con rechazo durable.

Consequences: El Core necesita un event/receipt log antes de proyectar dominio.
Mismo UUID con otro payload es conflicto permanente; un 2xx global no libera por
sí solo la outbox Edge.

Revisable: Yes

## DEC-062 — MQTT y catch-up HTTPS convergen en un único journal Edge

Status: Accepted

Decision: MQTT sigue siendo fast path; el feed HTTPS recupera commands/dosing
faltantes usando cursor opaco. Ambos pasan por la misma validación, inbox y
deduplicación. Edge avanza el cursor solo después de persistir toda la página y
reporta recepción durable mediante eventos sync separados del ACK físico.

Reason: Dos journals o avanzar cursor al leer permitirían pérdida, doble
ejecución o autoridades contradictorias durante reconexión.

Consequences: Leer/PUBACK no es ACK. Repetir una página es seguro y nunca
reactiva automáticamente órdenes ambiguas de una sesión física anterior.

Revisable: Yes

## DEC-063 — Retry sync no descarta evidencia y retiene receipts 90 días

Status: Accepted

Decision: Usar backoff exponencial con jitter (1 s inicial, 5 min máximo),
honrar `Retry-After` acotado, conservar pendientes sin máximo destructivo de
intentos y retener events/receipts locales y centrales al menos 90 días. La
ventana offline automática inicial es 30 días.

Reason: Un loop fijo degrada Edge/servidor y un máximo que borra filas pierde
evidencia. La retención debe cubrir retries, auditoría e idempotencia aceptada.

Consequences: Rechazos permanentes quedan observables y requieren
reconciliación; pruning será explícito y nunca elimina pendientes o evidencia
de dominio no resuelta.

Revisable: Yes

## DEC-064 — Core v5 separa batch, evento aceptado y receipt terminal

Status: Accepted

Decision: Persistir la ingestión Sync v1 en `sync_ingest_batches`,
`sync_ingest_events` y `sync_event_receipts`. El batch conserva identidad y hash
de idempotencia; el event log solo contiene eventos aceptados; el receipt
original durable contiene `accepted|rejected`. `duplicate` se deriva al repetir
el mismo UUID/identidad/hash y no se guarda como otro estado.

Reason: Separar intento, hecho aceptado y respuesta terminal permite detectar
conflictos sin reproyectar, conservar rechazos permanentes y mantener
`sync_outbox` como store independiente de intents backend→Edge.

Consequences: La secuencia es única por sitio/dispositivo; un receipt accepted
queda ligado al mismo batch, sitio, dispositivo, UUID y hash del evento; los
receipts no se actualizan. Retención/pruning e ingestión/proyección pertenecen a
los siguientes slices. Schema v5 no crea multi-tenancy de dominio.

Revisable: Yes

## DEC-065 — Conservar el UUID físico de dosing sin fabricar un command central

Status: Accepted

Decision: `dosing_requests` conserva el `command_uuid` ejecutable que Edge crea
después de aplicar calibración física. La correlación puede completarse sin una
fila `actuator_commands` central cuando Web no conoce duración u otros parámetros
físicos. Si esa fila central existe, una FK compuesta exige que ID, UUID y
actuador coincidan.

Reason: La intención Web está expresada en mililitros y Edge es propietario de
la calibración. Fabricar retrospectivamente un command incompleto violaría esa
frontera y debilitaría la trazabilidad de `nutrient.applied`.

Consequences: El evento confirmado puede enlazar request, comando físico y
`nutrient_application` real. `command_uuid` no implica ACK por sí mismo y Web no
infiere duración, éxito ni evidencia. La proyección debe seguir siendo
idempotente y rechazar correlaciones incompatibles.

Revisable: Yes

## DEC-066 — Ligar el feed Core al único dispositivo Edge configurado

Status: Accepted

Decision: Mientras Core v5 no tenga una dimensión de routing multi-device, el
feed catch-up requiere `HYDROBOX_CORE_DEVICE_KEY` y solo atiende al principal
Edge activo del mismo sitio y dispositivo. El cursor queda firmado y scoped por
endpoint, sitio y dispositivo. Configuración ausente o inválida falla 503; otro
dispositivo no obtiene el feed.

Reason: Las tablas actuales de commands/dosing son globales al Core ligado a un
sitio. Permitir que cualquier principal Edge del sitio las leyera duplicaría
autoridad y podría dirigir una intención física al dispositivo equivocado.

Consequences: El deployment actual soporta un Edge autoritativo por conexión
Core. Multi-device real requiere modelar routing explícito y revisar este binding;
la lectura sigue sin marcar `sent`, accepted o ACK.

Revisable: Yes

## DEC-067 — Distribuir Desktop mediante paquetes Debian nativos por arquitectura

Status: Accepted

Decision: HD-020 usa `.deb` como formato primario. Ubuntu Desktop `amd64`
incluye dependencias Python privadas bajo `/usr/lib/hydrobox-desktop`; Jetson se
construye nativamente en `arm64` y consume PyQt/OpenCV/NumPy provistos por
Ubuntu/JetPack. El launcher fija el directorio de assets, usa configuración y
logs XDG por usuario y no requiere activar un venv. AppImage queda pospuesto.

Reason: HydroBox necesita instalación, menú, upgrade y desinstalación normales;
`.deb` integra esas operaciones con Ubuntu y permite separar dependencias
Desktop de las librerías optimizadas/gestionadas por JetPack. Mantener también
AppImage antes de validar ARM64 duplicaría una matriz todavía no demostrada.

Consequences: CI construye y prueba cada arquitectura en runners Linux nativos;
ARM64 no equivale a validación física Jetson/JetPack. El paquete nunca contiene
`.env`, secretos, Edge ni firmware. La
configuración del usuario sobrevive upgrade/remove; firma, repositorio APT,
deployment y validación física Jetson continúan gated.

Revisable: Yes

## DEC-068 — Fase 23 integra el spine estable y no depende del hardening Mobile final

Status: Accepted

Decision: HD-027 depende de HD-012, WB-006 y MB-006. Integra los contratos ya
publicados API v1, Sync v1, MQTT v1 y serial v1, incorporando el corte disponible
de MB-007. MB-009 y las capacidades de fases 24–30 consumen y amplían ese spine;
no son prerrequisitos para iniciarlo ni se marcan implementadas por esta decisión.

Reason: La dependencia anterior HD-027 → MB-009 creaba un ciclo porque MB-009
depende de MB-007/MB-008, que requieren HD-014/HD-016/HD-018 posteriores y, en
parte, el propio HD-027. La secuencia del roadmap exige primero una integración
reproducible de capacidades existentes y luego UX operacional, alertas,
seguridad, cámara y hardening.

Consequences: Fase 23 puede validar auth, dominio, Automation disponible,
commands/dosing, offline/cache, MQTT/Sync y protocolo simulado sin inventar
health, alertas, cámara o ACK. El cierre integral de producto continúa en
HD-014–HD-018, MB-007–MB-009 y HD-022. Deployment y hardware siguen gated.

Revisable: Yes

## DEC-069 — La UX operacional presenta evidencia y freshness por separado

Status: Accepted

Decision: Desktop deriva su presentación operacional únicamente de fuentes
explícitas: disponibilidad del gateway, timestamps de telemetría/estado,
lifecycle durable del command y estado físico reportado. `unknown`, `online`,
`offline` y `stale` no se fusionan; `reported` permanece separado del estado
del command. La política inicial de freshness visual es 5 minutos y puede
inyectarse para pruebas/evolución.

Reason: Disponibilidad de un adapter, `desired_state`, escritura/publish o
`sent` no acreditan Arduino online, ACK ni ejecución. A la vez, evidencia
antigua no demuestra offline: debe verse como stale. Esta separación permite
operar sin falsos positivos mientras health productivo y HIL siguen pendientes.

Consequences: Core `pending|sent|acknowledged|failed|expired` se presenta como
`requested|sent|completed|failed|expired`. `accepted` solo aparece con evidencia
explícita y no se inventa cuando Core conserva `sent`. El gateway simulado se
identifica como simulación y no confirma hardware. Operator conserva lectura,
pero `DEC-048` bloquea mutaciones físicas; las vistas dependen de un modelo de
presentación y nunca de serial/MQTT directos.

Revisable: Yes

## DEC-070 — Correlacionar observabilidad con identidades de dominio

Status: Accepted

Decision: Usar como correlación primaria la identidad durable que ya pertenece
al flujo: `command_uuid`, `execution_uuid`, `event_uuid` o la identidad física
`boot_id` + `batch_seq` + `index`. `request_id` queda limitado al hop HTTP. Logs
y métricas son diagnóstico; Core, journal/inbox/outbox y receipts continúan
siendo la evidencia autoritativa. Los logs estructurados admiten solo metadata
acotada y redactada, nunca payloads completos ni secretos.

Reason: Crear IDs paralelos rompería la traza entre contratos ya publicados y
permitiría confundir observación con ACK. Reutilizar identidades canónicas hace
posible reconstruir recorridos sin migrations ni cambios incompatibles.

Consequences: MQTT y serial deben conservar la relación con `command_uuid`;
telemetría usa orden físico antes de obtener su UUID Sync. Métricas no usan IDs
como labels de alta cardinalidad. Web/Mobile amplían su instrumentación en
WB-009/MB-009 sin cambiar estas semánticas.

Revisable: Yes

## DEC-071 — Alertas centrales durables y ACK humano separado

Status: Accepted

Decision: Core será la fuente durable de incidentes de alerta compartidos. Un
productor determinista abre, deduplica y resuelve condiciones a partir de
evidencia real; Web/API las expone y Desktop/Web/Mobile solo presentan o
registran ACK humano autorizado. El ACK humano no resuelve la condición ni
equivale a ACK físico. HD-016 entrega inicialmente notificación in-app/pull;
canales push/email reales permanecen pendientes de adapters explícitos.

Reason: Derivar alertas independientemente en cada cliente produciría estados,
cooldowns y ACK contradictorios. Confundir acuse humano, entrega de transporte o
ausencia inicial con estado físico generaría alarmas falsas y evidencia
operacional inválida.

Consequences: Core v6 conserva incidentes, eventos, ACK y resultados de entrega;
solo una condición activa existe por dedupe key y una recurrencia resuelta crea
otro UUID. Cero permanece distinto de missing; unknown no es offline; los
clientes no inventan alertas. Cada entorno configura un único scheduler
productor, con persistencia idempotente como defensa ante carreras. La identidad
del actor del ACK es tipada: `core_user` conserva FK a `Core.users`, mientras
`api_user` conserva el `api_uuid` de Laravel sin copiar IDs numéricos entre
namespaces. Esto no sustituye el identity mapping futuro.

Revisable: Yes

## DEC-072 — Baseline productivo de seguridad fail-closed

Status: Accepted

Decision: Cada runtime productivo debe rechazar antes de servir o ejecutar si
su configuración viola el baseline de su frontera: HTTPS/cookies seguras y
debug desactivado en Web, identidad/scopes y límites por clase de operación en
API, mTLS/ACL/topics exactos en MQTT, secretos no legibles por terceros y
estado local protegido en Edge, cleartext bloqueado en Mobile, y ningún adapter
fake o acceso físico directo en Desktop. Logs, diagnósticos y CI nunca imprimen
secretos. Un transporte exitoso no se convierte en ACK físico.

Reason: Una advertencia de configuración permite publicar accidentalmente el
modo DEV o una credencial expuesta. El sistema controla acciones físicas y debe
fallar antes de aceptar tráfico cuando no puede demostrar sus invariantes.

Consequences: HD-017 incorpora verificadores de configuración, pruebas
negativas, rate limits, permisos de archivos, headers, audits de dependencias y
runbooks. Las credenciales reales y la comprobación de infraestructura se
realizan solo durante deployment autorizado; tests usan material efímero.

Revisable: Yes

## DEC-073 — Superficies API legacy default-off con rollback explícito

Status: Accepted

Decision: Las rutas Web legacy `/api/*` y la API separada `chatify/api/*` no se
registran por defecto. Se conserva su código y un opt-in explícito, temporal y
auditable mediante `HYDROBOX_LEGACY_API_ENABLED=true` y
`HYDROBOX_CHATIFY_API_ENABLED=true` para rollback. API v1 y Chatify Web
autenticado en `/chatify` permanecen activos. La retirada definitiva exige
evidencia WB-006 de cero uso externo.

Reason: La auditoría HD-017 confirmó lecturas y mutaciones legacy sin la
autorización versionada. Sin embargo, deshabilitarlas silenciosamente podría
romper un consumidor externo todavía no inventariado.

Consequences: `SEC-001`/`SEC-002` quedan mitigados cuando el despliegue conserva
ambos flags en `false`. Activarlos reabre temporalmente superficies sin bearer
v1 y exige motivo, ventana y retorno a `false`. No se eliminan controllers,
models, tablas ni procedures, ni se promueven esos endpoints a contrato v1.

Revisable: Yes

## DEC-074 — Transporte de cámara mediante sesión efímera y relay WebRTC

Status: Accepted

Decision: Mantener `hydrobox-edge-camera` como proceso aislado y hacer que
Desktop, Web y Mobile soliciten una sesión efímera autorizada por API. Usar
WebRTC cifrado con publicación WHIP y reproducción WHEP mediante relay/SFU/TURN
operado en infraestructura universidad, para que Edge establezca conectividad
saliente y ningún cliente acceda a una IP fija o puerto público de la Jetson.
No grabar ni retener media por defecto. La política inicial permite
`camera:read` a Admin/Operator y lo deniega a Viewer.

Reason: El legacy MJPEG público no autentica, escala mal y no funciona de forma
segura desde Web HTTPS/Mobile fuera de la LAN. WebRTC ofrece baja latencia,
cifrado y manejo de redes móviles/NAT. La decisión fue aceptada explícitamente
antes de iniciar la implementación; no autoriza deployment ni hardware real.

Consequences: Se requiere un contrato API de sesión, scope `camera:read`,
credenciales efímeras, señalización, relay/TURN, límites de recursos y clients
con lifecycle. HLS o MJPEG no son fallback automático ni contrato v1. El
contrato y los componentes simulados pueden probarse sin media real; hardware,
red, PKI, secretos y deployment reales no quedan autorizados.

Revisable: Yes

## DEC-075 — Smart Rules v1 son umbrales reversibles sin dosificación

Status: Accepted

Decision: Modelar Smart Rules v1 como una condición única `above|below` sobre
telemetría canónica, con hysteresis, debounce, freshness, cooldown y prioridad,
que solicita exclusivamente `set_state` reversible. Rechazar bombas
dosificadoras, `run_for`, dosing, scripts, composición AND/OR y ML.

Reason: Entrega reglas verificables y seguras sobre contratos existentes sin
automatizar ml antes de calibración/HIL ni crear un segundo lenguaje arbitrario.

Consequences: Core conserva definiciones versionadas; Edge ejecuta la copia
activa headless y genera commands mediante Domain/CommandCoordinator. Ampliar
acciones o expresividad requiere decisión y tests nuevos.

Revisable: Yes

## DEC-076 — Precedencia conservadora sin romper MQTT v1

Status: Accepted

Decision: Safety físico preempta todo. Un command externo vigente suprime
Smart Rules del mismo actuador mediante un hold durable y acotado. Alertas son
evidence-only. Entre reglas gana mayor prioridad; en empate gana OFF y después
el UUID menor. Mientras MQTT command-request v1 no transporte procedencia,
manual y calendario se tratan como una sola clase `external`.

Reason: Edge no puede distinguir manual/calendario con evidencia actual. Añadir
un campo silencioso rompería el contrato estricto; last-write-wins podría
reactivar actuadores contra intención del usuario.

Consequences: El hold es configurable y auditable. Diferenciar procedencias o
permitir acciones de alerta exige un contrato versionado aditivo posterior; no
se fabrica esa distinción dentro de v1.

Revisable: Yes

## DEC-077 — UX Desktop comprensible y accesibilidad local

Status: Accepted

Decision: El reporte visual del usuario dirige este corte: Avisos abre un panel
de notificaciones con una acción de revisión humana; UI presenta términos en
español y separa envío/confirmación/recuperación. Configuración conserva
preferencias locales de tamaño de texto y contraste, y muestra la cuenta propia
en lectura; Gestión de usuarios excluye la identidad actual.

Reason: La revisión real confirmó exceso de scroll y estados técnicos difíciles
de interpretar; configuración visual no debe cambiar dominio ni contratos.

Consequences: QSettings solo guarda preferencias de presentación. No se
introducen nuevos roles/permisos ni edición de credenciales. ACK humano no
resuelve una alerta; enviado no confirma ejecución. Inicio fue reorganizado y
esta implementación necesita aceptación visual general antes de cerrar HD-021.
Edición de perfil/paletas arbitrarias quedan pendientes, no aceptadas como
implementación completa por este corte.

Revisable: Yes

## DEC-078 — Preferencias locales y edición de la cuenta propia

Status: Accepted

Decision: El usuario autorizó completar Apariencia y Mi cuenta: paletas
predefinidas HydroBox/Océano/Grafito, tamaño/contraste locales y edición de
nombre, correo y teléfono del usuario Core autenticado en Desktop.

Reason: Completar la recomendación del reporte visual sin convertir Gestión
de usuarios en editor de la identidad propia ni exponer secretos.

Consequences: ProfileService obtiene el ID de la sesión, no de campos editables.
Repository bloquea la fila, comprueba cuenta activa y guarda nombre/correo y
teléfono atómicamente. Conserva apellidos, rol, estado y contraseña; cambiar
correo limpia email_verified_at y no fabrica verificación. No modifica la
identidad API Web ni credenciales; esa frontera permanece separada. Paletas
usan QSettings y mantienen tonos de warning/danger/success. No se admiten
paletas arbitrarias. Actualiza el alcance read-only de DEC-077.

Revisable: Yes

## DEC-079 — Aceptación visual centrada en los perfiles de uso

Status: Accepted

Decision: Para el cierre de HD-021 el usuario excluyó expresamente 1366×768
(no se usará) y 4K (sin monitor). El alcance operativo queda en 1080p 100/125 %
y 2K 125/150 %. Confirmó que Linux se ve prácticamente igual y sin problemas;
su aceptación reportada se conserva sin inventar capturas ni backend.

Reason: No exigir equipamiento inexistente ni un perfil ajeno al producto.

Consequences: 1366/4K siguen como regresión automatizada, no aceptación física
ni perfiles soportados por esta entrega. La revisión Windows/Linux proviene
del usuario; renders y runners arm64 no equivalen a prueba en Jetson. Este
cierre visual no cierra wiring, HIL, JetPack, streaming ni deployment físicos,
que permanecen en sus gates/fases. Registrar estas excepciones en #26.

Revisable: Yes

## DEC-080 — Sesión humana API separada para la cámara Desktop

Status: Superseded (destino reemplazado por DEC-086; wiring histórico aún activo)

Decision: El usuario aceptó explícitamente mantener el login Core local y
añadir una sesión humana API acotada a cámara, con tokens exclusivamente en
memoria y lifecycle del contrato v1 existente. No se migra todo el login a API.

Reason: La cámara exige Sanctum, identidad UUID, estado activo, rol, scope y
membresía de sitio. Un usuario Core autenticado no acredita esa autorización.

Consequences: Inicio API adicional explícito, identidad/sitio visibles y
separados del perfil Core; no equivalencia por ID numérico ni correo. Ninguna
contraseña/token se escribe en QSettings/.env/DB/log. Refresh es rotatorio y
no se reintenta automáticamente tras timeout/reuse. Cierre, expiración y logout
desprenden secretos locales y hacen cleanup remoto best-effort, sin fingir
revocación si la API no responde. El primer módulo probado no está conectado
a la UI: receptor, diálogo y timer siguen pendientes. No autoriza migración
Qt5→Qt6, captura, servidor, certificados, secretos reales ni deployment.

Revisable: Yes

Actualización2026-10-19: el usuario eligió explícitamente B, login API único y
flujo integrado con Web/Mobile, no A. DEC-086 registra aceptación y transición.
El wiring histórico de cámara/Core todavía existe mientras se migran las rutas;
no extender el doble login a control ni mapear Core↔API por ID/correo.

## DEC-081 — Retirada de la cadena vulnerable del build Web

Status: Accepted

Decision: El usuario aceptó migrar únicamente Tailwind 3 a Tailwind 4 + plugin Vite,
preservando diseño/funciones, Figtree, tema manual y forms. Navegadores Web
mínimos aceptados: Chrome/Chromium 111+, Firefox 128+, Safari 16.4+.
Aceptación explícita junto con el push de los checkpoints documentales previos.

Reason: SEC-WEB-01 bloquea npm audit; los parches compatibles ya publicados
no retiran braces/selector-parser. Un probe lock-only aislado con Tailwind
4.3.3 y forms 0.5.11 resuelve sin avisos ni esa cadena, sin modificar Web.

Consequences: Migración con diff local, assets/manifest coherentes, tests y revisión visual light/dark,
roles y tamaños; npm audit conserva su umbral. No API, DB, auth, contratos,
captura, hardware, deployment ni frameworks Desktop/Mobile. Un audit candidato
verde no demuestra UI correcta. Diseño:
Web/docs/FRONTEND_TAILWIND4_MIGRATION_DESIGN.md. Implementación local usa la
paleta/fallbacks anteriores y un adaptador build que preserva especificidad/orden
CSS v3 frente a styles legacy sin capas; no se cambian permisos ni seguridad.
Su nuevo push y CI propietarios requieren autorización/evidencia separadas.

Revisable: Yes

## DEC-082 — Admisión y cierre del control Desktop asíncrono

Status: Accepted

Decision: El usuario aceptó explícitamente la política junto con el push de
1520256/e17843a, tras presentar descarte de no iniciados, espera de iniciados y
posible demora de cierre por I/O. Implementar un owner local afín de control,
con barrera logout/exit. Al invalidar sesión, descartar solicitudes manuales
pendientes que aún no hayan empezado; terminar lo ya iniciado sin abort/retry,
después seis OFF sistémicos. Mantener Qt vivo con espera visible durante salida
normal hasta OFF/close. Logout no pausa reglas: Automation puede continuar tras
la barrera. No cambiar responsabilidad Desktop/Edge/API ni transporte.

Reason: Mover solo submit a un pool no define afinidad/orden/cierre; gateway se
comparte con manual/dosis/ticks/SAFE_OFF y admite un loop asyncio. Encolar no
es aceptación Edge. Drenar también pendientes no iniciados y descartarlos son
comportamientos funcionales distintos: requieren elección explícita.

Consequences: Implementar por etapas; primer ejecutor aislado, después bridge y
wiring completo, sin mezclar gateway entre Qt/owner ni cambiar transporte.
No timeout/SLA de cierre prometido ante I/O bloqueado, ni confirmación física.
SQL ya protege restore por estado/timestamp: no atribuirle una carrera actual
sin prueba. Tres nuevas pruebas DB caracterizan esa política; sonda secuencial
de12 escenarios solo explora admisión/barrera, no implementa executor. Plan y
límites: DESKTOP_CONTROL_EXECUTION_DESIGN.md. La aceptación funcional no equivale
a evidencia de implementación/CI, autorización de hardware ni nuevos pushes.

Revisable: Yes

## DEC-083 — Presión y cierre de la recepción de telemetría Desktop

Status: Accepted

Decision: 2026-10-17, el usuario aceptó la política tras explicación de cola
temporal en RAM, productor de segundo plano y límites ante DB/proceso; autorizó
el push2c50a7e/11bc3da. Inbox acotado: esperar espacio en productor no Qt,
sin descartar/coalescer snapshots admitidos antes de intentar persistir.
Logout conserva mediciones. Salida corta admisión con rechazo explícito de
no admitidos, termina iniciado, prioriza seis OFF y luego intenta todos los
admitidos antes de close/join, manteniendo Qt vivo.

Reason: No inferir de DEC-082 una política de pérdida de medidas ni prometer
memoria acotada con productor ilimitado/no bloqueante sin persistencia nueva.

Consequences: La publicación y el cierre pueden esperar, sin SLA ante I/O
bloqueado. Fallos de ingestión son no confirmados, sin retry/rollback/ACK
ficticios; RAM no garantiza recuperación ante cierre forzado/fallo DB/proceso.
No spool, cambio de transporte/contratos, hardware ni Main/Views híbridos.
Implementar/probar primero recepción afín aislada; aceptación no equivale a
evidencia de código/CI ni autorización de pushes posteriores. Detalle en
DESKTOP_CONTROL_TELEMETRY_POLICY.md.

Revisable: Yes

## DEC-084 — Admisión del guardado final PDF fuera de Qt

Status: Accepted

Decision: 2026-10-18, el usuario acepta explícitamente: «La autorizo, puedes
continua», en respuesta a la política propuesta. Cancelar
exportación pendiente si cambia contexto ANTES de que Qt revalide y admita
el reemplazo final. DESPUÉS de admitirlo, intentar una sola vez guardar en la
ruta elegida, aunque cambie vista/filtro/sesión o se pida salir. Una exportación
activa por proceso, sin cola, retenida hasta resultado/cleanup/join reales.
Cierre normal espera también PDF con Qt vivo, sin timeout garantizado de I/O.
Fallos no confirmados sin retry/rollback ficticio; resultado viejo no se presenta
a otra sesión. Destino/confirmación de sobrescritura del selector se conservan.

Reason: El rename actual es Qt tras claim/contexto. Moverlo a un worker separa
admisión y ejecución y deja atender logout/close entre ambas; requiere definir
el punto de no retorno sin acceder a QWidget desde worker ni prometer cancel
de un syscall iniciado. DEC-082/083 de control/telemetría no autorizan esta
política de exportación. Detalle DESKTOP_HISTORY_PDF_COMMIT_POLICY.md.

Consequences: Un guardado admitido puede finalizar después de ocultar la vista
o cerrar sesión; la salida puede demorar por disco/red/cleanup bloqueados.
No garantías ante kill/apagado/fallo de proceso, durabilidad fsync o aislamiento
de escritores externos. Implementar primero job puro aislado; después dueño de
proceso y barrera Main/Home con sus pruebas. La aceptación no acredita wiring
implementado ni autoriza publicar0119da5 o los nuevos commits. No cambios de
SQL/contrato/hardware. Evidencia del job: DESKTOP_HISTORY_PDF_JOB.md.

Enmienda ACCEPTED2026-10-19: usuario responde «Lo acepto, puedes continuar».
Separar refresco
automático por nuevas mediciones de cambios explícitos de intención; PDF del
corte al pulsar Exportar mientras Historial sigue vivo. Mantener cancelación
pre-admisión por filtro/Actualizar manual/hide/logout/exit y guardado admitido.
Detalle y evidencia: DESKTOP_HISTORY_PDF_COMMIT_POLICY.md. Aceptación funcional
no autoriza publicar nuevos commits; cada push conserva su gate separado.

Revisable: Yes

## DEC-085 — Corte completo temporal para paginar Historial sin perder filas

Status: Superseded

Retirada2026-10-19 por petición del usuario de descartar la dependencia de
Actualizar y revisar el valor real del alcance de #27. NUNCA aceptada ni
implementada. No sustituirla automáticamente por otro spool/cache/paginador.
Conservar refresco existente por nuevas mediciones; cualquier optimización
posterior exige un problema medido y alcance separado. Auditoría e inventario:
DESKTOP_ISSUE27_FUNCTION_AUDIT.md. El texto siguiente es HISTÓRICO, no un plan
vigente ni un permiso de implementación.

Decision: Pendiente de aceptación explícita. Propuesta2026-10-19: preparar en
worker un corte completo e inmutable en disco local privado; misma versión
InnoDB para filas/agregados, orden UTC+batch ID y calendario capturado una vez.
Publicar solo tras preparación completa, liberar conexión antes de navegación
y paginar quince filas desde esa copia. PDF completo consume el mismo corte,
con lease y política de guardado DEC-084 conservados. Nuevos datos/correcciones
aparecen al Actualizar, no se mezclan durante navegación/export. Conservar las
ventanas actuales de tabla y buckets, aunque no sean conjuntos idénticos.

Reason: Hoy el periodo entero sigue en RAM. OFFSET/keyset con conexiones nuevas
o máximo ID/fecha no congela membresía/valores ante commit fuera de orden,
backfill, UPDATE/DELETE. Mantener una transacción durante tiempo humano es otra
política operativa; no escogerla silenciosamente.

Consequences: Usa disco O(N), preparación O(N) antes de presentar y read view
retenido durante esa preparación, sin SLA. Una preparación y retención acotada
de handles, permisos Windows/Linux verificables; cleanup worker tras último
lector/PDF. Falta de espacio/permisos/integridad da error sin periodo parcial,
recorte ni fallback ilimitado a RAM. Posible demora de cierre y residuos privados
tras cleanup fallido/kill, sin backup, recuperación durable o borrado seguro
garantizados; no barrido de archivos ajenos. PDF/ReportLab todavía requieren
diseño/evidencia separados para memoria end-to-end. Implementar primero aislado
sin SQL/UI solo después de aceptar esta política; NO aceptada por el push de
130df9a/e8e7a5a. Detalle DESKTOP_HISTORY_VOLUME_DESIGN.md. Sin cambio de schema,
contratos compartidos, transporte/hardware ni nueva fase. #27/Fase31 OPEN.

Revisable: Yes

## DEC-086 — Desktop con una única identidad humana API

Status: Accepted

Decision: El usuario elige B explícitamente2026-10-19: Desktop, Web y Mobile
deben seguir un flujo integrado tipo SaaS, con autoridad humana del backend
API existente. No desarrollar A (Core + otra conexión API) como transición.
Sustituye DEC-080 como destino; no implica que Main ya esté migrado.

Reason: Dos logins/identidades según cliente contradicen el flujo solicitado.
API v1 ya dispone de token, refresh rotatorio, logout y me, con rol/sitio/scopes.
Desktop debe consumirlos, no copiar autenticación ni inferir una cuenta API
desde un ID numérico Core o correo coincidente.

Consequences: Migración incremental verificable: base HTTPS/sesión común ya
reutilizada por cámara; después login/controlador, ports de dominio, contratos
aditivos de cuenta/usuarios/recuperación faltantes e integración Main/cámara
con una instancia. No activar un login API con rutas Core todavía dependientes
de un actor local. Tokens en memoria, sin guardar passwords, sin fallback Core
implícito ni adoptar credenciales del sidecar automáticamente. API autoriza
cada operación; sin nuevo backend, principal de servicio o doble persistencia.
La expiración de vídeo no cerrará la sesión global en el wiring final.

No resuelve automáticamente autoridad OFF/scheduler/offline, calibración/HIL,
deployment o migración de datos de cuentas. Conservar límites de DEC-082 y de
DESKTOP_CONTROL_TRANSPORT_PROPOSAL.md; cualquier contrato incompatible o
comportamiento funcional aún no definido conserva su gate. #27 permanece OPEN.
Alcance/evidencia: DESKTOP_API_IDENTITY_MIGRATION.md.

Revisable: Yes

## DEC-087 — Primer contrato humano Smart Rules limitado a definiciones pausadas

Status: Accepted

Decision: Usuario acepta explícitamente2026-10-21 reutilizar la API Web humana,
scopes automation:read/write y tabla Core v7 para leer reglas activas/pausadas,
crear siempre pausadas y editar/eliminar solo pausadas con versión fuerte.
Mutar una activa devuelve409 sin pausarla; versión obsoleta412 tiene precedencia.
No añadir enable/pause humano ni modificar el feed Edge en este tramo.

Reason: Edge ya ejecuta definiciones activas; editar sus parámetros también
puede cambiar ejecución aunque el cliente no toque is_enabled. La integración
B no debe introducir efectos físicos implícitos ni otro backend/scheduler.

Consequences: Extensión aditiva preparada en Web0fda12f, decimales humanos
strings exactos4 y schemas distintos del feed numérico. Desktop debe usar la
misma sesión API sin IDs/actor Core inferidos. Habilitación/pausa y operación
de activas conservan su deuda/gates; no es una restricción definitiva de producto
ni cierre de B/#27. Evidencia en DESKTOP_API_AUTOMATION_AUDIT.md.

Revisable: Yes

## DEC-088 — Operación local offline y recuperación Jetson obligatorias en #27

Status: Accepted

Decision: Usuario acepta2026-10-21 y exige incluir en la misma #27 sensores
locales en vivo, estado/control seguro de actuadores y previsualización de cámara
sin Internet/servidor; reglas/horarios habilitados deben continuar en Edge sin
UI. Reutilizar store durable/sync Edge. Cuenta de recuperación propia por
Jetson, contraseña hasheada sin default universal, acceso local incluso tras
reinicio sin sesión central. Solo sensores/cámara/control seguro, con registro;
sin administración central ni edición de configuración/reglas compartidas.

Reason: La interfaz reside en la Jetson conectada al sistema; una caída del
servidor doméstico no debe impedir operación esencial del sitio. Un flujo SaaS
compartido no sustituye autonomía física local (DEC-032/033/035).

Consequences: Precisa excepción explícita y limitada a la identidad online B
DEC-086, no otro login diario ni fallback DB implícito. No inventar API IDs,
usar tokens vencidos, duplicar coordinadores o saltarse safety/calibración.
Provisión/sesiones/protección del store y arbitraje requieren diseño antes de
implementar. A13–A18 son criterios de cierre #27, no backlog posterior. SQLite
y runner simulados existentes no acreditan UI/cámara/hardware offline. Nuevos
endpoints/TTL/transporte concretos no se consideran ya aprobados o implementados.
Detalle: DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md. Push/deployment/secretos/HIL
conservan sus gates; nada se activa por esta decisión documental.

Actualización2026-11-03: LOCAL Web07d34fa/Desktop e45a428 prepara feed/lector
READ de calendarios existentes en misma API con Edge sync:read, sin identidad
humana nueva, cursor de ejecución compartido o activación.625 Laravel/593 Edge
por plataforma/3 MariaDB por plataforma PASS; límites en DESKTOP_AUTOMATION_FEED.
Ese corte no resuelve aún copia local/ledger/runner/actor de esas órdenes. Preservar
política once/daily/weekdays/misfire/DST y resolver origen/autoridad antes de
actuar; no convertir una descarga en ejecución de eventos viejos. Sin schema,
worker, DB nueva o hardware real. #27 sigue abierta.

Actualización local posterior2026-11-03: copia versionada preparada en el mismo
SQLite EventStore mediante migración10 aditiva. Snapshot/revisión/journal
atómicos, descarga completa, revisión esperada y última versión por UUID;
ausencias inactivan sin borrar esa versión. Fallos/cancelación conservan copia
previa; versión menor o resurrección con igual versión se rechazan. Reinicio,
pausa/baja, corrupción y rollback probados en DB temporal. No composición
periódica, ledger/runner/actor nuevo ni permiso físico por almacenar definiciones.
Core10 no cambia; revisar DESKTOP_AUTOMATION_FEED.md y CURRENT_STATE para CI.


Actualización local8f6851b,2026-11-03: registro de ocurrencias preparado en el
mismo SQLite EventStore11. Identidad calendario/instante excluye versión como
Core; reserva/journal del owner, snapshot/revisión originales, misfire existente,
no duplicado tras editar/baja/reinicio ni replay. No planner/cursor/runner activos,
admisión o actor físico nuevo. Primer horario y prioridades deben cerrarse antes
de componer actuación. Pruebas/migración solo temporales; detalle en
DESKTOP_AUTOMATION_OCCURRENCES.md. Core10 y contratos compartidos intactos.

Revisable: Yes

## DEC-089 — Ciclo de cuentas compartido y preservación de identidad

Status: Accepted

Decision: Usuario acepta2026-10-21 la propuesta de
DESKTOP_API_ACCOUNTS_AUDIT.md y autoriza publicar36fa72f/continuar. Laravel
Web conserva la autoridad de cuentas online B. Extender users aditivamente
para nombres/apellidos/teléfono, preservando name previo sin dividirlo por
suposición ni vincular Core por ID/email. Apariencia sigue local en QSettings.
Las bajas normales, incluido perfil propio Web y rechazo de solicitud,
desactivan sin borrar identidad/historial. Impedir último admin activo global
y por sitio, también con bajas concurrentes. Alta/aprobación otorga membresía
del sitio explícito en la misma transacción; no backfill general.

Reason: Un flujo humano común entre clientes no debe perder datos ya útiles,
dejar el sitio sin administración ni aprobar cuentas Web que no pueden acceder
al sitio API. Corregir la frontera existente antes de migrar Main.

Consequences: Admin gestiona OTRAS cuentas autorizadas en el sitio, sin cambio
de roles existentes innecesario; operador solo perfil/password propios. Rechazar
mutación global de cuentas con membresías ajenas, no prometer multitenancy.
Password propia requiere actual+nueva/confirmación y nuevo login normal tras
revocar familias/grants. Reset admin separado no permite saltarse la contraseña
actual propia. Reutilizar hasher/broker/revocación Laravel; recuperación primero
en flujo Web HTTPS existente. No prometer cierre de todas las cookies ni SMTP
real por pasar tests. Versionado/precondiciones y permisos se implementan en
el backend existente, no otro API/login ni contraseñas persistidas en Desktop.
Implementación al2026-10-21: abf4922 publicado protege bajas/aprobación Blade;
df73bfc publicado/CI verde prepara schema/perfil/password propios API con
validación Blade compartida. fc619d7 publicado/CI39726180266 verde implementa lista/consulta/alta
administrativa por sitio con grant atómico/comprobante sin payload sensible.
4786844 publicado/CI39727051115 verde implementa edición/estado/baja lógica/reset de OTRAS cuentas con
ETag fuerte, servicios existentes y revocación transaccional, sin schema ni
cambio de rol/reset propio nuevos.402 Laravel/10 MariaDB Windows/Linux y96
Desktop PASS. Consumidor342c93c local reutiliza sesión API/scope fijo propio,
sin reset local ni WRITE administrativo al operador;670 regresiones Windows/
Linux PASS. Push/CI propia, owner/formularios pendientes. Main Core,
DEC-088 obligatorio y #27 OPEN. Push/deployment/provisión real/hardware
conservan sus gates; la implementación local no acredita CI remota verde.

Revisable: Yes

## DEC-090 — Cerrar la interfaz B no apaga el cultivo

Status: Accepted (2026-10-23, respuesta explícita del usuario)

Decision: En B, cerrar sesión o la ventana desconecta al usuario y el vídeo,
corta nuevas admisiones, descarta lo no iniciado y espera el trabajo iniciado
sin replay. No solicita los seis OFF por el mero cierre de la interfaz.
Reglas y automatizaciones habilitadas deben continuar en Edge. El apagado
seguro se reserva a una acción explícita autorizada con safety y evidencia;
no se presenta una solicitud como ACK físico.

Reason: La interfaz no es el interruptor del cultivo. La continuidad local
de la Jetson debe ser independiente de una sesión humana y del servidor.

Consequences: Sustituye para B únicamente el OFF automático de DEC-082/083;
conserva sus barreras de trabajo, descarte, persistencia y cierre coordinado.
El runtime Core legacy no cambia por registrar esta decisión. Composición B,
autonomía Edge/DEC-088 y acción explícita de apagado siguen pendientes de
implementación/verificación. No autoriza hardware, deployment, push, un
principal de servicio inventado ni usar tokens humanos revocados. Tampoco
define comportamiento eléctrico ante apagar Jetson o perder alimentación.

Aclaración explícita del usuario2026-10-23: tampoco se detiene la cámara al
cerrar sesión o la ventana Desktop. Solo termina SU receptor/grant de playback;
la captura/publicación Edge no pertenece al proceso UI. Web/Mobile conservan
sus sesiones autorizadas, incluso para la misma cuenta. Esto no pide grabación
continua ni quita expiración, permisos o revocación global por seguridad. La
disponibilidad remota requiere Jetson/red/relay operativos; independencia de UI
no garantiza reproducción remota durante una caída de Internet/servidor.

Aplicación local2026-10-23: Main selecciona root online B con configuración API
compartida explícita; implementa drenaje de owners y logout/playback propios,
sin seis OFF ni apagar fuente Edge. Sin configuración conserva entrada legacy
previa; no es fallback por fallo API ni satisface DEC-088. CI propia y aceptación
con backend/hardware pendientes; detalle y evidencia en DESKTOP_API_MAIN.md y
CURRENT_STATE. No amplía autoridad ni declara autonomía física verificada.

Actualización2026-11-03: nueva unidad LOCAL061f6e0 prepara separación captura/salidas
sin otro owner: CameraRuntime recibe port local en memoria; consulta/publisher
remotos acotados no bloquean preview. Rotar/expirar grant remoto no cierra captura
local; retirar local no cierra viewers remotos.584 Edge por plataforma PASS con
skips previos, sin hardware ni media real. No define transporte/permisos/TTL
nuevos: falta componer auth/canal/decoder según perfil Jetson solicitado.
DESKTOP_LOCAL_CAMERA_FANOUT.md. Esta preparación no acredita A10/A15 físicos.

Revisable: Yes

## DEC-091 — Canal local Jetson mediante IPC Unix dentro de Edge

Status: Accepted (2026-10-23, autorización explícita del usuario)

Decision: Usuario aprueba publicar7e9337f y el canal de
DESKTOP_LOCAL_OFFLINE_DESIGN.md: socket Unix de filesystem exclusivo del equipo,
componente del mismo Edge core, con control de acceso del SO y autenticación
humana local limitada. No otro backend HTTP, listener LAN, DB ni coordinador.
Desktop consume datos, no abre el SQLite/serial. Comenzar por la proyección pura
de sensores/estado con pruebas, sin listener ni control físico.

Reason: Mantener operación esencial en la Jetson sin depender de servidor/red
y sin duplicar la arquitectura de control ya existente.

Consequences: La aprobación del canal no fija aún RPC, hash/coste, TTL/intentos,
provisión real ni arbitraje de WRITE; tampoco resuelve el registro central de
intenciones nacidas en Edge o el transporte local de vídeo. Esos puntos conservan
su diseño previo a implementación. Windows prueba el dominio por ports; IPC/
permisos se verifican en Linux. Nada habilita acceso anónimo, usa tokens API
vencidos o cambia los gates de push/deployment/hardware. #27 sigue abierta.

Revisable: Yes

## DEC-092 — Perfil limitado de recuperación local

Status: Accepted (2026-10-23, respuesta explícita del usuario al perfil funcional)

Decision: Usuario acepta el comportamiento de DESKTOP_LOCAL_RECOVERY_PROFILE.md:
contraseña propia de al menos15 caracteres, sesión8h/idle30min con refrescos
automáticos como uso, cinco fallos/5min => espera30s sin bloqueo permanente.
Comenzar por sensores/estado solo lectura, sin control físico. Credencial exclusiva
por Jetson con scrypt fijo64 MiB, salt aleatorio y sin nueva dependencia;
un hash off-loop,
sin cola, sesiones ligadas al peer/canal/generación. Primera conexión solo
sensores/estado read-only. No cambia login API ni añade control físico.

Reason: Concretar recursos/abuso y comportamiento visible sin convertir acceso
de recuperación en otro administrador central o fuente de trabajo bloqueante.

Consequences:72d6ee2 solo mide candidatos sintéticos;8b83755 implementa localmente
credencial, SQLite v7 aditivo y servicio de sesiones/intentos sin listener ni UI.
Hasher por puerto explícito, un worker sin cola y reserva durable antes del hash;
reinicio/cancelación no borran intentos. Datos de sesiones solo memoria. Perfil
de coste fijo stdlib; no downgrade automático. Laptop Windows/Linux no valida
recursos Jetson. Provisión real, IPC administrativo, arbitraje WRITE/cámara y
hardware conservan sus gates. No tokens API guardados, fallback o segunda DB.

Revisable: Yes

## DEC-093 — Provisión de recuperación reservada al administrador Linux

Status: Accepted (2026-10-24, respuesta explícita «Sí, exigir sudo en la Jetson»)

Decision: Instalar/cambiar la contraseña de recuperación requiere autoridad
administrativa de Linux mediante sudo en la Jetson (UID efectivo0 comprobado
por kernel). La cuenta Web ni la contraseña de recuperación autorizan ese reset.
El acceso administrativo es separado del acceso de lectura y no detiene Edge
ni el cultivo. No se configura nada real por aceptar esta política.

Reason: Poder recuperar el acceso local sin servidor, sin convertir al lector
offline en administrador ni abrir una segunda vía de reset de cuentas centrales.

Consequences: Reutilizar el mismo owner/store/worker; no CLI escritor de SQLite,
proceso de control adicional ni stop del cultivo para cambiar contraseña.
93f959b solo prepara operación interna con versión/auditoría, no prueba autoridad
OS ni expone herramienta. El adapter/CLI deben autenticar ambos extremos del
canal local antes del secreto, mantener contraseña fuera de argv/env/logs y
probar permisos, concurrencia/cancelación y respuesta perdida. Diseño técnico
en DESKTOP_LOCAL_PROVISIONING.md. Contrato administrativo/TTY/IPC y provisión
real siguen pendientes de implementar/verificar, con gates de push, secretos,
deployment y hardware intactos. No altera recuperación online B ni cierra #27.

Actualización2026-10-24:097d9a2/1ff9034 publicados implementan/verifican canal
administrativo root-only y CLI status/init/rotate sin acceso directo al SQLite.
Provisión persistente y aceptación TTY/recursos/hardware Jetson siguen pendientes;
esta evidencia no activa control offline. Ver DESKTOP_LOCAL_PROVISIONING.md y
CURRENT_STATE para CI y límites vigentes. El párrafo anterior describe el corte
interno93f959b, no una herramienta todavía ausente del código actual.

Revisable: Yes

## DEC-094 — Registrar intenciones locales como hechos, no nuevas ejecuciones

Status: Accepted (2026-10-24; API/procedencia y registro/recibo Edge publicados)

Decision: Continuar #27 preparando el registro de órdenes nacidas en Jetson con
su identificador original y actor, para sincronizar resultados sin volver a
ejecutarlas. Misma API Web, no otro backend/DB/coordinador. Registro de un hecho
no significa envío, aceptación física ni ACK. Nunca usar la creación de una
orden central ejecutable para importar ese historial.

Reason: Sync v1 actual exige que Core conozca la intención antes de sus resultados;
reenviarla como orden nueva rompería idempotencia y podría repetir efectos.

Consequences: Contrato Web591f9f9/Desktop5527208 publicado y probado, aún sin ruta
ni productor activo en ese corte. Desktopd92f07c/Webc3a538a PUBLICADOS preparan
Core v8 aditivo, recibo inmutable y exclusión de feeds/publicadores, probados
fresh+upgrade temporal. Web66b1333 PUBLICADO implementa registro transaccional con
principal Edge, recibo original, conflictos y sin despacho.35 casos HTTP y5
MariaDB por plataforma lo verifican; Desktop53aa1df añade prueba transversal.
Sin migración real; Web nuevo requiere Core v8 antes del deployment autorizado.
Desktopb9a11f0 PUBLICADO conserva procedencia antes de I/O en el payload inmutable
existente de command_inbox, sin otra tabla/migración (SQLite v7).17 casos nuevos
y suite377 Windows/Linux verifican atomicidad/reinicio y ausencia de backfill.
Desktopecc259d PUBLICADO con00ec5a2 integra envío/recibo durable y gate en Sync existente.
SQLite Edge v8 añade enlace de orden en outbox, sin tabla/owner/worker nuevos;
no modifica Core v8.397 casos Edge Windows/Linux y harness real4 verifican
registro→recibo→resultados sin replay; no autoriza WRITE humano ni deployment.
El permiso de preparar este contrato no habilita control offline ni resuelve
arbitraje; deployment, secretos, hardware y nuevos push conservan sus gates.
Ver DESKTOP_LOCAL_COMMAND_CONTRACT.md y especificación Web para límites actuales.

Revisable: Yes

## DEC-095 — Prioridad manual local acotada y devolución automática

Status: Accepted (2026-10-24; respuesta explícita «Sí, cinco minutos y devolución automática»)

Decision: Cada nueva orden manual local autenticada admitida tiene prioridad
durante cinco minutos únicamente sobre ese actuador. Durante ese periodo se
suprimen reglas/horarios de ese actuador y se rechazan solicitudes centrales,
sin dejarlas en espera para ejecutar después. Otros actuadores y cámara siguen
operando. Al vencer vuelve automáticamente a reglas/horarios con información
actual; no hay que pulsar Actualizar ni devolver control manualmente.

Reason: Permitir una intervención presencial sin que otro cliente la revierta,
sin suspender todo el cultivo ni dejarlo dependiendo de acciones manuales extra.

Consequences: Los cinco minutos son prioridad, no duración garantizada de ON;
safety físico siempre preempta. Logout/cierre UI no envía OFF ni adelanta el
vencimiento; polling/duplicar UUID no lo renuevan. Rechazar también órdenes
remotas antiguas que lleguen después. Resolver evidencia de una orden ya
iniciada antes de admitir otra contradictoria, sin cancelación/ACK fingidos.
Limitar primer WRITE a set_state reversible, misma autoridad/coordinador/store.
Contrato puro de precondición API–Edge publicado en Web5e203a7/
Desktop05165e3: UUIDs causales por actuador, recibos ligados y command-request v2,
sin alterar lectores v1. Core v9/repository Web2c91463 PUBLICADOS y
probados en DB temporales: historial/recibos/cabeza atómicos y precondición original
sin backfill. Web6663fd3 PUBLICADO añade registro HTTP Edge autenticado en MISMA API,
JSON estricto/4096bytes/recibo original, sin despacho ni privilegios humanos.
Desktop512b7ab PUBLICADO prepara persistencia causal/recibos y publicación ordenada
en SQLite Edge v9/outbox/Sync existentes, sin otro owner/worker. Origen recovery
explícito queda excluido de recuperación física; no productor activo ni permiso
de actuación.26 casos nuevos,442 Edge por plataforma y harness real5 verificados.
No writers v2 conectados; productor de intervenciones, timer y UI WRITE siguen
pendientes. No ejecución habilitada por registrar metadata.
Webbd7e31c PUBLICADO prepara creación central con snapshot original en MISMA
transacción que intención/desired aun con MQTT apagado. Sin llamadas HTTP/SCADA,
flag, transporte v2 o activación. Reintentos no recapturan ni convierten UUID v1;
feed/append/worker v1 evitan downgrade.39 casos nuevos y MariaDB concurrente
Windows/Linux verificados; detalle en auditoría. Esto no activa el control offline.
Webe5dd6d8 PUBLICADO prepara envelope/outbox/feed v2 en MISMA infraestructura, con
scope y bytes originales, sin lookup de cabeza o conversión v1.585 Laravel,
27 MariaDB Windows/Linux y harness6 verificados. Sin llamadas HTTP/SCADA ni
admisión física v2 Edge. Desktop6b78065 PUBLICADO prepara recepción/rechazo terminal
durable común MQTT/HTTPS; matching v2 solo received, nunca handoff físico v1.
En ese checkpoint la publicación central del rechazo seguía pendiente; el diseño
exacto Sync/Core10 fue aprobado explícitamente después del rechazo automático
inicial. Ver DEC-096 y DESKTOP_COMMAND_REJECTION_DESIGN.md.
DEC-096 registra después su implementación/publicación. Coordinador fenced
b2a0907 y conexión41de50f PUBLICADOS; MQTT/HTTPS conservan original y se excluye
bypass v1 remoto por otro UUID con autoridad inicializada. PUBLICADO437b712 prepara
la admisión humana interna autenticada y recuperación solo QUERY, sin IPC/UI
WRITE ni composición humana.533 Edge Windows/Linux con skips existentes PASS.
LOCAL14de0da implementa temporizador/devolución causal en el worker existente y
reevaluación por generación. Ancla monotónica/época durable y resto original UTC
tras otro arranque, sin reiniciar cinco minutos. Reloj no válido conserva la
prioridad local con diagnóstico sin bloquear otros actuadores.26 nuevas/559 Edge
Windows/Linux PASS con omisiones previas. IPC/UI WRITE sigue pendiente; ver
DESKTOP_LOCAL_AUTHORITY_TIMER.md para límites de reloj y despliegue no realizado.
No worker/cola/servicio/schema/flag nuevo ni actuación autorizada por metadata.
DESKTOP_LOCAL_COMMAND_SYNC_AUDIT.md
documenta hallazgos, fix de DEC-076 separado y siguiente contrato mínimo.
Sin deployment, hardware, provisión ni cambios incompatibles autorizados.

Actualización2026-11-03:14de0da/f873176 PUBLICADOS y CI41616991076 SUCCESS.
Unidad LOCAL3371dc1 integra IPC v2 y UI sin ampliar silenciosamente v1:
canal fija versión; mismo acceso/coordinador compuesto y scope control explícito.
Tres set_state reversibles; EOF previo revoca, operación admitida se drena sin
OFF. Consulta de UUID/resultado y prioridad no actúa ni renueva; timeout nunca
provoca replay. Desktop v2 requiere Edge actualizado; antiguo cliente v1 sigue
read-only.569 Edge con omisiones documentadas y67/68 Desktop/Main Windows/Linux
PASS, diez IPC finales PASS. Sin hardware/schema/worker/provisión real nuevos.
Ver DESKTOP_LOCAL_CONTROL_IPC.md. Cámara/calendarios y aceptación siguen pendientes.

Revisable: Yes

## DEC-096 — Rechazo de admisión como evento Sync propio, sin evidencia física inventada

Status: Accepted (2026-10-25; «Sí, apruebo ese diseño y su implementación local»)

Decision: Implementar LOCALMENTE el diseño exacto de
DESKTOP_COMMAND_REJECTION_DESIGN.md. Extender Sync existente con command.rejected:
command_uuid, actuator_key, authority_change_uuid original, reason y rejected_at.
Solo authority_conflict→failed y message_expired→expired, sin boot/uptime/ACK
inventados. Core10 amplía el CHECK del catálogo; SQLite Edge permanece9.

Reason: Un rechazo anterior al envío no es una respuesta física; command.failed
requiere uptime. El estado central debe salir de pending/sent sin repetir acciones.

Consequences: Mismos inbox/outbox/Sync/API, identidad Edge y scope; servidor y
esquema compatibles primero, Edge después. Conservar decisión/recibos originales,
validar snapshot/tiempos/terminales y no sobrescribir aceptación física. Fresh10/
upgrade9→10 y pruebas solo en DB efímera. Receptor, contratos y Core10 implementados
LOCALMENTE en el siguiente corte y después publicados. Productor/mapper/recovery
Edge a7c6886 PUBLICADO completa esta decisión en mismo Sync/inbox/outbox, SQLite9;
470 Edge Windows/Linux y harness Laravel6 PASS. Corrupción falla explícitamente,
no fabrica otro motivo ni ACK. No nueva DB/worker/cola. Al preparar ese bloque,
publicación/CI del productor y handoff físico eran pendientes distintos; no activar
WRITE por completar Sync.
CI40240775435 del diagnóstico pasó spine/nueve etapas; global falla SOLO cuota.
No demuestra causa única del timeout anterior. Sin deployment, DB real ni hardware;
los nuevos commits conservan su gate de push.
Checkpoint siguiente: Web8ef3c13 y Desktopb10076b publicados con autorización;
Web CI40260138713 SUCCESS y Desktop40260167294 spine SUCCESS/global SOLO cuota.
LOCALb2a0907 prepara coordinador/recovery fenced y guarda del escritor sin conectar
ingress automático: misma evidencia original, intento/handoff atómicos y QUERY
tras incertidumbre.495 Edge Windows/Linux con skips existentes; no nueva decisión
de producto, contrato público, migración, WRITE ni hardware. Ver
DESKTOP_FENCED_PHYSICAL_ADMISSION.md; exclusión global de bypass aún pendiente.

Revisable: Yes


## DEC-097 — Inicio de calendarios desde su recepción completa

Status: Accepted

Decision: Usuario elige explícitamente2026-11-03 comenzar al recibir un calendario
por primera vez o una versión editada, sin recuperar horarios anteriores.
Se incluye el instante exacto. Calendarios ya instalados conservan cursor y
ventana de misfire tras reinicio/corte; no reinicializar por polling ni por
cambios de otros calendarios.

Reason: No encender una bomba atrasada al descargar por primera vez su horario.
Recepción10:02 de un calendario10:00 inicia en el siguiente instante válido;
un cursor ya instalado desde09:59 puede evaluar10:00 a10:02 dentro de su tolerancia.

Consequences: Conservar primera recepción por versión; medirla después de todas
las páginas y mantener microsegundos. once anterior queda agotado localmente,
sin cambiar la definición central. El cálculo puro compartido conserva UTC/días
ISO/DST existentes. Persistencia del cursor, reserva/admisión, arbitraje y retiro
del motor anterior requieren integración/pruebas antes de activar ejecución.
No nuevo permiso físico, contrato incompatible, deployment ni DB real por esta
aceptación. Ver DESKTOP_AUTOMATION_PLANNING_DESIGN.md.

Revisable: Yes

## DEC-098 — Apagar gana entre calendarios simultáneos opuestos

Status: Accepted (2026-11-03; respuesta explícita «Que gane Apagar»)

Decision: Si dos calendarios solicitan estados opuestos al mismo actuador en
el mismo instante UTC, gana Apagar. La otra ocurrencia se registra como omitida,
sin ejecución posterior. No sustituye prioridad manual local de cinco minutos,
safety físico ni ventana de misfire. La pregunta y respuesta se refieren a
set_state, no autorizan convertir run_for/dosis en estados reversibles.

Reason: Precedencia explícita y consistente, sin last-write-wins por ID Core,
orden de descarga o llegada al escritor.

Consequences: Resolver el conjunto bajo la frontera del owner y conservar
razón/ocurrencia originales, sin ACK ficticio ni replay tras reiniciar. Para
peticiones idénticas, UUID menor es solo desempate técnico estable y evita WRITE
redundantes. Implementación/composición y pruebas físicas aún pendientes. Ver
DESKTOP_AUTOMATION_ADMISSION_DESIGN.md. No cambia contratos v1, despliega servicios
ni habilita hardware por esta aceptación.

Revisable: Yes

Evidencia de implementación local2026-11-04: guarda del conjunto y selector OFF/
empates en ingreso existente; cursores/reservas/intento/omisiones atómicos con
historia original en journal.703 Edge por plataforma PASS con skips previstos.
Ver DESKTOP_CALENDAR_STATE_ARBITRATION.md. No HIL ni runtime compuesto; proyección
central de omisiones aún pendiente. No altera la decisión del usuario.

## DEC-099 — Trabajo continuo, push ordinario y reserva de cuota

Status: Accepted (2026-11-04; instrucción explícita del usuario)

Decision: Continuar dentro del alcance de HydroBox sin pedir autorización por
cada push ordinario a ramas de desarrollo actuales; guardar contexto .md antes
y después de cada publicación. Consultar cuotas reales5h/semanal y detenerse si
cualquiera queda en10% o menos; parar también cuando falte aporte del usuario o
se reciba «para», alcanzando el checkpoint seguro más cercano.

Reason: Evitar microautorizaciones y preservar continuidad ante corte de red,
descarga/cierre o límites de uso. Se comprobó disponible una herramienta de
lectura de cuotas; no se estima saldo desde tokens o tiempo de ejecución.

Consequences: CODEX_AUTONOMOUS_POLICY.md concreta ramas, frecuencia de consulta,
campos/lecturas incompletas, reserva, pausa explícita y límites reales del monitor.
Raíces CODEX_AUTONOMOUS_MODE.md/CODEX_RECOVERY_PROMPT.md y los tres AGENTS se
alinean. Las instrucciones anteriores de preguntar por cada push normal quedan
sustituidas, no los gates de force push/merge/deploy/DB real/secretos/hardware/
contratos incompatibles. No se garantiza escritura final ante corte abrupto,
consumo exacto al10% ni ejecución con laptop apagada; guardar checkpoints previos.
No se cambia la arquitectura ni el orden de #27 ni se autoriza cerrar deuda.

Revisable: Yes

## DEC-100 — Conflictos de calendarios temporizados

Status: Accepted (2026-11-05; dos respuestas async explícitas del usuario)

Decision: Para el mismo actuador y exactamente el mismo instante, si coinciden
activaciones temporizadas con duraciones distintas, omitir ambas y registrar/
mostrar el conflicto. Apagar prevalece también sobre una temporizada. Las tareas
omitidas nunca se ejecutan después; las protecciones físicas siempre prevalecen.

Reason: Evitar una duración inesperada o actuaciones atrasadas al resolver
calendarios simultáneos. No elegir automáticamente duración menor/mayor.

Consequences: Resolver el conjunto dentro del owner existente y conservar
ocurrencias/definiciones/autoridad originales; un conflicto sin ganador no crea
comando ni ACK. No relajar contrato de omisión v1, que exige ganador, para hacerlo
pasar como otro hecho. Integración y sincronización requieren pruebas antes de
componer runner. Las temporizadas idénticas pueden coalescerse por el desempate
UUID estable existente, sin duplicar actuación. Esta decisión no define todavía
mezclas de Encender indefinido y temporizada sin Apagar; no inferir una duración.
No despliega, calibra ni habilita hardware por aceptar esta política.

Revisable: Yes

## DEC-101 — Encender indefinido frente a temporizada simultánea

Status: Accepted (2026-11-05; respuesta async explícita del usuario)

Decision: Si un calendario pide Encender sin duración y otro activación
temporizada del mismo actuador y exactamente el mismo instante, omitir ambas
y registrar el conflicto. Apagar y los límites de seguridad conservan prioridad.
No inventar una duración para el Encender indefinido ni ejecutar después las
activaciones omitidas. Extiende la política conservadora DEC-100.

Consequences: Extender selector/resolución/historia originales sin otra API/DB.
El payload de omisión2 necesita variantes cerradas para representar el estado1
sin duration_seconds ficticia y su testigo temporizado, y viceversa. Core12 ya
admite ese tipo/versión; no otra migration SQL. Actualizar/probar/publicar primero
proveedor Web, verificar CI y fijar consumidor antes de publicar productor nuevo.
El historial previo duration_conflict permanece inmutable al cambiar catálogo.
No habilita hardware, mezcla de prioridades manuales ni otro ejecutor.

Revisable: Yes

## DEC-102 — Verificación local de permiso de cámara

Status: Accepted (2026-11-08; respuesta explícita del usuario)

Decision: La cámara local comprueba contra Core local la autorización de la misma
sesión de recuperación cada500ms; si el servicio no responde o revoca esa sesión,
la vista local se pausa como máximo1s después. Puede volver automáticamente al
restablecerse autorización de ESA sesión, sin Internet ni otra contraseña. Si la
sesión terminó/reinició Core, no restaurar permisos ni repetir contraseña vieja.
Cerrar vista/sesión limpia inmediatamente su propia imagen. Cultivo y viewers
Web/Mobile mantienen sus procesos/grants, no se apagan por esa pausa local.

Consequences: Lease máximo1s limitado también por restante absoluto8h; actividad
de lectura renueva idle30min según perfil aceptado, nunca el absoluto. No vídeo
ni credencial maestra en Core/cámara compartidos; vínculo original de sesión/
canal/UID y scope local explícitos. No otra cuenta/DB/backend. Implementación y
pruebas por fases en DESKTOP_LOCAL_CAMERA_AUTH_DESIGN.md, sin activar hardware,
provisionar credenciales reales, desplegar ni ampliar contratos IPC1/2 existentes.

Revisable: Yes
