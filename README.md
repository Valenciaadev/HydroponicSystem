# HydroBox / HydroponicSystem

Aplicación de escritorio para monitoreo y control del sistema hidropónico HydroBox.

Este documento está pensado para que un integrante nuevo del equipo pueda **clonar, instalar, configurar, ejecutar, cambiar de modo, levantar la base de datos de desarrollo y trabajar con el proyecto sin depender de una configuración previa**.

> **Plataformas**
>
> - Windows 10/11
> - Linux Desktop — referencia principal: Ubuntu 22.04
> - NVIDIA Jetson — objetivo actual y probado: **Jetson Orin Nano + JetPack 6 / Ubuntu 22.04**
>
> **Python recomendado:** 3.10  
> **Base de datos:** MariaDB 10.6.x  
> **Base DEV Docker:** MariaDB 10.6.23  
> **GUI:** PyQt5

---

# 1. Antes de empezar

## 1.1. Repositorio

Repositorio:

```text
https://github.com/Valenciaadev/HydroponicSystem.git
```

Clonación HTTPS:

```bash
git clone https://github.com/Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
```

Clonación SSH, si ya se tiene una llave configurada en GitHub:

```bash
git clone git@github.com:Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
```

La refactorización multiplataforma se desarrolló en:

```text
Feature-Valencia
```

Mientras esa rama siga siendo la rama de integración activa:

```bash
git switch Feature-Valencia
git pull --ff-only origin Feature-Valencia
```

Cuando esos cambios sean integrados a `main`, basta con trabajar desde la rama que el equipo haya definido.

---

## 1.2. Archivos locales que NO se suben a Git

Nunca subir:

```text
.env
.env.docker
.venv/
__pycache__/
*.pyc
.vscode/
```

El repositorio contiene plantillas seguras:

```text
.env.example
.env.docker.example
```

Cada desarrollador crea sus archivos locales a partir de esas plantillas.

---

## 1.3. Bases de datos durante la transición a DB v2

La base de datos canónica del proyecto es:

```text
hydrobox
```

Corresponde a **HydroBox DB v2** y su fuente de verdad se encuentra en:

```text
database/
```

Durante la transición todavía existe la base legacy:

```text
hydrophonic_sys
```

`hydrophonic_sys` es utilizada temporalmente por partes del Desktop que todavía consultan el esquema v1.

No representa la arquitectura objetivo y no debe utilizarse como fuente para reconstruir DB v2.

No se realizará migración de históricos desde la base legacy. La adaptación de los componentes de la aplicación se hará contra el esquema nuevo `hydrobox`.

---

## 1.4. ORP y la columna heredada `ce_value`

La aplicación y el hardware trabajan conceptualmente con **ORP**.

En DB v1/legacy todavía existe:

```text
registro_mediciones.ce_value
```

Esa columna almacena históricamente el valor de ORP y se conserva únicamente mientras exista compatibilidad temporal con el Desktop legacy.

HydroBox DB v2 ya no utiliza `registro_mediciones` ni requiere renombrar `ce_value`.

En DB v2 las mediciones se almacenan mediante:

```text
measurement_batches
measurement_values
```

y ORP está representado por el sensor con clave:

```text
orp
```

Por tanto, la transición no consiste en renombrar físicamente:

```text
ce_value -> orp_value
```

sino en adaptar las consultas y escrituras del software al modelo normalizado de DB v2.

---
# 2. Cómo funcionan los modos

HydroBox usa tres variables principales:

```text
HYDROBOX_MODE
HYDROBOX_HARDWARE_ENABLED
HYDROBOX_CAMERA_ENABLED
```

## 2.1. Modo Development

```text
HYDROBOX_MODE=development
```

Características:

- entra directamente al panel de Administrador;
- el hardware físico queda **forzado a OFF**;
- no puede accionar físicamente bombas, lámparas o ventiladores;
- la cámara queda OFF por defecto si no existe un override;
- está pensado para desarrollar la GUI y usar la base Docker.

El launcher recomendado es:

Windows:

```powershell
.\run-dev.ps1
```

Linux/Jetson:

```bash
./run-dev.sh
```

---

## 2.2. Modo Production

```text
HYDROBOX_MODE=production
```

Características:

- usa el flujo normal de selección de usuario y login;
- puede usar cámara;
- el hardware físico solamente puede habilitarse si:
  1. el sistema está en `production`;
  2. se solicita explícitamente hardware;
  3. la aplicación detecta que realmente se está ejecutando en una NVIDIA Jetson.

En Windows o Linux Desktop normal, el hardware Jetson permanece deshabilitado aunque alguien intente solicitarlo.

---

## 2.3. Valores booleanos aceptados

Para cámara y hardware se aceptan:

```text
1 / 0
true / false
yes / no
on / off
```

Valores ambiguos generan un error intencional.

---

## 2.4. Comportamiento automático de la cámara

Si `HYDROBOX_CAMERA_ENABLED` **no está definido** ni en el entorno del proceso ni en `.env`:

```text
Development               -> cámara OFF
Production + PC normal     -> cámara OFF
Production + Jetson        -> cámara ON
```

Importante: `.env.example` contiene por seguridad:

```env
HYDROBOX_CAMERA_ENABLED=0
```

Por lo tanto, si se copia la plantilla sin cambios, la cámara quedará explícitamente apagada.

Para usar el comportamiento realmente automático se puede quitar o comentar esa línea en `.env`.

También puede forzarse la cámara por comando, como se documenta en cada plataforma.

---

# 3. Prioridad de configuración

`models/database.py` carga `.env` usando `python-dotenv` con:

```text
override=False
```

Esto significa:

1. una variable ya exportada en la terminal/proceso tiene prioridad;
2. `.env` solamente completa variables que todavía no existen.

Además, los launchers establecen explícitamente el modo.

Por ejemplo:

```text
run-dev.*        -> fuerza HYDROBOX_MODE=development
run-production.* -> fuerza HYDROBOX_MODE=production
```

Development también fuerza:

```text
HYDROBOX_HARDWARE_ENABLED=0
```

En Production, el launcher deja el hardware OFF por defecto y solo lo habilita cuando se solicita explícitamente antes de ejecutar el script.

---

# 4. Base de datos de desarrollo con Docker

HydroBox utiliza MariaDB 10.6.23 para la base de datos local de desarrollo.

El bootstrap Docker utiliza:

```text
compose.yaml
docker/init/001_hydrobox_core.sh
database/
```

Contenedor DEV:

```text
hydrobox-mariadb-dev
```

Volumen persistente:

```text
hydrobox_hydrobox_mariadb_dev_data
```

`database/` es la fuente de verdad del esquema HydroBox DB v2.

El directorio se monta dentro del contenedor en modo solo lectura:

```text
./database -> /opt/hydrobox/database
```

Durante la primera inicialización de un volumen vacío, el script:

```text
docker/init/001_hydrobox_core.sh
```

ejecuta en orden los scripts oficiales de:

```text
database/scripts/init/
database/core/ddl/tables/
database/core/ddl/functions/
database/core/ddl/procedures/
database/core/ddl/triggers/
database/core/ddl/views/
database/core/dml/catalogs/
database/core/dml/seeds/
```

El bootstrap crea:

```text
Base:        hydrobox
Tablas:      17
Vistas:       1
Versión DB:   1
```

Una instalación nueva contiene únicamente catálogos y datos estructurales necesarios para operar.

Las tablas operativas comienzan vacías.

No se crean:

```text
hydrophonic_sys
usuarios históricos
mediciones históricas
mediciones sintéticas
ciclos históricos
comandos históricos
```

El esquema legacy se conserva únicamente como referencia durante la transición de los componentes de la aplicación hacia DB v2.

---

## 4.1. Usuario MariaDB DEV

Docker crea un usuario MariaDB de aplicación y el bootstrap le otorga permisos sobre:

