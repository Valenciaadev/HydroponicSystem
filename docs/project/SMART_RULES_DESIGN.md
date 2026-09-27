# HydroBox — Smart Rules deterministas

Estado: **IMPLEMENTADO Y VERIFICADO LOCALMENTE / PUBLICACIÓN Y CI PENDIENTES**
Actualizado: **2026-09-27**

Este documento define HD-019. Smart Rules no es Machine Learning: evalúa
condiciones explícitas sobre telemetría reciente y solicita acciones lógicas por
las mismas fronteras de commands que el resto del sistema. Nunca escribe serial,
GPIO, pines o calibraciones.

## 1. Auditoría del estado real

- Core v6 no contiene tablas Smart Rules. `automation_rules` modela acciones
  por calendario, no condiciones de sensores.
- `measurement_batches`/`measurement_values` preservan cero frente a missing y
  `captured_at`; `MeasurementRepository.get_latest_readings()` ya recupera la
  última evidencia por sensor.
- `actuator_commands` conserva intención y lifecycle, pero no procedencia o
  prioridad. Automation se correlaciona mediante `automation_executions`.
- `AlertService` abre, deduplica, reconoce y resuelve incidentes. No emite
  commands y no debe transformarse implícitamente en un Rule Engine.
- Antes de HD-019, Edge SQLite v4 persistía telemetría, commands, journal y
  outbox, pero no reglas ni estado de evaluación. Ese gap queda cerrado en v5.
- MQTT command-request v1 y Sync v1 son estrictos. No distinguen comando manual
  de calendario y no se cambiarán incompatiblemente dentro de HD-019.
- El protocolo físico v1 ya ofrece snapshot `STATE`, commands idempotentes,
  safety local y un único owner serial; es una base suficiente para ejecutar
  reglas en host/simulación sin tocar firmware ni hardware.

## 2. Alcance v1

Cada regla contiene una sola condición de umbral y una acción reversible:

```text
sensor value above|below threshold
  + hysteresis
  + debounce
  + freshness
  + cooldown
→ set_state actuator active_state
→ set_state actuator inactive_state al liberar la condición
```

V1 admite únicamente `set_state`. No admite dosificación, `run_for`, expresiones
AND/OR, scripts, fórmulas, aprendizaje, predicción ni acceso físico. Los tres
actuadores de dosificación quedan rechazados explícitamente. Esta restricción
evita automatizar ml sin calibración y evidencia física suficientes.

Campos y límites iniciales:

| Campo | Contrato |
|---|---|
| `rule_uuid` | UUID estable |
| `version` | entero positivo; optimistic concurrency |
| `sensor_key` | key canónica activa |
| `direction` | `above` o `below` |
| `threshold` | decimal finito |
| `hysteresis` | decimal >= 0 |
| `debounce_seconds` | 0–3600 |
| `cooldown_seconds` | 0–86400 |
| `freshness_seconds` | 1–3600 |
| `priority` | 0–100 |
| `actuator_key` | key canónica no dosificadora |
| `active_state` | 0 o 1 |
| `inactive_state` | 0 o 1 y distinto de `active_state` |

## 3. Semántica determinista

Para `above`, una regla inactiva entra cuando `value >= threshold` y una regla
activa libera cuando `value <= threshold - hysteresis`. Para `below`, entra
cuando `value <= threshold` y libera cuando
`value >= threshold + hysteresis`.

El cambio debe permanecer continuo durante `debounce_seconds`. Missing, error,
timestamp futuro o lectura con edad superior a `freshness_seconds` no satisfacen
la condición, no generan un command y dejan evidencia de supresión. Al reiniciar
Edge se exige telemetría nueva y se reinicia cualquier debounce incompleto.

`cooldown_seconds` limita nuevas activaciones; nunca impide una transición a
OFF que reduzca riesgo. No se genera un nuevo command si el `STATE` físico
reciente ya coincide con el estado ganador.

## 4. Precedencia y conflictos

Orden de autoridad:

