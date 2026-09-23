# HD-027 — Integración del spine del ecosistema

Actualizado: **2026-09-23**.

Estado: **COMPLETADO / VERIFICADO / PUBLICADO / SIN DEPLOYMENT NI HIL**.

## 1. Objetivo y corrección de alcance

La Fase 23 integra las capacidades que ya tienen contratos versionados y
evidencia reproducible entre Desktop/Edge, Web/API y Mobile. No exige completar
por anticipado health, alertas, cámara, hardening final, Responsive/HiDPI ni
hardware físico: esas capacidades pertenecen a las fases 24–30 y se incorporan
al spine cuando sus issues propietarias terminan.

La dependencia histórica `HD-027 → MB-009` era circular:

```text
HD-027 (Fase 23)
  → MB-009 (Fases 27, 30–34)
    → MB-007 y MB-008
      → HD-014/HD-016/HD-018 (Fases 24, 26 y 28)
        → HD-027
```

La dependencia ejecutable queda corregida a `HD-012 + WB-006 + MB-006`. El
corte ya publicado de MB-007 se incluye donde existe; sus slices bloqueados no
se convierten en criterio de Fase 23. MB-009 **consume** la evidencia de esta
integración durante el hardening/release posterior y no la bloquea.

## 2. Estado auditado por frontera

| Frontera | Evidencia implementada | Límite vigente |
|---|---|---|
| Desktop → Edge | gateway/ingress in-process, UUID estable, journal durable y tests | SIMULATION ONLY; sin transporte productivo |
| Edge ↔ Firmware | protocolo serial v1, golden frames, peer C++ y runtime host | sin placa, wiring, calibración ni HIL |
| Web/API → Edge | MQTT v1 commands/dosing y catch-up HTTPS sobre un inbox común | broker/PKI/deployment institucional pendientes |
| Edge → Web/Core | Sync v1 con nueve eventos, receipts, retry/cursor y proyección atómica | endpoint real desplegado y rate limits operativos pendientes |
| Web → Core | API v1 sobre conexión Core v5 y presentation ports Core | Core sigue single-site por conexión; rollback legacy permanece |
| Mobile → Web/API | auth, catálogos, ciclos, telemetría, commands, dosing y Automation v1 | alertas, health agregado y cámara no existen todavía |
| Mobile offline | cache GET network-first scoped y sesión read-only restaurable | mutaciones nunca se encolan offline |
| Desktop Linux | `.deb` amd64/arm64 con lifecycle y runtime verificados | CI ARM64 no acredita JetPack/hardware |

Mobile ya no contiene consumidor activo `/api/*` ni MQTT directo. Esto satisface
la migración estática, pero no autoriza retirar el rollback Web: aún faltan
telemetría operacional de cero uso, inventario de consumidores externos y una
ventana aceptada de reversión.

## 3. Versiones congeladas para el spine

| Contrato | Versión/fuente | Productor | Consumidor |
|---|---|---|---|
| API humana/dominio | `/api/v1`, `Web/docs/api/openapi.json` | Web/API | Mobile y clientes autorizados |
| Sync durable | Sync v1 + golden batches | Edge | Web/Core |
| Command fast path | MQTT v1 + golden messages | Web/API | Edge |
| Tramo físico | Serial v1 + golden frames | Edge | Firmware |
| Core | schema version 5 | Desktop SQL | Desktop y Web adapter Core |

No se cambian keys, paths, topics, frames, estados o ownership dentro de
HD-027. Una incompatibilidad requiere versionado y HARD GATE.

## 4. Harness objetivo

El verificador coordinador debe ejecutar fronteras reales en procesos aislados,
sin red externa ni datos persistentes del usuario:

1. comprobar que los fixtures Sync/MQTT copiados entre repos son idénticos;
2. ejecutar Edge HTTPS adapter ↔ Laravel real ↔ SQLite temporal;
3. ejecutar Web publisher ↔ broker efímero mTLS/ACL ↔ Edge ↔ SQLite;
4. ejecutar Desktop/Core ↔ Edge ↔ peer Firmware C++ sobre protocolo v1;
5. verificar OpenAPI v1 contra el conjunto de operaciones consumido por Mobile;
6. ejecutar tests Web de auth/dominio y tests Mobile de cliente/cache/UX;
7. producir un resumen por frontera y fallar cerrado si falta un toolchain.

