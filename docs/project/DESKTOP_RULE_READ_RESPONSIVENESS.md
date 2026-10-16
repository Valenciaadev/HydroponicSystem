# PERF-01 — Lectores de Automatizaciones y Reglas inteligentes

2026-10-11; actualizado 2026-10-12. HD-022 / Desktop #27 abierto. Publicado y CI verde.

## Defecto reproducido y alcance

En dc15548, ambas vistas consultaban una vez durante su construcción y una
consulta fake demorada escribía una tarjeta después de hide. Repro aislado,
sin DB persistente. La frontera ERR-02 ya contenía errores públicos; no daba
ownership a las lecturas ni quitaba el coste SQL del constructor.

Home admin ahora usa defer_load=True: ninguna consulta de esas listas al
construirse o mientras están ocultas. showEvent inicia una lectura, no Home
change_view además de showEvent. Worker no recibe páginas/admin permisos nuevos.
Se comparte únicamente el lifecycle de presentación en views/rule_reads.py;
services, repositories, SQL, scheduling/DST/versiones y payloads no cambian.

## Ownership y single-flight

- Se captura en Qt el ID Core y un método de service no-Qt. Solo el método
  consulta en worker; widgets/provider de sesión se consultan y pintan en Qt.
  El ID sirve como ownership UI, no autorización DB ni sesión API/cámara.
- Generation/ID/permiso de entrega deben seguir vigentes. hide/close/Home close
  invalidan delivery y descartan tarjetas/cache/contadores. Reabrir mientras
  SQL antiguo sigue pendiente espera y agrupa una lectura de la sesión actual.
- Actualizar muestra Cargando y agrupa peticiones repetidas en una consulta
  posterior. Cancel delivery no cancela SQL, una transacción ni libera el slot
  antes de que termine. No hay queries solapadas en el lector async por vista.
- Cache de diez segundos de Automatizaciones solo aplica en la misma página
  visible y con el mismo owner; navegar fuera la invalida. show vuelve a leer.
- Pendiente/fallo no son cero reglas: contadores desconocidos; formato None
  es fallo, lista vacía real es el empty normal. Fallo de render parcial limpia
  todas las tarjetas. Errores/logs públicos siguen acotados por ERR-02.
- Constructor sin defer_load y refresh síncrono se conservan para compatibilidad;
  descartan delivery anterior. Esa ruta puede bloquear Qt/solapar una consulta
  antigua por compatibilidad: no se le atribuye la garantía async single-flight.

## Interacción con escrituras

Crear/editar/activar/duplicar/eliminar conservan las escrituras síncronas y
expected_version originales; el guard solo bloquea reentrada e invalida
lecturas anteriores antes de abrir formularios, confirmar o guardar. Un error
que abre un loop modal tampoco permite aplicar el snapshot pre-escritura.
Un refresco solicitado durante esa interacción espera hasta que termine.

Home deferred relee al salir de la interacción, también si se canceló o falló:
es una READ nueva, no retry automático de WRITE ni rollback/éxito asumido.
Así cancelar no deja la lista vacía esperando otra acción del usuario. Si la
página se ocultó/cerró entretanto, no arranca esa lectura. Una escritura
confirmada seguida de error de lectura permanece confirmada en persistencia;
la UI presenta lista no disponible, no éxito de refresh ni ACK físico.

No se trasladan catálogos del editor/historial de ejecuciones a workers en este
slice. Ownership/cierre y guardas de identidad WRITE se implementaron en el
seguimiento 912b7c0/262a3af publicado, CI 38217592720 SUCCESS ambos jobs:
DESKTOP_RULE_MODAL_LIFECYCLE.md. Catálogos d686ebb/aab4834 publicados, CI
38222219355 SUCCESS ambos jobs. Historial async ce582e6 local, push/CI pendientes:
DESKTOP_RULE_EXECUTION_HISTORY_RESPONSIVENESS.md.
No se afirma que ocultar una página cancele o revierta una operación ya enviada.

## Verificación

Regresiones con fixtures de ambas vistas: constructor lazy, UI activa durante
query realmente bloqueada, thread de query y render, refresh coalesced, hide/
close/sesión/reopen, compat sync, fallo/ausencia/render parcial/retry, invalidación
pre-mutation/error modal y reentrada, post-mutation READ sin retry WRITE,
cancelar sin delete, provider roto y Home admin/worker/cleanup independiente.
No se mide una SLA física con demoras sintéticas.

**19 regresiones nuevas; 481/481 Python oficiales**, MariaDB temporal/fresh
Core v7/cleanup PASS. 151/151 focales Windows y Linux en el corte intermedio;
tras añadir validación de None/cancelación y reread de interacción fallida,
**70/70 focales finales en ambas plataformas**. Compile/pip/diff PASS.
Workflow incluye el módulo en amd64/ARM64. Publicado be21198/b69ee14:
38211588255 SUCCESS ambos jobs, primer intento; 335/275 UI/API (1 skip OpenAPI
por runner), 19 lectores incluidas, ambos 27 media/controller, runtime/artifacts
y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo.

QA de geometría espera los lectores nuevos antes de verificar/capturar tarjetas;
ese wait es solo fixture/render y no bloquea la navegación productiva. Render
responsive y review Linux ambos roles PASS; Automatizaciones y empty de Reglas
inspeccionados. Seis estados loading/ready/error por plataforma final renderizados
con fixtures: Qt Windows y Linux, con texto/contadores/botones sin recortes.
Lectura/error Windows y tarjeta Smart/errores Linux inspeccionados visualmente.
Evidencia fuera de Git: .hydrobox-review-20261011/perf01-rule-reads/.

Historial/figuras/PDF/escrituras y PERF-01 global siguen abiertos. No cambiar
framework, contratos ni DB persistente; no Jetson/servidor/hardware/deployment.

## Continuidad 2026-10-16

El historial de catálogos/ejecuciones anterior quedó publicado/verificado; refs
actuales en CURRENT_STATE. Alta gestionada99d2baf publicada con d61316f, propia
CI38880774819 SUCCESS ambos intento1,700/655 UI/API y19 nuevas ambas.
Duplicar Automatizaciones e68b8ce publicada con08c5c02, propia CI38882119558
SUCCESS ambos intento1,717/672 UI/API y17 duplicación por arquitectura. Crear
Automatizaciones pausadas181655f publicada con 2ddf6e5, CI propia38885230796
SUCCESS ambos intento1,736/691 UI/API y19 de creación por arquitectura; snapshot frozen y writer
común/pending hasta relectura/contexto/resultado ambiguo sin retry. No se mueven
editar, activar, eliminar ni Smart Rules/control. El reader anterior no libera
busy ni publica filas durante WRITE; resultados READ/render/dispatch separados.
DESKTOP_RULE_CREATION_RESPONSIVENESS.md. Revisión UI posterior local en
DESKTOP_REVIEW_20261016.md; no implica otras WRITE nuevas.19 nuevas de creación,
875 oficiales/cleanup y165 focales Windows/Linux por perfil PASS. No rehacer
lectores ni deducir aceptación física o un SLA de estas pruebas.