1. safety/watchdog/`all_off` de firmware y Edge;
2. un command externo vigente (manual o calendario bajo el contrato v1);
3. Smart Rules activas;
4. ausencia de intención: no actuar.

Alertas permanecen evidence-only y por tanto no compiten ni activan hardware.
Una respuesta automática a una condición se expresa como Smart Rule auditable,
no como efecto oculto de `AlertService`.

El contrato actual no permite a Edge distinguir manual de calendario sin
cambiar MQTT v1. Ambos se agrupan de forma conservadora como `external` y
suprimen Smart Rules para ese actuador durante un hold configurable, persistido
y acotado (default DEV/test: 300 s). Una futura distinción exige un contrato
versionado nuevo; no se añade un campo silencioso a v1.

Entre Smart Rules del mismo actuador gana mayor `priority`; en empate gana OFF
y después el `rule_uuid` lexicográficamente menor. La selección y las reglas
suprimidas quedan en journal. Nunca se usa last-write-wins por reloj de cliente.

## 5. Persistencia y ejecución

- Core v7 es la autoridad de definiciones versionadas y habilitación global.
- Desktop ya administra definiciones mediante Repository/Service; la UI no conoce
  SQL ni hardware.
- Web **IMPLEMENTADO** expone a la identidad Edge un feed read-only, scoped,
  versionado y acotado con cursor firmado, revisión SHA-256 y ETag/304. Es una
  ruta aditiva; no modifica MQTT/Sync v1.
- Edge SQLite v5 **IMPLEMENTADO** conserva copia activa, hash canónico, runtime
  state, hold externo, reported state, intents y journal local.
- `SmartRuleRunner` headless **IMPLEMENTADO** vive dentro de
  `hydrobox-edge-core`, evalúa
  telemetría durable y entrega `PhysicalCommand(set_state)` al
  `CommandCoordinator`.
- `SmartRuleFeedCoordinator` **IMPLEMENTADO** valida todas las páginas antes de
  reemplazar snapshot+revisión en una transacción SQLite; 409/fallo/revisión
  inconsistente conserva el último snapshot bueno.
- Cada transición usa `evaluation_uuid`, `rule_uuid`, versión, identidad de la
  lectura y `command_uuid`. El journal local es evidencia autoritativa durante
  offline. La proyección central de estas ejecuciones será aditiva y no hará que
  Sync v1 acepte commands desconocidos de forma silenciosa.

El engine Desktop de Automation por calendario permanece transicional; Smart
Rules nuevas no se ejecutan desde una `QTimer` de la GUI.

Desktop **IMPLEMENTADO** ofrece una vista administrativa propia: CRUD
versionado, enable/disable, formulario básico corto, ajustes avanzados plegados,
estado vacío/error y exclusión de dosing. La evidencia actual es
host/simulación: Edge 183 tests (179 pass + 4 skips), Desktop 166/166 Python +
42/42 SQL y Web 205 tests/2,396 aserciones + build Vite. No acredita Jetson,
serial, firmware, servidor ni hardware real.

## 6. Casos de prueba obligatorios

- above/below en el borde exacto y liberación por hysteresis;
- ruido dentro de la banda sin oscilación;
- debounce continuo, interrupción y restart;
- missing/error/stale/future sin command;
- cooldown y OFF de seguridad no bloqueado;
- prioridades, empate OFF y desempate estable;
- hold externo, expiración y persistencia tras restart;
- dedupe por lectura/transición y command UUID estable;
- actualización de versión invalida estado transitorio anterior;
- DB fresh Core v7 y upgrade v6→v7 equivalentes;
- feed Web autorizado, scope/site/device, ETag/cursor o revisión, límites y
  respuestas inválidas;
- runtime Edge simulado sin serial directo desde el dominio de reglas.

## 7. Fuera de alcance y gates

- No se modifica firmware, wiring, pinout, calibración ni hardware real.
- No se habilita dosing automático.
- No se despliega servidor, broker, Jetson ni reglas productivas.
- No se cambia MQTT v1 ni Sync v1 de forma incompatible.
- ML/IA, predicción y feature engineering permanecen en fases 37–40.
