# HydroBox — Preparación para hardware real

Actualizado: **2026-09-08**

Estado: **PENDIENTE / HARDWARE GATED**. Este documento explica qué puede
configurarse hoy y evita confundir la simulación validada con una instalación
física lista.

## Respuesta corta

HydroBox **todavía no está listo para conectarse al hardware real**. Desktop ya
no abre serial, GPIO ni PoolKit y no contiene pinout. Development opera con un
gateway Edge simulado; Production permanece fail-closed porque todavía no
existe transporte Desktop/API↔Edge validado end-to-end, adapter serial Edge ni
firmware de placa. Los adapters MQTT Web/Edge locales aún esperan el harness
efímero TLS/ACL y no habilitan hardware.

No se debe reactivar `models/hardware_thread.py`, agregar
`HYDROBOX_HARDWARE_ENABLED`, restaurar `HYDROBOX_POOLKIT_PORT`/
`HYDROBOX_ENVIRONMENT_PORT` ni copiar pins históricos a Desktop.

## Archivos de entorno que sí se usan hoy

### `Desktop/.env`

Se crea copiando `Desktop/.env.example`. Configura únicamente la aplicación y
su acceso a Core:

```text
HYDROBOX_MODE=development|production
HYDROBOX_TIMEZONE=America/Mexico_City
HYDROBOX_DB_HOST=127.0.0.1
HYDROBOX_DB_PORT=3306
HYDROBOX_DB_USER=hydro
HYDROBOX_DB_PASSWORD=<secret>
HYDROBOX_ADMIN_ACCESS_CODE=<secret>
HYDROBOX_LOG_LEVEL=INFO
HYDROBOX_LOG_DIR=<optional-local-path>
```

Este archivo no lleva puerto Arduino, pinout, dirección I²C ni calibración.
Tampoco configura cámara: Desktop ya no abre Picamera2, OpenCV, V4L2 ni
GStreamer. El inventario de nombres del proceso aislado está en
`Desktop/edge/camera.env.example`; sus valores reales siguen sujetos a los
gates de deployment y hardware.

### `Desktop/.env.docker`

Se crea copiando `Desktop/.env.docker.example` solo cuando MariaDB DEV se
ejecuta con `compose.yaml`:

```text
HYDROBOX_DOCKER_DB_PORT=3306
HYDROBOX_DOCKER_DB_USER=hydro
HYDROBOX_DOCKER_DB_PASSWORD=<secret>
HYDROBOX_DOCKER_ROOT_PASSWORD=<secret>
```

No se versiona ninguno de los dos archivos reales.

### Configuración Edge

`Desktop/edge/.env.example` es un inventario de nombres para el runtime Edge,
pero el runtime **no carga automáticamente ese archivo**. Hoy solo admite
adapters `fake`/`disabled`; seleccionar un adapter real falla de forma segura.
La instalación Jetson futura deberá inyectar `HYDROBOX_EDGE_*` mediante un
archivo de servicio o secret store local no versionado, una vez diseñados los
adapters reales y su autenticación.

## Dónde irán los pins

Los pins no pertenecen a Desktop, MariaDB Core ni `.env` del cliente. El pinout
definitivo vivirá en la composición/HAL de placa del firmware Arduino. Esa
composición todavía no existe: `firmware/` contiene el core C++17 verificado en
host, sin pins ni drivers eléctricos.

`Arduino_junto.ino` es solo **CURRENT CANDIDATE / BASELINE**. Sus pins observados
están inventariados en `ARDUINO_IO_AUDIT.md`, pero no están aceptados como
wiring objetivo. El sketch probe sanitizado y los puertos PoolKit son
**LEGACY**.

## Información física que debe confirmarse antes de integrar

- modelo exacto y revisión del Arduino;
- modelo/JetPack/Ubuntu de la Jetson;
- modelo, interfaz y alimentación de cada sensor;
- módulos de relé/driver, polaridad, corriente y aislamiento de cada carga;
- modelo del ultrasónico, niveles TRIG/ECHO, geometría y montaje del tanque;
- buses/direcciones disponibles y compatibilidad eléctrica 3.3 V/5 V;
- diagrama de wiring revisado pin por pin;
- límites seguros `max_on_ms`, simultaneidad y estado ante reset/corte;
- puerto serial estable por identidad de dispositivo, no por un nombre
  `/dev/ttyUSB*` asumido;
- calibración de sensores y relación tiempo↔volumen de cada bomba.

Confirmar esos datos es un HARDWARE GATE. Ninguna prueba de UI, simulación o
host autoriza energizar bombas ni flashear una placa.

## Secuencia futura segura

1. Inventariar hardware y aprobar wiring/pinout.
2. Implementar la composición de placa y drivers contra el protocolo v1.
3. Implementar el adapter serial real del Edge con un único owner.
4. Probar firmware y Edge con cargas simuladas/banco seguro.
5. Calibrar sensores y bombas con procedimientos registrados.
6. Ejecutar HIL con límites, watchdog, desconexión y `ALL_OFF`.
7. Configurar identidad Edge y transporte autenticado hacia API/MQTT.
8. Solo entonces habilitar la instalación real mediante deployment autorizado.
