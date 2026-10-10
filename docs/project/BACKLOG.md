# HydroBox — Backlog maestro y plan de issues

Actualizado: **2026-09-27**

Estado: **FASE 8C — IMPLEMENTADA / OLA 1 PUBLICADA Y DETALLADA**

Este documento transforma `ROADMAP.md`, `CONTRACTS.md` y los riesgos auditados
en unidades de trabajo trazables. No acepta contratos pendientes ni sustituye
las decisiones que requieren HARD GATE.

## 1. Convenciones

### Prioridad

- **P0 — Blocker/seguridad:** bloquea el siguiente núcleo o evita una práctica insegura.
- **P1 — Alta:** necesaria para completar el track activo.
- **P2 — Media:** necesaria para operación integral, después de sus dependencias.
- **P3 — Diferida:** no iniciar hasta cumplir precondiciones expresas.

### Tamaño

- **S:** hasta una unidad corta y aislada.
- **M:** varios archivos/pruebas dentro de un componente.
- **L:** subfase completa o contrato compartido.
- **XL:** Epic multi-subfase o integración cross-repo.
- **XXL:** programa tardío que debe descomponerse antes de comenzar.

### Estado de publicación

- **WAVE 1:** publicar como issue de coordinación/inicio inmediato.
- **LOCAL:** conservar aquí hasta que sus dependencias permitan refinarlo.
- **GATED:** requiere decisión, hardware, deployment o secreto antes de ejecutar
  la parte bloqueada; documentar/diseñar sigue permitido.

Los owners son tracks propuestos, no asignaciones personales. No se infieren
responsables por autoría Git.

## 2. Secuencia de dependencias

```mermaid
flowchart LR
    SEC[Edge containment] --> ADR[Architecture decisions]
    ADR --> ER[Edge runtime]
    ADR --> FW[Arduino + protocol]
    ER --> ACK[ACK/reported state]
    FW --> ACK
    ACK --> INT[Desktop/Edge/Arduino integration]
    INT --> SYNC[Sync/offline]
    ADR --> API[API v1]
    API --> WEB[Web migration]
    API --> MOB[Mobile migration]
    SYNC --> ECO[Ecosystem integration]
    WEB --> ECO
    MOB --> ECO
    ECO --> OPS[UX/observability/alerts/security]
    OPS --> RULES[Smart Rules]
    OPS --> PILOT[Pilot operation]
    PILOT --> DATA[Data quality/dataset]
    DATA --> ML[ML/IA]
```

## 3. Epics de portafolio

| ID | Epic | Fases | Tracker | P | Tamaño | Depende de | Publicación |
|---|---|---:|---|---|---|---|---|
| `HD-E01` | Edge + Arduino + Desktop | 9–16 | Desktop | P0 | XL | Baseline `f7d9f5f` | WAVE 1 |
| `HD-E02` | Sync y operación distribuida | 17 | Desktop | P1 | XL | `HD-010` | WAVE 2 |
| `WB-E01` | API central + infraestructura + Web | 18–20 | Web | P0 | XL | `HD-003` | WAVE 1 |
| `MB-E01` | Mobile sobre API central | 21 | Mobile | P0 | XL | `WB-002` | WAVE 1 |
| `HD-E03` | Distribución Desktop Linux | 22 | Desktop | P2 | XL | `HD-010` | WAVE 2 |
| `HD-E04` | Ecosistema operacional | 23–28 | Desktop/coordinador | P1 | XXL | `HD-E02`, `WB-E01`, `MB-E01` | WAVE 2 |
| `HD-E05` | Smart Rules deterministas | 29 | Desktop/coordinador | P2 | XL | `HD-014`, `HD-015` | WAVE 2 |
| `HD-E06` | Calidad, piloto y operación | 30–35 | Desktop/coordinador | P2 | XXL | `HD-E04` | WAVE 2 |
| `HD-E07` | Datos y ML/IA predictiva | 36–40 | Desktop/coordinador | P3 | XXL | operación real suficiente | WAVE 2 |
| `HD-E08` | Regresión y deployment final | 41–42 | Desktop/coordinador | P2 | XXL | `HD-E07` | WAVE 2 |

## 4. Issues Desktop/coordinador

### Ola 1

