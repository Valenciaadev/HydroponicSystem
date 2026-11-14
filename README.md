# HydroBox Desktop, Edge y Core

Sistema hidropónico con clientes Web, Android y escritorio. Este repositorio reúne
la interfaz Python/PyQt5, el runtime autónomo de la Jetson, el esquema SQL Core,
el protocolo con Arduino y la documentación compartida.

Estado de referencia: **12 de noviembre de 2026 · integración #27 abierta**.
El código publicado y los servicios instalados pueden tener versiones distintas.

## Arquitectura

```text
Web / Android / Desktop con login normal
                 │ HTTPS /api/v1
                 ▼
         Laravel Web/API ── MariaDB hydrobox
                 │
      HTTPS Sync + MQTT de órdenes cuando se habilite
                 ▼
       Edge Core en Jetson ── SQLite privada
                 │ protocolo serial
                 ▼
       Arduino ── sensores y actuadores

Cámara USB ── proceso de cámara en Jetson ── visor nativo Desktop
                      └─ publicación remota Web/Mobile: pendiente
```

| Componente | Responsabilidad |
| --- | --- |
| Desktop | Interfaz, sesión humana API, presentación y solicitudes autorizadas. |
| Edge Core | Telemetría, persistencia offline, sincronización, autoridad, reglas y calendarios. Continúa al cerrar la interfaz. |
| Proceso de cámara | Captura y distribución autorizada; usuario, permisos y ciclo de vida propios. Desktop no abre el USB. |
| Core SQL | Modelo central canónico; DDL y migraciones en `database/`. |
| Firmware | Núcleo C++ host y [candidato Nano compilable](firmware/arduino/HydroBoxNano/README.md) sin heap. Pines pendientes y arranque bloqueado; chip, drivers restantes, conexiones y HIL todavía por confirmar. |

Desktop instalado consume la API, igual que Mobile. Los repositorios de acceso
directo a MariaDB se conservan para desarrollo, compatibilidad y pruebas; no son
la vía de autenticación del cliente instalado. La UI no abre la SQLite privada
ni inicia un backend dentro de su ventana.

## Estado implementado e instalado

| Área | Estado |
| --- | --- |
| API humana | Login, cuentas/perfil según rol, monitoreo, historial, cultivos, alertas, control, automatizaciones y reglas tienen clientes/controladores. |
| Core SQL | **Versión 12**, instalación y upgrades versionados, tablas sin prefijo. Laravel añade sus tablas `web_` y conserva excepciones explícitas. |
| Offline Edge | SQLite **16**, journal/outbox, deduplicación y recibos. Retención implementada con protección de pendientes/evidencia; no equivale a aceptación física del piloto. |
| Reglas y calendarios | Motores deterministas con pruebas de prioridad, conflictos y recuperación. No son ML. |
| Jetson instalada | Login API y recuperación local; Core y cámara como servicios separados. Arduino, MQTT y transporte central de Edge siguen deshabilitados en el perfil local instalado. |
| Cámara nativa | Recuperación confirmada estable; login normal aún con cortes. Correcciones de handoff/activación aplicadas; retiro TLS publicado y no instalado. Boot/hotplug físico sigue pendiente de aceptación. |
| Home offline unificada | Candidata publicada: Inicio, Sensores, Actuadores, Automatizaciones y Reglas; lectura de políticas opt-in mediante IPC V4. **No instalada todavía**; la Jetson conserva la tabla provisional. |
| Piloto/paridad | #27 sigue abierta. Hardware/HIL e integración operacional pendientes. Alinear Web/Mobile (A19–A21) va después de Desktop/offline. |

`pending`, `sent`, `dispatched`, recibo HTTPS o PUBACK no prueban actuación física.
Se distinguen intención, estado reportado y ausencia de evidencia; cero y dato
ausente son diferentes. Cerrar sesión o Desktop no debe apagar el cultivo ni
interrumpir la captura que necesiten otros espectadores.

Consultar [CURRENT_STATE](docs/project/CURRENT_STATE.md),
[matriz de aceptación](docs/project/DESKTOP_ACCEPTANCE_MATRIX.md),
[decisiones](docs/project/DECISIONS.md) y [arquitectura](docs/project/ARCHITECTURE.md).
Los checkpoints históricos no sustituyen el estado vigente.

## Stack

- Desktop: Python **3.10**, PyQt5 **5.15.6** en las dependencias DEV,
  matplotlib **3.5.1**, NumPy **1.23.5** y ReportLab **3.6.8**.
- Edge: Python `>=3.10,<3.13`; objetivo instalado Python 3.10.12/aarch64,
  SQLite, Paho **2.1.0**, pySerial **3.5** y pytz **2026.5**.
- Cámara: GStreamer del sistema/JetPack y receptor nativo opcional con locks/hashes
  en [requirements/](requirements/) y [edge/requirements/](edge/requirements/).
- MariaDB DEV/CI base: **10.6.23**. El servidor inicial usa 11.4/Core 12;
  esto no cambió la imagen DEV de `compose.yaml`.
- PowerShell **7**, Docker y Git para verificadores completos/cross-repo.

Jetson comprobada: L4T R36.4.7, glibc 2.35, GStreamer 1.20.3; el paquete ARM64
usa también Qt/GI del sistema. No sustituir bibliotecas de JetPack/CUDA, Qt,
NumPy o el SDK de cámara incidentalmente al preparar IA.

## Desarrollo local

Leer [AGENTS.md](AGENTS.md) antes de modificar. Para un checkout nuevo en Windows:

```powershell
py -3.10 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements\desktop.txt
Copy-Item .env.example .env
.\run-dev.ps1
```

Linux Desktop:

