# HydroBox Desktop

Cliente local de HydroBox para monitoreo, administración y control del sistema hidropónico. Está construido con Python 3.10 y PyQt5 y actualmente es el repositorio coordinador de los contratos y la documentación canónica del proyecto.

## Estado real

- HydroBox DB v2 es un fresh restart y usa exclusivamente la base `hydrobox`.
- Core schema version 7: 30 tablas, una vista y migrations reproducibles.
- Domains 1–7 implementados: Telemetry, Crop cycles, Sensors/ranges, Users/authentication, Actuators/commands, Nutrients/dosing y Automation & Scheduling.
- El scheduler legacy fue retirado. Automation conserva intención/calendario durable y delega comandos lógicos; no escribe serial directamente.
- `sent` y `dispatched` significan aceptación local, no ACK físico.
- Desktop entrega comandos mediante un gateway Edge inyectable. Development usa
  simulación explícita y Production queda fail-closed hasta existir transporte
  autenticado.
- `models/hardware_thread.py`, PoolKit, GPIO y serial son **LEGACY / INACTIVOS**;
  no forman parte del flujo Desktop actual.
- La base visual global y el rediseño operativo de Automation están documentados
  en [docs/project/DESKTOP_UX_REDESIGN.md](docs/project/DESKTOP_UX_REDESIGN.md).

La continuidad operativa está en [docs/project/CURRENT_STATE.md](docs/project/CURRENT_STATE.md). Antes de trabajar, lee también [AGENTS.md](AGENTS.md), [docs/project/DECISIONS.md](docs/project/DECISIONS.md), [docs/project/ROADMAP.md](docs/project/ROADMAP.md) y [docs/project/ARCHITECTURE.md](docs/project/ARCHITECTURE.md).

La revisión visual del 2026-10-10 fue aceptada y publicada; #26 está cerrado
en los perfiles acordados. Avisos y Preferencias están fuera de navegación,
abajo a la izquierda; «Ya la revisé» no resuelve una alerta. Apariencia guarda
paleta/texto/contraste locales. Mi cuenta permite editar nombre/correo/teléfono
propios en Core, preservando rol/estado/contraseña y sin cambiar identidad API.

La auditoría y el diseño pendiente de cámara/streaming viven en
[docs/project/CAMERA_STREAMING_DESIGN.md](docs/project/CAMERA_STREAMING_DESIGN.md).
El receptor Desktop nativo y su sesión API separada están publicados y
verificados en CI Linux amd64/ARM64: [estado y límites](docs/project/DESKTOP_CAMERA_RECEIVER.md).
No hay evidencia de cámara/relay/servidor reales funcionando por este cambio.

