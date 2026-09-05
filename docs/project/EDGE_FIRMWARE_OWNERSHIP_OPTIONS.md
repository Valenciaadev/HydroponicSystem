# HydroBox — Opciones de ownership para Edge y Firmware

Actualizado: **2026-09-05**

Estado: **HD-002 COMPLETADO / OPCIÓN A ACEPTADA**

No se ha movido ni copiado código. Este documento compara opciones dentro de
los tres repositorios existentes; crear un cuarto repositorio no está autorizado.

## 1. Decisión requerida

Definir dónde se versionarán y quién será responsable de:

- el runtime Edge moderno para Jetson;
- el firmware Arduino consolidado;
- los simuladores y fixtures del protocolo físico;
- la especificación versionada compartida Edge↔Arduino;
- sus manifests, tests, CI y documentación operativa.

La decisión no define todavía pinout, wiring, protocolo final, source of truth
distribuido ni deployment. Esos temas conservan sus propios gates.

## 2. Restricciones aceptadas

- HydroBox conserva tres repositorios principales: Desktop, Web/Backend y Mobile.
- Jetson/Edge ejecuta responsabilidades del sitio; Web/API pertenece al servidor
  central y Mobile es un cliente.
- Un único proceso/componente Edge debe ser owner del serial Arduino.
- Firmware y Edge deben poder evolucionar con tests de contrato coordinados.
- `Legacy-Reference/` no se convierte en source ni se ejecuta.
- `Firmware/` del workspace es evidencia read-only hasta aceptar su ubicación.
- No se reutilizan secretos, `.venv`, defaults físicos ni servicios legacy.

## 3. Opción A — Desktop/coordinador contiene Site Runtime y Firmware

Estado: **ACCEPTED — 2026-09-05**

Ubicación conceptual futura:

```text
HydroponicSystem/
├── edge/                 # runtime Jetson independiente
│   ├── src/
│   ├── tests/
│   └── manifest/lock
├── firmware/             # Arduino consolidado
│   ├── controller/
│   ├── tests/
│   └── protocol/
├── protocol/             # schemas/fixtures compartidos Edge↔Arduino↔Desktop
└── ...                   # Desktop actual
```

El layout exacto se diseñaría en `HD-003`/`HD-004`; este árbol no autoriza una
reestructura inmediata.

Ventajas:

- mantiene juntos Desktop, adaptador Edge, firmware y contrato físico;
- permite cambios atómicos del protocolo y sus simuladores;
- usa el repositorio coordinador y sus documentos/issue tracker actuales;
- el remoto `HydroponicSystem` representa el sistema, no solo una API central;
- evita contaminar Web con dependencias Jetson/serial o Mobile con hardware.

Costes/riesgos:

- el repositorio pasa a contener varios artefactos desplegables;
- CI, dependencias y releases deben aislarse por componente;
- no debe forzarse al Desktop a instalar librerías Jetson ni viceversa;
- puede requerir una reestructura posterior y cuidadosamente probada del root
  Desktop, sin mezclarla con el primer import de firmware.

Condiciones si se acepta:

1. manifests, entornos y entrypoints independientes para Desktop y Edge;
2. firmware con toolchain y tests propios;
3. paths/CI filtrados por componente;
4. contrato versionado y fixtures compartidos, sin importar código UI;
5. releases etiquetadas por componente;
6. import inicial conserva provenance y no copia credenciales ni notas
   operativas legacy.

## 4. Opción B — Edge en Web y Firmware en Desktop

Estado: **PROPOSED ALTERNATIVE / NOT RECOMMENDED**

Ventaja principal:

- separa firmware de un runtime de red que podría compartir conceptos con la
  API/MQTT.

Costes/riesgos:

- mezcla el servicio físico del sitio con el backend central universitario;
- separa en dos historiales cambios Edge↔Arduino que deben ser compatibles;
- obliga a coordinar CI/releases y fixtures cross-repo desde el primer día;
- aumenta el riesgo de que el Edge acceda directamente a internals Laravel/DB;
- diluye la responsabilidad del repositorio Desktop/coordinador.

Esta opción solo tendría sentido si se decidiera que el repo Web deja de
representar el servidor central y pasa a ser un monorepo backend+Edge, lo cual
sería un cambio arquitectónico mayor adicional.

## 5. Opción C — Edge y Firmware en Web/Backend

Estado: **PROPOSED ALTERNATIVE / NOT RECOMMENDED**

Ventaja principal:

- mantiene Edge y firmware en un mismo historial.

Costes/riesgos:

- acopla infraestructura universitaria y hardware local en un solo ciclo de
  release y seguridad;
- introduce toolchains Jetson/Arduino en el repositorio Laravel;
- contradice la frontera objetivo servidor central versus sitio;
- el issue tracker y documentación canónica actuales tendrían ownership
  dividido;
- complica permisos y deployments: publicar Web nunca debe implicar desplegar
  Edge o firmware.

## 6. Opción D — Mantenerlos fuera de Git

Estado: **CURRENT TEMPORARY STATE / INVALID AS TARGET**

`Firmware/` y `Legacy-Reference/` pueden permanecer read-only mientras se decide,
pero dejarlos fuera de un repositorio no proporciona historial, revisión, CI,
releases ni trazabilidad. Es una contención temporal, no una arquitectura final.

## 7. Decisión aceptada

Aceptar **Opción A**: usar `Valenciaadev/HydroponicSystem` como repositorio del
sistema de sitio y coordinador, con componentes explícitamente aislados para
Desktop, Edge, firmware y contrato físico.

La recomendación se basa en cohesión del contrato físico y separación respecto
al backend central. Permite que un cambio Edge↔Arduino sea revisable y probado
en un commit/PR coherente sin crear un cuarto repo.

El usuario aceptó explícitamente esta opción el 2026-09-05. `DEC-031` registra
la decisión. La aceptación autoriza diseñar las fronteras y preparar componentes
versionados, pero no autoriza reutilizar código legacy, conectar servicios
reales, asumir wiring/pinout ni flashear hardware.

## 8. Acción posterior según decisión

Al estar aceptada la Opción A:

- [x] registrar `DEC-031` como Accepted;
- [ ] diseñar en `HD-003` las fronteras y el contrato lógico;
- [ ] proponer layout final y estrategia de import con provenance;
- [ ] crear scaffolding limpio del Edge, sin copiar el runtime legacy;
- [ ] importar el candidate de firmware solo como baseline identificado;
- [ ] añadir simuladores antes de cualquier hardware real.

Las opciones B/C no fueron seleccionadas. Cualquier revisión que separe estos
componentes o cree un cuarto repositorio requiere un nuevo HARD GATE.