```text
hydrobox.*
```

No se crean usuarios funcionales de HydroBox dentro de la tabla `users`.

En una instalación fresh:

```text
users = 0
user_profiles = 0
```

Los usuarios de aplicación deberán crearse posteriormente por el flujo oficial de autenticación correspondiente.

---

## 4.2. Configuración Docker DEV por defecto

`.env.docker.example` usa:

```env
HYDROBOX_DOCKER_DB_PORT=3306

HYDROBOX_DOCKER_DB_USER=hydro
HYDROBOX_DOCKER_DB_PASSWORD=hydrobox_dev_password

HYDROBOX_DOCKER_ROOT_PASSWORD=hydrobox_dev_root_password
```

Son credenciales ficticias y exclusivas para desarrollo local.

Compose no crea directamente la base mediante `MARIADB_DATABASE`.

La base:

```text
hydrobox
```

es creada de forma estricta por:

```text
database/scripts/init/00_create_database.sql
```

Esto evita mantener una segunda definición del esquema fuera de `database/`.

---

## 4.3. Ciclo de vida de Docker

Validar configuración:

```bash
docker compose --env-file .env.docker config -q
```

Crear/iniciar:

```bash
docker compose --env-file .env.docker up -d
```

Ver estado:

```bash
docker compose --env-file .env.docker ps
```

Ver logs:

```bash
docker compose --env-file .env.docker logs -f
```

Detener conservando contenedor y volumen:

```bash
docker compose --env-file .env.docker stop
```

Volver a iniciar:

```bash
docker compose --env-file .env.docker start
```

Eliminar contenedor/red conservando el volumen:

```bash
docker compose --env-file .env.docker down
```

Reiniciar servicios:

```bash
docker compose --env-file .env.docker restart
```

Comprobar health del contenedor:

```bash
docker inspect --format '{{.State.Health.Status}}' hydrobox-mariadb-dev
```

Abrir la base DB v2 dentro del contenedor:

```bash
docker exec -it hydrobox-mariadb-dev mariadb -u hydro -p hydrobox
```

La contraseña solicitada es la configurada en `.env.docker`.

El contenido de `/docker-entrypoint-initdb.d` solamente se utiliza al inicializar un datadir vacío. Reiniciar un contenedor existente no vuelve a ejecutar el bootstrap.

### ⚠️ Reset destructivo de la base DEV

Solo cuando se quiera eliminar deliberadamente todo el contenido de la MariaDB DEV y reconstruir HydroBox DB v2 desde cero:

```bash
docker compose --env-file .env.docker down -v
docker compose --env-file .env.docker up -d
```

`down -v` elimina el volumen y todos sus datos.

Al crear un volumen nuevo se vuelve a ejecutar el bootstrap oficial desde `database/`.

No utilizar `down -v` como comando normal para detener Docker.

---
# 5. Configuración `.env` de la aplicación

La plantilla `.env.example` todavía representa el runtime Desktop legacy mientras se completa su adaptación a HydroBox DB v2.

Actualmente contiene:

```env
HYDROBOX_MODE=development

HYDROBOX_HARDWARE_ENABLED=0

HYDROBOX_CAMERA_ENABLED=0

HYDROBOX_DB_HOST=127.0.0.1
HYDROBOX_DB_PORT=3306
HYDROBOX_DB_USER=hydro
HYDROBOX_DB_PASSWORD=hydrobox_dev_password
HYDROBOX_DB_NAME=hydrophonic_sys

# Opcionales, únicamente para hardware Jetson:
# HYDROBOX_POOLKIT_PORT=/dev/ttyUSB0
# HYDROBOX_ENVIRONMENT_PORT=/dev/ttyACM0
```

### Estado de transición de la base de datos

La variable:

```text
HYDROBOX_DB_NAME=hydrophonic_sys
```

no representa la base canónica de DB v2.

Se conserva temporalmente porque `models/database.py` y varias consultas del Desktop todavía utilizan tablas del esquema v1, por ejemplo:

```text
seleccion_hortalizas
config_sensores
registro_mediciones
```

La base canónica nueva es:

```text
hydrobox
```

pero el Desktop no debe cambiarse a `HYDROBOX_DB_NAME=hydrobox` hasta completar su adaptación al modelo DB v2.

Un Docker creado desde cero mediante el `compose.yaml` actual instala únicamente DB v2 y **no crea `hydrophonic_sys`**.

Por ello, durante esta fase no debe asumirse que un Desktop legacy puede ejecutarse contra un volumen Docker fresh DB v2.

Los launchers sobrescriben el modo y, cuando corresponde, el flag de hardware.

Las variables seriales se mantienen temporalmente por compatibilidad y serán revisadas en la fase Hardware/Edge.

---
# 6. WINDOWS

## 6.1. Requisitos

Instalar:

- Git
- Python 3.10
- Docker Desktop con backend WSL 2
- PowerShell

### Git

Con WinGet:

```powershell
winget install --id Git.Git -e --source winget
```

Cerrar y volver a abrir la terminal y comprobar:

```powershell
git --version
```

---

## 6.2. Instalar Python 3.10

Instalar Python Install Manager:

```powershell
winget install 9NQ7512CXL7T -e --accept-package-agreements --accept-source-agreements --disable-interactivity
```

Instalar Python 3.10:

```powershell
py install 3.10
```

Comprobar:

```powershell
py -3.10 --version
```

Debe indicar Python 3.10.x.

---

## 6.3. Instalar WSL 2 para Docker Desktop

En PowerShell con permisos adecuados:

```powershell
wsl --install
```

Actualizar:

```powershell
wsl --update
```

Comprobar:

```powershell
wsl --version
```

Reiniciar Windows si el sistema lo solicita.

Después instalar **Docker Desktop** y usar el backend WSL 2.

Abrir Docker Desktop y esperar a que el engine esté iniciado.

Comprobar:

```powershell
docker version
docker compose version
```

Prueba opcional:

```powershell
docker run --rm hello-world
```

---

## 6.4. Clonar HydroBox

HTTPS:

```powershell
git clone https://github.com/Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
```

SSH:

```powershell
git clone git@github.com:Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
```

Si se trabaja todavía desde la rama de integración:

```powershell
git switch Feature-Valencia
git pull --ff-only origin Feature-Valencia
```

---

## 6.5. Evitar problemas LF/CRLF en este repositorio

El proyecto ya contiene `.gitattributes`.

Configurar el repositorio para que `.gitattributes` sea quien controle los finales de línea:

```powershell
git config --local core.autocrlf false
```

Comprobar:

```powershell
git config --local --get core.autocrlf
```

Resultado esperado:

```text
false
```

No es necesario modificar la configuración global de Git.

---

## 6.6. Crear el entorno virtual

Desde la raíz del proyecto:

```powershell
py -3.10 -m venv .venv
```

Comprobar:

```powershell
.\.venv\Scripts\python.exe --version
```

No es obligatorio activar el entorno para usar los launchers.

Si se desea activarlo manualmente:

```powershell
.\.venv\Scripts\Activate.ps1
```

Salir del entorno:

```powershell
deactivate
```

---

## 6.7. Política de PowerShell para ejecutar scripts

Si aparece:

```text
run-dev.ps1 is not digitally signed
```

configurar una sola vez para el usuario:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Después desbloquear los scripts del repositorio si Windows los marcó como descargados:

```powershell
Get-ChildItem -Path . -Filter "*.ps1" | Unblock-File
```

Comprobar:

```powershell
Get-ExecutionPolicy -List
```

---

## 6.8. Instalar dependencias Python

Actualizar pip:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