La CI coordinadora puede instalar toolchains; localmente cada paso conserva su
preflight y timeout. Ningún paso usa `.env` real, MariaDB persistente, broker
institucional, hardware, certificados reales o secretos versionados.

## 5. Escenarios mínimos

- login, refresh rotatorio, logout, `401`, `403` y revocación;
- catálogos/ciclo/telemetría con zero frente a missing y UTC/freshness;
- command y dosing idempotentes con `202 != sent != ACK`;
- Automation con ETag/`If-Match`, conflicto `412` e historial real;
- MQTT duplicado/expiry/topic/identidad/certificado inválidos;
- Sync success, receipt mixto, response perdida, restart, retry y cursor durable;
- offline Mobile read-only, cache scoped y mutaciones bloqueadas;
- serial v1 ACK accepted/completed, ERROR, STATE y reconexión simulada.

Alertas, health físico, cámara y notificaciones push solo se prueban cuando sus
dominios existan; nunca se sustituyen con fixtures presentados como datos reales.

## 6. Slices de implementación

### Slice A — Auditoría y dependency repair

- documentar matriz y límites;
- corregir HD-027 para depender de HD-012, WB-006 y MB-006;
- actualizar WB-006: Mobile migrado, retiro operacional aún gated.

**COMPLETADO / PUBLICADO** en `f9aad7e`, Web `d766204`–`66f1366` y
Mobile `71d8043`–`1c54867`.

### Slice B — Conformance Web ↔ Mobile

- añadir manifiesto machine-readable de operaciones Mobile v1;
- validar paths/methods/security/OpenAPI desde Web;
- validar que el cliente Mobile usa exactamente esa superficie y errores.

**COMPLETADO / VERIFICADO**: 24 operaciones, 83 tests Web/1,560 assertions y
CI Mobile `35839253688` verde tras corregir portabilidad del test JVM; el
wrapper cross-platform se revalidó en `35840610464`.

### Slice C — Orquestador cross-repo

- componer verificadores existentes sin duplicar lógica;
- ejecutar cada frontera con timeout/cleanup y resumen estable;
- añadir CI coordinada sobre commits/branches explícitos.

**COMPLETADO / PUBLICADO** en `5fd918f` y estabilizado para Linux CI en
`71f45a3`–`0ca56c9`. El harness local pasó contratos, Sync HTTPS, MQTT mTLS,
simulación Desktop/Edge/Firmware/Core y Web. Mobile pasó primero en CI propia y
después dentro de la matriz unificada. El workflow usa acceso read-only al Web
privado sin imprimir ni versionar el credential.

### Slice D — Cierre

- ejecutar matriz completa;
- documentar evidencia, gaps y rollback;
- actualizar continuidad y cerrar HD-027 solo con todos los pasos verdes.

**COMPLETADO / VERIFICADO** en CI `35916704220` sobre Desktop `0ca56c9`, Web
`6f986b8` y Mobile `0fa9ccd`. Los seis pasos pasaron y el artifact
`hydrobox-ecosystem-integration-evidence` registró el schema
`hydrobox.ecosystem-integration-evidence.v1`, `outcome=passed`, refs completas y
duración por frontera. Evidencia adicional: 114 tests Desktop/Core, 83 tests Web
con 1,560 assertions y Mobile test/lint/assemble con build exitoso. Desktop #32
está cerrado; Epic #36 continúa abierto para las fases 24–28.

## 7. Criterios de aceptación

- una sola matriz identifica versión, owner y consumidor por frontera;
- Web y Mobile concuerdan sobre cada operación v1 consumida;
- Sync, MQTT y serial pasan sus harnesses independientes y coordinados;
- retry/restart/offline y casos negativos no pierden evidencia ni fabrican ACK;
- cleanup deja cero procesos, contenedores o DB temporales HydroBox;
- los gaps de fases posteriores permanecen visibles y no bloquean falsamente el
  spine ya implementable;
- no hay deployment, hardware real, secretos ni cambios incompatibles.

## 8. Continuidad

La matriz debe conservarse como regresión al cambiar cualquiera de sus
contratos o verificadores. La siguiente unidad funcional es Fase 24 / HD-014;
health, freshness y lifecycle se incorporarán al spine solo desde evidencia
real, sin reabrir HD-027 ni fabricar ACK/estado físico.
