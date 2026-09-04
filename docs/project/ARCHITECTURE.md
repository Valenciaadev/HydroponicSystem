# HydroBox — Arquitectura

Actualizado: 2026-09-04

Este documento separa estrictamente lo que existe de la arquitectura objetivo. Las flechas objetivo son conceptuales mientras no exista un contrato versionado.

## A. CURRENT ARCHITECTURE

### Aplicaciones y datos actuales

```mermaid
flowchart LR
    D[Desktop<br/>Python + PyQt5] -->|repositories Domains 1-6| DB2[(MariaDB<br/>hydrobox DB v2)]
    D -. adaptadores/defaults legacy .-> DB1[(hydrophonic_sys<br/>LEGACY)]
    W[Web/Backend<br/>Laravel 12] --> WDB[(Esquema Web legacy)]
    M[Mobile<br/>Kotlin + Compose] -->|HTTPS API fija<br/>sin versión visible| W
    W -->|MQTT directo<br/>transicional| B[Broker actual]
    M -->|MQTT directo<br/>1883 sin TLS| B
    E[hydrobox-edge recuperado]:::legacy -. referencia; no ejecutar .-> B
    classDef legacy stroke-dasharray: 5 5
```

No se confirmó un despliegue operativo del servidor universitario a partir de los repositorios. Web y Mobile implementan integración existente, pero no representan todavía la API central/infraestructura objetivo.

### Desktop actual/transicional

```mermaid
flowchart LR
    UI[PyQt Views] --> S[Services / adapters]
    S --> C[(actuator_commands / DB v2)]
    S --> H[HydroBoxHardwareThread]
    H -->|serial legacy| A[Arduino candidate]
    H -->|serial legacy| P[PoolKit / ESP]
    H -->|GPIO legacy| U[Ultrasónico]
```

**IMPLEMENTADO:** repositories v2, commands `set_state`/`run_for`, dosificación manual y handoff al HardwareThread.

**TRANSITIONAL:** HardwareThread mezcla transporte, adquisición, dosing state machine y scheduler legacy; `sent` es aceptación local, no ACK físico. PoolKit y GPIO Raspberry aún aparecen en código.

### Arquitectura física histórica respaldada

```mermaid
flowchart TD
    Desktop --> HT[HydroBoxHardwareThread]
    HT --> Arduino[Arduino]
    Arduino --> Env[Humedad y temperatura aire]
    Arduino --> Act[Actuadores]
    HT --> Pool[PoolKit / ESP / Atlas]
    Pool --> Water[pH / ORP / temperatura agua]
    HT --> RPi[Raspberry GPIO]
    RPi --> Ultra[Nivel ultrasónico]
```

El mapeo observado del Arduino candidate es active-low, arranque OFF, FloraMicro→B1, FloraGrow→B2, FloraBloom→B3, bomba de agua, lámpara y ventilador. El ACK `OK:<cmd>` es primitivo.

### Firmware actual disponible

- `Arduino_junto.ino`: **CURRENT CANDIDATE / BASELINE**; no está confirmado como firmware flasheado ni definitivo.
- `probe_code_default.ino`: **LEGACY / READ-ONLY** Atlas/PoolKit; no forma parte de la arquitectura objetivo.
- Firmware unificado: **PENDIENTE**.

### DB Core actual

```mermaid
flowchart TB
    Catalogs[roles / statuses / crops / sensors / actuators / nutrients]
    Users[users / user_profiles]
    Cycles[crop_cycles]
    Telemetry[measurement_batches / measurement_values / measurement_snapshots]
    Commands[actuator_states / actuator_commands]
    Dosing[nutrient_applications]
    Sync[sync_outbox]
    Version[schema_versions]
    Cycles --> Telemetry
    Catalogs --> Cycles
    Catalogs --> Commands
    Catalogs --> Dosing
    Users --> Commands
```

Son 17 tablas y una vista, schema version 2. No existen tablas Automation.

## B. TARGET ARCHITECTURE