Instalar dependencias Desktop:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements\desktop.txt
```

Comprobar:

```powershell
.\.venv\Scripts\python.exe -m pip check
```

La configuración Desktop actual usa, entre otras:

```text
PyQt5 5.15.6
opencv-python 4.8.0.76
numpy 1.23.5
mysql-connector-python 9.3.0
```

### Importante: NumPy en Windows

Se usa:

```text
numpy==1.23.5
```

No regresar a `numpy==1.21.5` en Windows. Esa combinación provocó un error al importar OpenCV con Python 3.10.

---

## 6.9. Crear `.env`

```powershell
Copy-Item .env.example .env
```

La plantilla mantiene temporalmente:

```text
127.0.0.1:3306
hydrophonic_sys
usuario hydro
```

porque el Desktop todavía utiliza el esquema v1.

Esto **no significa** que el Docker fresh actual cree `hydrophonic_sys`.

El nuevo bootstrap Docker crea:

```text
hydrobox
```

y está destinado a HydroBox DB v2.

Hasta completar la adaptación del Desktop, no cambiar manualmente:

```text
HYDROBOX_DB_NAME=hydrobox
```

esperando compatibilidad inmediata, porque las consultas actuales todavía hacen referencia a tablas legacy.

Para validar DB v2 independientemente del Desktop puede utilizarse:

```powershell
.\database\scripts\verify\verify-core.ps1
```

No subir `.env` a Git.

---
## 6.10. Crear `.env.docker`

```powershell
Copy-Item .env.docker.example .env.docker
```

Validar Compose:

```powershell
docker compose --env-file .env.docker config -q
```

---

## 6.11. Levantar MariaDB DEV

Asegurarse primero de que Docker Desktop está iniciado.

```powershell
docker compose --env-file .env.docker up -d
```

Comprobar:

```powershell
docker compose --env-file .env.docker ps
```

El contenedor debe terminar en estado `healthy`.

También puede comprobarse con:

```powershell
docker inspect --format '{{.State.Health.Status}}' hydrobox-mariadb-dev
```

---

## 6.12. Si el puerto 3306 está ocupado

Comprobar:

```powershell
Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue
```

Si otra instancia MySQL/MariaDB ocupa el puerto, editar `.env.docker`:

```env
HYDROBOX_DOCKER_DB_PORT=3310
```

Y editar `.env`:

```env
HYDROBOX_DB_PORT=3310
```

Recrear/iniciar Compose:

```powershell
docker compose --env-file .env.docker up -d
```

El puerto de `.env` y el puerto host de `.env.docker` deben coincidir.

---

## 6.13. Ejecutar en Development

```powershell
.\run-dev.ps1
```

No es necesario activar `.venv`.

Resultado esperado:

```text
Launcher: development
Plataforma: windows
Hardware solicitado: 0
HYDROBOX_MODE=development
```

Development entra directamente al panel Admin.

El hardware real permanece OFF.

---

## 6.14. Development con cámara OFF

La plantilla `.env` ya la deja apagada:

```env
HYDROBOX_CAMERA_ENABLED=0
```

También puede forzarse en la sesión:

```powershell
$env:HYDROBOX_CAMERA_ENABLED="0"
.\run-dev.ps1
```

Después, si se desea quitar el override de la terminal:

```powershell
Remove-Item Env:HYDROBOX_CAMERA_ENABLED -ErrorAction SilentlyContinue
```

---

## 6.15. Development con cámara ON

Para probar una cámara USB/compatible con OpenCV:

```powershell
$env:HYDROBOX_CAMERA_ENABLED="1"
.\run-dev.ps1
```

Quitar el override después:

```powershell
Remove-Item Env:HYDROBOX_CAMERA_ENABLED -ErrorAction SilentlyContinue
```

El hardware de actuadores continúa OFF porque Development lo bloquea independientemente de la cámara.

---

## 6.16. Ejecutar en Production

```powershell
.\run-production.ps1
```

En un PC Windows:

```text
Modo: production
Hardware físico Jetson: OFF
Cámara: OFF por defecto si no se fuerza
Login: normal
```

La aplicación mostrará el flujo de selección/login.

---

## 6.17. Production con cámara ON

```powershell
$env:HYDROBOX_CAMERA_ENABLED="1"
.\run-production.ps1
```

Después:

```powershell
Remove-Item Env:HYDROBOX_CAMERA_ENABLED -ErrorAction SilentlyContinue
```

---

## 6.18. ¿Se puede activar el hardware Jetson en Windows?

No.

Aunque se intente:

```powershell
$env:HYDROBOX_HARDWARE_ENABLED="1"
.\run-production.ps1
```

`config/runtime.py` verifica que la plataforma sea una Jetson real.

En Windows:

```text
IS_JETSON=False
HARDWARE_ENABLED=False
```

No se debe modificar esta protección para “hacer pruebas”.

Para desarrollo de la GUI se usa Development.

---

## 6.19. Comprobar conexión a la base desde Python

```powershell
@'
from models.database import connect_db

connection = connect_db()

if connection is None:
    raise SystemExit("DB ERROR")

cursor = connection.cursor()
cursor.execute("SELECT DATABASE(), CURRENT_USER(), VERSION()")
print(cursor.fetchone())

cursor.close()
connection.close()

print("DB OK")
'@ | .\.venv\Scripts\python.exe -
```

---

## 6.20. Validación rápida de código

```powershell
.\.venv\Scripts\python.exe -m compileall -q .
```

Dependencias:

```powershell
.\.venv\Scripts\python.exe -m pip check
```

Docker:

```powershell
docker compose --env-file .env.docker config -q
docker compose --env-file .env.docker ps
```

---

## 6.21. Warning conocido de PyQt5

Puede aparecer:

```text
DeprecationWarning: sipPyTypeDict() is deprecated
```

Actualmente es un warning conocido de PyQt5/SIP y no impide ejecutar HydroBox.

No actualizar PyQt5/SIP de forma aislada únicamente para eliminar ese warning sin volver a ejecutar las pruebas de regresión.

---

# 7. LINUX DESKTOP

> Las instrucciones siguientes están pensadas principalmente para **Ubuntu 22.04 + Python 3.10**.
>
> El runtime está diseñado para Linux Desktop sin hardware físico. En esta etapa de migración no se hizo una segunda regresión completa independiente en un PC Linux porque Windows y Jetson cubrieron las pruebas principales. El hardware Jetson sigue protegido por detección de plataforma.

---

## 7.1. Instalar herramientas base

```bash
sudo apt update
sudo apt install -y \
  git \
  python3 \
  python3-pip \
  python3-venv \
  ca-certificates \
  curl
```

Comprobar:

```bash
git --version
python3 --version
```

Para reproducir exactamente el entorno actual se recomienda Python 3.10.

---

## 7.2. Instalar Docker Engine en Ubuntu

Agregar la llave oficial de Docker:

```bash
sudo apt update
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

Agregar el repositorio:

```bash
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
```

Actualizar e instalar:

```bash
sudo apt update
sudo apt install -y \
  docker-ce \
  docker-ce-cli \
  containerd.io \
  docker-buildx-plugin \
  docker-compose-plugin
```

Iniciar Docker:

```bash
sudo systemctl enable --now docker
```

Comprobar:

```bash
sudo docker run --rm hello-world
```

---

## 7.3. Usar Docker sin `sudo`

Agregar el usuario al grupo Docker:

```bash
sudo usermod -aG docker "$USER"
```

Cerrar sesión y volver a entrar.

Alternativamente para refrescar el grupo en la terminal actual:

```bash
newgrp docker
```

Comprobar:

```bash
docker run --rm hello-world
```

> El grupo `docker` concede privilegios equivalentes a un nivel elevado sobre el host. Solo deben pertenecer usuarios autorizados.

---

## 7.4. Clonar HydroBox

HTTPS:

```bash
git clone https://github.com/Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
```

SSH:

```bash
git clone git@github.com:Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
```

Si todavía se usa la rama de integración:

