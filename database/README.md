# HydroBox Database

Base de datos oficial de HydroBox DB v2, actualmente en Core schema version12.

Core11 agregó batch Sync2 y tipo lógico de omisión. Core12 modifica únicamente
el CHECK payload_version de sync_ingest_events:1 sigue válido;2 se admite solo
para automation.occurrence_omitted. Conserva34 tablas y una vista. No columnas
nuevas, comando ni ACK para registrar conflicto lógico de calendarios.
Upgrade explícito11→12: core/migrations/012_timed_automation_omissions.sql.
Verificación aislada fresh/upgrade con CHECK11 real:
scripts/verify/verify-timed-automation-omissions.ps1 (25 comprobaciones).
El DDL MariaDB no es rollback transaccional; no auto-migrar bases existentes.
Instalar Core12 y receptor compatible antes de publicar payload2 desde Edge.
Ver DESKTOP_TIMED_OMISSION_SYNC_DESIGN.md en docs/project desde raíz Desktop;
SQL preparado no habilita admisión física, runner ni despliegue.

Este directorio contiene la definición reproducible del dominio compartido de HydroBox y constituye la fuente de verdad para el esquema Core de la plataforma.

## Estado actual

HydroBox DB v2 utiliza la base de datos `hydrobox`. “DB v2” identifica
el fresh restart del proyecto; la versión evolutiva actual del esquema Core
es12. Una DB existente no se migra automáticamente.

El Core inicial está compuesto por:

- 34 tablas.
- 1 vista.
- 7 archivos de catálogos.
- 2 seeds de inicialización.
- 1 test permanente de esquema.
- 42 tests permanentes de integridad.

La instalación y la batería completa de pruebas fueron validadas con MariaDB 10.6.23.

## Principios

- `database/core` es la fuente de verdad del dominio compartido de HydroBox.
- El esquema Core debe poder reconstruirse desde cero exclusivamente a partir de los archivos versionados en este directorio.
- Docker no debe mantener una segunda copia independiente del esquema.
- Laravel y Chatify conservan sus propias migraciones como fuente de verdad para sus objetos internos.
- Las tablas internas de frameworks o librerías no deben duplicarse dentro del Core.
- HydroBox DB v2 es un inicio limpio.
- No se migrarán registros históricos de las bases de datos v1.
- Las bases legacy pueden utilizarse como referencia funcional o estructural, pero no como fuente de datos para poblar DB v2.
- Las tablas operativas deben iniciar vacías.
- Los catálogos y estados bootstrap necesarios para el funcionamiento del sistema forman parte de la instalación oficial.
- Los identificadores técnicos `*_key` deben utilizarse para integración entre aplicaciones siempre que sea posible, evitando depender de IDs numéricos fijos.
- Los timestamps de eventos generados por HydroBox v2 se interpretan semánticamente en UTC.
- El Core no almacena configuración física específica del hardware, como puertos seriales, buses o direcciones de dispositivos. Esa responsabilidad corresponde a la capa Edge.

## Estructura

La estructura principal es:

- `core/ddl/tables`: tablas del dominio.
- `core/ddl/views`: vistas del dominio.
- `core/ddl/functions`: reservado para funciones futuras.
- `core/ddl/procedures`: reservado para procedimientos futuros.
- `core/ddl/triggers`: inmutabilidad de evidencia/recibos y origen de órdenes.
- `core/dml/catalogs`: catálogos oficiales.
- `core/dml/seeds`: datos bootstrap requeridos.
- `core/tests/schema`: verificaciones de estructura.
- `core/tests/integrity`: verificaciones de reglas e integridad.
- `integrations/laravel-chatify`: contrato con Laravel, Sanctum y Chatify.
- `scripts/init`: inicialización de la base.
- `scripts/install`: instalación del Core.
- `scripts/verify`: verificadores automatizados.

## DDL

Los archivos de `core/ddl/tables` se ejecutan en orden numérico.

Actualmente definen:

