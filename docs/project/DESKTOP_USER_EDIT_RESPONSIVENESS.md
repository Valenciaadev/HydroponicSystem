# Usuarios — edición aceptada fuera de Qt

2026-10-15; verificación actualizada2026-10-16. PERF-01 / HD-022 / #27, Fase31.
Implementación1bf954d publicada con8da5d43; propia CI38876751940 SUCCESS ambos
intento1,681/636 UI/API,18 nuevas en cada arquitectura,13 Cultivos (sonda40ms),
16 desactivación/19 lifecycle y ambos27 media/renders/runtime/artifacts.
Sin rerun/SIGSEGV nuevo. Alta gestionada sucesora local: guía separada.
Sin SQL, dependencias, permisos o contrato de repository nuevos.

## Auditoría y frontera de aceptación

Home usa UserManagementView(defer_load=True). EditDialog.save_changes todavía
calculaba el hash y llamaba update_user desde Qt. update_user abre conexión y
cursor propios, bloquea el target, actualiza users/user_profiles y hace commit;
después llama get_by_id. Esa última consulta puede fallar aunque el cambio ya
esté confirmado en DB. No se modifica esa secuencia ni se presenta su excepción
como rollback efectivo. Registro/create_user se auditará aparte.

La confirmación existente pasa por las guardas usuario/epoch antes de capturar
el formulario y otra vez antes de despachar. UserEditSnapshot frozen captura
ID, nombre/apellidos, correo y contraseña opcional, como valores planos; no
captura QWidget, diálogo, getter de sesión ni diccionario mutable de la lista.
El worker captura solo snapshot, port update_user, hasher y función pública de
allowlist. Correo/contraseña se excluyen del repr; no se registra el snapshot,
perfil, SQL, hash ni texto privado de excepción.

Despachar es aceptar, aunque QThreadPool todavía no haya empezado el hash.
Cerrar/ocultar/cambiar sesión/destruir la página después no cancela ni revierte
el trabajo aceptado. Una sesión caducada antes de aceptar no calcula hash ni
escribe. El actor de UI controla presentación, no introduce autoridad DB nueva.

## Ejecución y reconciliación

- El hash opcional y update_user se ejecutan juntos fuera de Qt; contraseña
  vacía envía password_hash=None y conserva la contraseña existente. La entrada
  del diálogo se limpia al aceptar; esto no promete borrado seguro de memoria.
- Edición y desactivación comparten un solo BackgroundCall/slot por página,
  `_user_write_pending`, hasta resolver la relectura. No se duplican writers
  independientes que puedan solaparse entre sí. Nueva intención/formulario y
  refresh síncrono se bloquean; refresh async se coalesce. La READ anterior no
  publica datos ni libera la guarda. Los nombres internos anteriores de
  desactivación se generalizan; sus 16 regresiones se conservan.
- Solo un dict con ID entero del target confirma edición. La fila completa,
  que puede incluir datos de cuenta, NO cruza la cola Qt: solo bool/mensaje
  público. None/bool/ID distinto o de tipo inesperado/excepción no confirman.
  Una relectura coincidente no prueba que este WRITE ambiguo haya tenido éxito.
- Se emite data_updated una vez, solo con resultado y contexto actuales; la
  señal antigua de desactivación conserva su semántica. Su READ queda diferida
  hasta finished y se cierra la cadena de diálogos. El aviso visible se entrega
  después de la relectura, comprobando usuario/epoch otra vez.
- Si falló la lista después de un resultado confirmado, el aviso distingue
  «Edición confirmada» de «No se pudo actualizar la lista». No retry de hash o
  SQL ni promesa de rollback por fallo post-commit. Errores públicos fijos y
  duplicado de correo conservan allowlist; errores desconocidos solo tipo,
  operación/outcome y mensaje general. Dispatch rechazado/fallido se acota sin
  reintentar ni liberar a la fuerza un slot que todavía esté en vuelo.