```bash
git switch Feature-Valencia
git pull --ff-only origin Feature-Valencia
```

---

## 7.5. Crear entorno virtual

```bash
python3 -m venv .venv
```

Activar:

```bash
source .venv/bin/activate
```

Actualizar pip:

```bash
python -m pip install --upgrade pip
```

Instalar:

```bash
python -m pip install -r requirements/desktop.txt
```

Comprobar:

```bash
python -m pip check
```

Los launchers también pueden utilizarse sin activar manualmente el entorno porque llaman directamente a:

```text
.venv/bin/python
```

---

## 7.6. Permisos de launchers

```bash
chmod +x run-dev.sh run-production.sh
```

---

## 7.7. Crear archivos `.env`

```bash
cp .env.example .env
cp .env.docker.example .env.docker
```

No subir ninguno de los dos archivos.

---

## 7.8. Levantar base DEV

Validar:

```bash
docker compose --env-file .env.docker config -q
```

Iniciar:

```bash
docker compose --env-file .env.docker up -d
```

Comprobar:

```bash
docker compose --env-file .env.docker ps
```

---

## 7.9. Si 3306 está ocupado

Comprobar:

```bash
ss -ltnp | grep ':3306'
```

Cambiar en `.env.docker`:

```env
HYDROBOX_DOCKER_DB_PORT=3310
```

Cambiar en `.env`:

```env
HYDROBOX_DB_PORT=3310
```

Después:

```bash
docker compose --env-file .env.docker up -d
```

---

## 7.10. Development

```bash
./run-dev.sh
```

Hardware:

```text
OFF siempre
```

Cámara:

```text
OFF por defecto si HYDROBOX_CAMERA_ENABLED no está definido.
```

Con `.env.example` copiado literalmente también queda OFF porque contiene `HYDROBOX_CAMERA_ENABLED=0`.

---

## 7.11. Development + cámara ON

```bash
HYDROBOX_CAMERA_ENABLED=1 ./run-dev.sh
```

---

## 7.12. Development + cámara OFF

```bash
HYDROBOX_CAMERA_ENABLED=0 ./run-dev.sh
```

---

## 7.13. Production

```bash
./run-production.sh
```

En Linux Desktop normal:

```text
IS_JETSON=False
Hardware físico=OFF
```

---

## 7.14. Production + cámara ON

```bash
HYDROBOX_CAMERA_ENABLED=1 ./run-production.sh
```

---

## 7.15. Production + cámara OFF

```bash
HYDROBOX_CAMERA_ENABLED=0 ./run-production.sh
```

---

## 7.16. Intentar hardware en Linux Desktop

Aunque se ejecute:

```bash
HYDROBOX_HARDWARE_ENABLED=1 ./run-production.sh
```

el runtime detecta que no es una Jetson:

```text
HARDWARE_ENABLED=False
```

La protección no debe eliminarse.

---

## 7.17. Validación rápida Linux

```bash
./.venv/bin/python -m compileall -q .
./.venv/bin/python -m pip check
docker compose --env-file .env.docker config -q
docker compose --env-file .env.docker ps
```

Conexión DB:

```bash
./.venv/bin/python - <<'PY'
from models.database import connect_db

connection = connect_db()

if connection is None:
    raise SystemExit("DB ERROR")

cursor = connection.cursor()
cursor.execute("SELECT DATABASE(), CURRENT_USER(), VERSION()")
print(cursor.fetchone())

cursor.close()
connection.close()

print("DB OK")
PY
```

---

# 8. NVIDIA JETSON NANO / ORIN NANO

## 8.1. Objetivo actual

El hardware actual del proyecto está validado sobre:

```text
NVIDIA Jetson Orin Nano
JetPack 6.x
Ubuntu 22.04
Python 3.10
```

El launcher establece:

```text
JETSON_MODEL_NAME=JETSON_ORIN_NANO
```

Por lo tanto, un **Jetson Nano clásico de generaciones anteriores** no debe asumirse compatible automáticamente con esta configuración. JetPack 4/Ubuntu 18.04 y otras generaciones requieren una validación separada.

En este documento, “Jetson” se refiere al objetivo actual Orin Nano.

---

## 8.2. Verificar Jetson

```bash
cat /etc/nv_tegra_release
```

Comprobar Python:

```bash
python3 --version
```

Comprobar arquitectura:

```bash
uname -m
```

En Orin Nano se espera ARM64/aarch64.

---

## 8.3. Instalar herramientas base

```bash
sudo apt update
sudo apt install -y \
  git \
  python3 \
  python3-pip \
  python3-venv \
  python3-pyqt5 \
  python3-serial \
  python3-reportlab \
  ca-certificates \
  curl
```

No ejecutar `sudo apt autoremove` como parte de la instalación del proyecto.

---

## 8.4. Verificar dependencias pesadas de JetPack/Ubuntu

```bash
python3 - <<'PY'
modules = [
    "cv2",
    "numpy",
    "PyQt5",
    "matplotlib",
    "serial",
    "bcrypt",
    "dateutil",
    "reportlab",
    "pytz",
]

for module in modules:
    try:
        imported = __import__(module, fromlist=["*"])
        version = getattr(imported, "__version__", "sin __version__")
        print(f"OK    {module:15} {version}")
    except Exception as error:
        print(f"FALTA {module:15} {type(error).__name__}: {error}")
PY
```

El entorno Jetson está diseñado para usar las librerías pesadas proporcionadas por Ubuntu/JetPack mediante `--system-site-packages`, en lugar de reinstalar OpenCV, NumPy, PyQt5 y otras librerías de plataforma desde pip.

Si en una imagen limpia faltan paquetes estándar de Ubuntu, pueden instalarse con APT según el módulo faltante. Evitar sustituir indiscriminadamente las versiones de JetPack por wheels de pip.

---

## 8.5. Verificar Jetson.GPIO

```bash
JETSON_MODEL_NAME=JETSON_ORIN_NANO python3 -c \
  "import Jetson.GPIO as GPIO; print('Jetson.GPIO OK', GPIO.VERSION)"
```

Si el módulo no existe, debe instalarse/configurarse Jetson.GPIO para la versión de JetPack utilizada antes de habilitar hardware físico.

---

## 8.6. Permisos GPIO y serial

Crear el grupo GPIO si no existe:

```bash
sudo groupadd -f -r gpio
```

Agregar el usuario a GPIO y `dialout`:

```bash
sudo usermod -aG gpio,dialout "$USER"
```

Cerrar sesión y volver a entrar, o reiniciar la Jetson.

Comprobar:

```bash
groups
```

Debe aparecer:

```text
gpio
dialout
```

Si Jetson.GPIO está instalado pero faltan sus reglas udev, localizar el archivo:

```bash
JETSON_MODEL_NAME=JETSON_ORIN_NANO python3 - <<'PY'
from pathlib import Path
import Jetson.GPIO

rules = Path(Jetson.GPIO.__file__).resolve().parent / "99-gpio.rules"
print(rules)
print("EXISTE:", rules.exists())
PY
```

Si `EXISTE: True`, instalar la regla:

```bash
RULES_PATH="$(
JETSON_MODEL_NAME=JETSON_ORIN_NANO python3 - <<'PY'
from pathlib import Path
import Jetson.GPIO
print(Path(Jetson.GPIO.__file__).resolve().parent / "99-gpio.rules")
PY
)"

sudo cp "$RULES_PATH" /etc/udev/rules.d/99-gpio.rules
sudo udevadm control --reload-rules
sudo udevadm trigger
```

Después volver a iniciar sesión/reiniciar antes de realizar pruebas físicas.

---

## 8.7. Clonar HydroBox

```bash
mkdir -p ~/Projects
cd ~/Projects
git clone https://github.com/Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
```

SSH:

```bash
git clone git@github.com:Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
```

Mientras siga activa la rama de integración:

