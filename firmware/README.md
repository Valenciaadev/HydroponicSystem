# HydroBox consolidated firmware

Estado: **HD-008 / NÚCLEO HOST-SIMULATED EN CONSTRUCCIÓN**

Este es el firmware objetivo nuevo y versionado. No es una copia de los
sketches recuperados en `../Firmware/`; estos continúan como referencia externa
de solo lectura.

El código actual implementa componentes portables sin Arduino APIs, pins ni
drivers físicos. Su alcance y gates están en
`docs/project/FIRMWARE_RUNTIME_DESIGN.md`.

## Verificación local

`scripts/verify.ps1` exige Desktop `.venv` para comprobar que el header C++ de
fixtures coincide con el JSON canónico, y un compilador C++17 para build/tests.
En la estación auditada no hay compilador local. La baseline reproducible usa
`scripts/verify-docker.ps1` con la imagen oficial fijada
`gcc:14.2.0-bookworm`; esto es una prueba host, no una compilación de placa.

No ejecutar flash, abrir serial ni energizar cargas desde este componente.