- Hide/show mismo u otro usuario no revive la señal/aviso antiguo. Se relee para
  la página visible actual; si quedó oculta, al mostrarla. Al destruirla, Qt
  desconecta presentación, no aborta el callable aceptado.

Standalone/defer_load=False permanecen síncronos explícitamente. Bootstrap y
alta no cambian. Tampoco SQL/locking/último administrador, autorizaciones,
validación de nombres/apellidos/correo/contraseña ni contratos Web/Mobile.

## Verificación

18 pruebas nuevas sobre UserManagementView(defer_load=True), la ruta de Home
(no un fixture del Home completo): clic Guardar/confirmación real, hash y SQL
fuera de Qt, timer vivo, entrega Qt, snapshot fijo y contraseña vacía; demoras
del hash/SQL; errores privados, filas inesperadas y validación fija; duplicados,
formularios y escrituras cruzadas; cambio de actor/hide/show/cierre/destrucción;
job aún en pool con snapshot frozen sin widgets; READ fallida tras confirmación,
READ anterior y reconciliación lenta; dispatch rechazado/fallido; guardas antes
de aceptar y hide durante READ. Una prueba adicional dentro de esas18 invoca
el repository real con conexión inyectada y get_by_id fallido tras commit:
commit/SQL ocurren una vez y el helper devuelve no confirmado, sin retry.

Los helpers reutilizan utilidades de fixtures, no heredan sus TestCase/tests.
La primera ejecución detectó un fallo de montaje del test de pool: el mock del
pool retenía también la relectura. Se limitó el mock al enqueue de WRITE; sin
reset productivo de slot, omitir aserciones ni atribuirlo a Qt/OS.

Primera matriz:110/110 focales Windows Qt nativo, Linux vendor y Linux venv
system-site-packages, compilación/pip check PASS. Primera suite oficial819:
un fallo en una aserción temporal anterior de Cultivos, nuevas18 de edición
PASS. CI-05 documentado y corregido solo en tests; control negativo/intervalo
lento y espera acotada, sin debilitar thread/busy/relectura ni cambiar runtime.
DESKTOP_QT_PROGRESS_PROBE.md (fix localb8f78b7). Matriz final ampliada:
**123/123 Windows Qt nativo, Linux vendor y Linux venv system-site-packages**
PASS. **820/820 oficiales** fresh Corev7/MariaDB10.6 temporal, verificador y
cleanup PASS; ausencia del contenedor exacto
`hydrobox-automation-repository-test-20261015195920-c3e590` confirmada. Compilación,
pip check, diff/staging revisados PASS. No rerun de CI remota.
QA fuera de Git: `.hydrobox-review-20261015/user-edit/`, sin .env ni DB persistente.
Módulo/triggers y guarda de tests ejecutados añadidos a ambos jobs CI.

## Límites / siguiente paso

Single-flight por página, no exclusión global entre clientes/procesos. No
durabilidad extra/cancelación SQL/rollback garantizado ante pérdida de proceso,
ni SLA de DB/red/hash. Snapshot conserva valores en memoria hasta acabar el
callable; no borrado seguro universal. No nuevo actor SQL ni bypass de login.

Push previo16c9fae/4cf69c4 cumplido: CI38836808930 SUCCESS ambos intento1,
SHA4cf69c4, 662/617 UI/API, 16 desactivación confirmadas en cada arquitectura,
15 scripts, ambos27 media y renders/runtime/upgrade/remove/artifacts. Sin
rerun/SIGSEGV nuevo. Esa evidencia valida desactivación, NO esta edición nueva.

Push autorizado cumplido; no usar38836808930 como CI propia ni rehacer edición.
Alta/hash/lectura post-commit gestionados en sucesor local99d2baf, con el mismo
slot/pending y bootstrap/standalone sync. DESKTOP_USER_REGISTRATION_RESPONSIVENESS.md;
propio push/CI pendientes. Después otras WRITE Reglas/control,
volumen/paging/disco/draw Historial, manuales y aceptación integral. #27,
PERF-01/CTRL-01/OPS-01 siguen abiertos; sin Jetson/hardware/servidor/deployment.
