# HydroBox Desktop — Baseline congelado

Fecha: **2026-09-05**

Estado: **FASE 8B — IMPLEMENTADA / BASELINE LOCAL CONGELADO**

## Identidad

- Repositorio: `Valenciaadev/HydroponicSystem`
- Rama verificada: `feature/db-v2`
- Commit candidato verificado: `f7d9f5fdad5ab744b705fc8abd326e4747f8253d`
- Plataforma verificada: Windows, Python 3.10.11
- Base temporal: MariaDB 10.6.23
- Publicación: no se creó tag, push, merge ni deployment

El commit candidato incluye el cierre funcional de Desktop Consolidation /
Hardening, Domains 1–7, retiro del scheduler legacy y la consolidación de
contratos. El commit que añade esta declaración es un checkpoint documental
posterior y no cambia la lógica congelada.

## Evidencia de verificación

`verify-desktop.ps1` finalizó con exit code 0 sobre el candidato:

| Verificación | Resultado |
|---|---|
| Python y dependencias | Python 3.10.11; `pip check` OK |
| Compilación | `compileall` OK |
| Core fresh install | 21 tablas, 1 vista, schema version 3 |
| Integridad SQL | 22/22 OK |
| Consistencia DB | `mariadb-check` OK |
| Upgrade aislado | Core v2 → v3 OK |
| Suite Python/DB | 59/59 OK |
| UI/lifecycle | smoke admin/worker y exclusión de segunda instancia OK |
| Cleanup | contenedores temporales eliminados |
| Hardware | no activado |

El contenedor persistente `hydrobox-mariadb-dev` permaneció saludable y no fue
usado como objetivo destructivo. `hydrophonic_sys` no fue utilizada.

## Alcance congelado

- HydroBox DB v2/Core schema v3 y migrations reproducibles.
- Telemetry, Crop cycles, Sensors/ranges, Users/authentication,
  Actuators/commands, Nutrients/dosing y Automation & Scheduling.
- Repositories, services, views, runtime/config, lifecycle y logging actuales.
- Dosificación manual y Automation mediante servicios lógicos compartidos.
- Retiro del scheduler calendario legacy de `HydroBoxHardwareThread`.
- Tests/verificadores actuales y contratos registrados en `CONTRACTS.md`.

## Exclusiones preservadas

- `main.py`: dos cambios locales temporales de puertos, fuera del baseline.
- `AGENTS.md`: cambios locales del usuario en Desktop, Web y Mobile.
- PoolKit, GPIO ultrasónico, calibración y protocolo serial transicional.
- ACK/reported state físico end-to-end.
- Edge/Arduino definitivo, sync operativo y API/MQTT objetivo.
- Web/Mobile modernizados, distribución Linux, Smart Rules y ML/IA.

Después del freeze, el usuario autorizó integrar esas dos exclusiones: los
`AGENTS.md` quedaron permanentes y los puertos se registraron en `5c9c2c3` como
estado temporal, no como contrato final. El commit candidato congelado y su
evidencia no cambian.

## Limitaciones conocidas

- Esta verificación confirma el baseline de desarrollo Windows; Linux/Jetson
  aún requiere validación real.
- Los warnings PyQt/SIP y Matplotlib conocidos no produjeron fallos.
- `sync_outbox` existe en DB, pero no tiene productor Python operativo.
- `sent`/`dispatched` continúan siendo aceptación local, no ACK físico.
- Los contratos Web/Mobile actuales continúan **LEGACY / TRANSITIONAL**.

## Política posterior

Este baseline es la referencia para preparar el backlog. No convierte ningún
contrato futuro en aceptado. Cambios incompatibles de keys, API, MQTT o serial
requieren HARD GATE; cada repositorio conserva commits separados.

Siguiente fase: **8C — Backlog, Epics y GitHub Issues**.
