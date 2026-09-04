# HydroBox — Estado actual

Actualizado: **2026-09-04**

## Repositorios y Git

| Repo | Rama | HEAD | Working tree |
|---|---|---|---|
| Desktop — `Valenciaadev/HydroponicSystem` | `feature/db-v2` | `12fa218` | `M main.py` preexistente + Core v3 en progreso |
| Web — `Luisgabrielmancillas/HydroBoxWeb` | `feature-valencia` | `ad7ca7d` | limpio |
| Mobile — `Alexis-Dev3loper/HydroBox` | `feature-valencia` | `2e03121` | limpio |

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

Domain 7 — Automation & Scheduling — **EN IMPLEMENTACIÓN**.

- 4.0A Audit: **COMPLETA** según el contexto de continuidad.
- 4.0B Functional/Relational Design: **COMPLETA** (`12fa218`).
- 4.0C Core schema v3: **EN PROCESO; DRAFT SIN VALIDACIÓN DINÁMICA**.
- No existen artefactos `AutomationRepository`, `AutomationService`, `AutomationEngine`, `AutomationView` ni tablas Automation.

## Subfase exacta y siguiente acción

Restaurar primero el toolchain local y validar el draft Core v3:

1. hacer disponible Docker con MariaDB 10.6.23, sin tocar `hydrophonic_sys` ni la DB DEV persistente;
2. ejecutar `& .\database\scripts\verify\verify-core.ps1` desde Desktop;
3. corregir únicamente errores del draft v3 hasta validar fresh install, 22 tests de integridad y upgrade aislado v2→v3;
4. revisar/stagear explícitamente los artefactos DB (nunca `main.py`) y crear el commit local de Core schema v3;
5. continuar con `AutomationRepository` y tests Python después de restaurar `.venv` Python 3.10.

## Verificaciones de esta etapa

- Git real, remotos, ramas, HEAD, últimos cinco commits y working trees de los tres repos.
- Diff exacto de `Desktop/main.py`: solo los dos puertos temporales esperados.
- Inventario estático de tecnologías, dependencias, configuración, source, tests, migraciones y DB.
- Lectura de scripts Core, README de firmware, candidato Arduino y estructura Edge legacy.
- Diseño funcional/relacional aceptado y registrado en `AUTOMATION_DESIGN.md` y DEC-025/028/029/030.
- Draft Core v3 creado: cuatro tablas, migration 003, schema version 3, siete tests nuevos y verificadores fresh/upgrade.
- `git diff --check`: OK.
- Parse estático de los tres scripts PowerShell de verificación: OK.
- Docker/MariaDB: **NO EJECUTADO**; el CLI Windows `docker` no existe en `PATH` ni en las rutas estándar inspeccionadas. WSL conserva `docker-desktop`, pero su propio wrapper rechaza invocación directa y solicita usar el CLI del host.
- Tests Python: **NO EJECUTADOS**; `.venv\Scripts\python.exe` apunta a un Python 3.10.11 base que ya no existe y no hay `python`/`py` disponible en `PATH`.

La última consulta MariaDB previa falló porque `127.0.0.1:3306` no escuchaba. **No es evidencia de corrupción de DB.**

## Observaciones abiertas

- Desktop README conserva datos de rama/transición DB desactualizados.
- `HydroBoxHardwareThread` aún contiene PoolKit, GPIO ultrasónico y scheduler legacy.
- Core v3 permanece sin commit y no debe considerarse validado hasta completar la batería MariaDB aislada.
- El entorno Desktop requiere restaurar el CLI Windows de Docker y el Python 3.10 base de `.venv`; no se sustituyó por Python global.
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