```bash
git switch Feature-Valencia
git pull --ff-only origin Feature-Valencia
```

---

## 8.8. Crear venv Jetson

En Jetson es importante usar:

```bash
python3 -m venv --system-site-packages .venv
```

Activar:

```bash
source .venv/bin/activate
```

Comprobar:

```bash
python --version
cat .venv/pyvenv.cfg
```

Debe aparecer:

```text
include-system-site-packages = true
```

Instalar las dependencias comunes del proyecto:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements/jetson.txt
```

Comprobar:

```bash
python -m pip check
```

---

## 8.9. Comprobar imports dentro del venv

```bash
./.venv/bin/python - <<'PY'
modules = [
    "cv2",
    "numpy",
    "PyQt5",
    "matplotlib",
    "serial",
    "bcrypt",
    "dateutil",
    "reportlab",
    "pytz",
    "mysql.connector",
]

for module in modules:
    try:
        imported = __import__(module, fromlist=["*"])
        version = getattr(imported, "__version__", "sin __version__")
        print(f"OK    {module:15} {version}")
    except Exception as error:
        print(f"FALTA {module:15} {type(error).__name__}: {error}")
PY
```

---

## 8.10. Permisos de launchers

```bash
chmod +x run-dev.sh run-production.sh
```

---

# 9. Docker en Jetson

## 9.1. Primero comprobar si Docker ya existe

```bash
docker --version
docker compose version
```

Si funciona, no reinstalarlo.

El proyecto solo usa Docker para la MariaDB de desarrollo; no necesita GPU dentro del contenedor MariaDB.

---

## 9.2. Si Docker no está instalado

Jetson Orin Nano con Ubuntu 22.04 ARM64 puede usar Docker Engine para Ubuntu.

Agregar repositorio:

```bash
sudo apt update
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

```bash
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
```

```bash
sudo apt update
sudo apt install -y \
  docker-ce \
  docker-ce-cli \
  containerd.io \
  docker-buildx-plugin \
  docker-compose-plugin
```

```bash
sudo systemctl enable --now docker
```

Agregar el usuario:

```bash
sudo usermod -aG docker "$USER"
```

Cerrar sesión y volver a entrar.

Comprobar:

```bash
docker run --rm hello-world
```

---

# 10. Base de datos en Jetson durante la transición a DB v2

En Jetson deben distinguirse el entorno DB v2 de desarrollo y la futura instalación productiva.

La base canónica en ambos casos es:

```text
hydrobox
```

La base legacy `hydrophonic_sys` no forma parte de la arquitectura objetivo y no debe restaurarse como base de producción.

---

## 10.1. HydroBox DB v2 con Docker

Docker es el método recomendado para validar y desarrollar el Core DB v2 sin modificar una MariaDB local de producción.

Si el puerto `3306` está reservado para MariaDB local, puede utilizarse:

```text
3310
```

Crear:

```bash
cp .env.docker.example .env.docker
```

Editar `.env.docker`:

```env
HYDROBOX_DOCKER_DB_PORT=3310
```

Validar:

```bash
HYDROBOX_DOCKER_DB_PORT=3310 \
docker compose --env-file .env.docker config -q
```

Iniciar:

```bash
docker compose --env-file .env.docker up -d
```

Comprobar:

```bash
docker compose --env-file .env.docker ps
```

Un volumen Docker nuevo instala automáticamente:

```text
hydrobox
17 tablas
1 vista
schema_version = 1
```

mediante los scripts oficiales de `database/`.

Durante la fase actual, este entorno permite validar DB v2, pero el Desktop legacy todavía no debe apuntarse a `hydrobox` hasta que sus consultas sean adaptadas.

---

## 10.2. MariaDB local de producción objetivo

La arquitectura objetivo utiliza MariaDB local en:

```text
127.0.0.1:3306
```

Instalar el servidor si aún no existe:

```bash
sudo apt update
sudo apt install -y mariadb-server mariadb-client
```

Iniciar y habilitar:

```bash
sudo systemctl enable --now mariadb
```

Comprobar:

```bash
sudo systemctl is-active mariadb
sudo mariadb -NBe "SELECT VERSION();"
```

### Importante

HydroBox DB v2 es un **fresh start**.

No se debe restaurar como nueva producción un dump histórico de:

```text
hydrophonic_sys
```

y no se migrarán históricos legacy de mediciones, usuarios, ciclos, mensajes o actuadores.

La instalación productiva de `hydrobox` deberá realizarse a partir de los scripts oficiales contenidos en:

```text
database/
```

una vez que los componentes de la aplicación hayan completado su integración con DB v2.

Mientras esa integración esté pendiente, no debe considerarse finalizado el despliegue productivo de la nueva base.

---

## 10.3. Usuario de aplicación para DB v2

En la instalación productiva el usuario de aplicación deberá recibir permisos sobre:

```text
hydrobox.*
```

Ejemplo:

```sql
CREATE USER 'hydro'@'localhost'
IDENTIFIED BY 'CONTRASENA_REAL_PRIVADA';

CREATE USER 'hydro'@'127.0.0.1'
IDENTIFIED BY 'CONTRASENA_REAL_PRIVADA';

GRANT ALL PRIVILEGES
ON hydrobox.*
TO 'hydro'@'localhost';

GRANT ALL PRIVILEGES
ON hydrobox.*
TO 'hydro'@'127.0.0.1';

FLUSH PRIVILEGES;
```

No conceder `GRANT OPTION`.

Si los usuarios ya existen, no recrearlos a ciegas. Revisar primero:

```bash
sudo mariadb -NBe \
  "SELECT User, Host FROM mysql.user WHERE User='hydro';"
```

---

## 10.4. `.env` objetivo después de integrar el Desktop con DB v2

Cuando el Desktop haya sido adaptado completamente al nuevo esquema, su configuración deberá utilizar:

```env
HYDROBOX_DB_HOST=127.0.0.1
HYDROBOX_DB_PORT=3306
HYDROBOX_DB_USER=hydro
HYDROBOX_DB_PASSWORD=CONTRASENA_REAL_PRIVADA
HYDROBOX_DB_NAME=hydrobox
```

Esta configuración es el **objetivo de DB v2**.

No debe aplicarse todavía al Desktop legacy mientras continúe consultando tablas v1.

Proteger el archivo:

```bash
chmod 600 .env
```

Nunca copiar una contraseña real a:

```text
.env.example
README.md
código Python
scripts versionados
tickets
capturas
```

---

## 10.5. Estado temporal de la transición

Actualmente existen dos conceptos distintos:

```text
HydroBox DB v2
    Base: hydrobox
    Fuente: database/
    Docker fresh: compatible
    Arquitectura objetivo: sí

Desktop legacy
    Base temporal: hydrophonic_sys
    Consultas v1: todavía presentes
    Arquitectura objetivo: no
```

No deben mezclarse ambos esquemas ni copiar tablas legacy dentro de `hydrobox`.

La siguiente fase de integración DB consiste en adaptar el Desktop para utilizar exclusivamente el modelo v2.

Una vez completada esa adaptación:

```text
HYDROBOX_DB_NAME=hydrobox
```

será la configuración normal tanto para desarrollo como para producción.

---
# 11. Modos de ejecución en Jetson

## 11.1. Development seguro

```bash
./run-dev.sh
```

Resultado:

```text
Modo: development
Hardware: OFF forzado
Cámara: depende del override; con .env.example queda OFF
Panel: Admin directo
```

---

## 11.2. Development + cámara ON

Permite probar cámara sin habilitar actuadores:

```bash
HYDROBOX_CAMERA_ENABLED=1 ./run-dev.sh
```

El hardware físico sigue bloqueado.

Esta es la forma recomendada de probar únicamente cámara.

---

## 11.3. Development + cámara OFF

```bash
HYDROBOX_CAMERA_ENABLED=0 ./run-dev.sh
```