Para uso cotidiano y diagnóstico seguro consulta la
[guía de usuario, operación y recuperación](docs/project/DESKTOP_OPERATING_GUIDE.md).
La [matriz de aceptación de #27](docs/project/DESKTOP_ACCEPTANCE_MATRIX.md)
relaciona requisitos, pruebas y sesiones pendientes; no declara el piloto listo.

## Requisitos

- Python 3.10.
- PowerShell 7 para los verificadores oficiales de DB y Desktop.
- Docker con el comando `docker` disponible para MariaDB DEV y pruebas aisladas.
- Windows 10/11 o Linux Desktop; el target Edge posterior es NVIDIA Jetson con Ubuntu/JetPack, todavía sujeto a validación integral de hardware.

Las dependencias se dividen en:

- `requirements/base.txt`: dependencias Python comunes.
- `requirements/desktop.txt`: Windows/Linux Desktop sin GPIO ni cámara Jetson.
- `requirements/linux-package.txt`: runtime `amd64` del paquete Linux, sin
  serial legacy ni componentes Edge/Firmware.
- `requirements/jetson.txt`: dependencias comunes instalables por pip; las librerías pesadas/plataforma deben provenir de Ubuntu/JetPack mediante un venv con `--system-site-packages`.
- `requirements/camera-receiver.txt`: extra opcional recvonly, versiones fijadas;
  Python 3.10 y Linux glibc >=2.34. No se instala por defecto ni acredita JetPack.

No actualices PyQt5, OpenCV, NumPy ni otras dependencias de plataforma de forma incidental. Requieren una matriz de compatibilidad y regresión separada.

La excepción horaria TZ-01 fija `pytz` (Python/datos IANA puros) en
`requirements/base.txt`, también para Jetson. No depende de `python3-tz` de apt.
Ver [datos horarios y límites operativos](docs/project/DESKTOP_TIMEZONE_DATA.md):
actualizar la dependencia no recalcula calendarios UTC ya persistidos ni cambia
la zona/datos horarios del sistema operativo.

## Instalación local

### Windows

```powershell
py -3.10 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements\desktop.txt
Copy-Item .env.example .env
Copy-Item .env.docker.example .env.docker
```

### Linux Desktop

```bash
python3.10 -m venv .venv
./.venv/bin/python -m pip install -r requirements/desktop.txt
cp .env.example .env
cp .env.docker.example .env.docker
chmod +x run-dev.sh run-production.sh
```

La distribución instalable no requiere activar un venv. HD-020 construye un
`.deb` con launcher, icono, entrada de menú y configuración/logs XDG:

```bash
./packaging/linux/build-deb.sh --version 1.0.0 --profile desktop
sudo dpkg -i dist/linux/hydrobox-desktop_1.0.0_amd64.deb
hydrobox-desktop --print-paths
```

Consulta [docs/project/DESKTOP_LINUX_PACKAGING.md](docs/project/DESKTOP_LINUX_PACKAGING.md)
para targets, upgrade, desinstalación y límites de validación Jetson.

### Jetson (preparación, no validación física)

```bash
python3 -m venv --system-site-packages .venv
./.venv/bin/python -m pip install -r requirements/jetson.txt
cp .env.example .env
cp .env.docker.example .env.docker
chmod +x run-dev.sh run-production.sh
```

Antes de habilitar hardware en Jetson deben verificarse versión de JetPack/Ubuntu, `Jetson.GPIO`, permisos de `dialout`/GPIO, wiring, niveles eléctricos, pinout y firmware real. Flashear firmware o accionar bombas requiere el gate de hardware correspondiente.

## Configuración y secretos

`.env` configura el proceso Desktop. Variables principales:

```text
HYDROBOX_MODE=development|production
HYDROBOX_TIMEZONE=America/Mexico_City
HYDROBOX_DB_HOST=127.0.0.1
HYDROBOX_DB_PORT=3306
HYDROBOX_DB_USER=hydro
HYDROBOX_DB_PASSWORD=<secret>
HYDROBOX_ADMIN_ACCESS_CODE=<secret>
HYDROBOX_LOG_LEVEL=INFO
HYDROBOX_LOG_FORMAT=text|json
HYDROBOX_LOG_DIR=<optional-local-path>
```

Desktop no configura ni abre la cámara física. La cámara objetivo pertenece al
proceso aislado `hydrobox-edge-camera`; sus variables de captura/publicación,
credenciales y parámetros media se provisionarán en Edge durante el deployment
autorizado, nunca en el `.env` de Desktop.
Desktop solo admite las tres opciones no secretas de cliente
`HYDROBOX_CAMERA_API_BASE_URL`, `HYDROBOX_CAMERA_SITE_KEY` y
`HYDROBOX_CAMERA_RELAY_ORIGIN`; la cuenta API se introduce explícitamente en UI
y sus tokens no se persisten. Ver la guía del receptor antes de configurar.

`.env.docker` configura exclusivamente MariaDB DEV:

```text
HYDROBOX_DOCKER_DB_PORT=3306
HYDROBOX_DOCKER_DB_USER=hydro
HYDROBOX_DOCKER_DB_PASSWORD=<secret>
HYDROBOX_DOCKER_ROOT_PASSWORD=<secret>
```

Reglas:

- No versionar `.env`, `.env.docker`, passwords, access codes, tokens ni claves.
- Los ejemplos contienen placeholders, nunca credenciales operativas.
- `compose.yaml` exige credenciales explícitas; no tiene passwords fallback.
- El nombre Core `hydrobox` está fijado por código y no se configura mediante entorno.
- Los logs redactan defensivamente valores de variables sensibles conocidas y rotan localmente; esto no sustituye evitar incluir secretos en mensajes.

## MariaDB DEV

Validar y levantar el servicio:

```powershell
docker compose --env-file .env.docker config -q
docker compose --env-file .env.docker up -d
docker compose --env-file .env.docker ps
```

En Linux los comandos son iguales. El volumen `hydrobox_mariadb_dev_data` es
persistente. El bootstrap instala Core schema v7 únicamente cuando MariaDB
inicializa un volumen nuevo.

Si el volumen ya existía, **no** ejecutes el instalador fresh sobre él. Consulta
primero `MAX(hydrobox.schema_versions.version_number)` y aplica en orden solo las
migrations que falten. Para Core v2, aplica primero 003:

```powershell
Get-Content .\database\core\migrations\003_automation_scheduling.sql -Raw |
  docker exec -i hydrobox-mariadb-dev sh -lc `
    'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

Para Core v3, aplica una sola vez 004:

```powershell
Get-Content .\database\core\migrations\004_api_control_intents.sql -Raw |
  docker exec -i hydrobox-mariadb-dev sh -lc `
    'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

Para Core v4, aplica después una sola vez 005:

```powershell
Get-Content .\database\core\migrations\005_sync_ingest.sql -Raw |
  docker exec -i hydrobox-mariadb-dev sh -lc `
    'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

Para Core v5, aplica después una sola vez 006:

```powershell
Get-Content .\database\core\migrations\006_alerts_notifications.sql -Raw |
  docker exec -i hydrobox-mariadb-dev sh -lc `
    'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

Después confirma versión 6, columna `automation_rules.version`, tabla
`dosing_requests`, tablas Sync v1 y las cuatro tablas de alertas. Si la versión
confirmada es 6, aplica después una sola vez 007:

```powershell
Get-Content .\database\core\migrations\007_smart_rules.sql -Raw |
  docker exec -i hydrobox-mariadb-dev sh -lc `
    'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

Después confirma versión 7 y la tabla `smart_rules`. Las migrations no deben
repetirse y nunca se aplican a `hydrophonic_sys`. Las instalaciones nuevas
conservan el flujo normal de Compose/fresh install.

Para detener sin destruir datos:

```powershell
docker compose --env-file .env.docker stop
```

No uses `down -v` como operación normal: elimina el volumen persistente y requiere autorización destructiva. Nunca uses `hydrophonic_sys` para pruebas destructivas.

La fuente de verdad, instalación, migrations y verificaciones SQL están documentadas en [database/README.md](database/README.md).

## Ejecutar el Desktop

Development, siempre sin hardware físico:

```powershell
.\run-dev.ps1
```

```bash
./run-dev.sh
```

Production fail-closed hasta configurar un transporte Edge productivo:

```powershell
.\run-production.ps1
```

```bash
./run-production.sh
```

El Desktop usa un lock por usuario. Una segunda instancia termina antes de
construir la ventana, recuperar Automation o iniciar timers. Ninguno de estos
launchers abre serial, GPIO o PoolKit. No existe un flag que habilite hardware
desde Desktop: Production rechaza comandos físicos hasta que exista un adapter
Edge productivo y autenticado. Consulta
[docs/project/HARDWARE_READINESS.md](docs/project/HARDWARE_READINESS.md) antes
de preparar Jetson, Arduino o wiring.

## Verificación oficial

Desde la raíz del repositorio:

```powershell
& .\verify-desktop.ps1
```

En Linux/Jetson, con PowerShell 7 instalado:

```bash
pwsh ./verify-desktop.ps1
```

El verificador:

1. usa el Python de `.venv`;
2. ejecuta `pip check`;
3. compila `config`, `controllers`, `models`, `services`, `views`, `main.py` y tests;
4. ejecuta `git diff --check` para working tree y staging;
5. crea MariaDB temporal y valida Core fresh install, tests SQL y upgrades v2→v3→v4→v5→v6→v7;
6. crea otra MariaDB temporal y ejecuta toda la suite Python/DB con Qt offscreen;
7. elimina los contenedores temporales y restaura variables de entorno.

No usa la DB DEV persistente. Para conservar un contenedor únicamente cuando falla:

```powershell
& .\verify-desktop.ps1 -KeepContainerOnFailure
```

Los verificadores específicos siguen disponibles:

```powershell
& .\database\scripts\verify\verify-core.ps1
& .\database\scripts\verify\verify-automation-repository.ps1
```

La regresión unificada de contratos y simulación Desktop/Core↔Edge↔Firmware se
ejecuta sin hardware ni red productiva y exige imágenes Docker ya presentes:

```powershell
& .\scripts\verify-contract-simulation.ps1 `
  -PythonPath "$PWD/.venv/Scripts/python.exe" `
  -DockerPath "<absolute-docker.exe>"
```

La matriz, los timeouts y el cleanup están documentados en
[docs/project/CONTRACT_SIMULATION_HARNESS.md](docs/project/CONTRACT_SIMULATION_HARNESS.md).

## Estructura

```text
config/                  runtime, seguridad, DB y logging
controllers/             coordinación UI existente
models/repositories/     persistencia Core Domains 1–7
models/database.py       adapters públicos de compatibilidad Desktop
models/telemetry_compatibility.py
services/                commands, dosing, Automation y lifecycle
views/                   interfaz PyQt5
database/                fuente de verdad Core schema v7
tests/                   unitarios, UI offscreen e integración DB
edge/                    runtime Edge moderno, aislado y simulado
firmware/                core C++17 host-simulated, sin board adapter
protocol/                contrato físico v1 y golden fixtures
scripts/                 verificadores cross-component
docs/project/            continuidad, decisiones, roadmap y arquitectura
```

## Límites actuales y siguiente núcleo

- Desktop completó Consolidation/Hardening, Baseline Freeze e integración Edge
  simulada; HD-011 añadió el harness unificado reproducible.
- El firmware `Arduino_junto.ino` es **CURRENT CANDIDATE / BASELINE**, no firmware definitivo confirmado.
- El firmware probe sanitizado es **LEGACY / READ-ONLY REFERENCE**.
- La arquitectura objetivo mueve sensores, actuadores y ultrasónico a un Arduino único bajo un Edge Jetson de alto nivel.
- ACK/reported state y el protocolo físico v1 están implementados en host/simulación.
  Sync/offline y API tienen implementaciones y pruebas de software; eso no acredita
  transporte productivo Desktop, MQTT/infraestructura ni operación física real.
  El servidor doméstico está inventariado, no desplegado: ver
  [preparación del despliegue](docs/project/DEPLOYMENT_READINESS.md).
- Smart Rules ya es un motor determinista separado de Automation y sin ML; su
  operación productiva sigue gated. Machine Learning/IA predictiva queda casi
  al final, después de operación real, observabilidad, calidad e históricos
  suficientes.

No afirmes como implementado lo que la documentación canónica marque `PLANNED`, `PROPOSED`, `TEMPORARY` o `LEGACY`.
