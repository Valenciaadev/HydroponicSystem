# PERF-01 — Preparación async de editores de Reglas

2026-10-12. Fase 31 / HD-022 / Desktop #27 abierto. d686ebb/aab4834 publicados;
CI 38222219355 SUCCESS ambos jobs. Continúa DESKTOP_RULE_MODAL_LIFECYCLE.md.

## Ruta real y compatibilidad

Las páginas admin de Home usan defer_load=True. Crear/editar ahora abre una
ventana centrada de preparación, con progreso indeterminado y Cancelar, sin
esperar SQL antes de mostrar feedback. Solo al recibir ambos catálogos se
cierra la preparación y se abre el editor existente, también centrado. No se
construye un formulario incompleto ni se modifica su diseño/validación.

Automation captura métodos list_actuators/list_nutrients; Smart captura
list_sensors/list_actuators. Un único worker por lector de catálogos llama
ambos ports con active_only=True. En Qt se comprueba ID Core/epoch/diálogo
exacto y se construyen/pintan widgets. Ningún getter o constructor Qt corre en
worker. WRITE sigue sync y las guardas pre-service/versiones/creator anteriores
se conservan; no hay retry de WRITE, ACK o rollback fingidos.

El constructor sin defer_load mantiene la preparación síncrona para compat;
los constructores públicos de AutomationDialog/SmartRuleDialog siguen
recibiendo listas. No se promete latencia/single-flight de esa ruta sync.
Worker no recibe nuevas vistas/permisos; API/Core auth siguen separados.

## Ownership, cierre y reintento

- El reader es hijo de la página, no del popup descartable: cancelar y volver
  a abrir no permite solapar SQL ni destruir el owner mientras termina.
- La petición contiene diálogo, query plain y contexto. Se usa identidad de
  petición y de modal, no solo ID de usuario. Cancel/hide/close/Home close/
  finally invalidan delivery; el slot permanece ocupado hasta terminar SQL.
- Una reapertura mientras el query viejo sigue activo espera en la ventana de
  carga. Peticiones repetidas coalesce solo la última. El resultado viejo no
  puede abrir el formulario nuevo, aunque use el mismo usuario.
- Si falla un catálogo no se entrega el otro a un editor parcial. Tuple con
  dos listas es el formato interno esperado; None es error, listas vacías
  reales son normales y se conserva la validación existente sin fake ceros.
- Error: mensaje fijo inline, sin diagnóstico/SQL, Reintentar explícito y
  Cancelar disponible. La petición completada se retira antes de pintar el
  fallo o aceptar el popup: finished no dispara retries automáticos.
- Cambiar sesión/epoch o fallar el provider rechaza la preparación, no crea
  editor ni envía WRITE. El handoff y guardar siguen verificando el contexto.
  No se afirma que cancelar detenga SQL o revierta una operación enviada.
- Los ports se consultan como antes, no en una nueva transacción/snapshot DB
  atómico. DTOs y claves/unidades/filtrado de actuadores se conservan.

## Regresiones y límite de evidencia

17 casos nuevos en ambos tipos de reglas: constructor lazy, consulta bloqueada
con Qt activo/threads separados y construcción en Qt, create/edit confirmados
con payload/versiones, cancelación con éxito/error tardío, primer/segundo query
fallido sin formulario parcial ni auto-retry, None/retry/empty, requests
coalesced, reapertura en vuelo con datos nuevos, sesión/hide/Home close, guardas
del editor después del handoff y fallo de accept contenido. Todas las queries
son fixtures; no DB persistente ni HIL. La actividad durante una demora fake
no es SLA física de clicks/SQL/Jetson.

**517/517 Python oficiales**, MariaDB temporal/fresh Core v7/cleanup PASS.
**202/202 focales Windows y Linux**, incluidas las 17 regresiones nuevas;
compile/pip/diff PASS. Renders responsive/review Linux de ambos roles PASS.
Preparación loading/error y handoff al editor se renderizaron con fixtures
en Linux y Qt Windows; carga Windows y error/editor Linux inspeccionados.

El primer QA específico falló al restaurar la propiedad side_effect de un Mock,
no en las 202 pruebas ni en los renders generales. El script fuera de Git se
corrigió para parchear el método del repository, y solo esa captura se repitió:
PASS Linux/Windows, sin rerun de suite ni cambio de producción para ocultarlo.
QA espera lectura/layout/paint solo antes de capturar; no se añade wait a la
navegación productiva. Evidencia fuera de Git: perf01-rule-catalogs/.
CI 38222219355 SUCCESS ambos jobs primer intento sobre aab4834: 371/311 UI/API
(1 skip OpenAPI por runner), 17 catálogos, ambos 27 media/controller, runtime/
artifacts y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo.

Historial ejecuciones async ce582e6 local verificado; push/CI propios pendientes.
Ver DESKTOP_RULE_EXECUTION_HISTORY_RESPONSIVENESS.md. Siguiente: TZ-01 (datos
horarios obsoletos) y después Historial general/figuras/
PDF/escrituras y demás deuda/documentación/testing/aceptación de #27. Sin SQL,
contratos, cambios Qt/framework, secretos, servidor/Jetson ni deployment.