---

## 11.4. Production seguro, hardware OFF

```bash
HYDROBOX_HARDWARE_ENABLED=0 ./run-production.sh
```

Si `.env` conserva:

```env
HYDROBOX_CAMERA_ENABLED=0
```

también tendrá cámara OFF.

---

## 11.5. Production, hardware OFF, cámara ON

```bash
HYDROBOX_HARDWARE_ENABLED=0 \
HYDROBOX_CAMERA_ENABLED=1 \
./run-production.sh
```

Útil para validar login + cámara antes de habilitar actuadores.

---

## 11.6. Production, hardware ON, cámara OFF

```bash
HYDROBOX_HARDWARE_ENABLED=1 \
HYDROBOX_CAMERA_ENABLED=0 \
./run-production.sh
```

Usar solo cuando el Arduino/hardware esté correctamente conectado y se haya verificado el puerto serial.

---

## 11.7. Production, hardware ON, cámara ON

```bash
HYDROBOX_HARDWARE_ENABLED=1 \
HYDROBOX_CAMERA_ENABLED=1 \
./run-production.sh
```

Este es el modo físico completo.

---

## 11.8. Production con cámara en modo automático

Para que la lógica automática decida:

```text
Production + Jetson -> cámara ON
```

`HYDROBOX_CAMERA_ENABLED` debe estar ausente.

Quitar o comentar en `.env`:

```env
# HYDROBOX_CAMERA_ENABLED=0
```

Y ejecutar:

```bash
HYDROBOX_HARDWARE_ENABLED=0 ./run-production.sh
```

Para hardware completo con cámara automática:

```bash
HYDROBOX_HARDWARE_ENABLED=1 ./run-production.sh
```

---

# 12. Puertos seriales en Jetson

Puerto de ambiente/Arduino por defecto:

```text
/dev/ttyACM0
```

Baudrate actual:

```text
9600
```

Listar dispositivos:

```bash
ls -l /dev/ttyACM* /dev/ttyUSB* 2>/dev/null
```

Más detalle:

```bash
./.venv/bin/python -m serial.tools.list_ports -v
```

También puede revisarse el kernel:

```bash
dmesg | tail -n 50
```

Override del puerto Arduino:

```env
HYDROBOX_ENVIRONMENT_PORT=/dev/ttyACM0
```

Existe además el override heredado:

```env
HYDROBOX_POOLKIT_PORT=/dev/ttyUSB0
```

La capa de hardware conserva compatibilidad/autodetección para ese puerto. No debe conectarse hardware heredado únicamente para “satisfacer” esa variable si la configuración física actual no lo utiliza.

---

# 13. Cámara

Cuando la cámara está habilitada, `SummaryView` intenta utilizar los backends disponibles.

La lógica contempla:

- Picamera2 cuando está disponible;
- OpenCV/V4L2 para cámara USB;
- pipeline GStreamer para CSI Jetson como fallback.

Para comprobar dispositivos V4L2:

```bash
ls -l /dev/video* 2>/dev/null
```

Si se quiere verificar únicamente la cámara y NO los actuadores:

```bash
HYDROBOX_CAMERA_ENABLED=1 ./run-dev.sh
```

Development mantiene el hardware físico apagado.

---

# 14. Hardware: reglas de seguridad

El hardware físico solamente debe probarse en Jetson.

Nunca quitar esta condición de `config/runtime.py`:

```text
production
AND hardware solicitado
AND Jetson real
```

Antes de ejecutar:

```bash
HYDROBOX_HARDWARE_ENABLED=1 ./run-production.sh
```

verificar:

```bash
groups
ls -l /dev/ttyACM* /dev/ttyUSB* 2>/dev/null
./.venv/bin/python -m serial.tools.list_ports -v
```

La aplicación intenta realizar un cierre ordenado y llevar estados de actuadores a OFF al cerrar.

Aun así, cualquier prueba física debe hacerse con supervisión y con el sistema eléctrico/mecánico en condiciones seguras.

---

# 15. Ejecutar Python directamente sin launchers

Los launchers son la opción recomendada porque aplican las protecciones correctas.

Para diagnóstico puede ejecutarse directamente.

## Windows

```powershell
$env:HYDROBOX_MODE="production"
$env:HYDROBOX_HARDWARE_ENABLED="0"
$env:HYDROBOX_CAMERA_ENABLED="0"

.\.venv\Scripts\python.exe main.py
```

Limpiar:

```powershell
Remove-Item Env:HYDROBOX_MODE -ErrorAction SilentlyContinue
Remove-Item Env:HYDROBOX_HARDWARE_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:HYDROBOX_CAMERA_ENABLED -ErrorAction SilentlyContinue
```

## Linux

```bash
HYDROBOX_MODE=production \
HYDROBOX_HARDWARE_ENABLED=0 \
HYDROBOX_CAMERA_ENABLED=0 \
./.venv/bin/python main.py
```

## Jetson con hardware

```bash
JETSON_MODEL_NAME=JETSON_ORIN_NANO \
HYDROBOX_MODE=production \
HYDROBOX_HARDWARE_ENABLED=1 \
HYDROBOX_CAMERA_ENABLED=0 \
./.venv/bin/python main.py
```

Usar ejecución directa únicamente para diagnóstico. Para operación normal usar `run-dev.*` o `run-production.*`.

---

# 16. Referencia de variables de entorno

| Variable | Ejemplo | Uso |
|---|---|---|
| `HYDROBOX_MODE` | `development` | `development` o `production` |
| `HYDROBOX_HARDWARE_ENABLED` | `0` | Solicita hardware físico; solo puede activarse realmente en Production + Jetson |
| `HYDROBOX_CAMERA_ENABLED` | `0` | Override de cámara; si no existe, runtime decide |
| `HYDROBOX_DB_HOST` | `127.0.0.1` | Host MariaDB |
| `HYDROBOX_DB_PORT` | `3306` | Puerto al que se conecta la app |
| `HYDROBOX_DB_USER` | `hydro` | Usuario MariaDB |
| `HYDROBOX_DB_PASSWORD` | `...` | Password MariaDB; obligatorio |
| `HYDROBOX_DB_NAME` | `hydrophonic_sys` | Runtime Desktop legacy temporal; objetivo DB v2: `hydrobox` |
| `HYDROBOX_DOCKER_DB_PORT` | `3306` | Puerto host del MariaDB Docker |
| `HYDROBOX_DOCKER_DB_USER` | `hydro` | Usuario DEV |
| `HYDROBOX_DOCKER_DB_PASSWORD` | `hydrobox_dev_password` | Password DEV |
| `HYDROBOX_DOCKER_ROOT_PASSWORD` | `hydrobox_dev_root_password` | Root de MariaDB DEV |
| `HYDROBOX_ENVIRONMENT_PORT` | `/dev/ttyACM0` | Override Arduino Nano |
| `HYDROBOX_POOLKIT_PORT` | `/dev/ttyUSB0` | Compatibilidad serial heredada |
| `JETSON_MODEL_NAME` | `JETSON_ORIN_NANO` | Ayuda a Jetson.GPIO; los launchers Jetson lo establecen |

---

# 17. Matriz rápida de ejecución

