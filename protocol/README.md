# HydroBox protocol contracts

Estado: **HD-006 PHYSICAL ACCEPTED / HD-012 SYNC IMPLEMENTATION IN PROGRESS**

Este componente contiene la especificación y los fixtures del contrato físico
Edge ↔ Arduino. No es un driver, no abre serial y no controla hardware.

- `v1/SPEC.md`: propuesta completa del protocolo v1.
- `v1/fixtures/golden_frames.json`: casos interoperables válidos.
- `reference/`: codec/validator Python de referencia, no productivo.
- `tests/`: verificación determinista sin dispositivos ni dependencias externas.
- `sync/v1/`: contrato HTTPS de eventos durables Edge→servidor, con JSON Schema,
  fixtures compartidos y reglas semánticas; no implementa red ni deployment.

`DEC-039`–`DEC-043` están aceptadas. Edge y el núcleo C++ de firmware tienen
codecs independientes y pasan los mismos fixtures. El runtime firmware produce
además un trace validado por este oráculo Python. Esto no autoriza pinout,
wiring, flash, cargas físicas, deployment ni secretos. Cambios posteriores
incompatibles requieren una versión mayor y un nuevo HARD GATE.
