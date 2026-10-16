# Automatizaciones — edición fuera de Qt

2026-10-16. Códigob97bb4f publicado con9beb14e, propia CI38940720034 verde.
Fase31 / PERF-01 / HD-022 / Desktop #27 OPEN. Solo editar en
AutomationView(defer_load=True), ruta Home. Sin SQL, permisos, dependencias,
contratos, política de calendario o control físico nuevos.

## Auditoría y diseño

edit_rule llamaba update_automation en Qt después de catálogos/editor. El editor
conserva enabled de la fila y produce claves, estado/duración/dosis, calendario,
fecha/hora/zona/días/gracia y usuario actual. El servicio valida/normaliza y
calcula next_run_at con su hora habitual de procesamiento. Repository abre
conexión/transacción, bloquea la fila, aumenta versión, actualiza definición y
calendario/días, conserva creador (no lo reescribe), hace commit/cierra y consulta
get_rule. Esa última lectura puede fallar después de una escritura persistida.

Automation NO recibe expected_version en update_automation: no se añade ese
parámetro ni se atribuye protección optimista por copiar el editor. Se conserva
el contrato de concurrencia anterior; no se reimplementa el calendario en Views.
Tampoco se usa el snapshot de creación que exige pausa: editar conserva tanto
activa como pausada, sin habilitar/pausar implícitamente desde el formulario.

La tarjeta se copia antes del modal. AutomationEditSnapshot frozen captura UUID
canónico, estado bool/entero0–1 y pares clave/valor planos del formulario; exige
que enabled conserve ese estado. El helper existente copia secuencias a tuplas
recursivas (días sin alias mutable), admite Decimal/fecha/hora y rechaza QWidget/
callables/dicts arbitrarios. repr oculta definición. El worker captura solo
puerto y snapshot, no QWidget/getter de sesión/conexión Qt ni hora calculada por
la vista. Creador/definición no se recapturan tras cambiar de sesión.

Writer/pending común con crear/duplicar, independiente del decorador, hasta
resolver la READ de reconciliación. Bloquea otras mutaciones/historial/refresh;
READ anterior no libera busy ni publica filas viejas. Usuario/epoch antes de
dispatch y al presentar. Ocultar/cerrar/cambiar sesión/destruir descarta delivery
obsoleto, no aborta una escritura aceptada incluso aún en pool. No segundo slot.

Solo bool/mensaje público llega a Qt. Confirma resultado del servicio con mismo
UUID, estado bool/entero0–1 coincidente, versión entera positiva y next_run_at
explícito: None pausada, datetime UTC naive activa. No exige observed_version+1
ni prueba identidad de cada campo frente a cambios concurrentes de otro cliente.
No representa bloqueo optimista o snapshot DB global. «Edición confirmada» no
afirma pausa/ejecución/ACK. Error/resultado ambiguo no provoca retry ni rollback
fingido; READ/render/dispatch posterior fallido se distingue de WRITE confirmado.
Allowlist/logs siguen componente automation. Servicio/SQL/creador/calendario/
transacciones y standalone síncrono no cambian. Smart Rules mantiene su propio
expected_version. No se mueve activar/pausar/eliminar ni se opera hardware.

## Regresión

21 nuevas sin heredar tests ni duplicar discovery: Editar/catálogos/Guardar reales
para ambos estados, thread worker/delivery Qt/progreso; pool con snapshot frozen,
mutación de tarjeta/días/formulario/actor; copia de target antes del editor;
rechazo de QWidget/estado/UUID; resultados ambiguos de UUID/estado/versión/next_run,
validación pública y errores privados. Sin simular expected_version: un resultado
con versión posterior válida no se rechaza por no ser versión observada+1.
Mutaciones cruzadas/duplicación/historial/refresh, hide/show/actor/destrucción,
READ vieja/lenta/fallida/render/dispatch/rechazo; guardas antes/después de editor y
antes de aceptar, cancelación y compat standalone. Servicio real comprueba los
tres calendarios activos/pausados y hora de procesamiento, set_state/run_for/
nutrient_dose (solo definición, sin I/O físico). Repository real con conexión
inyectada comprueba lock/version+1/creador no reescrito/estado/calendario/días y
commit/cierre una vez antes de get_rule fallido, sin rollback/retry.
165 focales intermedias offscreen PASS; triggers/comandos de ambos jobs CI y
guard de cobertura incluyen el módulo.

**947/947 oficiales PASS**, fresh Corev7/MariaDB10.6 temporal, verificador/
cleanup y ausencia del contenedor exacto
hydrobox-automation-repository-test-20261016112459-c705ba confirmados.
**237/237 finales PASS por perfil** Windows Qt windows explícito, Linux vendor
y Linux venv system-site-packages; Linux offline/network none sobre imagen
existente, no JetPack/HIL. Compilación/pip check/diff/staging completo PASS.
QA ignorado .hydrobox-review-20261016/automation-edit/, sin .env/DB persistente.

Push autorizado1970225/48aea7a cumplido: propia CI38938948050 SUCCESS ambos
jobs intento1, SHA48aea7a996796e8e31d9f3dbb66ce287e6a05dcc:787/742 UI/API
(1 skip OpenAPI cada uno),19 edición Smart confirmadas por arquitectura,
15 scripts y ambos27 media/runtime/renders/artifacts; sin rerun. Ese run valida
Smart, NO esta edición Auto nueva.

Push autorizado b97bb4f/9beb14e cumplido: propia CI38940720034 SUCCESS ambos
jobs intento1, SHA9beb14e64f144ce2527f5bbac1f2564b5077da4a:808/763 UI/API
(1 skip OpenAPI cada uno),21 edición Auto confirmadas en cada arquitectura,
15 scripts y ambos27 media/runtime/renders/artifacts. Sin rerun. Esa evidencia
no cubre el sucesor habilitar/pausar descrito en DESKTOP_RULE_TOGGLE_RESPONSIVENESS.md.

## Continuidad / límites

Después de su propia publicación/CI, auditar habilitar/pausar de ambas familias
por separado: Auto calcula próxima ejecución y actualiza regla/calendario;
Smart usa expected_version y puede no aumentar versión si ya coincide el estado.
No aplicarles sin adaptar el validador de edición Smart que exige versión+1.
Conservar guardas de sesión, resultados ambiguos y servicios/SQL; control físico
permanece fuera. Eliminación se mantiene como frontera separada.
Auditoría y slice habilitar/pausar publicados en24e2501/fd07e8a; ver
DESKTOP_RULE_TOGGLE_RESPONSIVENESS.md, propia CI38949242042 SUCCESS ambos intento1.

Sin cancelación SQL, durabilidad extra, menor latencia/RSS o SLA DB/red/Jetson.
Otras WRITE, volumen/paging/disco/draw, CI-01, manuales y aceptación integral
pendientes. #27/PERF-01/CTRL-01/OPS-01 abiertos. Sin .env/DB persistente,
secretos, Web/Mobile, Jetson/servidor/hardware o deployment.