| ID | Título | Fase | P | Tamaño | Owner propuesto | Depende de | Criterio de aceptación resumido |
|---|---|---:|---|---|---|---|---|
| `HD-001` | Contener y sanitizar la referencia Edge legacy | 9 | P0 | M | Edge/Security | — | Inventario sin secretos; riesgos/dependencias/config documentados; prohibición de ejecutar legacy; plan de rotación sin usar credenciales reales. |
| `HD-002` | Decidir ownership y ubicación versionada de Edge/Firmware | 9–10 | P0 | S | Architecture | `HD-001` | Propuesta compara opciones sin crear cuarto repo; decisión del usuario registrada antes de mover/copiar código. |
| `HD-003` | Diseñar arquitectura Edge↔Desktop↔ecosistema | 10 | P0 | L | Architecture | `HD-001`, `HD-002` | ADRs propuestos para source of truth, ownership serial, API/MQTT, offline y lifecycle; ningún contrato ambiguo se marca Accepted sin gate. |
| `HD-004` | Diseñar runtime Edge reproducible para Jetson | 11 | P1 | L | Edge | `HD-003` | Layout, procesos, config por entorno, health, reconexión, logs y estrategia de pruebas/mocks definidos; no reutiliza `.venv` legacy. |
| `HD-005` | Auditar I/O y preparar plan del Arduino único | 12 | P0 | L | Firmware/Hardware | `HD-003` | Matriz sensor/actuador/capacidad, gaps y wiring por verificar; PoolKit/GPIO excluidos del objetivo; no se asume pinout ni se flashea. |
| `HD-006` | Especificar protocolo físico versionado v1 | 13 | P0 | L | Edge/Firmware | `HD-003`, `HD-005` | Frames/versionado, IDs, ACK accepted/completed, ERROR, timeout, retry, dedupe, expiry, heartbeat, watchdog y `ALL_OFF` documentados y testables. |
| `HD-007` | Implementar Edge moderno con simuladores | 11 | P1 | XL | Edge | `HD-004`, `HD-006` | Runtime instalable en entorno DEV, adaptadores serial/MQTT aislados, reconexión y health probados sin hardware; secretos solo por config externa. |
| `HD-008` | Implementar firmware Arduino consolidado | 12–13 | P1 | XL | Firmware | `HD-005`, `HD-006` | Sensores/actuadores/ultrasónico integrados por interfaces verificables; arranque seguro, watchdog y pruebas de protocolo; flash real queda GATED. |
| `HD-009` | Implementar ACK y reported state end-to-end | 14 | P0 | L | Edge/Desktop | `HD-006`, `HD-007`, `HD-008` | `sent != ACK`; command UUID correlacionado; accepted/completed/error/timeout actualizan historial y `reported_state` solo con evidencia. |
| `HD-010` | Integrar Desktop con Edge y retirar acceso físico transicional | 16 | P0 | XL | Desktop/Edge | `HD-007`, `HD-009` | Desktop usa adapter Edge testeado; Automation/manual dosing conservan servicios; PoolKit/GPIO/serial directo quedan retirados con regresión. |
| `HD-011` | Crear harness de contratos y simulación end-to-end | 13–16 | P1 | L | QA/Integration | `HD-006`, `HD-009` | Fixtures versionados cubren telemetry, commands, retry/dedupe, disconnect y errores; ejecutable sin hardware ni servicios productivos. |
| `HD-028` | Consolidar base visual Desktop y UX Automation | 16A | P1 | L | Desktop/UX | `HD-010` | Tema global, reglas en tarjetas, formulario condicional y estados vacíos no modales validados sin cambiar contratos de dominio. |

### Backlog posterior

| ID | Título | Fase | P | Tamaño | Owner propuesto | Depende de | Criterio de aceptación resumido |
|---|---|---:|---|---|---|---|---|
| `HD-012` | Diseñar y activar sync/offline/outbox | 17 | P1 | XL | Edge/Desktop/API | `HD-010`, `WB-002` | Ownership, eventos/versiones, retry, idempotencia, orden, conflictos y retención definidos; productor/consumidor probados con desconexiones. |
| `HD-013` | Calibrar bombas, sensores y nivel | 15 | P1 | L | Hardware/QA | `HD-008`, `HD-009` | Procedimiento, unidades, incertidumbre, persistencia de calibración y criterios de seguridad documentados; ejecución física GATED. |
| `HD-027` | Integrar Desktop, Web, Mobile, Server y Edge | 23 | P1 | XL | Integration | `HD-012`, `WB-006`, `MB-006` | El spine publicado opera sobre contratos compatibles/versionados; pruebas cubren auth, telemetría, comandos, dosing, Automation disponible, offline/sync y errores sin adapters implícitos. |
| `HD-014` | Implementar UX de health/freshness/comandos | 24 | P1 | L | Desktop/UX | `HD-009`, `HD-010`, `HD-027` | UI distingue unknown/online/offline/stale y desired/sent/ACK/reported con errores comprensibles y tests. |
| `HD-015` | Unificar auditoría y observabilidad | 25 | P1 | XL | Platform/QA | `HD-010`, `HD-012`, `WB-007` | Correlation IDs, logs estructurados, métricas, health e historiales permiten rastrear sensor/comando extremo a extremo sin secretos. |
| `HD-016` | Implementar alertas y notificaciones | 26 | P2 | XL | Domain/Clients | `HD-014`, `HD-015` | Casos out-of-range, stale, offline, timeout, dosing y Automation tienen dedupe, severidad, ACK de usuario y tests. |
| `HD-017` | Hardening integral del ecosistema | 27 | P0 | XL | Security | `HD-015`, `WB-005`, `MB-002` | Threat model, authn/authz, TLS, permisos, dependencias, DB/MQTT/cámara, backups y auditoría revisados; hallazgos trazados. |
| `HD-018` | Endurecer cámara y streaming | 28 | P2 | XL | Edge/Web/Mobile | `HD-007`, `WB-002` | Lifecycle/reconnect/cleanup, auth, autorización y transporte seguro probados; sin stream público por defecto. |
| `HD-019` | Implementar Smart Rules deterministas | 29 | P2 | XL | Domain/Edge | `HD-014`, `HD-015`, `HD-016` | Reglas con hysteresis, debounce, cooldown, prioridad/conflictos y safety; crean commands y nunca escriben serial directamente. |
| `HD-020` | Empaquetar Desktop como aplicación Linux | 22 | P2 | XL | Desktop/Release | `HD-010` | Instalación, menú, icono, launcher, config, logs, actualización y desinstalación validados sin venv manual. |
| `HD-021` | Validar Responsive/HiDPI multiplataforma | 30 | P3 | L | Desktop/UX | `HD-020` | Matriz 1366×768–4K y 100–200% en Windows/Linux/Jetson con defectos y criterios de aceptación cerrados. |
| `HD-022` | Cerrar pulido, documentación y testing integral | 31, 32, 33, 34 | P2 | XXL | QA/Docs | `HD-E04`, `HD-020` | Deuda priorizada, manuales, unit/integration/contract/HIL/security y aceptación end-to-end completados. |
| `HD-023` | Ejecutar deployment piloto y operación estable | 35 | P1 | XL | Operations | `HD-022` | Deployment autorizado, runbook, SLOs, incidentes/mantenimiento y periodo operativo suficiente registrados. Deployment real GATED. |
| `HD-024` | Evaluar calidad de datos y dataset histórico | 36 | P2 | XL | Data/QA | `HD-015`, `HD-023` | Freshness, faltantes, outliers, procedencia, timestamps, cobertura, sesgos y etiquetas evaluados; dataset aceptado o rechazado con evidencia. |
| `HD-025` | Investigar, entrenar y validar ML/IA predictiva | 37, 38, 39, 40 | P3 | XXL | Data/ML | `HD-024` aceptado | Caso de uso, baseline, features, particiones, reproducibilidad, robustez y safety validados; inferencia solo vía Domain Services. |
| `HD-026` | Ejecutar regresión y operación final | 41, 42 | P2 | XXL | QA/Operations | `HD-025` | Regresión/safety final y deployment autorizado reproducible, monitoreado, mantenible y documentado. |