```bash
python3.10 -m venv .venv
./.venv/bin/python -m pip install -r requirements/desktop.txt
cp .env.example .env
bash ./run-dev.sh
```

Sin configuración API/local, `development` conserva la entrada de compatibilidad
con gateway simulado y puede necesitar MariaDB DEV. Configurar API o recuperación
exige su autenticación incluso en development. `production` no ofrece bypass;
sin configuración válida muestra que falta preparar el acceso.

Para MariaDB DEV, copiar `.env.docker.example` a `.env.docker`, establecer
credenciales propias y revisar antes de levantar:

```powershell
docker compose --env-file .env.docker config -q
docker compose --env-file .env.docker up -d
```

El bootstrap Core solo se ejecuta en volumen nuevo. Para bases existentes,
consultar versión y aplicar únicamente los upgrades correspondientes según
[database/README.md](database/README.md). No hacer fresh/reset ni `down -v` sobre
la base compartida. Web local usa esa misma MariaDB; no la antigua SQLite.

## Sesión y cámara

Ejemplo ilustrativo, sin valores ni credenciales del despliegue:

```dotenv
HYDROBOX_MODE=production
HYDROBOX_API_BASE_URL=https://hydrobox.example.invalid/api/v1
HYDROBOX_API_SITE_KEY=example-site
HYDROBOX_TIMEZONE=America/Mexico_City
```

La cuenta se introduce en UI. La recuperación local usa contraseña propia,
provisionada administrativamente en Edge; no modifica la cuenta Web. Su socket
Unix verifica UID del servicio. Desktop nunca abre el archivo SQLite de Edge.

Los pares `HYDROBOX_LOCAL_READ_SOCKET`/`HYDROBOX_LOCAL_READ_SERVER_UID` y
`HYDROBOX_LOCAL_CAMERA_SOCKET`/`HYDROBOX_LOCAL_CAMERA_SERVER_UID` se configuran
tras provisionar sus servicios. La cámara con login normal añade
`HYDROBOX_API_LOCAL_CAMERA_DEVICE_KEY`, conserva la sesión API y no pide otra
contraseña. Si no puede verificar el permiso central, pausa ese visor y ofrece
recuperación local explícita; no cambia de identidad automáticamente.

`HYDROBOX_LOCAL_POLICIES_ENABLED=1` selecciona Home local/IPC V4 y requiere un
proveedor compatible actualizado **antes** que el consumidor; default `0`.
No activarlo contra un proveedor antiguo. Ver
[lectura de políticas](docs/project/DESKTOP_LOCAL_POLICY_READS.md).

Para `.deb`, configuración XDG, SDK, actualización y rollback:
[empaquetado Linux](docs/project/DESKTOP_LINUX_PACKAGING.md),
[preparación Jetson](docs/project/DESKTOP_JETSON_RECEIVER_PREPARATION.md) y
[guía operativa](docs/project/DESKTOP_OPERATING_GUIDE.md). Un `git pull` no
actualiza automáticamente la aplicación o los servicios instalados.

## Verificación

```powershell
.\verify-desktop.ps1
```

Linux: `pwsh ./verify-desktop.ps1`. Requiere `.venv`, Docker y PowerShell 7;
comprueba dependencias, sintaxis, Core SQL y suite Desktop contra MariaDB
**temporal**, con Qt offscreen. No usa la DB DEV persistente.

[Edge](edge/README.md) tiene sus propios verificadores en `edge/scripts/`.
Los harness de [scripts/](scripts/) cubren contratos, firmware host, MQTT efímero
y Sync con Laravel. CI verifica paquetes AMD64/ARM64 y ecosistema con commits
Web/Mobile fijados. Pruebas sintéticas no equivalen a aceptación del piloto.

## Integración de IA / YOLO

Un colaborador puede iniciar dataset, entrenamiento y prototipo aislado en
paralelo. **Todavía no hay modelo YOLO, inferencia productiva ni contrato de
resultados de IA implementados en estas tres aplicaciones.**

Empezar por la [guía para el colaborador](docs/project/AI_INTEGRATION_HANDOFF.md).
El [acuerdo entre frentes](docs/project/AI_WORKSTREAM_COORDINATION.md) separa
integración #27 de IA y define ramas, continuidad propia y cambios compartidos.
La captura pertenece al proceso de cámara y el control físico a Edge/firmware.
IA no debe abrir una segunda cámara USB, bloquear captura ni controlar
actuadores directamente. Las primeras salidas serán observaciones/recomendaciones;
su persistencia y presentación necesitan contrato y pruebas. Las Smart Rules
actuales siguen siendo deterministas y separadas del modelo.

## Mapa y repositorios compañeros

| Ruta | Contenido |
| --- | --- |
| `main.py`, `views/`, `controllers/` | UI y coordinación de sesiones. |
| `services/`, `config/` | Clientes API/locales, cámara y configuración. |
| `models/repositories/` | Core y compatibilidad de desarrollo. |
| `database/` | SQL canónico Core 12. |
| `edge/src/hydrobox_edge/` | Dominio, aplicación, adapters y cámara de Edge. |
| `firmware/`, `protocol/` | Núcleo C++ host y contratos; no flashear sin identificar placa. |
| `packaging/`, `.github/workflows/` | Paquetes y CI. |
| `tests/`, `edge/tests/`, `docs/project/` | Pruebas, arquitectura y continuidad. |

[Web/API](https://github.com/Luisgabrielmancillas/HydroBoxWeb/tree/feature-valencia)
y [Android](https://github.com/Alexis-Dev3loper/HydroBox/tree/feature-valencia).
Trabajar en ramas propias desde un commit coordinado; `main` o una instalación
real no necesariamente contiene toda la rama de desarrollo. No versionar
credenciales, `.env`, datos personales, imágenes de usuarios o dumps reales.
