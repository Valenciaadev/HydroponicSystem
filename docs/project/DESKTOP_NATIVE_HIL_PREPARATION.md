# Preparación de validación física — #27

2026-11-09. PLAN LOCAL, no ejecución ni autorización física. La retención de
telemetría y el adaptador serial están publicados/probados en simulación/PTY;
no equivale a tener firmware de placa ni despliegue real listo.

## Bloqueos comprobados

- Estado software vigente en CURRENT_STATE: d48a9df tuvo ambas CI SUCCESS;
  dd85937 añadió aceptación sin API/reinicio Core y su paquete Linux pasó ambas
  arquitecturas. 3bda6af añadió fuente GStreamer sintética viva; su paquete
  Linux también pasó AMD64/ARM64. Ecosystem42579491140 intento1 falló al descargar
  Gradle con HTTP504; intento2 falló al descargar Python con HTTP504 antes de los
  tests. Conservar ese bloqueo externo; no declarar toda la CI aprobada. El fallo histórico4c1f76b/42464894416 no es el
  resultado de esos SHAs nuevos ni debe borrarse del historial.
- Desktop/firmware/README.md sigue declarando BOARD ADAPTER GATED: core C++17
  host-simulated, sin Arduino APIs/pins/drivers/entrypoint. No asumir que la placa
  actual habla protocolo1 ni que el sketch legacy sea compatible.
- ARDUINO_IO_AUDIT/Arduino_junto son referencia/candidato, no wiring aceptado.
  No copiar pines a Desktop ni reactivar hardware_thread/PoolKit.
- Se desconoce modelo/revisión/firmware instalado en la placa objetivo y puerto
  estable. Sin esos datos no seleccionar perfil, abrir serial ni flashear.
- Timedatectl recibido; gate continuo/GC integrados en Sync existente y
  publicados, sin HIL ni despliegue. Aware UTC o la consulta recibida no son un
  permiso permanente.

## Información recibida y próxima identificación

Respuesta recibida2026-11-08: NTP=yes, NTPSynchronized=yes,
TimeUSec=Sun 2026-11-08 14:29:42 CST. Placa indicada Arduino Nano, variante/sketch
desconocidos. /dev/serial/by-id/ no existe. El operador aclaró que NO tiene la
placa en su poder: no solicitar más salidas USB ahora ni inferir fallo de driver.
Identificación y prueba física esperan a tener la placa. UTC observado permite
preparar la comprobación continua; no es un permiso persistente de GC. Ver
DESKTOP_RETENTION_RUNTIME.md para integración local, sin desplegar en Jetson.

Referencia de consultas de solo lectura; identificación USB solo cuando el
operador vuelva a disponer del Nano y esté conectado a la Jetson:

```sh
timedatectl show -p NTPSynchronized -p NTP -p TimeUSec
ls -l /dev/serial/by-id/
```

Reportar también modelo/revisión de placa y nombre/versión del firmware cargado.
Si el directorio no existe, reportarlo: no adivinar ttyUSB/ttyACM ni enchufar una
placa al azar como sustituto de la identificación. No se requieren contraseñas,
tokens, archivos .env ni acceso remoto a la Jetson para responder.

## Preparación concreta del martes 10 de noviembre

La aplicación Desktop es un cliente: instalar su .deb no instala Edge, firmware
ni un sketch Arduino. El código disponible permite probar la interfaz y los
recorridos simulados; no permite afirmar que los sensores conectados aparecerán
por USB antes de completar el adaptador de placa y componer el enlace físico.

El código auditado mantiene dos límites explícitos: `hydrobox-edge --run` compone
adaptadores simulados y `hydrobox-edge-camera` solo ofrece `--check-config` y
`--self-test`. No usar esas opciones para prometer captura/serial productivos.
`--self-test` de Core crea/abre estado SQLite: no es una consulta de solo lectura
contra una instalación existente. No ejecutarlo sobre el state-dir real durante
el inventario.

Recibidos2026-11-09: Python3.10.12, glibc2.35 y fkppl UID/GID1000, con grupos
dialout/video/render/i2c/gpio entre otros. No repetir estas consultas; se conservan
solo como referencia. Preparación concreta y verificación del receptor instalado:
[guía de receptor Jetson](DESKTOP_JETSON_RECEIVER_PREPARATION.md). No se instaló
nada ni se eligieron UIDs de Core/cámara por recibir los datos:

```sh
python3 --version
getconf GNU_LIBC_VERSION
id
```

Datos ya recibidos: Orin Nano8GB, Ubuntu22.04 ARM64/L4T36.4.7, GStreamer1.20.3,
MX Brio705 y MJPEG1280×720@30; NTP sincronizado en la consulta del8 de noviembre.
Edge declara Python>=3.10,<3.13. El receiver opcional tiene pins propios en
requirements/camera-receiver.txt; validarlos contra el intérprete real antes de
instalar, sin sustituir Python/GStreamer del sistema ni actualizar JetPack por
inferencia. No inventar UID de Core/cámara ni añadir el usuario a grupos ahora.