## 5. Issues Web/Backend

| ID | Título | Fase | P | Tamaño | Owner propuesto | Depende de | Publicación | Criterio de aceptación resumido |
|---|---|---:|---|---|---|---|---|---|
| `WB-001` | Crear baseline reproducible del Web legacy | 18 | P0 | M | Web/QA | — | WAVE 1 | Instalación/test documentados sin secretos; ausencia de `.env.example` y stored procedures versionados resuelta o declarada; contratos legacy congelados. |
| `WB-002` | Diseñar API central v1 y seguridad | 18 | P0 | L | API/Architecture | `HD-003`, `WB-001` | WAVE 1 | OpenAPI, versionado, errors, authn/authz, roles, UUIDs, timestamps y compatibilidad aprobados antes de implementar. |
| `WB-003` | Implementar API v1 de catálogos, ciclos y telemetría | 18 | P1 | XL | API | `WB-002` | WAVE 2 | Usa keys/UUID/UTC canónicos, paginación/validación, idempotencia donde aplica y contract tests. |
| `WB-004` | Implementar API v1 de commands, dosing y Automation | 18 | P1 | XL | API | `WB-002`, `HD-009` | WAVE 2 | No fake ACK; manual dosing permanece; permisos, expiry, estados e historial cubiertos por tests. |
| `WB-005` | Diseñar infraestructura reproducible del servidor universidad | 19 | P0 | XL | Platform/Security | `WB-002` | WAVE 1 | Topología Web/API/DB/MQTT, TLS, firewall, backups, logs, DNS, secretos y recovery definidos; deployment real GATED. |
| `WB-006` | Migrar Web fuera del esquema y procedures legacy | 20 | P1 | XL | Web/API | `WB-003`, `WB-004` | WAVE 2 | Views/controladores consumen dominio v1; adapter temporal explícito; no IDs numéricos como identidad compartida; tests de regresión. |
| `WB-007` | Implementar transporte MQTT seguro y trazable | 18–19 | P1 | XL | API/Platform | `HD-003`, `WB-005` | COMPLETADO LOCAL / DEPLOYMENT GATED | Topics/payloads versionados, auth/TLS, ACL, QoS, dedupe/correlation y telemetría de fallos probados. |
| `WB-008` | Integrar UX Web de comandos, Automation, alertas y cámara | 20, 24–28 | P2 | XL | Web/UX | `WB-004`, `WB-006`, `HD-016`, `HD-018` | WAVE 2 | UI refleja lifecycle real, permisos y errores; no confirma por publish; pruebas feature/browser pertinentes. |
| `WB-009` | Endurecer tests, observabilidad y seguridad Web/API | 25, 27, 31–34 | P1 | XL | Web/QA/Security | `WB-003`–`WB-008` | WAVE 2 | Unit/feature/contract/security, logs correlacionados, dependency audit y runbooks pasan criterios acordados. |

## 6. Issues Mobile