| Plataforma | Comando | Modo | Hardware | Cámara |
|---|---|---|---|---|
| Windows | `.\run-dev.ps1` | DEV | OFF | según `.env`; plantilla OFF |
| Windows | `.\run-production.ps1` | PROD | OFF | según `.env`; plantilla OFF |
| Windows | `$env:HYDROBOX_CAMERA_ENABLED="1"; .\run-dev.ps1` | DEV | OFF | ON |
| Windows | `$env:HYDROBOX_CAMERA_ENABLED="1"; .\run-production.ps1` | PROD | OFF | ON |
| Linux | `./run-dev.sh` | DEV | OFF | según `.env`; plantilla OFF |
| Linux | `./run-production.sh` | PROD | OFF | según `.env`; plantilla OFF |
| Linux | `HYDROBOX_CAMERA_ENABLED=1 ./run-dev.sh` | DEV | OFF | ON |
| Jetson | `./run-dev.sh` | DEV | OFF | según `.env`; plantilla OFF |
| Jetson | `HYDROBOX_CAMERA_ENABLED=1 ./run-dev.sh` | DEV | OFF | ON |
| Jetson | `HYDROBOX_HARDWARE_ENABLED=0 ./run-production.sh` | PROD | OFF | según `.env` |
| Jetson | `HYDROBOX_HARDWARE_ENABLED=0 HYDROBOX_CAMERA_ENABLED=1 ./run-production.sh` | PROD | OFF | ON |
| Jetson | `HYDROBOX_HARDWARE_ENABLED=1 HYDROBOX_CAMERA_ENABLED=0 ./run-production.sh` | PROD | ON | OFF |
| Jetson | `HYDROBOX_HARDWARE_ENABLED=1 HYDROBOX_CAMERA_ENABLED=1 ./run-production.sh` | PROD | ON | ON |

---

# 18. Matriz rápida de base de datos

| Escenario | Host | Puerto app | Credenciales |
|---|---|---:|---|
| Windows Docker DEV | `127.0.0.1` | `3306` normalmente | DEV |
| Linux Docker DEV | `127.0.0.1` | `3306` normalmente | DEV |
| PC con 3306 ocupado | `127.0.0.1` | `3310` u otro libre | DEV |
| Jetson Docker DEV | `127.0.0.1` | `3310` recomendado | DEV |
| Jetson MariaDB REAL | `127.0.0.1` | `3306` | REAL privada |

Recordar modificar **ambos lados** para Docker:

```text
.env.docker -> HYDROBOX_DOCKER_DB_PORT
.env        -> HYDROBOX_DB_PORT
```

---

# 19. Comprobar la estructura de HydroBox DB v2

Una instalación nueva de HydroBox DB v2 contiene:

```text
17 tablas base
1 vista
```

Las 17 tablas del Core son:

```text
roles
user_statuses
users
user_profiles
crops
crop_cycles
sensors
crop_sensor_ranges
measurement_batches
measurement_values
actuators
actuator_states
actuator_commands
nutrients
nutrient_applications
sync_outbox
schema_versions
```

La vista oficial es:

```text
measurement_snapshots
```

Para revisar las tablas y vistas dentro del MariaDB DEV:

```bash
docker exec -it hydrobox-mariadb-dev \
  mariadb -u hydro -p hydrobox \
  -e "SHOW FULL TABLES;"
```

La contraseña solicitada es la configurada en `.env.docker`.

La estructura completa también puede validarse mediante los verificadores oficiales incluidos en:

```text
database/scripts/verify/
```

Para ejecutar una validación completa y aislada del Core sobre un MariaDB temporal:

```powershell
.\database\scripts\verify\verify-core.ps1
```

Este proceso crea un entorno temporal, instala DB v2 desde cero, ejecuta las pruebas de esquema e integridad y elimina el entorno temporal al finalizar correctamente.

No utiliza ni modifica el volumen persistente de `hydrobox-mariadb-dev`.

---

# 20. Estado esperado de una instalación fresh DB v2

Inmediatamente después de instalar HydroBox DB v2 desde cero, el estado esperado es:

```text
roles                       2
user_statuses               3
users                       0
user_profiles               0
crops                       6
crop_cycles                 0
sensors                     6
crop_sensor_ranges         36
measurement_batches         0
measurement_values          0
actuators                   6
actuator_states             6
actuator_commands           0
nutrients                   3
nutrient_applications       0
sync_outbox                 0
schema_versions             1
```

Además:

```text
base_tables                17
views                       1
current_schema_version      1
```

La vista:

```text
measurement_snapshots
```

debe existir con:

```text
SQL SECURITY INVOKER
```

Las tablas operativas comienzan vacías:

```text
users
user_profiles
crop_cycles
measurement_batches
measurement_values
actuator_commands
nutrient_applications
sync_outbox
```

Los registros iniciales pertenecen únicamente a catálogos y configuración estructural necesaria para que el sistema pueda operar.

Una instalación fresh no crea:

```text
hydrophonic_sys
usuarios históricos
mediciones históricas
mediciones sintéticas
ciclos históricos
historial de actuadores
```

En una base DEV persistente, los conteos de las tablas operativas cambiarán conforme se utilice el sistema. Eso es normal.

El estado fresh oficial puede comprobarse sobre un contenedor recién inicializado mediante:

```powershell
.\database\scripts\verify\verify-fresh-install.ps1 `
    -ContainerName <nombre-del-contenedor>
```

Para la comprobación integral recomendada del Core debe utilizarse:

```powershell
.\database\scripts\verify\verify-core.ps1
```

---
# 21. Flujo Git recomendado para colaboradores

Actualizar la rama antes de trabajar:

```bash
git status
git pull --ff-only
```

Crear una rama para una tarea:

```bash
git switch -c feature/nombre-del-cambio
```

Antes de commit:

```bash
git status
git diff --check
```

Agregar:

```bash
git add -A
```

Comprobar staged:

```bash
git diff --cached --check
git diff --cached --stat
```

Commit:

```bash
git commit -m "tipo: descripcion breve"
```

Push:

```bash
git push -u origin feature/nombre-del-cambio
```

Nunca incluir `.env` o `.env.docker`.

Comprobar específicamente:

```bash
git status --short
```

Si `.env` o `.env.docker` aparecen staged, detenerse antes del commit.

---

# 22. Actualizar una instalación existente

Entrar al repositorio:

```bash
cd /ruta/al/HydroponicSystem
```

Comprobar que no existan cambios sin guardar:

```bash
git status
```

Actualizar:

```bash
git pull --ff-only
```

Si cambiaron dependencias:

Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements\desktop.txt
```

Linux:

```bash
./.venv/bin/python -m pip install -r requirements/desktop.txt
```

Jetson:

```bash
./.venv/bin/python -m pip install -r requirements/jetson.txt
```

Si cambió `compose.yaml`:

```bash
docker compose --env-file .env.docker up -d
```

No usar `down -v` para una actualización normal.

---

# 23. Troubleshooting

## 23.1. `run-dev.ps1 cannot be loaded / not digitally signed`

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
Get-ChildItem -Path . -Filter "*.ps1" | Unblock-File
```

---

## 23.2. `docker` no responde en Windows

Abrir Docker Desktop y esperar a que el engine arranque.

Después:

```powershell
docker version
docker compose version
```

---

## 23.3. Puerto 3306 ocupado

Windows:

```powershell
Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue
```

Linux/Jetson:

```bash
ss -ltnp | grep ':3306'
```

Cambiar Docker y app al mismo puerto alternativo, por ejemplo `3310`.

---

## 23.4. La app no conecta a MariaDB

Revisar `.env`:

```text
HYDROBOX_DB_HOST
HYDROBOX_DB_PORT
HYDROBOX_DB_USER
HYDROBOX_DB_PASSWORD
HYDROBOX_DB_NAME
```

Revisar Docker:

```bash
docker compose --env-file .env.docker ps
```

Revisar health:

```bash
docker inspect --format '{{.State.Health.Status}}' hydrobox-mariadb-dev
```

---

## 23.5. Docker está healthy pero Python no conecta en Windows

El proyecto ya contiene una protección específica para Windows en `models/database.py`, usando el conector MySQL en modo Pure Python y timeout de conexión.

No retirar esta compatibilidad sin volver a probar Qt + MariaDB en Windows.

---

## 23.6. Error de OpenCV/NumPy en Windows

Comprobar:

```powershell
.\.venv\Scripts\python.exe -c "import numpy, cv2; print(numpy.__version__, cv2.__version__)"
```

Configuración esperada:

```text
NumPy 1.23.5
OpenCV 4.8.0
```

Si el venv fue creado con versiones antiguas, reinstalar desde el requirements actual:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade --force-reinstall -r requirements\desktop.txt
```