| Momento | Resultado que se puede comprobar | Condición previa |
| --- | --- | --- |
| Antes de tener el Nano | Revisar versiones, elegir artefacto por SHA/arquitectura y preparar entorno aislado | Salidas anteriores, CI propia aprobada y revisión de comandos de instalación |
| Identificación del banco | Variante/chip/sketch, puerto by-id y esquema de alimentación/señales | Placa disponible; fotos/inventario del operador |
| Prueba eléctrica y calibración | Lecturas brutas y referencias de cada sensor en banco acordado | Modelos, voltajes, cableado y procedimiento; no equivale todavía a integración HydroBox |
| Integración serial | Handshake, seis claves/unidades, errores y freshness en Core/Desktop | Firmware de placa compatible, capacidad de memoria y perfil serial verificados |
| Pérdida y reinicio | Recuperación local, persistencia de pendientes y sesión nueva tras reiniciar Core | Instalación/roles/provisión explícitos y aceptación anterior |
| Control y operación continua | Salidas autorizadas con protecciones, autonomía sin interfaz/servidor | Validación de relés/límites y autorización física concreta |

Si faltan los datos de placa el martes, documentar las calibraciones de banco y
sus referencias por separado. No alterar esquemas, usar valores simulados como
mediciones reales ni cargar un sketch adivinado para presentar una integración
completa. La prueba física se concreta con el operador al recibir el inventario.

## Ficha del banco pendiente del equipo

Las claves/unidades siguientes proceden de `edge/src/hydrobox_edge/domain/telemetry.py`.
Son el contrato de datos, no una asignación de pines ni una identificación de los
sensores físicos. Completar con el inventario cuando esté disponible:

| Variable / clave | Unidad del protocolo | Modelo de sensor y módulo | Interfaz, tensión y conexión confirmadas |
| --- | --- | --- | --- |
| pH / ph | pH | Pendiente | Pendiente |
| ORP / orp | mV | Pendiente | Pendiente |
| Temperatura del agua / water_temperature | degC | Pendiente | Pendiente |
| Nivel del agua / water_level | cm | Pendiente | Pendiente |
| Temperatura ambiente / air_temperature | degC | Pendiente | Pendiente |
| Humedad ambiente / air_humidity | percent | Pendiente | Pendiente |

Para cada calibración conservar fecha/hora, operador, modelo/identificador,
referencia utilizada con su valor/unidad, lectura bruta antes de conversión,
lectura resultante, repeticiones y condiciones observadas. Los coeficientes y el
criterio de aceptación quedan pendientes del sensor/método concreto; no guardar
un coeficiente supuesto para completar la ficha. Identificar también sketch y
conexiones utilizados, para no atribuir esas mediciones a otro firmware.

## Orden posterior, condicionado al inventario

1. Contrastar placa y firmware con protocolo/capacidades/budget de memoria reales.
   Identificar HAL/board profile faltante y wiring/alimentación/polaridades/límites
   antes de escribirlo o compilar para una placa específica.
2. Concretar perfil de enlace: path by-id, baud, DTR/RTS y efecto del reset/watchdog.
   Revisar permisos del servicio sin ejecutar chmod/cambiar grupos por inferencia.
3. Preparar comando/script exacto de prueba y revisión con operador. Solicitar
   autorización física separada cuando sea concreto; no ejecutar ejemplos con
   placeholders ni habilitar pyserial en la composición por este documento.
4. Probar primero captura/handshake sobre banco acordado. Abrir puerto puede
   pulsar DTR/RTS/resetear; HELLO/SESSION no es observación eléctrica pasiva.
   No confundir ausencia de COMMAND con garantía de no cambiar estado físico.
5. Validar sensores, identidad/frescura y pérdida/reinicio de enlace, sin fake ACK.
   Después probar salidas/calibraciones con límites acordados por actuador.
6. Integrar writer/servicio headless y recepción API reales solo con evidencia;
   cerrar Desktop/sesión no detiene servicio Edge, cultivo ni captura independiente.
7. Reloj: validar en la instalación la comprobación continua ya compuesta en
   Sync. Incertidumbre retiene datos,
   no bloquea lecturas/control/cámara; conservar pendientes y evidencia siempre.

## Evidencia que aún NO existe

HIL de Jetson/placa, firmware board adapter/wiring aceptados, medición de latencia
serial bajo carga, calibraciones/dosificación, cámara E2E y aceptación conjunta
offline/restore. A19–A21 van después de Desktop. #27/A17 siguen OPEN.

Este plan acompaña próximo bloque funcional; no otro push documental para anotar
un push. Estado remoto/CI real se conserva en CURRENT_STATE.md.


## Revisión de memoria, sin suponer variante de Nano

Auditoría read-only posterior: runtime.hpp usa std::map/std::vector/std::string,
configuración dedupe_capacity64 por defecto y protocolo permite frames de512B.
No existe perfil/toolchain Nano/Arduino en CMake ni medida de SRAM/flash de la
placa. Son datos del núcleo HOST, no prueba de que ese binario quepa/compile en
un Nano específico. No convertir sizeof de amd64 en consumo AVR ni recomendar
cambio de placa antes de identificarla. La adaptación necesita presupuesto de
memoria/stack/heap y capacidades negociadas, además de drivers/pinout; conservar
validación/idempotencia/watchdog, sin inventar ACK ni desactivar límites para
hacer que compile. No se compiló/flasheó ninguna placa en esta revisión.
