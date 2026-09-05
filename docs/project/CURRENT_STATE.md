# HydroBox — Estado actual

Actualizado: **2026-09-05**

## Repositorios y Git

| Repo | Rama | HEAD | Working tree |
|---|---|---|---|
| Desktop — `Valenciaadev/HydroponicSystem` | `feature/db-v2` | `4ca87c5` | `M AGENTS.md` y `M main.py`, ambos preexistentes/no incluidos |
| Web — `Luisgabrielmancillas/HydroBoxWeb` | `feature-valencia` | `ad7ca7d` | limpio |
| Mobile — `Alexis-Dev3loper/HydroBox` | `feature-valencia` | `2e03121` | limpio |

## No tocar

`Desktop/main.py` contiene exactamente dos cambios locales preexistentes de prueba de hardware:

- `DEFAULT_ENVIRONMENT_SERIAL_PORT`: `/dev/ttyACM0` → `/dev/ttyUSB0`.
- `poolkit_port`: `/dev/ttyUSB0` → `/dev/ttyUSB99`.

Son **TEMPORALES**. `/dev/ttyUSB99` es artificial. No revertir, stagear, commitear, normalizar ni convertirlos en configuración final.

`Desktop/AGENTS.md` contiene además un cambio local posterior al último checkpoint recuperado. No fue creado, corregido, stageado ni incluido en los commits de Hardening 7.6; preservarlo hasta que el usuario decida su destino.

`Firmware/` y `Legacy-Reference/` son solo lectura hasta sus fases formales. No ejecutar Edge legacy ni modificar sketches.

## Última fase terminada

Domain 7 — Automation & Scheduling + retiro del scheduler legacy — **IMPLEMENTADO**.

- Core schema version 3 con `automation_rules`, `automation_schedules`, `automation_schedule_weekdays` y `automation_executions`.
- Fresh install y upgrade aislado v2→v3 reproducibles.
- `AutomationRepository`, `ScheduleCalculator`, `AutomationService` y `AutomationEngine`.
- Acciones `set_state`, `run_for` y `nutrient_dose` mediante servicios de dominio; manual dosing permanece disponible.
- Claim/deduplicación, historial, misfire, soft delete, recuperación conservadora y estados sin fake ACK.
- `AutomationView` administrativa e integración en `HomeView`.
- UI manual de actuadores migrada al servicio lógico compartido.
- Scheduler calendario eliminado de `HydroBoxHardwareThread`; el hardware solo acepta/ejecuta solicitudes.

Commits de la fase: `12fa218`, `16f3f05`, `f2ef852`, `f6539c5`, `bdb0de5`, `f0d3d1e`, `04b8eb3`.

## Fase actual

Desktop Consolidation / Hardening — **ACTUAL**.

Subfase exacta: **7.6 Verificación y documentación operativa COMPLETA** (`64805c9`, `4ca87c5`). El plan verificable está en `HARDENING_PLAN.md`.

## Siguiente acción exacta

Ejecutar **7.7 — Regresión final de Hardening** según `HARDENING_PLAN.md`:

1. ejecutar `verify-desktop.ps1` desde el HEAD actual;
2. confirmar `pip check`, compileall, Core fresh/upgrade, 22/22 SQL y suite Python/DB;
3. confirmar el smoke UI offscreen existente y evaluar si falta una prueba de arranque mínima;
4. revisar Git completo, contenedores y los cambios locales preservados;
5. cerrar Hardening y declarar candidato a Desktop Baseline Freeze solo si no quedan fallos críticos.

Preservar los dos cambios temporales de `main.py` durante toda la auditoría y cualquier staging posterior.

## Verificaciones vigentes

- `database/scripts/verify/verify-core.ps1`: fresh install 21 tablas + 1 view, schema version 3, 22/22 tests SQL, `mariadb-check`, cleanup y upgrade v2→v3: **OK**.
- `database/scripts/verify/verify-automation-repository.ps1`: **57/57 tests OK** contra MariaDB 10.6.23 temporal tras 7.5; contenedor eliminado.
- `verify-desktop.ps1`: flujo unificado **OK** tras 7.6; Python 3.10.11, `pip check`, compileall, Core fresh/upgrade, 22/22 SQL y 57/57 Python/DB. Los dos contenedores temporales fueron eliminados y las variables DB del proceso se restauraron.
- Factories inyectables, error común y exports públicos de los siete repositories y seis services: **3/3 tests OK**.
- Exclusión de instancia con `QLockFile`, rechazo previo a construir la ventana y liberación normal/fallo: **5/5 tests OK**.
- Compatibilidad de telemetría (missing/zero, UTC/local, periodos y wrappers públicos): **8/8 tests OK**.
- Logging rotativo central, niveles validados, redacción de secretos y rutas negativas DB/Automation: **OK**.
- `py_compile` con `.venv` Python 3.10.11 sobre integración Domain 7: **OK**.
- `pip check` y `compileall` de todo Desktop durante 7.0A: **OK**.
- Compose con `.env.docker` local: **OK**; sin credenciales explícitas: rechazo esperado **OK**.
- Búsqueda de símbolos del scheduler legacy retirado: sin referencias.
- `git diff --check` y revisión completa de staging antes de cada commit: **OK**.
- No se utilizó `hydrophonic_sys` ni la DB DEV persistente para pruebas.

La consulta histórica fallida a `127.0.0.1:3306` solo indicó que no había servidor escuchando. **No es evidencia de corrupción de DB.**

## Observaciones abiertas

- `sent`/`dispatched` siguen siendo aceptación local, no ACK físico; esa confirmación pertenece a Edge + Arduino.
- Desktop aún contiene PoolKit, GPIO ultrasónico, protocolo serial y calibraciones temporales dentro de `HydroBoxHardwareThread`.
- La guía operativa ya refleja DB v2/Core v3 y los verificadores actuales; su ejecución Linux/Jetson aún requiere validación real en esas plataformas.
- `sync_outbox` existe, pero todavía no tiene productor Python operativo.
- Web usa DB/API/MQTT legacy y tiene riesgos de seguridad ya documentados; no desviar la fase actual para corregirlos.
- Mobile conserva `passwordPlain` en Room y MQTT 1883 sin TLS; tratar en su fase, sin reproducir secretos.
- El firmware candidate no está confirmado como definitivo ni como binario actualmente flasheado.

## Orden inmediato aceptado

1. completar Desktop Consolidation / Hardening;
2. consolidar contratos y documentación;
3. crear Desktop Baseline Freeze;
4. generar backlog, Epics y GitHub Issues;
5. repartir trabajo entre el equipo;
6. iniciar Edge + Arduino + integración Desktop como siguiente núcleo técnico.

API/servidor/Web/Mobile podrán paralelizarse cuando los contratos estén suficientemente claros. Smart Rules es posterior y ML/IA permanece casi al final, después de operación real y datos confiables.