---

## 23.7. Hardware solicitado pero deshabilitado

Comprobar primero la plataforma.

En Development:

```text
Siempre OFF
```

En Windows/Linux PC:

```text
Siempre OFF
```

Solo puede quedar ON en:

```text
Production + Jetson real + HYDROBOX_HARDWARE_ENABLED=1
```

---

## 23.8. Jetson no encuentra Arduino

```bash
ls -l /dev/ttyACM* /dev/ttyUSB* 2>/dev/null
./.venv/bin/python -m serial.tools.list_ports -v
groups
```

Comprobar que el usuario pertenezca a:

```text
dialout
```

Si el dispositivo cambió de nombre, usar:

```env
HYDROBOX_ENVIRONMENT_PORT=/dev/ttyACM1
```

por ejemplo.

---

## 23.9. Cámara deshabilitada aunque sea Production en Jetson

Revisar `.env`.

Si contiene:

```env
HYDROBOX_CAMERA_ENABLED=0
```

la cámara está explícitamente apagada.

Para una ejecución:

```bash
HYDROBOX_CAMERA_ENABLED=1 ./run-production.sh
```

Para modo automático, quitar/comentar la variable en `.env`.

---

## 23.10. No aparece `picamera2`

La cámara tiene fallback por OpenCV cuando corresponde.

No instalar paquetes de Raspberry Pi a ciegas en Windows/Linux/Jetson solo para eliminar el mensaje.

Primero comprobar si la cámara disponible funciona mediante OpenCV/V4L2/GStreamer.

---

# 24. Estado actual y trabajo futuro

La refactorización actual prioriza estabilidad multiplataforma y seguridad de hardware.

Quedan como mejoras independientes:

1. **Responsive / HiDPI real**
   - optimización para 1366×768, 1080p, 2K y 4K;
   - redistribución de layouts;
   - escalado DPI controlado.

2. **Base de datos v2**
   - migración controlada de `ce_value` a `orp_value`;
   - normalización y constraints;
   - revisión de modelos de mediciones;
   - índices y versionado.

3. **ACK físico del Arduino Nano**
   - correlación comando/respuesta;
   - distinguir “comando enviado” de “acción confirmada físicamente”.

4. **Integración/revisión de HydroBox Edge**
   - se tratará como una etapa independiente.

No mezclar estas mejoras con una corrección urgente sin pruebas de regresión.

---

# 25. CHEAT SHEET

## Windows — instalación inicial

```powershell
winget install --id Git.Git -e --source winget

winget install 9NQ7512CXL7T -e --accept-package-agreements --accept-source-agreements --disable-interactivity
py install 3.10

git clone https://github.com/Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
git switch Feature-Valencia

git config --local core.autocrlf false

py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements\desktop.txt

Copy-Item .env.example .env
Copy-Item .env.docker.example .env.docker

Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
Get-ChildItem -Path . -Filter "*.ps1" | Unblock-File

docker compose --env-file .env.docker up -d

.\run-dev.ps1
```

Production PC:

```powershell
.\run-production.ps1
```

Cámara ON:

```powershell
$env:HYDROBOX_CAMERA_ENABLED="1"
.\run-production.ps1
Remove-Item Env:HYDROBOX_CAMERA_ENABLED -ErrorAction SilentlyContinue
```

Docker:

```powershell
docker compose --env-file .env.docker up -d
docker compose --env-file .env.docker ps
docker compose --env-file .env.docker stop
docker compose --env-file .env.docker start
docker compose --env-file .env.docker down
```

Reset DEV destructivo:

```powershell
docker compose --env-file .env.docker down -v
docker compose --env-file .env.docker up -d
```

---

## Linux — instalación inicial

```bash
sudo apt update
sudo apt install -y git python3 python3-pip python3-venv ca-certificates curl

git clone https://github.com/Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
git switch Feature-Valencia

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements/desktop.txt

cp .env.example .env
cp .env.docker.example .env.docker

chmod +x run-dev.sh run-production.sh

docker compose --env-file .env.docker up -d

./run-dev.sh
```

Production:

```bash
./run-production.sh
```

Cámara:

```bash
HYDROBOX_CAMERA_ENABLED=1 ./run-dev.sh
HYDROBOX_CAMERA_ENABLED=0 ./run-dev.sh
HYDROBOX_CAMERA_ENABLED=1 ./run-production.sh
HYDROBOX_CAMERA_ENABLED=0 ./run-production.sh
```

---

## Jetson Orin Nano — instalación inicial

```bash
sudo apt update
sudo apt install -y \
  git \
  python3 \
  python3-pip \
  python3-venv \
  python3-pyqt5 \
  python3-serial \
  python3-reportlab

mkdir -p ~/Projects
cd ~/Projects

git clone https://github.com/Valenciaadev/HydroponicSystem.git
cd HydroponicSystem
git switch Feature-Valencia

python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements/jetson.txt

sudo groupadd -f -r gpio
sudo usermod -aG gpio,dialout "$USER"

cp .env.example .env
cp .env.docker.example .env.docker
chmod 600 .env

chmod +x run-dev.sh run-production.sh
```

Después de agregar grupos, cerrar sesión y volver a entrar.

DEV seguro:

```bash
./run-dev.sh
```

DEV + cámara:

```bash
HYDROBOX_CAMERA_ENABLED=1 ./run-dev.sh
```

PROD sin hardware:

```bash
HYDROBOX_HARDWARE_ENABLED=0 ./run-production.sh
```

PROD cámara solamente:

```bash
HYDROBOX_HARDWARE_ENABLED=0 \
HYDROBOX_CAMERA_ENABLED=1 \
./run-production.sh
```

PROD hardware, sin cámara:

```bash
HYDROBOX_HARDWARE_ENABLED=1 \
HYDROBOX_CAMERA_ENABLED=0 \
./run-production.sh
```

PROD completo:

```bash
HYDROBOX_HARDWARE_ENABLED=1 \
HYDROBOX_CAMERA_ENABLED=1 \
./run-production.sh
```

Docker DEV recomendado en Jetson:

```text
.env.docker -> HYDROBOX_DOCKER_DB_PORT=3310
.env        -> HYDROBOX_DB_PORT=3310
```

```bash
docker compose --env-file .env.docker up -d
```

Base REAL:

```text
127.0.0.1:3306
```

---

# 26. Referencias oficiales

Python en Windows:

```text
https://docs.python.org/3/using/windows.html
```

Entornos virtuales Python:

```text
https://docs.python.org/3/library/venv.html
```

Docker Desktop para Windows:

```text
https://docs.docker.com/desktop/setup/install/windows-install/
```

Docker + WSL 2:

```text
https://docs.docker.com/desktop/features/wsl/
```

Docker Engine para Ubuntu:

```text
https://docs.docker.com/engine/install/ubuntu/
```

Post-instalación Docker en Linux:

```text
https://docs.docker.com/engine/install/linux-postinstall/
```

Jetson.GPIO:

```text
https://github.com/NVIDIA/jetson-gpio
```

Git para Windows:

```text
https://git-scm.com/install/windows
```

---

# 27. Regla final

Si se tiene duda sobre qué comando ejecutar, usar primero la opción segura:

```text
Development
Hardware OFF
Cámara OFF
Base Docker DEV
```

Es decir:

Windows:

```powershell
.\run-dev.ps1
```

Linux/Jetson:

```bash
./run-dev.sh
```

y habilitar cámara/hardware únicamente cuando esa prueba sea el objetivo explícito.
