# Preparación de validación física — #27

2026-11-08. PLAN LOCAL, no ejecución ni autorización física. La retención de
telemetría y el adaptador serial están publicados/probados en simulación/PTY;
no equivale a tener firmware de placa ni despliegue real listo.

## Bloqueos comprobados

- Native4c1f76b,950 Edge enumeradas/platform con skips esperados; CI propia
  42464894416 FAILURE tras dos intentos: descargas Kotlin/Python con HTTP504.
  No declarar CI aprobada ni HIL validado. Detalle en CURRENT_STATE.md.
- Desktop/firmware/README.md sigue declarando BOARD ADAPTER GATED: core C++17
  host-simulated, sin Arduino APIs/pins/drivers/entrypoint. No asumir que la placa
  actual habla protocolo1 ni que el sketch legacy sea compatible.
- ARDUINO_IO_AUDIT/Arduino_junto son referencia/candidato, no wiring aceptado.
  No copiar pines a Desktop ni reactivar hardware_thread/PoolKit.
- Se desconoce modelo/revisión/firmware instalado en la placa objetivo y puerto
  estable. Sin esos datos no seleccionar perfil, abrir serial ni flashear.
- Timedatectl recibido; gate continuo/GC integrados solo localmente, sin HIL ni
  despliegue. Aware UTC o la consulta recibida no son un permiso permanente.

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
7. Reloj: concretar fuente fiable antes de componer GC. Incertidumbre retiene datos,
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
