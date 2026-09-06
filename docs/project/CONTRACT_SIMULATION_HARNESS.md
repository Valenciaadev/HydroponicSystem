# HD-011 — Harness de contratos y simulación

Estado: **COMPLETADO / SIMULATION ONLY / SIN HARDWARE**
Fecha: 2026-09-06

## Propósito y límites

Este harness proporciona una entrada reproducible para verificar los contratos
HydroBox desde Desktop/Core hasta Edge y el firmware C++ ejecutado en host. No
abre serial, no usa GPIO, no flashea una placa, no contacta servicios
productivos y no define el futuro transporte MQTT/HTTPS.

La única fuente de frames interoperables es
`protocol/v1/fixtures/golden_frames.json`. El header C++ generado se comprueba
contra ese JSON; no se mantienen copias manuales de fixtures.

## Matriz de escenarios

| Escenario | Fuente/evidencia ejecutada |
|---|---|
| Frames command, telemetry, ACK, STATE y ERROR válidos | golden v1 → referencia Python → codec Edge → codec C++ |
| Malformed, CRC, versión, campos y tamaños inválidos | siete golden inválidos y parser incremental Edge/Firmware |
| `set_state` y `run_for` | Desktop Service → ingress Edge → journal/frame; peer C++ → ACK/STATE |
| Dosing manual | `DosingService` → `run_for`, mismo UUID y duración; sin `nutrient_applications` ficticia |
| Telemetry completa, parcial, missing y zero | firmware/runtime, coordinador Edge y persistencia Core temporal |
| Fresh/stale, timeout, gap y reorder | reloj falso y batches Edge durables |
| ACK accepted/completed y terminal ERROR | router Edge, peer C++ y proyección Core separada |
| Retry, dedupe, expiry y replay | simulador de referencia, journal SQLite y runtime C++ |
| Disconnect, reconnect, restart y sesión nueva | serial/bus falsos, supervisor y store reabierto |
| Backpressure, soak y cleanup | límites Edge/Firmware, timeouts por proceso y contenedores etiquetados |

Los dobles existentes son deliberadamente independientes:

- `protocol/reference/firmware_simulator.py`: oráculo determinista del contrato;
- `edge/adapters/simulation`: Arduino, serial, clock, bus y API inyectables;
- `edge/tests/support/firmware_process.py`: proceso C++ real en host/container;
- fakes Desktop: solo reemplazan repositories/DB cuando el caso no prueba Core.

## Ejecución

Desde la raíz Desktop, con Docker ejecutándose y las imágenes ya disponibles
localmente:

```powershell
./scripts/verify-contract-simulation.ps1 `
  -PythonPath "$PWD/.venv/Scripts/python.exe" `
  -DockerPath "<absolute-docker.exe>"
```

El comando no descarga imágenes (`--pull never`). Ejecuta pasos separados con
timeout, genera un ID único, etiqueta todos sus containers y elimina solo esos
recursos al terminar o fallar. MariaDB usa password y puerto efímeros; nunca
apunta a `hydrobox` persistente ni a `hydrophonic_sys`.

## Añadir o cambiar casos

1. Si cambia el wire compatible v1, editar primero el JSON canónico y regenerar
   el header C++; una incompatibilidad requiere nueva major y HARD GATE.
2. Mantener codecs/reference independientes; no importar uno desde otro.
3. Añadir la semántica al nivel propietario: protocolo, Edge, Firmware o Core.
4. Actualizar esta matriz sin copiar frames completos.
5. Ejecutar el comando único y comprobar también una incompatibilidad/fixture
   inválido, timeout y cleanup.

HIL, serial real, wiring, calibración, secrets, red productiva y deployment
permanecen fuera de alcance y bajo sus gates correspondientes.

## Evidencia de cierre

Ejecución limpia del comando único el 2026-09-06:

- referencia/protocolo: **18/18**;
- Edge: **101/101** (99 pass y 2 omitidos en la fase sin peer);
- firmware: 15 golden válidos + 7 inválidos, runtime, aplicación y trace de 39
  frames;
- Edge↔firmware C++ real en host container: **2/2**;
- Desktop/Core MariaDB temporal: **86/86**;
- preflight negativo con imagen deliberadamente ausente: exit 1, sin pull;
- cero procesos Python o containers HydroBox temporales después del cierre.
