# ERR-02 — Automatización y Reglas inteligentes

2026-10-11. HD-022 / Desktop #27 abierto. Publicado con CI propia verde;
no acredita el módulo posterior local de cierre/PDF.

## Cambios y contratos preservados

- Refresco sync y queued comparte frontera de lectura/presentación: distingue
  error de vacío, elimina tarjetas anteriores/parciales y libera Actualizar.
  Automatización muestra contadores desconocidos (—), no cero, y no cachea el
  fallo como snapshot reciente. Navegación puede solicitar lectura de nuevo;
  no se reintenta una mutación.
- Logs acotados: componente/operación/tipo/outcome, sin excepción cruda,
  traceback, SQL, datos personales, definiciones o identificadores de regla.
  ValueError arbitrario recibe fallback; solo un subconjunto de mensajes
  literales conocidos conserva texto público. No se admiten prefijos/regEx que
  permitan incrustar datos dinámicos como timezone. Conflicto/not-found tipado
  Smart Rules tiene aviso fijo para actualizar, no diagnóstico original.
- CRUD, toggle y duplicación llaman una sola vez al mismo service y conservan
  argumentos/expected_version. Fallo incierto no declara rollback ni éxito.
  Un guardado confirmado con fallo de refresco se presenta como lectura fallida,
  no se repite la escritura. Confirmación/cancelación de borrado intactas.
- Editor usa finally para deleteLater ante error de exec/definition. Validación
  inline de fecha contiene excepciones arbitrarias y conserva el mensaje DST
  fijo; no se altera conversión UTC, resolución de ambigüedad ni calendario.
- Historial Automation protege consulta/construcción de tabla/exec y elimina
  el diálogo parcial. Límite 200, columnas y etiquetas conservados. Dispatched
  sigue «Orden enviada», no ejecución confirmada; error_message no se muestra.

Sin SQL, services/engine/repository, schedulers, estados, permisos, API/MQTT,
calibración o hardware modificados. Reglas siguen páginas administrativas;
no se añade ninguna ruta al trabajador. UI exitosa mantiene layout/payloads.
No saneamiento universal ni rediseño de autenticación/autoridad.

## Evidencia y límites

`tests/test_rule_error_boundary.py`: 13 regresiones con Qt real y servicios/
catálogos sintéticos. Cubre fallos sync/queued, parcial render, cache inválida,
fallback/allowlists/conflicto, mutations sin retry, argumentos/versiones,
cancelación, cleanup de editor/historial y DST. Adversarial SQL/correo/password
sintético ausente de mensajes/logs; sin acceso a datos reales.
La prueba histórica que exigía DB unavailable en UI se corrige para exigir
mensaje seguro y contadores desconocidos, no se omite.

**109/109 focales Windows**, compilación/pip/diff check PASS. Linux usa source
tar publicado + cinco archivos read-only, contenedor efímero sin red/.env,
regresiones visuales de ambos roles y render responsive. Suite oficial usa
MariaDB temporal/fresh Core v7: **363/363 Python oficiales PASS**, cleanup
confirmado. **131/131 Linux** PASS más render responsive final, sin SQL ni
DB persistente modificados. No aceptación visual/hardware real nueva.
Evidencia fuera de Git `.hydrobox-review-20261011/err02-rules/`.
Workflow incluye módulo/vistas en ambos runners y habilita PYTHONFAULTHANDLER
para conservar stack nativo si vuelve a ocurrir CI-02; no se omiten renders.

Lecturas/mutaciones iniciales y construcción de tabla siguen síncronas. No se
resuelve generación/ownership de una lectura async concurrente con mutación
por este slice (PERF-01), ni logout/Home/PDF. Sin nueva aceptación física,
JetPack, media real, deployment ni cierre #27.

## Incidente CI del baseline anterior

`38172760558` sobre `769080b`, intento 1: ARM64 SUCCESS (126 UI/API, 1 skip
OpenAPI, 27 media/controller); amd64 176 UI/API pasan (1 skip), pero el proceso
render-desktop-ux.py responsive termina con SIGSEGV/exit 139. Codecs/artifact
final amd64 no llegaron a ejecutarse. No hay stack nativo ni causa demostrada.
No atribuirlo a SQL/hardware o al nuevo módulo que no existe en ese checkout.

La fuente publicada reproduce 11 veces el render responsive sin fallo en el
contenedor Linux local, con faulthandler. Primera ejecución conserva ocho PNGs
y manifest; otras diez son efímeras. No equivale al runner/deps exactos ni
demuestra fix. Se relanzó únicamente el job fallido (intento 2), sin modificar
el SHA ni publicar fuente nueva. Registrar resultado, conservar primer fallo
y deuda de diagnóstico CI-02; un rerun verde no demuestra causa ni corrección.
Resultado intento 2 **SUCCESS**: amd64 repite 12 scripts/entorno + 176 UI/API
(1 skip), render responsive/review/preferencias, 27 media/controller, lifecycle/
runtime y artifacts. ARM64 conserva SUCCESS del intento 1, no rerun: 126 UI/API
(1 skip) + 27 media/controller. SHA confirmado `769080b`; no acredita este
slice local ni su nuevo diagnóstico, ni JetPack/HIL/deployment.

Publicación autorizada `fd2bc51`/`a8b24cb`: CI `38174275713` SUCCESS en primer
intento, amd64 12 scripts/entorno + 201 UI/API y ARM64 151 UI/API (1 skip
OpenAPI por runner), incluidos 13 tests reglas y vistas. Ambos pasan 27 media/
controller/runtime/artifacts; renders responsive/review/preferencias y
lifecycle amd64 verdes. PYTHONFAULTHANDLER ya publicado, no reaparición de
CI-02 en este corte ni causa/fix demostrados del incidente anterior.
