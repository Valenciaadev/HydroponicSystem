# ERR-02 — Actuadores, Características y dosificación

2026-10-11. HD-022 / Desktop #27 abierto. Módulo publicado, CI verde tras rerun;
primer incidente nativo conserva deuda de diagnóstico CI-02.

## Alcance

- Catálogo Actuadores: fallo vs vacío normal, limpieza de tarjetas/controles
  antiguos o parciales, retry por reapertura sin duplicados. Refresco sync y
  queued: aviso fijo, invalida labels/tooltips de evidencia anterior, luego
  permite recuperación. Un fallo de commands no dice «sin órdenes recientes».
- Características: lectura sync/deferred y presentación parcial fallida limpian
  los siete campos. Ausencia se distingue de error; sin key/diagnóstico en
  stdout, UI o log. Apertura de ambos modales usa error fijo.
- Dosificación: error de nutriente vs ausencia, no cachear fallo como éxito
  vacío; contexto inválido limpia nombre/hint y deshabilita Suministrar. Se
  mantiene BackgroundCall y entrega Qt queued ya existentes.
- Toggle/dosis: errores arbitrarios dan resultado **no confirmado**; no
  afirma rollback físico ni reintenta una mutación. Dosis preserva solamente
  validaciones ValueError literales conocidas. `tracking_error` se muestra
  como advertencia de seguimiento, no rechazo ni aplicación confirmada.
- Services de command/dosing: mismo UUID, orden create→submit→mark_sent y
  best-effort mark_failed, mismos retornos/scalars/estados/transacciones.
  Tracking error sigue `None|string`, ahora texto fijo. Persistencia de error
  del adaptador y logs del seguimiento/fallo ya no llevan diagnóstico crudo ni
  traceback. El tipo de excepción y UUID de dominio siguen siendo correlación.

## Bug de propietario del modal corregido

La ruta real `ActuatorView._open_dialog` pasaba la vista como padre Qt, pero
el diálogo buscaba gateway/sesión directamente en ella; esas capacidades
pertenecen a la aplicación. Ahora inyecta `control_owner` separado del padre
visual, más la capacidad `can_control && allow_dose_management` vigente.
Suministrar permanece bloqueado para Trabajador incluso por llamada directa
desde esa ruta. El administrador conserva el gateway/ID de su aplicación.
No se habilita transporte productivo: `DisabledEdgeCommandGateway` sigue
fail-closed; las pruebas solo usan gateways simulados.

## Invariantes y límites

`accepted` no es ACK, `sent` no es ejecución, `desired` no es `reported` y no
se crea nutrient_application por un clic. No schema/SQL, API/MQTT/protocolo,
calibración, transacción ni rediseño de permisos. No conversión de errores de
transporte en hechos físicos nuevos. Apariencia anterior del toggle ante
excepción no prueba rollback de intención ni hardware.

No se redacta universalmente todo el proceso: cadenas de causa de DispatchError
siguen internas, otras fronteras deben contenerlas. Resultados válidos de
services/repositories mantienen sus contratos; malformed result envelopes,
filas eliminadas tras cargar catálogo y eventos posteriores fuera de este
alcance no se acreditan saneados. Automation/Smart Rules, logout/Home, escritura/
cleanup PDF, lecturas iniciales síncronas y PERF-01 siguen pendientes.
La lectura de nutriente puede repetirse por acción del usuario/reapertura;
ninguna mutación se reintenta automáticamente. No aceptación visual nueva,
Jetson/relay ni hardware físico.

## Regresiones

`tests/test_control_error_boundary.py`: 22 pruebas con Qt real, repositorios,
gateway y datos sintéticos. Fallo/tracking/mark_failed preservan UUID y no
duplican entrega; logs/UI/retornos/persistencia no contienen diagnóstico SQL,
correo o password sintéticos. Incluye sync/deferred, invalidación de datos,
parcial render/metadata, retry sin widgets duplicados, advertencias sin ACK,
validaciones conocidas y ruta real del modal para ambos roles.

Focales Windows finales: **99/99 PASS**, compilación/pip/diff check correctos.
Un primer proceso focal sin salida se detuvo tras identificar sus dos procesos
exactos; la repetición con diagnóstico de bloqueo pasó (26 tests). No se
atribuye al producto ni se acepta como prueba ese intento interrumpido.
Primer corte antes del ajuste de propietario: 120 Linux y 349 Python PASS;
no acreditan la fuente final. Repetición final: **121/121 Linux** y
**350/350 Python oficiales** con MariaDB temporal, fresh Core v7 y cleanup
confirmado. No DB persistente ni SQL modificados. Compilación final PASS.
Linux usa tar versionado + siete archivos read-only, contenedor efímero sin red
ni `.env`; evidencia fuera de Git `.hydrobox-review-20261011/err02-control/`.
Publicado `f261f39`/`769080b`: `38172760558` intento 2 SUCCESS. amd64
176 UI/API y ARM64 126 UI/API (1 skip OpenAPI por runner), incluidos 22 tests
control y services compat. Ambos pasan además 27 media/controller/runtime y
artifacts; amd64 renders/lifecycle verdes en rerun. ARM64 conserva su SUCCESS
del intento 1. Primer amd64 exit 139 en renderer tras tests verdes sigue
CI-02, no causa/fix demostrado; 11 renders fuente publicada Linux local pasan.
Este run no acredita el nuevo módulo local de reglas; ver su documento.