1. `roles`
2. `user_statuses`
3. `users`
4. `user_profiles`
5. `crops`
6. `crop_cycles`
7. `sensors`
8. `crop_sensor_ranges`
9. `measurement_batches`
10. `measurement_values`
11. `actuators`
12. `actuator_states`
13. `actuator_commands`
14. `nutrients`
15. `nutrient_applications`
16. `sync_outbox`
17. `schema_versions`
18. `automation_rules`
19. `automation_schedules`
20. `automation_schedule_weekdays`
21. `automation_executions`
22. `dosing_requests`
23. `sync_ingest_batches`
24. `sync_ingest_events`
25. `sync_event_receipts`
26. `alerts`
27. `alert_events`
28. `alert_acknowledgements`
29. `alert_notification_attempts`
30. `smart_rules`
31. `local_command_registrations`
32. `control_authority_changes`
33. `control_authority_heads`
34. `command_authority_preconditions`

La vista `measurement_snapshots` proporciona una representación tabular de cada evento de captura con los valores de los sensores conocidos.

## Catálogos

Los catálogos oficiales se encuentran en `core/dml/catalogs`.

Actualmente inicializan:

- Roles.
- Estados de usuario.
- Cultivos.
- Sensores.
- Rangos cultivo/sensor.
- Actuadores.
- Nutrientes.

Estos registros forman parte de la configuración funcional oficial de HydroBox.

## Seeds

Los seeds se encuentran en `core/dml/seeds`.

Actualmente contienen:

- Estado inicial de los actuadores.
- Versión inicial del esquema Core.

No representan datos históricos ni datos operativos ficticios.

## Estado esperado después de una instalación limpia

Una instalación nueva debe contener:

| Recurso | Registros |
|---|---:|
| roles | 2 |
| user_statuses | 3 |
| users | 0 |
| user_profiles | 0 |
| crops | 6 |
| crop_cycles | 0 |
| sensors | 6 |
| crop_sensor_ranges | 36 |
| measurement_batches | 0 |
| measurement_values | 0 |
| actuators | 6 |
| actuator_states | 6 |
| actuator_commands | 0 |
| nutrients | 3 |
| nutrient_applications | 0 |
| sync_outbox | 0 |
| automation_rules | 0 |
| automation_schedules | 0 |
| automation_schedule_weekdays | 0 |
| automation_executions | 0 |
| dosing_requests | 0 |
| sync_ingest_batches | 0 |
| sync_ingest_events | 0 |
| sync_event_receipts | 0 |
| alerts | 0 |
| alert_events | 0 |
| alert_acknowledgements | 0 |
| alert_notification_attempts | 0 |
| smart_rules | 0 |
| local_command_registrations | 0 |
| control_authority_changes | 0 |
| control_authority_heads | 0 |
| command_authority_preconditions | 0 |
| schema_versions | 10 |

Además deben existir 34 tablas base, 1 vista y `current_schema_version = 10`.

Core v9 prepara almacenamiento causal; NO activa endpoint, control humano offline
ni MQTT v2. `009_control_authority.sql` es un upgrade aditivo explícito desde v8:
crea historial/recibos inmutables, cabeza por sitio/dispositivo/actuador y snapshot
original de las órdenes futuras. No rellena órdenes v1 con la cabeza actual, no
emite MQTT ni modifica desired/reported. Una instalación fresca ya incluye v9;
no ejecutar después la migration sobre ella. MariaDB DDL no ofrece rollback
transaccional del esquema: respaldar y verificar versión antes de un despliegue
autorizado. Las pruebas de rollback citadas son de DATOS, no de DDL.

Verificación aislada fresh + upgrade v8→v9 y rollback de datos:

    & .\database\scripts\verify\verify-control-authority.ps1

Las reglas de cadena, actor `local_recovery`, recibos originales y captura bajo
transacción se aplican en `Web/app/Repositories/Core/ControlAuthorityRepository.php`.
Las constraints SQL respaldan scope/FK, un sucesor por predecesor, uso único del
comando y modo automático de snapshots; no reemplazan el validador completo del
DTO. El repository todavía no está conectado a rutas ni a escritores v1. Los
futuros escritores v2 deben capturar dentro de la transacción ORIGINAL de creación,
sin publicar o reconstruir un comando antiguo con una precondición nueva.

## Instalación del Core

El instalador oficial es `database/scripts/install/install-core.ps1`.

