# Reglas — eliminación confirmada fuera de Qt

2026-10-16. Código17a1578 publicado con11166b2. CI38973294768 roja por CI-06.

Actualización de sucesor: fix test-only2474542 publicado conc6b24cb/1add2a9;
propia CI38976160243 SUCCESS ambos intento1,871/826 UI/API (1 skip por job),
23 eliminación/17 dosis/1 retenida catálogo confirmadas ambas,15 scripts y ambos
27 media/runtime/renders/artifacts PASS. No rerun ni reinterpretación del rojo.
Sucesor toggle manual locald242de9: DESKTOP_ACTUATOR_TOGGLE_LIFECYCLE.md;
su propia CI sigue pendiente, no se acredita por el padre verde.
Fase31 / PERF-01 / HD-022 / Desktop #27 OPEN. Solo eliminación
de AutomationView y SmartRuleView(defer_load=True), ruta Home. No SQL, permisos,
calendarios, dependencias, transporte ni contratos nuevos. No opera hardware.

## Auditoría y diseño

Ambas vistas llamaban delete en Qt tras confirmar. Los dos servicios delegan
borrado lógico a su repository: deshabilitar, deleted_at con hora normal del
repository y versión+1. No borran ejecuciones ni envían una orden de parada.
Auto bloquea fila y limpia next_run_at de su calendario en la misma transacción;
no recibe expected_version. Smart bloquea fila y exige expected_version antes
del UPDATE. Ambos hacen commit/cierre antes de get_rule(include_deleted=True):
puede fallar esa lectura cuando el borrado ya persistió. Servicio/SQL intactos.

El modal sigue en Qt, con No predeterminado, parent/observador y guardas tras
confirmar. Se copia la tarjeta antes de mostrarlo; en Home se captura snapshot
frozen UUID canónico y versión positiva solo Smart. Así no se cambia el objetivo
por mutación del dict durante el bucle modal o la espera en pool. Cancelar,
ocultar/reabrir/cambiar sesión durante confirmación no acepta WRITE. Standalone
sigue síncrono, ahora también usa la copia del objetivo anterior al modal.

Tras Yes y guarda de contexto, writer/pending común con crear/editar/duplicar/
habilitar hasta READ de reconciliación. Bloquea segunda confirmación, otras
mutaciones/historial/refresh. Worker captura solo puerto y snapshot, sin QWidget,
getter de sesión, conexión Qt o fecha de borrado fabricada por la vista.
Usuario/epoch son ownership de presentación en Qt, no autorización DB nueva.

Solo bool/mensaje público vuelve a Qt. Confirma mismo UUID, estado bool/int0
deshabilitado, deleted_at datetime UTC naive y versión: positiva Auto, observada
+1 Smart. Auto exige next_run_at explícito None. No aplicar el validador toggle
Smart, cuyo no-op sí admite versión igual. No es bloqueo global ni prueba que
otro cliente no cambie después del commit. Resultado ausente/ambiguo o error no
reintenta ni finge rollback. READ/render/dispatch posterior fallido se distingue
del WRITE confirmado. Cerrar/ocultar/cambiar sesión/destruir descarta delivery
viejo, no aborta una escritura aceptada incluso aún en pool. El aviso conserva
historial y dice que no confirma una detención del equipo; no cancela una orden
en curso ni convierte borrado lógico en ACK físico.

## Regresión y evidencia

23 nuevas sin herencia que duplique discovery: botón Eliminar y Sí/No reales,
No predeterminado, ownership/cierre de modal, progreso Qt mientras WRITE está
retenido, worker y delivery acotado. Captura antes del modal/pool con tarjeta
mutable, snapshots frozen sin QWidget, target/versión inválidos, cambio de actor/
epoch/provider durante confirmación y al aceptar; nunca WRITE sin confirmación.
Slot compartido y segunda confirmación, hide/show/actor/destrucción, READ vieja/
lenta/fallida/render, dispatch/rechazo, resultados UUID/estado/versión/deleted_at/
next_run ambiguos, mensajes públicos y errores privados sin retry. Servicios/
repositories reales con conexiones inyectadas comprueban reloj, lock, UPDATE
solo lógico sin tocar ejecuciones, limpiar calendario Auto, versión Smart,
conflicto antes de UPDATE y fallo post-commit sin rollback/repetición.
Standalone conserva llamada síncrona y target copiado antes del modal.