Todo este apartado es **PLANNED / PENDIENTE**, salvo las decisiones de dirección marcadas como aceptadas.

### Topología objetivo

```mermaid
flowchart TB
    subgraph Clients[Clientes]
        Desktop[Desktop]
        WebClient[Web]
        Mobile[Mobile]
    end

    subgraph University[Servidor universidad]
        WebBackend[Web / Backend]
        API[API central versionada]
        DB[(MariaDB central)]
        MQTT[MQTT broker]
        Ops[Reverse proxy / TLS / backups / logs]
    end

    subgraph Site[Sitio hidropónico]
        Jetson[Jetson Orin Nano]
        Edge[Edge moderno]
        Arduino[Arduino único]
        Sensors[Sensores<br/>pH · ORP · temp agua · nivel<br/>temp aire · humedad]
        Actuators[Actuadores<br/>3 nutrientes · agua · LED · fan]
        Camera[Cámara]
    end

    Desktop --> API
    WebClient --> WebBackend
    Mobile --> API
    WebBackend --> API
    API --> DB
    API <--> MQTT
    MQTT <--> Edge
    Edge <--> Arduino
    Arduino <--> Sensors
    Arduino --> Actuators
    Edge <--> Camera
    Edge -. sync/offline .-> DB
    Jetson --> Edge
```

La relación exacta Desktop↔API/MQTT, el source of truth, la sincronización y el ownership de cada estado deben diseñarse en la fase de arquitectura. El diagrama no autoriza una implementación prematura.

### Arquitectura física objetivo aceptada

```mermaid
flowchart LR
    J[Jetson] --> E[Edge de alto nivel]
    E --> A[Arduino único]
    A --> S[Todos los sensores<br/>incluido ultrasónico]
    A --> X[Todos los actuadores]
```

Jetson gestiona conectividad, sincronización/offline, cámara, observabilidad y runtime de alto nivel. Arduino gestiona I/O físico, safety de bajo nivel y protocolo. PoolKit/ESP y GPIO directo de Raspberry no se conservan por defecto.

### Flujo conceptual futuro de comandos

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API / Domain
    participant DB as Command store
    participant MQ as MQTT
    participant E as Edge
    participant A as Arduino
    C->>API: intención autorizada
    API->>DB: command con ID/expiration
    API->>MQ: publicar command
    MQ->>E: entregar
    E->>A: protocolo físico versionado
    A-->>E: ACK accepted / completed o ERROR
    E-->>API: estado/reportado
    API-->>C: estado convergente
```

**CONTRATO DEFINITIVO PENDIENTE:** command/correlation IDs, QoS, topics, retained policy, deduplicación, retries, expiration, ACK stages, reported state y offline reconciliation.

### Flujo de Automation objetivo

```mermaid
flowchart LR
    AE[Automation Engine] --> DS[Domain Services]
    DS --> AC[(actuator_commands)]
    AC --> HE[Hardware / Edge]
    HE --> AR[Arduino]
```

Automation define intención futura/recurrente; `actuator_commands` representa cada orden concreta. El engine no escribe serial. Hardware no decide calendarios. Manual dosing usa servicios comunes y permanece disponible.

### Fronteras de seguridad y operación

- Clientes → API autenticada/autorizada; nunca DB directa.
- API/DB/MQTT en universidad con TLS, permisos mínimos, firewall y backups.
- Edge autentica dispositivo, tolera offline y deduplica comandos.
- Estado físico procede de confirmación; sensor ausente no equivale a cero.
- Cámara requiere autenticación y lifecycle seguro.
- Observabilidad y calidad de datos preceden Smart Rules avanzadas y ML.

## Discrepancias pendientes de decisión

- Existe una API legacy y MQTT directo en Web/Mobile, mientras la API central y el flujo unificado siguen planeados.
- Desktop contiene acceso físico local y scheduler legacy, mientras el objetivo mueve el runtime físico a Edge y separa calendario.
- El firmware README nombra un sketch sanitizado diferente al nombre real del archivo.
- No hay evidencia de infraestructura universidad desplegada en estos repositorios.