Ejemplo desde la raíz del repositorio:

    & .\database\scripts\install\install-core.ps1 `
        -ContainerName hydrobox-mariadb-dev

El instalador ejecuta en este orden:

1. Inicialización de la base.
2. Tablas.
3. Funciones.
4. Procedimientos.
5. Triggers.
6. Views.
7. Catálogos.
8. Seeds.

La creación del esquema es deliberadamente estricta.

El instalador está diseñado para una base nueva. No debe utilizarse como mecanismo de actualización sobre una instalación de HydroBox ya existente.

## Verificación de Fresh Install

El verificador de una instalación limpia es `database/scripts/verify/verify-fresh-install.ps1`.

Ejemplo:

    & .\database\scripts\verify\verify-fresh-install.ps1 `
        -ContainerName hydrobox-mariadb-dev

Comprueba:

- Cantidad de tablas.
- Cantidad de views.
- Catálogos esperados.
- Tablas operativas vacías.
- Versión actual del esquema.
- Integridad física de las tablas mediante `mariadb-check`.

## Verificación completa del Core

La validación oficial completa es:

    & .\database\scripts\verify\verify-core.ps1

Este comando:

1. Crea un contenedor MariaDB temporal y aislado.
2. Espera al servidor MariaDB definitivo.
3. Instala HydroBox Core schema v9 desde cero.
4. Ejecuta la verificación de fresh install.
5. Ejecuta el test permanente de esquema.
6. Ejecuta los 42 tests permanentes de integridad.
7. Verifica nuevamente que la base haya quedado limpia.
8. Construye un baseline v2 aislado y valida migration 003 a v3.
9. Construye un baseline v3 aislado, preserva un fixture y valida migration 004 a v4.
10. Construye un baseline v4, preserva un fixture y valida migration 005 a v5.
11. Construye un baseline v5, preserva un fixture y valida migration 006 a v6.
12. Valida upgrade v6→v7, recibos locales fresh/v7→v8 y autoridad fresh/v8→v9.
13. Elimina los contenedores temporales.

El contenedor de pruebas no publica puertos y no utiliza la base DEV existente.

