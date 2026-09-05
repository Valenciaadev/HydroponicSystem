# HydroBox — Estado actual

Actualizado: **2026-09-05**

## Repositorios y Git

| Repo | Rama | HEAD | Working tree |
|---|---|---|---|
| Desktop — `Valenciaadev/HydroponicSystem` | `feature/db-v2` | `0ecc7c9` (catálogo local; cierre de publicación posterior) | `M AGENTS.md` y `M main.py`, ambos preexistentes/no incluidos |
| Web — `Luisgabrielmancillas/HydroBoxWeb` | `feature-valencia` | `ad7ca7d` | `M AGENTS.md` preexistente/no incluido |
| Mobile — `Alexis-Dev3loper/HydroBox` | `feature-valencia` | `2e03121` | `M AGENTS.md` preexistente/no incluido |

## No tocar

`Desktop/main.py` contiene exactamente dos cambios locales preexistentes de prueba de hardware:

- `DEFAULT_ENVIRONMENT_SERIAL_PORT`: `/dev/ttyACM0` → `/dev/ttyUSB0`.
- `poolkit_port`: `/dev/ttyUSB0` → `/dev/ttyUSB99`.

Son **TEMPORALES**. `/dev/ttyUSB99` es artificial. No revertir, stagear, commitear, normalizar ni convertirlos en configuración final.

Los tres `AGENTS.md` contienen cambios locales ajenos a los commits de esta ejecución. No fueron corregidos, stageados ni incluidos; preservarlos hasta que el usuario decida su destino.

`Firmware/` y `Legacy-Reference/` son solo lectura hasta sus fases formales. No ejecutar Edge legacy ni modificar sketches.

## Última fase terminada

Fase 8C — Backlog, Epics y GitHub Issues — **IMPLEMENTADA**.

- `BACKLOG.md`: 10 Epics de portafolio y 45 issues de trabajo; 55 filas totales con cobertura explícita de Fases 9–42.
- Ola 1 publicada: 12 issues Desktop (`#5–#16`), 4 Web (`#1–#4`) y 3 Mobile (`#1–#3`).
- Los Epics enlazan sus issues hijos; todos tienen prioridad, tamaño, owner-track, dependencias, aceptación y hard gates.
- Sin assignees, milestones ni fechas inventadas. No se hizo push.

Baseline Desktop permanece congelado en `f7d9f5f`; su evidencia está en `DESKTOP_BASELINE.md`.

## Fase actual

Gate de coordinación 8C→9 — reparto de trabajo — **PENDIENTE DE INFORMACIÓN EXTERNA**.

Subfase exacta: **asignación nominal PENDIENTE**. No existe un roster/ownership confirmado y no se infieren responsables desde Git.

## Siguiente acción exacta

Cerrar el reparto antes de iniciar Fase 9:

1. obtener del usuario los GitHub usernames/roles del equipo o confirmar que los issues permanezcan sin assignee;
2. asignar solo los issues que correspondan al ownership confirmado;
3. iniciar Fase 9 por `HD-001` / Desktop `#6`, auditoría read-only de seguridad Edge legacy;
4. mantener `HD-002` como HARD GATE antes de decidir dónde versionar Edge/Firmware.

Preservar los dos cambios temporales de `main.py` durante toda fase posterior y cualquier staging.

## Verificaciones vigentes

- `database/scripts/verify/verify-core.ps1`: fresh install 21 tablas + 1 view, schema version 3, 22/22 tests SQL, `mariadb-check`, cleanup y upgrade v2→v3: **OK**.
- `database/scripts/verify/verify-automation-repository.ps1`: **59/59 tests OK** contra MariaDB 10.6.23 temporal tras 7.7; contenedor eliminado.
- `verify-desktop.ps1`: regresión final **OK** desde el cierre funcional de Hardening; Python 3.10.11, `pip check`, compileall, Core fresh/upgrade, 22/22 SQL y 59/59 Python/DB. Los contenedores temporales fueron eliminados; la DB DEV persistente no fue usada.
- Factories inyectables, error común y exports públicos de los siete repositories y seis services: **3/3 tests OK**.
- Exclusión de instancia con `QLockFile`, rechazo previo a construir la ventana y liberación normal/fallo: **5/5 tests OK**.
- Compatibilidad de telemetría (missing/zero, UTC/local, periodos y wrappers públicos): **8/8 tests OK**.
- Logging rotativo central, niveles validados, redacción de secretos y rutas negativas DB/Automation: **OK**.
- HomeView admin/worker y navegación Automation mediante widgets simulados en Qt offscreen: **2/2 OK**.
- `py_compile` con `.venv` Python 3.10.11 sobre integración Domain 7: **OK**.
- `pip check` y `compileall` de todo Desktop durante 7.0A: **OK**.
- Compose con `.env.docker` local: **OK**; sin credenciales explícitas: rechazo esperado **OK**.
- Búsqueda de símbolos del scheduler legacy retirado: sin referencias.
- `git diff --check` y revisión completa de staging antes de cada commit: **OK**.
- No se utilizó `hydrophonic_sys` ni la DB DEV persistente para pruebas.
- Auditoría 8A contrastada con Desktop `be33bbe`, Web `ad7ca7d` y Mobile `2e03121`: **OK**; no modificó lógica ni repos secundarios.

La consulta histórica fallida a `127.0.0.1:3306` solo indicó que no había servidor escuchando. **No es evidencia de corrupción de DB.**

## Observaciones abiertas

- `sent`/`dispatched` siguen siendo aceptación local, no ACK físico; esa confirmación pertenece a Edge + Arduino.
- Desktop aún contiene PoolKit, GPIO ultrasónico, protocolo serial y calibraciones temporales dentro de `HydroBoxHardwareThread`.
- La guía operativa ya refleja DB v2/Core v3 y los verificadores actuales; su ejecución Linux/Jetson aún requiere validación real en esas plataformas.
- PyQt/SIP y una ruta de importación Matplotlib emiten warnings de deprecación en Python 3.10; no producen fallos y la actualización de dependencias pesadas queda fuera de este hardening.
- `sync_outbox` existe, pero todavía no tiene productor Python operativo.
- Web usa DB/API/MQTT legacy y tiene riesgos de seguridad ya documentados; no desviar la fase actual para corregirlos.
- Mobile conserva `passwordPlain` en Room y MQTT 1883 sin TLS; tratar en su fase, sin reproducir secretos.
- El firmware candidate no está confirmado como definitivo ni como binario actualmente flasheado.

## Orden inmediato aceptado

1. Desktop Consolidation / Hardening — **COMPLETADO**;
2. consolidar contratos y documentación — **COMPLETADO**;
3. crear Desktop Baseline Freeze — **COMPLETADO**;
4. generar backlog, Epics y GitHub Issues — **COMPLETADO**;
5. repartir trabajo entre el equipo — **PENDIENTE DE ROSTER/OWNERSHIP**;
6. iniciar Edge + Arduino + integración Desktop como siguiente núcleo técnico.

API/servidor/Web/Mobile podrán paralelizarse cuando los contratos estén suficientemente claros. Smart Rules es posterior y ML/IA permanece casi al final, después de operación real y datos confiables.
