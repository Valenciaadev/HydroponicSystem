# HydroBox Desktop — Continuidad para agentes

## Inicio obligatorio de cada sesión

1. Leer `docs/project/CURRENT_STATE.md`.
2. Leer `docs/project/DECISIONS.md`.
3. Consultar `docs/project/ROADMAP.md`.
4. Consultar `docs/project/ARCHITECTURE.md`.
5. Consultar `docs/project/PROJECT_CONTEXT.md` cuando se necesite contexto amplio.
6. Ejecutar `git status --short`.
7. Ejecutar `git branch --show-current`.
8. Ejecutar `git log -5 --oneline --decorate`.
9. Preservar todos los cambios locales del usuario.
10. Continuar desde el punto exacto de `CURRENT_STATE.md`, contrastándolo con Git/código real.
11. Actualizar `CURRENT_STATE.md` al cerrar una etapa importante.

Si Git/código contradice la documentación, el repositorio describe el presente: documentar la discrepancia antes de modificar y no resolverla silenciosamente.

## Flujo obligatorio

```text
AUDIT → DESIGN → IMPLEMENT → TEST → VERIFY → COMMIT → PUSH only with approval
```

No hacer commit ni push sin el alcance/autorización correspondiente. No ejecutar migraciones destructivas ni borrar cambios locales. Revisar diff y staging explícito; nunca asumir que `git add .` es seguro.

## Stack y límites actuales

- Python 3.10 + PyQt5; usar `./.venv/Scripts/python.exe` en Windows o el venv 3.10 del proyecto, no Python global.
- MariaDB 10.6; DB v2 canónica `hydrobox`; fuente de verdad SQL en `database/`.
- Domains 1–7 están implementados sobre DB v2; el Core está en schema version 3.
- Domain 7 Automation y la retirada del scheduler legacy terminaron en `04b8eb3`; la fase actual es Desktop Consolidation / Hardening.
- `HydroBoxHardwareThread` es transicional: contiene serial, PoolKit/GPIO y dosing state machine, pero ya no decide calendarios. No ampliar su alcance físico sin el diseño Edge/Arduino.
- Views presentan; repositories persisten; services aplican dominio; Hardware/Edge ejecuta lo físico.
- Automation Engine nunca escribe serial. `sent != ACK`; `desired_state != reported_state`; no fake ACK.

## Protección vigente

- No tocar los cambios temporales preexistentes de `main.py` (`/dev/ttyUSB0` y `/dev/ttyUSB99`) salvo instrucción explícita.
- No ejecutar ni modificar `../Legacy-Reference/` ni `../Firmware/` desde tareas Desktop comunes.
- No usar ni destruir `hydrophonic_sys`; es legacy.
- No leer/publicar `.env` ni secretos. Documentar solo nombres como `HYDROBOX_DB_PASSWORD=<secret>`.
- Antes de SQL nuevo, verificar tanto upgrade como fresh install y revisar los instaladores/verificadores reales.

## Verificación proporcional

Usar scripts existentes y el venv cuando el alcance lo autorice. Para cambios Python: compilación/tests relevantes. Para DB: contenedor/DB temporal aislado, nunca una DB del usuario. Siempre ejecutar `git diff --check` y revisar exactamente qué cambió.
