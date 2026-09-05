# HydroBox physical protocol

Estado: **HD-006 PROPOSED / HARD GATE PENDIENTE**

Este componente contiene la especificación y los fixtures del contrato físico
Edge ↔ Arduino. No es un driver, no abre serial y no controla hardware.

- `v1/SPEC.md`: propuesta completa del protocolo v1.
- `v1/fixtures/golden_frames.json`: casos interoperables válidos.
- `reference/`: codec/validator Python de referencia, no productivo.
- `tests/`: verificación determinista sin dispositivos ni dependencias externas.

No implementar este protocolo en `edge/` o firmware hasta que su HARD GATE sea
aceptado. Cambios posteriores incompatibles requieren una versión mayor.