| ID | Título | Fase | P | Tamaño | Owner propuesto | Depende de | Publicación | Criterio de aceptación resumido |
|---|---|---:|---|---|---|---|---|---|
| `MB-001` | Crear baseline reproducible y tests Mobile | 21 | P0 | M | Mobile/QA | — | WAVE 1 | Build/tests reproducibles, entornos configurables y comportamiento API/MQTT legacy documentado sin secretos. |
| `MB-002` | Eliminar persistencia de password y diseñar sesión segura | 21, 27 | P0 | L | Mobile/Security | `WB-002`, `MB-001` | WAVE 1 | `passwordPlain` deja de persistirse; token lifecycle/secure storage/logout/expiry/error se prueban; no credenciales en logs. |
| `MB-003` | Migrar cliente a API v1 y keys canónicas | 21 | P0 | L | Mobile/API | `WB-002`, `WB-003` | WAVE 2 | Base URL por entorno, auth, DTOs versionados y `crop_key`/sensor keys sin dependencia de IDs legacy; contract tests. |
| `MB-004` | Retirar control MQTT directo y mostrar lifecycle real | 21 | P0 | XL | Mobile/Commands | `WB-004`, `HD-009`, `MB-003` | WAVE 2 | Commands pasan por API; UI distingue requested/sent/ACK/failed/expired/reported; no actualiza estado por publish local. |
| `MB-005` | Migrar cultivos, telemetría, unidades y tiempo | 21 | P1 | L | Mobile/Domain | `MB-003` | WAVE 2 | Corrige cruce Rúcula/Acelga, elimina duraciones no canónicas, nivel usa unidad/transformación aceptada y timestamps timezone-aware. |
| `MB-006` | Implementar offline/cache y manejo de errores | 17, 21 | P1 | L | Mobile/Data | `HD-012`, `MB-003` | WAVE 2 | Política de cache/freshness/retry/conflicto explícita, estados offline visibles y tests de reconexión. |
| `MB-007` | Integrar Automation, alertas, health e historial | 21, 24–26 | P2 | XL | Mobile/UX | `MB-004`, `HD-014`, `HD-016` | WAVE 2 | Pantallas consumen API autorizada y representan estados/errores reales con pruebas Compose. |
| `MB-008` | Integrar cámara segura | 21, 28 | P2 | L | Mobile/Media | `HD-018`, `MB-003` | WAVE 2 | Stream autenticado, lifecycle/background/errores y permisos probados; sin endpoint público fijo. |
| `MB-009` | Endurecer release, accesibilidad, seguridad y regresión | 27, 30–34 | P1 | XL | Mobile/QA | `MB-002`–`MB-008` | WAVE 2 | Unit/UI/contract/security, dependency audit, accesibilidad, configuración release y documentación cumplen matriz acordada. |

## 7. Cobertura remota del roadmap — PUBLICADA

El 2026-09-06 se completó la materialización del backlog: **56 issues** entre
los tres repositorios, 37 de ellas añadidas en la segunda ola. Cubren todas las
fases 9–42 y la Fase 16A adelantada. Permanecen sin assignee, milestone ni fecha
inventada. Cada issue nueva incluye objetivo, dependencias, guía específica,
entregables, criterios, verificación, handoff y hard gates.

### Mapa GitHub

