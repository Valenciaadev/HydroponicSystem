# Usuarios — desactivación aceptada fuera de Qt

2026-10-15. PERF-01 / HD-022 / Desktop #27, Fase31. Código `16c9fae` publicado
con4cf69c4; propia CI38836808930 SUCCESS ambos intento1. Sin SQL, permisos, contratos o
dependencias nuevos. Las guardas de Usuarios1546073 permanecen vigentes.

## Auditoría y aceptación

Home crea UserManagementView con defer_load=True. La desactivación todavía
invocaba UserRepository.deactivate_user en Qt. Ese repository ya recibe solo ID,
abre su conexión/cursor, inicia transacción, valida usuario/estado/último admin,
confirma y devuelve True, con cleanup propio. No se mueve una conexión/cursor de
Qt al worker ni se modifica el SQL/invariante existente. Mi cuenta y Cultivos
ya tienen otros writers; no se rehacen. Alta/edición necesitan auditoría aparte
porque añaden hash y lectura posterior al commit.

La interacción valida usuario/epoch al entrar y otra vez antes de despachar.
El despacho es **aceptación**, incluso si QThreadPool aún no ha ejecutado el
callable. Cerrar el diálogo, ocultar, cambiar sesión o destruir la página no
promete cancelar ni revertir una escritura aceptada. Antes de aceptación, una
intención caducada sí se descarta sin llamar al repository.

El worker captura solo operation, target_id y public_error (función pura de
allowlist). No recibe QWidget, contexto de diálogo ni getter de actor mutable.
La identidad del contexto se usa en Qt para propiedad de presentación, no como
autorización DB nueva. El target es una captura del ID seleccionado, no el
diccionario mutable de la lista. No se registra ID, perfil, SQL, claves o textos
de excepción. El helper devuelve bool/mensaje público, no la excepción privada.

## Slot, relectura y confirmación

- Un BackgroundCall por página retiene el slot hasta terminar. La guarda pending
  cubre también la relectura; no abre otro formulario de Usuarios ni acepta otra
  desactivación durante ese intervalo. Ocultar/reabrir no libera el slot SQL.
- Una READ anterior puede acabar, pero su delivery se invalida al aceptar WRITE;
  no reemplaza los datos ni libera la guarda. Se coalescen solicitudes de lectura;
  la relectura posterior espera el slot del reader, sin solapar otro READ.
- Solo `result is True` confirma. False/None/1/excepción no confirman. El mensaje
  fijo de último administrador activo sigue siendo visible; cualquier error
  desconocido recibe resultado no confirmado y log por tipo/operación/outcome.
- La señal interna existente user_deleted de la raíz se emite una vez únicamente
  con True/contexto actual. Su petición de refresh queda diferida hasta finished;
  no dispara una segunda consulta. Se cierran la raíz y sus confirmaciones.
- El aviso visible se entrega al resolver la relectura (correcta o fallida),
  comprobando usuario/epoch otra vez. Una READ fallida tras True muestra que la
  desactivación se confirmó pero la lista no pudo actualizarse; no dice rollback.
  Una READ coincidente no convierte un WRITE ambiguo en confirmado.
- Si cambió la vida de la página o la identidad, se descarta el aviso/señal antiguo
  y se relee para la página actual si está visible. Si queda oculta, consulta al
  mostrarla; si se destruye, Qt desconecta delivery, no aborta el callable.
- Error/rechazo de dispatch se muestra acotado y reconcilia sin retry. No se
  intenta interrumpir una transacción ni se libera a la fuerza un slot en vuelo.
- Standalone y defer_load=False conservan compatibilidad síncrona explícita.
  En16c9fae registro/edición seguían síncronos; sucesor de edición local descrito
  en DESKTOP_USER_EDIT_RESPONSIVENESS.md. Este bloque no resuelve todo PERF-01.

## Verificación

16 tests nuevos sobre UserManagementView(defer_load=True), la ruta que usa Home:
demoras y timer Qt vivo; thread de
WRITE distinto/entrega Qt; ID capturado; False/None/1/errores privados; último
admin fijo; duplicados y refresh; hide/show mismo u otro actor; cambio de identidad
sin hide; cierre/destrucción; operación aceptada aún en pool sin captura QWidget;
READ fallida tras confirmación; READ vieja sin liberar busy; reconciliación lenta;
dispatch fallido/rechazado; identidad ausente y segundo chequeo antes de aceptar;
hide durante la relectura. Sin heredar TestCase ni duplicar discovery de fixtures.

92/92 focales Windows Qt nativo, Linux vendor y Linux venv system-site-packages.
**801/801 oficiales** sobre fresh Corev7/MariaDB 10.6 temporal, verificador y
cleanup PASS; ausencia del contenedor exacto
`hydrobox-automation-repository-test-20261015193510-c4c7f7` confirmada.
Compilación/pip check/diff/staging revisados PASS. Módulo/triggers y
guarda de tests ejecutados incorporados en ambas arquitecturas. QA fuera de Git:
`.hydrobox-review-20261015/user-write/`, sin .env ni DB persistente.

## Límites y continuidad

Single-flight por página, no exclusión global entre procesos/clientes. No paging
de usuarios, SLA/latencia de DB/red/Jetson, cancelación SQL, durabilidad extra ni
garantía ante pérdida de proceso/conexión. Una relectura no prueba causalidad
universal ni impide que otro cliente modifique después el estado.

El push039d07d/9964f0a se cumplió: propia CI38835196285 SUCCESS ambos intento1,
SHA9964f0a, 646/601 UI/API, regresión CI-04 confirmada en ambos, 15 scripts y
ambos27 media/renders/runtime/upgrade/remove/artifacts. Sin rerun/SIGSEGV nuevo;
ese run no valida esta nueva desactivación async.

Push autorizado cumplido: CI38836808930 SUCCESS ambos intento1, SHA4cf69c4,
662/617 UI/API, 16 nuevas confirmadas en cada arquitectura, 15 scripts y ambos27
media/renders/runtime/upgrade/remove/artifacts. Sin rerun/SIGSEGV nuevo.
Sucesor de edición/hash1bf954d publicado comparte writer/pending con desactivación; nombres
internos `_user_write_*`, mismas16 regresiones retenidas. No usa dos slots que
permitan escrituras cruzadas. Ver DESKTOP_USER_EDIT_RESPONSIVENESS.md; propia
CI38876751940 verde ambos intento1,681/636 UI/API y18 nuevas ambas arquitecturas.
Alta gestionada sucesora local99d2baf comparte el mismo slot/pending; bootstrap/
standalone sync. DESKTOP_USER_REGISTRATION_RESPONSIVENESS.md; propio push/CI
pendientes. Después Reglas/control por fronteras sin cambiar semántica física. Volumen/SQL paging/
metadata/draw Historial, manuales y aceptación integral siguen pendientes.
#27/PERF-01/CTRL-01/OPS-01 abiertos; no hardware/Jetson, secretos, servidor,
deployment ni cambios Web/Mobile.
