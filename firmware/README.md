# HydroBox consolidated firmware

Estado: **NÚCLEO HOST + CANDIDATO NANO COMPILABLE / HARDWARE PENDIENTE**

Actualización12nov2026: el dueño autorizó preparar código local a partir de las
fotos, con pines pendientes explícitos. Candidato independiente sin heap/STL en
[`arduino/HydroBoxNano`](arduino/HydroBoxNano/README.md); abrir el `.ino` y editar
`HardwareConfig.h`. Se comprobó compilación para ATmega328P y ambos bootloaders,
pero el chip, wiring, niveles y modelos de sensores aún deben confirmarse.
La configuración entregada bloquea GPIO/ADC/EEPROM y el handshake operativo.
Esto no autoriza flash, no abre serial ni necesita la Jetson.

Este es el firmware objetivo nuevo y versionado. No es una copia de los
sketches recuperados en `../Firmware/`; estos continúan como referencia externa
de solo lectura.

El núcleo host original implementa componentes portables sin Arduino APIs, pins ni
drivers físicos:

- codec v1 independiente y parser incremental acotado;
- loop único parser → runtime → escritura;
- handshake, capabilities, sesión, heartbeat y snapshots;
- commands idempotentes, expiry, dedupe, QUERY y backpressure;
- safe boot, watchdog, max-on, `all_off` y fallo HAL explícito;
- batches de los seis sensores mediante una HAL sustituible;
- fakes, soak, wrap de reloj y validación cruzada con el oráculo Python.

Su alcance y gates están en `docs/project/FIRMWARE_RUNTIME_DESIGN.md`. La
composición de placa real y la aceptación física permanecen pendientes. El nuevo
entrypoint Arduino tiene pines sin asignar, pH/ORP analógicos opt-in y cuatro
canales con modelo/driver todavía sin confirmar; no se adivinan por las fotos.

## Verificación local

`scripts/verify.ps1` exige Desktop `.venv` para comprobar que el header C++ de
fixtures coincide con el JSON canónico, y un compilador C++17 para build/tests.
En la estación auditada no hay compilador local. La baseline reproducible usa
`scripts/verify-docker.ps1` con la imagen oficial fijada
`gcc:14.2.0-bookworm`; esto es una prueba host, no una compilación de placa.

No ejecutar flash, abrir serial ni energizar cargas desde este componente.

El verificador host incluye ahora el runtime Nano contra el oráculo Python y
PhysicalSession real de Edge, arranque del `.ino` con APIs Arduino falsas y
fallos del contador EEPROM. `scripts/verify-nano.sh` compila, sin dispositivos,
cuatro perfiles AVR y comprueba flash/SRAM desde los ELF. Su README documenta
variables de herramientas y configuración; no instala paquetes del sistema.