| ID | Issue remoto |
|---|---|
| `HD-E01` | [Desktop #5](https://github.com/Valenciaadev/HydroponicSystem/issues/5) |
| `HD-001` | [Desktop #6](https://github.com/Valenciaadev/HydroponicSystem/issues/6) |
| `HD-002` | [Desktop #7](https://github.com/Valenciaadev/HydroponicSystem/issues/7) |
| `HD-003` | [Desktop #8](https://github.com/Valenciaadev/HydroponicSystem/issues/8) |
| `HD-004` | [Desktop #9](https://github.com/Valenciaadev/HydroponicSystem/issues/9) |
| `HD-005` | [Desktop #10](https://github.com/Valenciaadev/HydroponicSystem/issues/10) |
| `HD-006` | [Desktop #11](https://github.com/Valenciaadev/HydroponicSystem/issues/11) |
| `HD-007` | [Desktop #12](https://github.com/Valenciaadev/HydroponicSystem/issues/12) |
| `HD-008` | [Desktop #13](https://github.com/Valenciaadev/HydroponicSystem/issues/13) |
| `HD-009` | [Desktop #14](https://github.com/Valenciaadev/HydroponicSystem/issues/14) |
| `HD-010` | [Desktop #15](https://github.com/Valenciaadev/HydroponicSystem/issues/15) |
| `HD-011` | [Desktop #16](https://github.com/Valenciaadev/HydroponicSystem/issues/16) |
| `HD-012` | [Desktop #17](https://github.com/Valenciaadev/HydroponicSystem/issues/17) |
| `HD-013` | [Desktop #18](https://github.com/Valenciaadev/HydroponicSystem/issues/18) |
| `HD-014` | [Desktop #19](https://github.com/Valenciaadev/HydroponicSystem/issues/19) |
| `HD-015` | [Desktop #20](https://github.com/Valenciaadev/HydroponicSystem/issues/20) |
| `HD-016` | [Desktop #21](https://github.com/Valenciaadev/HydroponicSystem/issues/21) |
| `HD-017` | [Desktop #22](https://github.com/Valenciaadev/HydroponicSystem/issues/22) |
| `HD-018` | [Desktop #23](https://github.com/Valenciaadev/HydroponicSystem/issues/23) |
| `HD-019` | [Desktop #24](https://github.com/Valenciaadev/HydroponicSystem/issues/24) |
| `HD-020` | [Desktop #25](https://github.com/Valenciaadev/HydroponicSystem/issues/25) |
| `HD-021` | [Desktop #26](https://github.com/Valenciaadev/HydroponicSystem/issues/26) |
| `HD-022` | [Desktop #27](https://github.com/Valenciaadev/HydroponicSystem/issues/27) |
| `HD-023` | [Desktop #28](https://github.com/Valenciaadev/HydroponicSystem/issues/28) |
| `HD-024` | [Desktop #29](https://github.com/Valenciaadev/HydroponicSystem/issues/29) |
| `HD-025` | [Desktop #30](https://github.com/Valenciaadev/HydroponicSystem/issues/30) |
| `HD-026` | [Desktop #31](https://github.com/Valenciaadev/HydroponicSystem/issues/31) |
| `HD-027` | [Desktop #32](https://github.com/Valenciaadev/HydroponicSystem/issues/32) |
| `HD-028` | [Desktop #33](https://github.com/Valenciaadev/HydroponicSystem/issues/33) |
| `HD-E02` | [Desktop #34](https://github.com/Valenciaadev/HydroponicSystem/issues/34) |
| `HD-E03` | [Desktop #35](https://github.com/Valenciaadev/HydroponicSystem/issues/35) |
| `HD-E04` | [Desktop #36](https://github.com/Valenciaadev/HydroponicSystem/issues/36) |
| `HD-E05` | [Desktop #37](https://github.com/Valenciaadev/HydroponicSystem/issues/37) |
| `HD-E06` | [Desktop #38](https://github.com/Valenciaadev/HydroponicSystem/issues/38) |
| `HD-E07` | [Desktop #39](https://github.com/Valenciaadev/HydroponicSystem/issues/39) |
| `HD-E08` | [Desktop #40](https://github.com/Valenciaadev/HydroponicSystem/issues/40) |
| `WB-E01` | [Web #1](https://github.com/Luisgabrielmancillas/HydroBoxWeb/issues/1) |
| `WB-001` | [Web #2](https://github.com/Luisgabrielmancillas/HydroBoxWeb/issues/2) |
| `WB-002` | [Web #3](https://github.com/Luisgabrielmancillas/HydroBoxWeb/issues/3) |
| `WB-005` | [Web #4](https://github.com/Luisgabrielmancillas/HydroBoxWeb/issues/4) |
| `WB-003` | [Web #5](https://github.com/Luisgabrielmancillas/HydroBoxWeb/issues/5) |
| `WB-004` | [Web #6](https://github.com/Luisgabrielmancillas/HydroBoxWeb/issues/6) |
| `WB-006` | [Web #7](https://github.com/Luisgabrielmancillas/HydroBoxWeb/issues/7) |
| `WB-007` | [Web #8](https://github.com/Luisgabrielmancillas/HydroBoxWeb/issues/8) |
| `WB-008` | [Web #9](https://github.com/Luisgabrielmancillas/HydroBoxWeb/issues/9) |
| `WB-009` | [Web #10](https://github.com/Luisgabrielmancillas/HydroBoxWeb/issues/10) |
| `MB-E01` | [Mobile #1](https://github.com/Alexis-Dev3loper/HydroBox/issues/1) |
| `MB-001` | [Mobile #2](https://github.com/Alexis-Dev3loper/HydroBox/issues/2) |
| `MB-002` | [Mobile #3](https://github.com/Alexis-Dev3loper/HydroBox/issues/3) |
| `MB-003` | [Mobile #4](https://github.com/Alexis-Dev3loper/HydroBox/issues/4) |
| `MB-004` | [Mobile #5](https://github.com/Alexis-Dev3loper/HydroBox/issues/5) |
| `MB-005` | [Mobile #6](https://github.com/Alexis-Dev3loper/HydroBox/issues/6) |
| `MB-006` | [Mobile #7](https://github.com/Alexis-Dev3loper/HydroBox/issues/7) |
| `MB-007` | [Mobile #8](https://github.com/Alexis-Dev3loper/HydroBox/issues/8) |
| `MB-008` | [Mobile #9](https://github.com/Alexis-Dev3loper/HydroBox/issues/9) |
| `MB-009` | [Mobile #10](https://github.com/Alexis-Dev3loper/HydroBox/issues/10) |

### Verificación fase → issue

| Fase(s) | Cobertura remota principal |
|---|---|
| 9–16 | HD-E01 / HD-001–HD-011; Fase 15 física continúa en HD-013 |
| 16A | HD-028 |
| 17 | HD-E02 / HD-012; cliente Mobile en MB-006 |
| 18 | WB-E01 / WB-002–WB-004 y WB-007 |
| 19 | WB-005 y WB-007 |
| 20 | WB-006 y WB-008 |
| 21 | MB-E01 / MB-001–MB-009 |
| 22 | HD-E03 / HD-020 |
| 23 | HD-E04 / HD-027 |
| 24 | HD-014, WB-008 y MB-007 |
| 25 | HD-015, WB-009 y MB-007 |
| 26 | HD-016, WB-008 y MB-007 |
| 27 | HD-017, WB-009, MB-002 y MB-009 |
| 28 | HD-018, WB-008 y MB-008 |
| 29 | HD-E05 / HD-019 |
| 30 | HD-E06 / HD-021 y MB-009 |
| 31–34 | HD-022, WB-009 y MB-009 |
| 35 | HD-023 |
| 36 | HD-E07 / HD-024 |
| 37–40 | HD-025 |
| 41–42 | HD-E08 / HD-026 |

Las fases 0–8C ya estaban completadas antes de crear la ola de ejecución y se
conservan en historial/commits; no se fabricaron issues retroactivas para trabajo
cerrado. Todas las fases pendientes o gated tienen tracker remoto.

Los diez Epics contienen checklists enlazados a sus issues hijos. El estado
remoto se actualiza por cierre real, no se infiere de esta descripción.

Cada issue ejecutable contiene una guía específica con:

- preparación y verificación Git obligatorias;
- 7–9 pasos numerados y comprobables para su alcance concreto;
- entregables esperados;
- verificación mínima y rutas negativas;
- checklist de cierre/handoff;
- hard gates aplicables.

El usuario confirmó que los issues deben permanecer sin assignee hasta que el
equipo los reparta posteriormente. Esto no bloquea continuar por dependencias.

Estado de ejecución al 2026-09-27:

- `HD-E01` / Desktop #5: **COMPLETADO / CLOSED / SIMULATION ONLY**; todos los
  hijos #6–#16 están cerrados y la evidencia integrada está publicada en
  `feature/db-v2` hasta `1b803d8`. Hardware, calibración, HIL y deployment reales
  permanecen en fases/gates separados;
- `HD-001` / Desktop #6: **COMPLETADO** mediante auditoría read-only y matriz de
  contención en `EDGE_LEGACY_AUDIT.md`;
- `HD-002` / Desktop #7: **COMPLETADO**; el usuario aceptó Opción A y `DEC-031`
  asigna Edge/Firmware al repositorio coordinador como componentes aislados;
- `HD-003` / Desktop #8: **COMPLETADO**; el usuario aceptó conjuntamente
  `DEC-032`–`DEC-035` y desbloqueó `HD-004`;
- `HD-004` / Desktop #9: **DISEÑO COMPLETADO**; `EDGE_RUNTIME_DESIGN.md` y
  `DEC-036`–`DEC-038` definen el runtime reproducible, sin implementación ni
  deployment, y desbloquean la auditoría `HD-005`;
- `HD-005` / Desktop #10: **AUDIT/DESIGN COMPLETADO**; `ARDUINO_IO_AUDIT.md`
  cubre las doce keys físicas, contradicciones legacy, recursos/TBD y validación
  segura sin modificar firmware ni hardware; `HD-006` queda desbloqueado;
- `HD-006` / Desktop #11: **COMPLETADO / CONTRATO ACCEPTED**;
  `protocol/v1/` contiene especificación, golden fixtures, codec y simulador;
  `DEC-039`–`DEC-043` están Accepted y `HD-007` queda desbloqueado;
- `HD-007` / Desktop #12: **COMPLETADO / SIMULATION ONLY**; runtime Edge,
  SQLite, protocol port, session/commands/telemetry/sync, composition,
  MessageBus/API/Arduino fakes, reconexión, health y failure injection pasan
  su baseline. La extensión WB-007 añadió el adapter MQTT Paho y validó el
  transporte contra un broker efímero TLS/ACL; Linux/Jetson, broker institucional
  y adapters serial/HTTPS permanecen como trabajo posterior;
- `HD-008` / Desktop #13: **COMPLETADO / HOST-SIMULATED ONLY**; core C++17 de
  firmware, HAL, protocolo, commands, telemetría y safety pasan GCC con
  sanitizers y validación cruzada. Placa, drivers, wiring, flash y HIL siguen
  gated; la issue #13 está cerrada y `HD-009` queda desbloqueado;
- `HD-009` / Desktop #14: **COMPLETADO / END-TO-END SIMULADO**; el harness
  Edge↔Firmware real en host y la proyección Core separan sent, accepted,
  completed y STATE, con retry/idempotencia y regresión DB temporal. La issue
  #14 está cerrada y `HD-010` queda desbloqueado;
- `HD-010` / Desktop #15: **COMPLETADO / END-TO-END SIMULADO**; Desktop usa
  gateway Edge inyectable, Automation/manual dosing conservan comandos Core,
  telemetría preserva UUID/UTC/source/zero/missing y el flujo activo ya no
  importa serial, PoolKit, GPIO ni `HydroBoxHardwareThread`. Producción queda
  fail-closed; transporte real y hardware siguen gated;
- `HD-011` / Desktop #16: **COMPLETADO / SIMULATION ONLY**; un comando único
  ejecuta fixtures v1, Edge, firmware/peer C++ y Desktop/Core con timeout,
  imágenes locales, labels y cleanup. HD-012/Fase 17 pasa a AUDIT-DESIGN;
- `WB-001` / Web #2: **COMPLETADO / PUBLICADO** en `e4e03c2` + `1d42298`;
  instalación desde locks, entorno sanitizado, 186 PHP, 31 tests y build Vite;
- `WB-002` / Web #3: **DESIGN ACEPTADO / PUBLICADO / CLOSED** en `a740fc5` +
  `c8d7c5b`; OpenAPI, seguridad, errores, compatibilidad y ejemplos pasan sus
  contract tests;
- `WB-003` / Web #5: **IMPLEMENTADO / PUBLICADO / CLOSED** en
  `659f5a4` + `d69ba23`; once rutas de catálogos, ciclos y telemetría pasan
  87/87 tests Web, 939 assertions, lint PHP y build Vite;
- `WB-004` / Web #6: **IMPLEMENTADO / PUBLICADO / CLOSED** en
  Desktop `8dbd67d` y Web `b0b2b4a`; Core v4 añade intención durable de dosing
  y versión Automation, y la API conserva lifecycle/ETag sin fake ACK. Verificado
  con 25/25 SQL, 99/99 Python y 99/99 Web (1024 assertions);
- `WB-005` / Web #4: **DESIGN COMPLETADO / PUBLICADO / CLOSED** en Web
  `97f1786`; topología, TLS/firewall, mínimo privilegio,
  secretos, backup/restore, observabilidad y runbook están definidos sin
  manifests ni deployment real. Verificado con 103/103 Web (1056 assertions);
- `WB-006` / Web #7: **IMPLEMENTATION COMPLETE LOCALLY / PUBLICATION PENDING**;
  auditoría/diseño, Dashboard, Comparación, Notificaciones e Historial/PDF están
  publicados. Landing y Gestión de hortalizas quedaron implementados localmente
  en `c3d763e` + `9f28504` por `crop_key`, con autorización y transición atómica
  del ciclo. SCADA de lectura quedó en `8e12a19` + `95d80d2` con estados Core
  separados; las mutaciones quedaron en `45480fa` + `153bb06` mediante commands
  y dosing `pending`, sin MQTT/ACK/calibración Web. Verificado con 132/132 Web
  (1285 assertions). `8c76f22` elimina la última lectura legacy activa de
  Gestión de usuarios y `1df6039` documenta el manifiesto; sólo el retiro legacy
  continúa gated por Mobile y evidencia de cero consumidores;
- `HD-012`: **COMPLETADO LOCALMENTE / DEPLOYMENT GATED** en Web `aab53d0` y
  Desktop `84d83cb` + `acdce82`; contrato, stores, HTTPS, catch-up, retry,
  receipts, observabilidad y reconciliación cross-repo pasan la matriz aislada;
  Desktop #17 está **CLOSED** con evidencia publicada;
- `WB-007`: **COMPLETADO LOCALMENTE / DEPLOYMENT GATED** en Web `1d1129b` y
  Desktop/Edge `eb2a273`; publisher y subscriber reales pasan el harness
  MQTT 3.1.1 mTLS/ACL con persistencia, dedupe y casos negativos. El broker
  institucional, PKI real y deployment no están implementados;
- `HD-028`: **COMPLETADO / PUBLICADO** en `f27581a` y refinado en `c23950c`;
  base visual, Automation y
  estados vacíos probados y **CLOSED** como Desktop #33. Responsive/HiDPI
  integral permanece en HD-021;
- `HD-021`, baseline histórico: **BASELINE SOFTWARE PUBLICADO / CI VERDE / VALIDACIÓN REAL
  PENDIENTE** en `880d745`–`24d5607`; HiDPI Qt, formularios responsive sin
  scroll, Inicio adaptable, renderer/manifiesto, 170/170 tests y CI Linux
  `36376725105` amd64/arm64 están validados. La matriz gráfica real
  Windows/Linux/Jetson sigue abierta; ver
  `RESPONSIVE_HIDPI_VALIDATION.md`;
- `HD-021`, primera revisión histórica 2026-10-10: `89bdb2d` corrige el reporte real de 43
  capturas, con 178/178 Python, 42/42 SQL y renders Windows/Linux. El bloque
  permanece **LOCAL / REVISIÓN GENERAL PENDIENTE**, sin push/cierre; se detiene
  el avance hasta que el usuario revise. Trazabilidad:
  `DESKTOP_VISUAL_REVIEW_20261010.md`;
- `HD-021`, cierre 2026-10-10: **COMPLETADO / PUBLICADO / VERIFICADO**.
  #26 CLOSED; `f61704e` / `76f3302`, 200/200 Python y CI `38085836723`
  verde amd64/arm64 (43/43 UI instalada). DEC-079 acepta perfiles de uso
  1080p/2K y revisión Windows/Linux reportada; 1366/4K físicos excluidos.
  Hardware/HIL/JetPack/streaming no se atribuyen como validados por este cierre.
- `MB-001`: **COMPLETADO / PUBLICADO** en Mobile `9e4eef9`–`f4bb635`; CI
  `35002475731` y `35003103537` pasan 10/10 unit, lint y assemble; Mobile #2
  está **CLOSED**;
- `MB-002`: **COMPLETADO / VERIFICADO / PUBLICADO** en Mobile
  `86b7762`–`2e6cb0c`; CI `35036523635` pasa 29 tests, lint y assemble; Mobile
  #3 está **CLOSED**;
- `MB-003`: **COMPLETADO / VERIFICADO / PUBLICADO** en Mobile
  `b59726b`–`0b7f10c`; CI `35060435836` pasa 40/40 tests, lint y assemble,
  no quedan referencias activas a rutas/IDs de dominio legacy y Mobile #4 está
  **CLOSED**;
- `MB-004`: **COMPLETADO / VERIFICADO / PUBLICADO** en `2f8907f`–`92c9862`;
  elimina MQTT directo y representa commands/dosing por API sin fake ACK. CI
  `35081160677` pasa tests/lint/assemble y Mobile #5 está **CLOSED**;
- `MB-005`: **COMPLETADO / VERIFICADO / PUBLICADO** en
  `64d5566`–`1a1c594`; catálogo API gobierna duración/unidad/rango, cero y
  missing no se colapsan y freshness/hora local tienen tests. CI `35131675188`
  pasa test/lint/assemble y Mobile #6 está **CLOSED**;
- `MB-006`: **COMPLETADO / VERIFICADO / PUBLICADO** en
  `b6e5be7`–`6700725`; cache network-first scoped, restore offline read-only,
  retry/invalidation y estados live/cache/stale suman 55 tests en source.
  CI `35138093458` pasa test/lint/assemble y Mobile #7 está **CLOSED**;
- `MB-007`: **COMPLETADO / VERIFICADO / PUBLICADO** en
  `95f4e1a`–`4bf12e6`; CI `35811253177`, `35813115448` y `35814618710` están
  verdes. Editor, historial real y retirada de demos suman 66 tests en source.
  HD-016 añade en `378818d` alertas durables/cache y ACK humano online; el
  source suma 73 tests. CI `36112739068` pasa test/lint/assemble y Mobile #8
  está **CLOSED**;
- `HD-020`: **COMPLETADO / VERIFICADO / PUBLICADO** en `3bbc5c3`–`86b9da4`;
  CI `35835803417` valida `.deb` nativo `amd64`/`arm64`, launcher/menú/icono,
  XDG config/logs, lifecycle de paquete y smoke Qt/lock. Desktop #25 y Epic #35
  están **CLOSED**; JetPack/hardware físico no se infieren de CI ARM64;
- `HD-027`: **COMPLETADO / VERIFICADO / PUBLICADO**. `DEC-068` corrige la
  dependencia circular; CI unificada `35916704220` pasa seis pasos sobre
  Desktop `0ca56c9`, Web `6f986b8` y Mobile `0fa9ccd`, y conserva un artifact
  de evidencia v1 con `outcome=passed`. Desktop #32 está **CLOSED**; Epic #36
  sigue **OPEN** para HD-013–HD-018;
- `HD-014`: **COMPLETADO / VERIFICADO / PUBLICADO** en `18cceec` + `01019aa`.
  La UX Desktop separa gateway, health/freshness, desired/reported y lifecycle,
  conserva cero/missing, advierte timeout sin inventar terminal y bloquea
  mutaciones de Operator. Pasan 126/126 pruebas y CI `35944146180` está verde
  en amd64/arm64; Desktop #19 está **CLOSED**;
- `HD-016`: **COMPLETADO / VERIFICADO / PUBLICADO** en
  Desktop `0adcd2b`–`7ec4818`, Web `ac90b2b`–`25f7e41` y Mobile
  `378818d`–`0c8f450`. Core v6 pasa 39/39 integridad, Desktop 145/145 y Web
  focal 7/7; CI Desktop `36112737787` y Mobile `36112739068` están verdes;
  Desktop #21 y Mobile #8 están **CLOSED**;
- `HD-017`: **COMPLETADO / VERIFICADO / PUBLICADO**.
  Desktop `8c78b60`…`29d5421`, Web `56e40c0`…`0a36aa3` y Mobile `3f64c67`
  cubren threat model, guards/rate limits/headers, dependencias, permisos,
  cleartext, supply chain y runbook. `DEC-073` deja `/api/*` y
  `chatify/api/*` default-off con rollback explícito. CI Web `36226234286`,
  Mobile `36226234133`, Linux `36226228937` y ecosistema `36226692936` pasan;
  Desktop #22 está **CLOSED**;
- `HD-018` / `WB-008` / `MB-008`: **COMPLETADO / VERIFICADO / PUBLICADO** en
  Desktop/Edge `3f57e60`–`55e6a10`, Web `3af4c52`–`1f38eee` y Mobile
  `a301406`–`698dda9`. CI Web `36290575986`, Mobile `36290989457`, Linux
  `36290572707` y ecosistema `36290572717` pasan; Desktop #23, Web #9 y Mobile
  #9 están **CLOSED**. Media real, relay y Jetson continúan gated;
- `HD-019`: **COMPLETADO / VERIFICADO / PUBLICADO** en Desktop/Core/Edge
  `8850f26`–`9c3db2a` y Web `be7e19b`. CI Web `36348998650`, Linux
  `36348998846` e integración transversal `36349505082` pasan; Desktop #24 y
  Epic #37 están **CLOSED**;
- Desktop #18 y #27–#31, y sus Epics #34, #36 y #38–#40, están **OPEN /
  PLANNED**; Web #7–#8 y #10, y Mobile #10 conservan su estado remoto real. Con
  lo anterior todas las fases del roadmap poseen al menos una issue ejecutable
  y un tracker por repo;
- los issues permanecen sin assignee por indicación del usuario.

Cada issue remoto debe incluir:

- ID canónico en el título;
- estado **PLANNED / PENDIENTE**;
- prioridad, tamaño y owner-track propuesto;
- dependencias por ID y, después de publicar, links/números GitHub;
- contexto y alcance/no-alcance;
- criterios de aceptación;
- hard gates aplicables;
- referencia a la documentación canónica del repo Desktop.

No asignar personas, milestones ni fechas sin información confirmada. No crear
issues diferidos solo para replicar todas las filas: se materializan cuando sus
dependencias estén suficientemente definidas.

## 8. Reglas de ejecución

- Un issue cross-repo conserva un tracker coordinador y enlaza commits separados.
- API/MQTT/serial incompatibles requieren HARD GATE antes de Accepted/implementación.
- Diseño y simulación no autorizan deployment, secretos, flash ni hardware real.
- `CURRENT_STATE.md` identifica el siguiente issue listo; GitHub no sustituye la
  continuidad canónica.
- Al cerrar un issue se registran tests, commit(s), riesgos y dependencias
  desbloqueadas.
- Smart Rules no se mezcla con ML. `HD-025` permanece P3 hasta que `HD-024`
  demuestre un dataset operacional confiable.
