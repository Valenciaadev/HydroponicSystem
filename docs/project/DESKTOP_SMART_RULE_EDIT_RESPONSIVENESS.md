# Smart Rules — edición versionada fuera de Qt

2026-10-16. Código1970225 publicado con48aea7a, propia CI38938948050 verde.
Fase31 / PERF-01 / HD-022 / Desktop #27 OPEN. Solo editar en
SmartRuleView(defer_load=True), ruta Home; no activación/eliminación ni control.
Sin SQL, permisos, dependencias, motor o contratos nuevos.

## Auditoría y diseño

edit_rule llamaba update_rule en Qt tras catálogos/editor. El editor conserva
is_enabled de la fila, sin control para cambiarlo; el usuario actual se captura
en Qt. SmartRuleService valida catálogos/números y pasa expected_version.
Repository abre conexión/transacción, SELECT FOR UPDATE, comprueba versión,
actualiza version+1/definición/estado, conserva creador (no lo escribe), hace
commit/cierra y después get_rule. Fallar esa lectura puede dejar WRITE persistido.

La tarjeta se copia antes de abrir el editor, no después: UUID/versión/estado
pertenecen a la intención abierta, no a un dict de tarjeta mutable durante el
modal. SmartRuleEditSnapshot frozen captura esos valores y la definición plana
con el helper existente (incluye Decimal/creador del editor; repr oculta campos).
Solo admite UUID canónico, versión entera positiva y estado bool/entero0–1 de
la fila, con definición que conserva ese estado. Rechaza QWidget/valores no
planos o cambio de estado antes del dispatch; el servicio sigue validando el
dominio y repository sigue controlando conflictos. No se reutiliza el snapshot
de creación que exige pausa: se conservan tanto reglas activas como pausadas.

El worker recibe solo puerto update_rule y snapshot, no QWidget/getter de sesión
ni conexión Qt. Conserva expected_version/UUID/definición aunque cambien los
objetos originales o actor tras aceptar. Writer/pending común con crear sigue
ocupado hasta resolver READ de reconciliación; no hay segundo slot que solape
mutaciones. READ anterior no libera busy ni publica filas antiguas. Guardas de
usuario/epoch antes del dispatch y al presentar. Cerrar/ocultar/cambiar sesión/
destruir descarta delivery obsoleto, no cancela SQL aceptado incluso aún en pool.

Entrega solo bool/mensaje público; confirma únicamente mismo UUID, estado
bool/entero0–1 igual al capturado y versión entera exactamente expected_version+1.
Una lectura posterior con otra versión/estado no demuestra esta edición: queda
no confirmada, sin retry. Mensaje «Edición confirmada», no afirma pausa ni ACK.
Conflicto/not-found/validación mantienen la allowlist Smart; errores privados
solo tipo/componente/operación/outcome. READ/render/dispatch de reconciliación
fallidos tras WRITE confirmado se distinguen de fallo de edición. No rollback
fingido por error post-commit. No exclusión global entre clientes.

Standalone/defer_load=False conserva servicio síncrono. No cambian creación
pausada, duplicación Auto, editar Auto, toggle/delete, transacciones, creador
persistido ni control físico. La conexión nace/cierra en el repository existente.

## Regresión

19 nuevas, sin heredar tests de las fixtures ni duplicar discovery: Editar/
catálogos/Guardar reales para ambos estados, thread worker/delivery Qt/progreso;
snapshot frozen y pool pendiente, alias de tarjeta mutado durante el editor,
rechazo de estado/target/valores no planos; UUID/estado/versión de resultados
ambiguos, errores privados/conflicto/not-found/validación; mutaciones cruzadas,
refresh, hide/show/actor/destrucción, READ antigua/lenta/fallida/render/dispatch,
guardas de identidad antes/después del editor y antes de aceptar, cancelación,
standalone y hide durante reconciliación. Servicios/repository reales con
conexión inyectada verifican lock/version+1/creador no reescrito/estado conservado,
commit una vez antes de get_rule fallido; conflicto de versión hace rollback
sin UPDATE/commit/retry.140 focales intermedias offscreen PASS.
El módulo se añade a triggers/comandos de ambos jobs y guard de cobertura CI.

**926/926 oficiales PASS**, fresh Corev7/MariaDB10.6 temporal, verificador/
cleanup y ausencia del contenedor exacto
hydrobox-automation-repository-test-20261016110223-27d4f5 confirmados.
**216/216 finales PASS por perfil** Windows Qt windows explícito, Linux vendor
y Linux venv system-site-packages; Linux offline/network none sobre imagen
existente, no JetPack/HIL. Compilación/pip check/diff/staging completo PASS.
QA ignorado .hydrobox-review-20261016/smart-edit/, sin .env/DB persistente.

Push autorizado5d486d2/044939d cumplido: propia CI38936085755 SUCCESS ambos jobs
intento1, SHA044939dd35f8596e77ddb16440d382b689b99a3a:768/723 UI/API (1 skip
OpenAPI cada uno),19 creación Smart confirmadas por arquitectura,15 scripts y
ambos27 media/runtime/renders/artifacts; sin rerun. Ese run acredita creación,
NO esta edición nueva.

Después, push autorizado1970225/48aea7a cumplido: propia CI38938948050 SUCCESS
ambos jobs intento1, SHA48aea7a996796e8e31d9f3dbb66ce287e6a05dcc:787/742 UI/API
(1 skip OpenAPI cada uno),19 edición Smart confirmadas en cada arquitectura,
15 scripts y ambos27 media/runtime/renders/artifacts; sin rerun. No acredita
el sucesor de edición Auto.

## Siguiente frontera / límites

Después de su propia publicación/CI, auditar edición de Automatizaciones:
update_automation recalcula calendario/next_run usando hora de procesamiento,
repository bloquea fila y aumenta versión pero NO recibe expected_version.
No inventar ese parámetro ni atribuirle la guarda optimista de Smart Rules.
Conserva creador en SQL, actualiza regla/calendario/días y consulta después del
commit. Snapshot de creación pausada no sirve para editar una activa. Preservar
calendario/estado y actor; activación/eliminación/control se mantienen separados.
Sucesor publicado b97bb4f/9beb14e: DESKTOP_AUTOMATION_EDIT_RESPONSIVENESS.md,
propia CI38940720034 SUCCESS ambos intento1. No rehacer edición Smart.

No cancelación SQL, garantía ante pérdida de proceso, menor latencia/RSS ni SLA
DB/red/Jetson. Volumen/paging/disco/draw, otras WRITE, CI-01, manuales y aceptación
integral siguen pendientes. #27/PERF-01/CTRL-01/OPS-01 abiertos. Sin .env/DB
persistente, secretos, Web/Mobile, Jetson/servidor/hardware ni deployment.
