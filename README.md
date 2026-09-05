# HydroBox Desktop

Cliente local de HydroBox para monitoreo, administración y control del sistema hidropónico. Está construido con Python 3.10 y PyQt5 y actualmente es el repositorio coordinador de los contratos y la documentación canónica del proyecto.

## Estado real

- HydroBox DB v2 es un fresh restart y usa exclusivamente la base `hydrobox`.
- Core schema version 3: 21 tablas, una vista y migrations reproducibles.
- Domains 1–7 implementados: Telemetry, Crop cycles, Sensors/ranges, Users/authentication, Actuators/commands, Nutrients/dosing y Automation & Scheduling.
- El scheduler legacy fue retirado. Automation conserva intención/calendario durable y delega comandos lógicos; no escribe serial directamente.
- `sent` y `dispatched` significan aceptación local, no ACK físico.
- Development fuerza hardware físico a OFF. Production solo puede habilitarlo cuando se solicita y el runtime detecta una Jetson real.
- PoolKit, GPIO ultrasónico, protocolo serial y calibraciones del `HardwareThread` son arquitectura **TRANSITIONAL**; no deben convertirse en contrato definitivo durante trabajo ordinario de Desktop.

La continuidad operativa está en [docs/project/CURRENT_STATE.md](docs/project/CURRENT_STATE.md). Antes de trabajar, lee también [AGENTS.md](AGENTS.md), [docs/project/DECISIONS.md](docs/project/DECISIONS.md), [docs/project/ROADMAP.md](docs/project/ROADMAP.md) y [docs/project/ARCHITECTURE.md](docs/project/ARCHITECTURE.md).

## Requisitos

- Python 3.10.
- PowerShell 7 para los verificadores oficiales de DB y Desktop.
- Docker con el comando `docker` disponible para MariaDB DEV y pruebas aisladas.
- Windows 10/11 o Linux Desktop; el target Edge posterior es NVIDIA Jetson con Ubuntu/JetPack, todavía sujeto a validación integral de hardware.

Las dependencias se dividen en:

- `requirements/base.txt`: dependencias Python comunes.
- `requirements/desktop.txt`: Windows/Linux Desktop sin GPIO ni cámara Jetson.
- `requirements/jetson.txt`: dependencias comunes instalables por pip; las librerías pesadas/plataforma deben provenir de Ubuntu/JetPack mediante un venv con `--system-site-packages`.

No actualices PyQt5, OpenCV, NumPy ni otras dependencias de plataforma de forma incidental. Requieren una matriz de compatibilidad y regresión separada.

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
HYDROBOX_HARDWARE_ENABLED=0|1
HYDROBOX_CAMERA_ENABLED=0|1
HYDROBOX_DB_HOST=127.0.0.1
HYDROBOX_DB_PORT=3306
HYDROBOX_DB_USER=hydro
HYDROBOX_DB_PASSWORD=<secret>
HYDROBOX_ADMIN_ACCESS_CODE=<secret>
HYDROBOX_LOG_LEVEL=INFO
HYDROBOX_LOG_DIR=<optional-local-path>
```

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

En Linux los comandos son iguales. El volumen `hydrobox_mariadb_dev_data` es persistente. El bootstrap instala Core schema v3 únicamente cuando MariaDB inicializa un volumen nuevo.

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

Production con hardware OFF por defecto:

```powershell
.\run-production.ps1
```

```bash
./run-production.sh
```

El Desktop usa un lock por usuario. Una segunda instancia termina antes de construir la ventana, recuperar Automation, iniciar timers o crear estado de hardware.

En una Jetson real, solicitar hardware sigue siendo explícito:

```bash
HYDROBOX_HARDWARE_ENABLED=1 ./run-production.sh
```

No ejecutes ese comando hasta completar las verificaciones físicas. El runtime rechaza hardware en Development y en hosts que no sean Jetson.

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
5. crea MariaDB temporal y valida Core fresh install, 22 tests SQL y upgrade v2→v3;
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

## Estructura

```text
config/                  runtime, seguridad, DB y logging
controllers/             coordinación UI existente
models/repositories/     persistencia Core Domains 1–7
models/database.py       adapters públicos de compatibilidad Desktop
models/telemetry_compatibility.py
services/                commands, dosing, Automation y lifecycle
views/                   interfaz PyQt5
database/                fuente de verdad Core schema v3
tests/                   unitarios, UI offscreen e integración DB
docs/project/            continuidad, decisiones, roadmap y arquitectura
```

## Límites actuales y siguiente núcleo

- Desktop completó Consolidation / Hardening y es candidato técnico a baseline; faltan consolidar contratos/documentación y ejecutar el Baseline Freeze formal.
- El firmware `Arduino_junto.ino` es **CURRENT CANDIDATE / BASELINE**, no firmware definitivo confirmado.
- El firmware probe sanitizado es **LEGACY / READ-ONLY REFERENCE**.
- La arquitectura objetivo mueve sensores, actuadores y ultrasónico a un Arduino único bajo un Edge Jetson de alto nivel.
- ACK/reported state, protocolo físico definitivo, sync/offline, API, MQTT y servidor universitario pertenecen a fases posteriores.
- Después del baseline se crearán backlog/Epics/issues y se repartirá el trabajo. Edge + Arduino + integración Desktop es el siguiente gran núcleo técnico.
- Smart Rules será un motor determinista posterior. Machine Learning/IA predictiva queda casi al final, después de operación real, observabilidad, calidad e históricos suficientes.

No afirmes como implementado lo que la documentación canónica marque `PLANNED`, `PROPOSED`, `TEMPORARY` o `LEGACY`.
