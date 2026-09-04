# HydroBox — Estado actual

Actualizado: **2026-09-04**

## Repositorios y Git

| Repo | Rama | HEAD | Working tree |
|---|---|---|---|
| Desktop — `Valenciaadev/HydroponicSystem` | `feature/db-v2` | `ed246d924bed172de437e1c62a0246456bd8edc7` | `M main.py` |
| Web — `Luisgabrielmancillas/HydroBoxWeb` | `feature-valencia` | `dfc7741a23ed40ce561445183086189be3b3acd0` | limpio |
| Mobile — `Alexis-Dev3loper/HydroBox` | `feature-valencia` | `2779cc591ff9e833407f67e22619227fa6005476` | limpio |

## No tocar

`Desktop/main.py` contiene exactamente dos cambios locales preexistentes de prueba de hardware:

- `DEFAULT_ENVIRONMENT_SERIAL_PORT`: `/dev/ttyACM0` → `/dev/ttyUSB0`.
- `poolkit_port`: `/dev/ttyUSB0` → `/dev/ttyUSB99`.

Son **TEMPORALES**. `/dev/ttyUSB99` es artificial. No revertir, stagear, commitear, normalizar ni convertirlos en configuración final.

`Firmware/` y `Legacy-Reference/` son solo lectura en la etapa actual. No ejecutar Edge legacy ni modificar sketches.

## Última fase terminada

Desktop DB v2 Domains 1–6 — **IMPLEMENTADO**:

1. Telemetry
2. Crop cycles
3. Sensors/ranges
4. Users/authentication
5. Actuators/commands
6. Nutrients/dosing

## Fase actual

Domain 7 — Automation & Scheduling — **EN DISEÑO; NO IMPLEMENTADO**.

- 4.0A Audit: **COMPLETA** según el contexto de continuidad.
- 4.0B Functional Design: **EN PROCESO**.
- 4.0C Relational Design y siguientes: **PENDIENTES**.
- No existen artefactos `AutomationRepository`, `AutomationService`, `AutomationEngine`, `AutomationView` ni tablas Automation.

## Subfase exacta y siguiente acción

Abrir una sesión de **AUDIT/DESIGN de Domain 7**, sin modificar SQL:

1. formalizar la auditoría de `database/scripts/install/install-core.ps1`, `database/scripts/verify/verify-core.ps1` y `database/scripts/verify/verify-fresh-install.ps1`;
2. incorporar que fresh install procesa inicialización, tablas, funciones, procedimientos, triggers, vistas, catálogos y seeds en orden de nombre;
3. terminar el diseño relacional e invariantes de Automation, incluidos upgrade y fresh install;
4. presentar el diseño antes de crear migration 003 o cualquier tabla.

La auditoría de continuidad del 2026-09-04 leyó los scripts y confirmó su orden, pero no cerró 4.0B ni diseñó/implementó Domain 7.

## Verificaciones de esta etapa

- Git real, remotos, ramas, HEAD, últimos cinco commits y working trees de los tres repos.
- Diff exacto de `Desktop/main.py`: solo los dos puertos temporales esperados.
- Inventario estático de tecnologías, dependencias, configuración, source, tests, migraciones y DB.
- Lectura de scripts Core, README de firmware, candidato Arduino y estructura Edge legacy.
- No se instalaron dependencias; no se ejecutaron apps, servicios, firmware, MariaDB, migraciones ni tests de aplicación/DB.

La última consulta MariaDB previa falló porque `127.0.0.1:3306` no escuchaba. **No es evidencia de corrupción de DB.**

## Observaciones abiertas

- Desktop README conserva datos de rama/transición DB desactualizados.
- `HydroBoxHardwareThread` aún contiene PoolKit, GPIO ultrasónico y scheduler legacy.
- Web usa esquema/API legacy; sus rutas API no muestran middleware de autenticación y falta `.env.example` aunque el README lo requiere.
- Web contiene tres archivos raíz vacíos versionados: `Admin,`, `admin@local.test,` y `true`.
- Mobile guarda actualmente `passwordPlain` en Room y usa API/MQTT fijos; MQTT usa puerto 1883 sin TLS.
- Los tests Desktop son SQL (15 integridad + 1 schema); no hay tests Python detectados. Web tiene 11 tests Pest/PHPUnit. Mobile solo tiene dos tests de ejemplo.
- El nombre real del firmware legacy no incluye `_sanitized`, aunque su contenido sensible visible usa placeholders.

## Orden inmediato después de Domain 7

Todo lo siguiente es **PLANNED / PENDIENTE**:

1. retirar completamente el scheduler legacy correspondiente;
2. ejecutar Desktop Consolidation / Hardening;
3. consolidar contratos y documentación;
4. crear un baseline estable del Desktop;
5. generar backlog, Epics y GitHub Issues;
6. repartir trabajo entre el equipo;
7. iniciar Edge + Arduino + integración con Desktop como siguiente núcleo técnico.
