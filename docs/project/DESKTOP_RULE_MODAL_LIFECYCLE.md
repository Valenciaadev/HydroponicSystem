# Reglas — ownership modal y guardas antes de WRITE

2026-10-12. Fase 31 / HD-022 / Desktop #27 abierto. 912b7c0/262a3af publicados;
CI 38217592720 SUCCESS ambos jobs. Complementa DESKTOP_RULE_READ_RESPONSIVENESS.md.

## Defecto reproducido

En b69ee14 una confirmación fake cambiaba ID Core 7→8 y devolvía Yes: ambas
vistas llamaban delete una vez para la regla anterior. Los lectores ya tenían
generation/owner, pero el WRITE tras exec_ carecía de la misma frontera. Repro
solo con Mock; ningún dato persistente ni equipo físico fue afectado.

## Contexto de interacción

El guard captura ID Core y epoch de página en Qt antes de la interacción. Debe
coincidir con el owner del snapshot de la lista; al cambiar sesión se requiere
Actualización explícita antes de otra acción. stop/hide/close incrementan epoch:
volver al mismo ID o reabrir la página no valida una confirmación anterior.

Se comprueba nuevamente después de aceptar el editor y justo antes de cada
service CREATE/EDIT/toggle/duplicate/delete. La definición usa el ID capturado,
no un getter tardío. Un provider que falla se trata fail-closed. La excepción
interna RuleInteractionExpired produce texto fijo y logs sin IDs, campos,
diagnósticos ni SQL. Solo se usa antes del handoff al service, por lo que «No
se envió esta operación» no afirma rollback de una operación ya enviada.

No es nueva autorización DB, mapping API/Core, control de roles ni garantía de
revocación distribuida. La ruta de desarrollo/compatibilidad conserva owner
None si coincide; la cuenta autenticada/rol siguen siendo responsabilidad del
flujo de acceso actual. Smart Rules conserva expected_version; servicios,
repositorios, payloads, scheduling/DST y protocolos permanecen iguales.

## Ownership de los diálogos

- Cada página guarda un solo diálogo activo: editor, confirmación o historial
  de ejecuciones. Mientras esté abierto se rechaza reentrada en otro editor,
  WRITE o historial. No se pierde el owner por reemplazar la referencia.
- stop/hide/close/Home close desprenden la referencia antes de reject. Los
  finally de la interacción hacen reject/deleteLater independientes incluso
  si exec/definition falla. Un reject que falla no salta deleteLater; logs solo
  incluyen operación y tipo de excepción. No se destruye el diálogo en mitad
  de exec: la destrucción diferida ocurre al regresar.
- El constructor de editor fallido limpia solo los nuevos QDialog hijos de
  esa fábrica. Conserva hijos anteriores; no hay barrido de ventanas ajenas.
- exec_message_box admite observer opcional para registrar la confirmación
  real, cuyo padre Qt sigue siendo la ventana superior. El observer se libera
  en finally, incluso si exec falla. Sin observer mantiene su comportamiento
  anterior; no se cambia la UI/semántica de todos los avisos incidentalmente.
- Historial de ejecuciones verifica contexto después de su query antes de
  construir/mostrar filas, bloquea reentrada y se cierra con la página. Sigue
  leyendo síncronamente; enviado no equivale a ejecución física confirmada.

## Resultado expirado y relectura

Una interacción expirada limpia snapshot/cache, deja contadores desconocidos y
un aviso inline recuperable si la página aún está activa. No abre un error
modal sobre un Home ya cerrado. No arranca el reread automático que borraría
el aviso: Actualizar consulta para la sesión actual explícitamente. Oculta,
solo se descarta/loguea. Cancelación/fallo ordinario mantiene el READ posterior
del slice anterior; jamás retry WRITE ni rollback/ACK fingido.

En este slice las queries de catálogos de editor y las escrituras eran síncronas. No se
les atribuye SLA ni una mejora de latencia de un segundo por estas guardas.
Primero se hace seguro el ownership; luego se podrá mover solo la lectura
a workers sin entregar un formulario viejo a otra sesión.

## Verificación y siguiente frontera

19 regresiones nuevas: sesión cambiada antes/durante/después del modal,
provider fallido, hide/reopen mismo ID, definición capturada y segundo check
pre-service, tarjeta vieja, reentrada, editor/confirmación/historial Qt reales,
fallo de constructor parcial/exec/definition/reject y Home close con otro
cleanup fallido. Los callbacks QTimer de fixtures capturan errores para que
una aserción no escape a Qt ni oculte la regresión como crash nativo.

**500/500 Python oficiales**, MariaDB temporal/fresh Core v7/cleanup PASS.
**185/185 focales Windows y Linux**; 19 regresiones nuevas incluidas, compilación/
pip/diff PASS. Responsive/review Linux ambos roles y modales reales con fixtures
PASS; formulario Automatizaciones/Smart y aviso inline de sesión inspeccionados.
Qt Windows nativo renderiza ambas confirmaciones/editores/avisos; confirmación
Smart y aviso de sesión inspeccionados con texto y sin recortes. No aceptación
física nueva ni prueba de datos/cámara/hardware reales.
CI 38217592720 sobre 262a3af SUCCESS ambos jobs, primer intento: 354/294 UI/API
(1 skip OpenAPI por runner), 19 modales incluidas, ambos 27 media/controller,
runtime/artifacts y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo.
Evidencia QA fuera de Git: perf01-rule-modals/. Catálogos d686ebb/aab4834 publicados,
38222219355 SUCCESS ambos jobs. Historial async ce582e6 local, push/CI pendientes:
DESKTOP_RULE_EXECUTION_HISTORY_RESPONSIVENESS.md. Siguiente: TZ-01 y
después Historial/figuras/PDF/escrituras y auditoría final/manuales/aceptación.
No DB persistente, SQL, contratos, framework, secretos, Jetson/servidor ni HIL.

## Continuidad 2026-10-16

TZ/Historial/PDF y alta gestionada tienen slices posteriores publicados; no
rehacerlos desde la instrucción histórica anterior (CURRENT_STATE manda).
Duplicar Automatizaciones en worker e68b8ce publicada con08c5c02, propia
CI38882119558 SUCCESS ambos intento1,717/672 UI/API,17 duplicación ambas.
Crear Automatizaciones pausadas181655f publicada con 2ddf6e5, propia
CI38885230796 SUCCESS ambos intento1,736/691 UI/API y19 de creación ambas,
conservando usuario/epoch
y guarda de otras interacciones hasta terminar WRITE/relectura. El decorador
termina al despachar; un slot/pending independiente sobrevive hide/close/sesión.
Comparte writer/pending con duplicación y captura definición/creador/días frozen.
No cambia editar/toggle/delete/Smart Rules ni confirmación física.
DESKTOP_RULE_CREATION_RESPONSIVENESS.md. Revisión UI posterior local:
DESKTOP_REVIEW_20261016.md.19 nuevas de creación,
875 oficiales/cleanup y165 focales Windows/Linux por perfil PASS. Alta99d2baf
con d61316f verificada por CI38880774819,700/655 UI/API,19 nuevas ambas,
sin rerun/SIGSEGV nuevo; esa CI no valida las escrituras posteriores de Reglas.
