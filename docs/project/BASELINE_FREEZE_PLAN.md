# HydroBox Desktop — Plan de Baseline Freeze

Actualizado: **2026-09-05**

Estado: **FASE 8B — IMPLEMENTADA**

Este plan definió cómo declarar un baseline Desktop reproducible después de la
consolidación de contratos. Su cierre verificable está registrado en
`DESKTOP_BASELINE.md`.

## 1. Objetivo

Crear una frontera conocida desde la cual puedan abrirse issues y paralelizarse
Edge/Arduino/API/Web/Mobile sin reinterpretar el estado de Desktop.

El freeze significa:

- commit exacto identificado;
- Core schema version 3 reproducible;
- contratos implementados documentados;
- regresión Desktop satisfactoria;
- deuda/legacy/futuro separados;
- working tree conocido y cambios del usuario preservados.

No significa que el producto completo, Edge, hardware, API central, Web o Mobile
estén terminados.

## 2. Alcance congelable

- DB v2/Core v3: 21 tablas, una vista, migrations y catálogos.
- Domains 1–7 de Desktop.
- Automation y retiro del scheduler legacy.
- Fronteras repositories/services/views existentes.
- Runtime, configuración, lifecycle y logging endurecidos.
- Verificadores y tests Desktop.
- `CONTRACTS.md`, decisiones, arquitectura y roadmap vigentes.

## 3. Fuera del freeze

- los dos puertos temporales locales de `main.py`;
- cambios locales no integrados de `AGENTS.md`;
- PoolKit/GPIO/protocolo/calibración transicional;
- ACK/reported state end-to-end;
- Edge/Arduino definitivo;
- sync/outbox operativo;
- API central/MQTT objetivo;
- migración Web/Mobile;
- empaquetado Linux;
- Smart Rules y ML/IA.

Excluirlos evita presentarlos como implementados; no elimina su backlog.

## 4. Criterios obligatorios

### Git y trazabilidad

- [x] Rama y remote verificados.
- [x] HEAD de candidato registrado.
- [x] `git diff --check` y `git diff --cached --check` pasan.
- [x] No hay staging accidental.
- [x] Los dos cambios temporales de `main.py` permanecen fuera del baseline.
- [x] Cambios locales de usuario en los tres repos están documentados.
- [x] No se hizo push, tag remoto, merge ni deployment sin aprobación.

### Core DB

- [x] Fresh install crea 21 tablas, una vista y schema version 3.
- [x] 22/22 tests SQL pasan.
- [x] Upgrade aislado v2→v3 pasa.
- [x] `mariadb-check` pasa.
- [x] Contenedores temporales se eliminan.
- [x] DB DEV persistente y `hydrophonic_sys` no se usan destructivamente.

### Desktop

- [x] `.venv` usa Python 3.10.
- [x] `pip check` pasa.
- [x] `compileall` pasa.
- [x] Suite Python/DB completa pasa.
- [x] Smoke UI offscreen admin/worker pasa.
- [x] Segunda instancia se rechaza antes de inicializar UI/Automation/hardware.
- [x] No se activa hardware físico.

### Contratos y documentación

- [x] Keys de sensores, actuadores, nutrientes y cultivos coinciden con SQL.
- [x] Estados de commands/Automation/outbox coinciden con constraints y services.
- [x] UTC/local y missing-vs-zero están documentados.
- [x] Contratos Web/Mobile actuales están marcados LEGACY/TRANSITIONAL.
- [x] Gaps de API/MQTT/serial están PENDIENTES, no inventados.
- [x] `CURRENT_STATE.md` identifica siguiente acción exacta.
- [x] `ROADMAP.md` marca Fase 8B terminada solo después de todos los checks.

### Seguridad

- [x] No se versionan secretos ni contenido real de `.env`.
- [x] Los ejemplos usan placeholders.
- [x] Logs/tests/docs no reproducen credenciales.
- [x] Riesgos legacy quedan registrados sin ejecutar servicios legacy.

## 5. Verificación candidata

Desde Desktop:

```powershell
git status --short
git branch --show-current
git log -5 --oneline --decorate
git diff --check
git diff --cached --check
& .\verify-desktop.ps1
```

En Linux/Jetson, cuando exista ese entorno de validación:

```bash
pwsh ./verify-desktop.ps1
```

La falta de una prueba real Linux/Jetson debe permanecer registrada; no impide
un baseline de desarrollo Windows si todos los criterios definidos para ese
baseline se cumplen, pero sí impide afirmar validación multiplataforma completa.

## 6. Artefacto de cierre esperado

Al completar Fase 8B, `CURRENT_STATE.md` debe registrar:

- hash del commit funcional congelado;
- hash del checkpoint documental posterior, si existe;
- fecha y plataforma de verificación;
- versiones Python/MariaDB;
- conteos de tests;
- cambios locales excluidos;
- riesgos/deuda conocidos;
- siguiente fase exacta: Fase 8C Backlog/Epics/GitHub Issues.

No se requiere crear un tag para que el baseline sea trazable. Cualquier tag o
publicación remota se realiza solo con autorización.

## 7. Condiciones que bloquean el freeze

- fallo reproducible en tests/compilación/Core;
- discrepancia no documentada entre SQL y `CONTRACTS.md`;
- secreto versionado por el candidato;
- migración no reproducible;
- cambio del usuario incluido por accidente;
- contrato compartido ambiguo presentado como aceptado;
- evidencia de activación o dependencia de hardware real para verificar Desktop.

Warnings de deprecación conocidos no bloquean por sí solos mientras no causen
fallos y permanezcan registrados como deuda.

## 8. Cambios posteriores

Después del freeze:

- fixes compatibles parten del baseline y conservan tests;
- cambios de schema requieren migration y fresh/upgrade;
- cambios cross-repo requieren contrato versionado;
- renombrar keys o romper API/MQTT/serial activa HARD GATE;
- cada repo mantiene su historia y commits separados.