Los dos escenarios READ de bucle modal/reentrada del decorador usan ahora el
modo standalone síncrono; sus callbacks Qt no se ejecutan desde un fake de
worker. El camino Home async tiene las regresiones dedicadas anteriores.
Matriz inicial75/75 PASS. Triggers/comandos/guard CI incluyen nuevo módulo en
amd64 y ARM64 sin retirar cobertura previa. Compilación/pip check PASS.

992/992 oficiales PASS, fresh Corev7/MariaDB10.6 temporal con verificador
existente; cleanup y ausencia del contenedor exacto
hydrobox-automation-repository-test-20261016124523-e8cd4b confirmados.
282/282 finales PASS por perfil: Windows Qt windows explícito, Linux vendor
y Linux venv system-site-packages. Linux offline/network none sobre imagen
existente, sin JetPack/HIL. Compilación/pip check/diff/staging completo PASS.
Sin fallos nuevos en esas matrices locales. Publicación/CI propia auditadas abajo.

Push autorizado24e2501/fd07e8a cumplido: propia CI38949242042 SUCCESS ambos
jobs intento1, SHAfd07e8a82608be796b44540e7d42927a2d69ef2b:830/785 UI/API
(1 skip OpenAPI cada uno),22 toggle confirmadas en cada arquitectura,15 scripts
y ambos27 media/runtime/renders/artifacts; sin rerun. Ese run valida habilitar/
pausar, NO este sucesor de eliminación aún local.

Push autorizado17a1578/11166b2 cumplido: propia CI38973294768 intento1,
SHA11166b224c3f4a7bd48979f3c84ccebc0ae6300c: ARM64 SUCCESS808 UI/API (1 skip),
27 media/artifact; amd64 FAILURE853 UI/API (1 fail/1 GeneratorExit secundario/
1 skip) en test_confirmed_edit_keeps_version_and_selected_keys.23 eliminación
confirmadas en cada arquitectura;15 scripts amd64 PASS, sin acreditar etapas
runtime/renders/media saltadas. No rerun. CI-06 reproduce fixture que afirma
WRITE antes de ejecutarse también en archive previofd07e8a; fix test-only
2474542 con153 focales por perfil y propia CI38976160243 verde como consta arriba. Ver
DESKTOP_RULE_CATALOG_TEST_SYNC.md. No atribuir el fallo a borrado lógico ni Qt/OS.

## Continuidad y límites

Después de propia publicación/CI, auditar solicitudes de control de Actuadores
y dosificación: captura de actor/intent, persistencia, gateway y tracking. Solo
lectura/simulación; antes de mover escrituras diseñar su frontera de aceptación
y resultado ambiguo, sin retry físico automático ni mezclar desired/reported o
sent/ACK. No implementar transporte real ni operar bombas por esta auditoría.
Auditoría cumplida y guardas acotadas de modal de dosis publicadas c6b24cb:
DESKTOP_DOSING_MODAL_LIFECYCLE.md. Envíos físicos siguen síncronos/contrato
existente. Toggle manual protegido en sucesor locald242de9; continuar diseño de
operación completa/ownership con SAFE_OFF tras verificar su propia CI.

Sin cancelación SQL, durabilidad extra, menor RSS/latencia medida ni SLA DB/red/
Jetson. Otras WRITE/control, volumen/paging/draw/disco, CI-01, manuales y
aceptación integral siguen pendientes. #27/PERF-01/CTRL-01/OPS-01 abiertos.
Sin .env/DB persistente/secretos/Web/Mobile/Jetson/servidor/hardware/deployment.
QA ignorado .hydrobox-review-20261016/rule-delete/.