Para conservar el contenedor cuando ocurra un fallo:

    & .\database\scripts\verify\verify-core.ps1 `
        -KeepContainerOnFailure

Esto permite inspeccionar exactamente el estado de MariaDB en el punto del fallo.

## Tests de esquema

`core/tests/schema/01_fresh_install_counts.sql` verifica que una instalación nueva tenga exactamente la estructura y los registros iniciales esperados.

## Tests de integridad

Los tests ubicados en `core/tests/integrity` cubren actualmente los siguientes casos.

### Telemetría

- Diferencia entre un valor real `0.0000` y un sensor ausente.
- Un `crop_cycle_id` no puede utilizarse sin su `crop_id`.

### Actuadores

- Flujo válido de `set_state`.
- Comando válido `run_for`.
- `set_state` no puede contener `duration_ms`.
- `run_for` no puede contener `target_state`.

### Nutrientes

- Aplicación válida de nutrientes.
- Un nutriente solo puede utilizar su actuador de dosificación asignado.
- `amount_ml` debe ser mayor que cero.
- `application_uuid` debe ser único.

### Sync Outbox

- Flujo completo `pending -> processing -> error -> processing -> synced`.
- `payload` debe contener JSON válido.
- `event_uuid` debe ser único.
- El estado `synced` requiere `synced_at`.

### Automation & Scheduling

- Flujo válido rule → schedule → execution → command dispatched.
- Payload de acción tipado.
- Una ocurrencia no puede reclamarse dos veces.
- Payload de calendario tipado.
- Días ISO limitados a 1–7.
- Dosificación vinculada al actuador asignado al nutriente.
- `dispatched` requiere command y no representa ACK físico.

### Intenciones de dosificación

- Una intención válida permanece `pending` sin duración ni command físico.
- Edge puede correlacionarla con un `actuator_command` calibrado y, tras
  evidencia real, con una `nutrient_application`.
- `completed` se rechaza si faltan esas correlaciones físicas.
- La DB rechaza correlacionar la intención con el actuador incorrecto.

### Alertas y notificaciones

- Workflow válido open → acknowledged → resolved y recurrencia con UUID nuevo.
- Una sola condición activa por dedupe key.
- Estados/timestamps contradictorios son rechazados.
- Un ACK por alerta e idempotencia por actor/key.
- Eventos de alerta son inmutables.
- Intentos de notificación validan lifecycle, retry y timestamps.

Los tests positivos utilizan transacciones y `ROLLBACK`.

Los tests negativos deben ser rechazados explícitamente por MariaDB con el código de error y la constraint esperados.

## Integración Laravel / Chatify

La documentación específica se encuentra en `database/integrations/laravel-chatify`.

El Core comparte la entidad `users`, pero las tablas internas administradas exclusivamente por Laravel, Sanctum o Chatify deben continuar siendo responsabilidad de las migraciones del proyecto Web.

## Versionado del esquema

La tabla `schema_versions` registra las versiones instaladas del Core.

Los registros de versión son históricos e inmutables.

La versión inicial es:

- `version_number = 1`
- `version_key = core-v2-initial`

La versión 2 es:

- `version_number = 2`
- `version_key = core-v2-single-active-cycle`

La versión 2 incorpora la restricción estructural que garantiza que
HydroBox tenga como máximo un ciclo de cultivo activo a la vez.

La versión 3 es:

- `version_number = 3`
- `version_key = core-v3-automation-scheduling`

La versión 3 incorpora reglas, calendarios, días seleccionados y
ejecuciones durables de Automation & Scheduling.

La versión 4 es:

- `version_number = 4`
- `version_key = core-v4-api-control-intents`

La versión 4 agrega una versión entera monotónica a las reglas de Automation,
la intención durable `dosing_requests` y la calidad de evidencia opcional en
aplicaciones de nutrientes. No incorpora calibración física al Core.

La versión 5 es:

- `version_number = 5`
- `version_key = core-v5-sync-ingest`

La versión 5 separa batches idempotentes, eventos aceptados y receipts
terminales de Sync v1. Conserva identidad sitio/dispositivo, secuencia por
source, hashes de conflicto, payload JSON y la relación exacta de cada receipt
accepted con su evento. `duplicate` se deriva del receipt original y no es un
estado durable adicional. También conserva el `command_uuid` calibrado por Edge
en `dosing_requests`, sin fabricar un `actuator_commands` incompleto.
`sync_outbox` continúa siendo un store distinto.

La versión 6 es:

- `version_number = 6`
- `version_key = core-v6-alerts-notifications`

La versión 6 agrega alertas durables, eventos inmutables, ACK humano idempotente
y trazabilidad de intentos de notificación. Mantiene separados ACK humano,
resolución del incidente y ACK físico de hardware.

La versión 7 es:

- `version_number = 7`
- `version_key = core-v7-smart-rules`

La versión 7 agrega definiciones centrales versionadas de Smart Rules v1. Solo
admite umbrales reversibles `above|below` sobre sensores canónicos y acciones
`set_state` sobre actuadores no dosificadores; la ejecución física pertenece a
Edge y no al esquema SQL.

La versión actual es 8 (`core-v8-local-command-receipts`): `origin_key` distingue
`central` de `edge_local` sin alterar estados de evidencia. Las órdenes existentes
siguen centrales. `local_command_registrations` liga por FK un padre local a su
sitio/dispositivo, cuerpo canónico con actor, SHA-256 y fecha original de registro;
recibo y origen son inmutables. No crea órdenes ejecutables, usuarios, MQTT ni
cambia `desired_state`. SQL verifica JSON/size/hash y relaciones; el validador
versionado y la futura transacción API aún deben verificar dominio/identidad/edad.
El endpoint y productor Edge siguen sin implementar; no habilita WRITE offline.

Upgrade explícito desde v7: `core/migrations/008_local_command_registration.sql`.
No ejecutar fresh sobre DB existente. Las guardas Web de este checkpoint requieren
Core v8 antes del despliegue; no hay migración automática ni fallback al v7.
MariaDB DDL no garantiza rollback transaccional; deployment real exige su gate.

`scripts/verify/verify-local-command-registration.ps1` crea solo contenedores
sin red/puertos/volúmenes y verifica fresh + reconstrucción v7 + migration 008,
preservación de datos, hash golden, inmutabilidad, exclusión y rollback del par
orden/registro. La batería `verify-core.ps1` lo incluye junto a los upgrades previos.

Para una instalación existente en versión 1, la actualización se
encuentra en:

`database/core/migrations/002_single_active_crop_cycle.sql`

Para una instalación existente en versión 2, la actualización se
encuentra en:

`database/core/migrations/003_automation_scheduling.sql`

Para una instalación existente en versión 3, la actualización se encuentra en:

`database/core/migrations/004_api_control_intents.sql`

Para una instalación existente en versión 4, la actualización se encuentra en:

`database/core/migrations/005_sync_ingest.sql`

Para una instalación existente en versión 5, la actualización se encuentra en:

`database/core/migrations/006_alerts_notifications.sql`

Para una instalación existente en versión 6, la actualización se encuentra en:

`database/core/migrations/007_smart_rules.sql`

Sobre el contenedor DEV persistente, confirmar primero la versión real. Si es 2,
aplicar una sola vez 003:

```powershell
Get-Content .\database\core\migrations\003_automation_scheduling.sql -Raw |
  docker exec -i hydrobox-mariadb-dev sh -lc `
    'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

Después deben existir las cuatro tablas `automation_*` y la versión 3. Si la
versión confirmada es 3, aplicar una sola vez 004:

```powershell
Get-Content .\database\core\migrations\004_api_control_intents.sql -Raw |
  docker exec -i hydrobox-mariadb-dev sh -lc `
    'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

Después deben existir `automation_rules.version`, `dosing_requests` y la
versión 4. Si la versión confirmada es 4, aplicar una sola vez 005:

```powershell
Get-Content .\database\core\migrations\005_sync_ingest.sql -Raw |
  docker exec -i hydrobox-mariadb-dev sh -lc `
    'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

Después deben existir `sync_ingest_batches`, `sync_ingest_events`,
`sync_event_receipts`, el trigger de inmutabilidad y la versión 5. Si la versión
confirmada es 5, aplicar una sola vez 006:

```powershell
Get-Content .\database\core\migrations\006_alerts_notifications.sql -Raw |
  docker exec -i hydrobox-mariadb-dev sh -lc `
    'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

Después deben existir las cuatro tablas de alertas, sus constraints/triggers y
la versión 6. Si la versión confirmada es 6, aplicar una sola vez 007:

```powershell
Get-Content .\database\core\migrations\007_smart_rules.sql -Raw |
  docker exec -i hydrobox-mariadb-dev sh -lc `
    'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

Después deben existir `smart_rules`, el índice lógico compuesto requerido en
`actuators` y la versión 7. Este flujo no
reinstala Core, no borra datos y nunca debe apuntar a `hydrophonic_sys`.

Una instalación fresca no necesita ejecutar esa migración: el DDL
actual ya contiene todas las estructuras y el seed registra las versiones
1 a 9.

La ruta aislada de upgrade v2→v3 puede ejecutarse de forma independiente:

    & .\database\scripts\verify\verify-upgrade-v2-to-v3.ps1

La ruta aislada de upgrade v3→v4 es:

    & .\database\scripts\verify\verify-upgrade-v3-to-v4.ps1

La ruta aislada de upgrade v4→v5 es:

    & .\database\scripts\verify\verify-upgrade-v4-to-v5.ps1

La ruta aislada de upgrade v5→v6 es:

    & .\database\scripts\verify\verify-upgrade-v5-to-v6.ps1

La ruta aislada de upgrade v6→v7 es:

    & .\database\scripts\verify\verify-upgrade-v6-to-v7.ps1

La ruta aislada fresh + upgrade v7→v8 y sus invariantes es:

    & .\database\scripts\verify\verify-local-command-registration.ps1

Una versión existente no debe actualizarse silenciosamente mediante un seed.

## Regla de desarrollo

Después de cualquier modificación al esquema, catálogos, seeds, views o reglas de integridad, debe ejecutarse:

    & .\database\scripts\verify\verify-core.ps1

El cambio no debe considerarse válido si la batería completa no finaliza con:

    HydroBox DB v2 - CORE VALIDADO
    Fresh install:   OK
    Schema tests:    OK
    Integrity tests: 42/42 OK
    Final cleanup:   OK
    Upgrade v2->v3:  OK
    Upgrade v3->v4:  OK
    Upgrade v4->v5:  OK
    Upgrade v5->v6:  OK
    Upgrade v6->v7:  OK
    Local receipts fresh/v7->v8: OK
    Authority fresh/v8->v9: OK
