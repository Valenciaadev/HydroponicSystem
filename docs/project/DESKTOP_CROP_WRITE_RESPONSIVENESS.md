# Cultivos — persistencia aceptada fuera de Qt

2026-10-15. PERF-01 / HD-022 / Desktop #27, Fase31. Código `d1a661c` publicado
con `a7cd978`, CI propia verde. No cambia SQL, permisos, transacciones ni control
físico. La guarda de intención `4cee604` permanece vigente.

## Auditoría y frontera de aceptación

Home construye Cultivos con `defer_load=True`. Antes, su timer difería el
write pero `finalize_db_update` todavía invocaba `update_crop_selection`
directamente en Qt. El adapter conserva el contrato bool y llama a
CropRepository.select_crop; el repository abre/cierra una conexión propia,
no conserva una conexión/cursor del thread UI y ya serializa la selección
mediante su transacción/invariante de un único ciclo activo.

La ruta de interacción diferida ahora valida usuario/epoch/request en Qt y
despacha una sola operación a BackgroundCall. Ese despacho es la **aceptación**:
incluso si el pool todavía no empezó a ejecutarla, ocultar/logout/destruir
no promete cancelarla. La guarda del timer sí descarta intenciones que aún
no fueron aceptadas. El worker recibe solo el port de escritura y crop_id;
no llama a QWidget ni consulta un proveedor mutable de sesión/actor.

`persist_crop_selection` invoca el adapter una vez. Solo True confirma; False
o excepción son resultado no confirmado, nunca rollback ni confirmación por
mera coincidencia visual. Las excepciones inesperadas se loguean por tipo,
operación/outcome, sin mensaje, SQL, rutas o datos privados. No retry automático.
No se modifica el actor/source del adapter ni se introduce autorización nueva.

## Slot y reconciliación

El slot `_selection_writer` es independiente del guard de presentación
`_selection_pending`. No se libera al ocultar/reabrir ni al terminar una lectura
antigua: permanece ocupado hasta recibir el fin del trabajo. Durante ese
tiempo no se permite otra selección, el selector ni el entrypoint sync
compatible; Actualizar coalesce sin iniciar una lectura nueva.

Una lectura anterior puede estar todavía en curso al admitir la escritura;
su entrega se descarta y no libera el slot. Al terminar el write se consulta
una vez el estado actual (coalescing si la lectura anterior aún no terminó).
La confirmación espera esa relectura y exige el mismo usuario/epoch. Si el
write fue confirmado pero falla la lectura, se informa «se guardó, pero no se
pudo actualizar»; si el write es ambiguo, se pide revisar antes de reintentar.

Ocultar cancela solo la entrega del resultado y conserva el trabajo aceptado.
Reabrir espera el slot y luego lee Core para el contexto actual, sin emitir
una confirmación vieja. Destruir desconecta entrega por ownership QObject;
el worker conserva únicamente su operación/ID. No nueva conexión `destroyed`,
hook Event, abort de thread/transacción, timeout SQL universal ni fake ACK.

La ruta standalone y `finalize_db_update` se conservan como compatibilidad
sync explícita; Home usa la ruta diferida con worker. El single-flight es por
instancia de vista, no exclusión global entre clientes o procesos. La
concurrencia de Core continúa bajo el repository/DB, sin SQL nuevo.

## Pruebas

12 métodos nuevos usan el constructor real `defer_load=True`: timer Qt activo
durante write bloqueado, thread distinto y entrega en Qt, relectura demorada
antes de emitir, False/excepción privada sin retry, entrypoints duplicados,
hide/show con mismo/nuevo usuario, cambio de usuario sin hide, pool con trabajo
aceptado aún en cola, destrucción antes de completar, lectura fallida tras
write confirmado, fallo de dispatch y liberación, lectura antigua descartada
sin liberar el slot y fallo de identidad antes de dispatch sin datos viejos.
Algunos casos comparten método/subtests; no se duplican TestCase de fixtures.

Los tests existentes conservan aserciones y guardas. Esperan ambos slots y
bombeo Qt en vez de bloquear el thread que debe entregar el resultado. Dos
sondas de reentrada artificial dentro de persistencia quedan expresamente en
el entrypoint sync compatible; los cambios de vida del worker se hacen en
Qt en la suite nueva, nunca llamando widgets desde un worker de prueba.

86/86 focales Windows nativo, 86/86 Linux vendor y86/86 Linux venv con
system-site-packages. **765/765** oficiales fresh Corev7/MariaDB temporal,
cleanup confirmado por el verificador y ausencia del contenedor exacto.
Compilación/pip check/diff/staging check PASS. Sin nuevo SQL ni cambios de
dependencias, rerun CI o cierre nativo nuevo. QA aislada en
`.hydrobox-review-20261015/crop-write/`, sin .env ni DB persistente.
Ambos jobs CI incluyen módulo/triggers y guarda del comando ejecutado.

El push anterior `4cee604`/`78fcf9b` se cumplió: propia CI `38828001544`
SUCCESS ambos jobs intento1, SHA78fcf9b, 614/569 UI/API, 12 lifecycle nuevas
confirmadas en ambos, 15 scripts y ambos27 media/renders/runtime/upgrade/remove/
artifacts. Sin rerun/SIGSEGV nuevo. Ese run no verifica esta escritura async.

## Límites y continuidad

Push autorizado `d1a661c`/`a7cd978` cumplido: propia CI `38830040398` SUCCESS
amd64/ARM64, intento1, SHAa7cd978. 626/581 UI/API y12 WRITE Cultivos nuevas
confirmadas en ambos, 15 scripts y ambos27 media/renders/runtime/upgrade/remove/
artifacts. Sin rerun/SIGSEGV nuevo. No acredita la guarda Usuarios1546073 local.

Demoras inyectadas prueban capacidad de respuesta/ownership, no latencia de
DB/red/Jetson ni SLA de cada clic. El write aceptado puede quedar ambiguo si
se pierde el proceso/conexión; la relectura no demuestra causalidad universal.
No hay cancelación de SQL ni promesa de durabilidad distinta a la del Core.
Otras escrituras (Usuarios/registro/Reglas/control), volumen total/SQL paging/
draw/metadata de Historial, manuales y aceptación integral siguen pendientes.
No cerrar #27/PERF-01/CTRL-01/OPS-01 por este slice, ni tocar Web/Mobile,
hardware/Jetson, servidor, secretos o deployment. Mi cuenta ya usa worker.
La siguiente auditoría produjo guarda de Usuarios (sin mover WRITE), publicada
con1546073/7f20ae9, propia CI38832353569 SUCCESS ambos intento1, 645/600 UI/API
y19 nuevas por arquitectura. DESKTOP_USER_MODAL_LIFECYCLE.md; CI-04/039d07d
publicado con9964f0a/propiaCI38835196285 verde. Sucesor local16c9fae añade
desactivación Usuarios en worker, no alta/edición: DESKTOP_USER_WRITE_RESPONSIVENESS.md.
No usar estos runs como CI propia de esa nueva escritura.
