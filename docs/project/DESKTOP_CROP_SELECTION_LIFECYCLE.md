# Cultivos — selección encolada y vida de la página

2026-10-15. HD-022 / Desktop #27, Fase 31. Código `4cee604` local; push/CI propia
pendientes. Es una guarda previa al trabajo de rendimiento de escrituras,
no una migración de persistencia a background.

## Defecto reproducido

`handle_crop_selection` difería el write mediante un singleShot sin dueño de
QObject. La guarda comparaba el usuario y `_accept_reads`, pero ocultar y
reabrir la página con el mismo usuario devolvía ambos al valor anterior: el
callback antiguo podía ejecutar la selección. También retenía el guard de
selección hasta ejecutarse y no distinguía un callback de una intención nueva.

Ocho métodos iniciales reprodujeron los fallos antes del fix: selección tras
hide/show/close, reentrada oculta, replay, guard retenido y refresco obsoleto.
Se conserva el contrato: bool del adapter, relectura posterior y emisión solo
tras write confirmado para el contexto vigente. Error ambiguo no es rollback.

## Implementación

Se captura usuario + epoch de vida visible y se conserva la identidad del
request. El callback consume ese request antes de entrar en persistencia:
replay o callback antiguo no puede ejecutar ni liberar una intención nueva.
Se vuelve a comprobar epoch tras consultar identidad y después del write.
La confirmación pendiente de la lectura posterior también lleva ese epoch.

Un QTimer single-shot hijo de la vista entrega el callback en Qt. Ocultar
detiene el timer, descarta callback/request/confirmación, avanza epoch y limpia
el guard de esa vida visible. Destruir la vista destruye su timer. El finally
de una operación antigua tampoco libera una intención nacida tras reabrir.
Se mantiene el camino sync compatible y no se añaden threads ni SQL.

Una escritura que ya entró al repository no se cancela ni se revierte al
ocultar. Si el contexto cambió, solo se descarta su presentación obsoleta;
reabrir vuelve a consultar la selección real, sin reintentar la mutación.
Estas guardas son ownership UI, no autorización DB nueva ni control físico.

## Diagnóstico nativo conservado

Una variante local inicial añadía una conexión `destroyed` a un Event para
proteger el callback sin dueño. Hubo tres terminaciones Windows access
violation (0xC0000005), incluidas las suites existentes sin el módulo nuevo.
No se publicó esa variante ni se aceptó un rerun como arreglo.

Comparación aislada: baseline `a9186cc` pasó las 51 pruebas existentes; variante
nueva con hook falló; misma variante quitando únicamente esa conexión pasó
las mismas 51. Se retiró ese diseño y se usó el timer hijo, sin hook/Event.
La suite final conserva todos los casos y pasa 74/74 Windows nativo; no se
ha demostrado el mecanismo C++ exacto ni un defecto de Qt/Windows. Los logs
quedan en `.hydrobox-review-20261015/crop-selection/`. No se modifica ni oculta
la evidencia histórica independiente de CI-02/renderer.

## Regresión y siguientes pasos

12 métodos nuevos: hide/show con mismo ID, llamada oculta, callback antiguo
frente a selección nueva, one-shot, hide durante relectura poswrite, cambio de
vida dentro del write, close/reopen, compatibilidad sync, destrucción con
DeferredDelete/timer real, timer real tras reopen, reentrada del proveedor de
identidad y finally antiguo frente a request nuevo. Sin duplicar clases de
fixtures. Las pruebas antiguas solo interceptan el helper de encolado en vez
del singleShot global; guardan las mismas aserciones de contrato y privacidad.
El módulo nuevo se ejecuta en ambos jobs Linux, triggers y guarda packaging.

74/74 focales Windows nativo, 74/74 Linux vendor y74/74 Linux venv con
system-site-packages. **753/753** oficiales fresh Corev7/MariaDB temporal,
cleanup confirmado por verificador y ausencia del contenedor exacto.
Compilación/pip check/diff/staging check PASS. Suite oficial completa sin
reaparición del cierre nativo tras retirar la variante con hook, sin omitir
casos ni desactivar GC/diagnóstico. La CI propia del nuevo código está pendiente.

El push anterior `f2f44b3`/`a9186cc` se cumplió: CI `38825858316` SUCCESS ambos
jobs intento1, SHAa9186cc, 602/557 UI/API, 11 input-PDF confirmadas en ambos,
15 scripts y ambos27 media/renders/runtime/upgrade/remove/artifacts. Ese run
no acredita este nuevo lifecycle de Cultivos.

La escritura de selección sigue siendo síncrona en Qt; esta guarda no mejora
su latencia SQL ni cancela transacciones. Para moverla a worker se necesita
un slot de operación separado de `_selection_pending`, que permanezca ocupado
hasta terminar aunque la página cambie, sin QWidget/actor mutable en el worker,
sin retry automático y con relectura del resultado ambiguo. Resto de WRITE,
volumen total/SQL paging/draw/metadata de Historial, manuales y aceptación
siguen pendientes. #27/PERF-01/CTRL-01/OPS-01 abiertos; no hardware, Jetson,
servidor, secretos, DB persistente ni cambios Web/Mobile.
