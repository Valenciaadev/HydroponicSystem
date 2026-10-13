# Desktop — PERF-01: liberación de frames del trabajo terminado

2026-10-12. Auditoría del ownership común de BackgroundCall, después de
publicar PDF page-volume. Sin nuevo SQL, formato PDF, contratos, permisos,
WRITE de dominio, retry/rollback físico, threads por petición ni límites de filas.

## Defecto reproducido y corrección

Un error entregado como objeto por la señal queued mantenía los traceback
frames del trabajo y sus datos locales. El QRunnable también guardaba el
callable y su snapshot incluso tras terminar. Con GC de ciclos desactivado,
weakrefs reproducen ambas retenciones en código publicado; no se deduce un
ahorro RSS o una latencia real a partir de esto.

_Work libera operation en finally, antes de emitir done. En Exception,
_detach_error_frames recorre causa/contexto, con visited para nodos repetidos/
ciclos, y elimina los traceback de todos. Se entrega el mismo objeto error,
tipo/args/errno y links cause/context/suppress conservados. Resultado exitoso
intacto; no stringify de diagnósticos o captura/log de locales. Fuentes Python
3.10: [contexto de excepciones](https://docs.python.org/3.10/library/exceptions.html#exception-context)
y [frames de traceback](https://docs.python.org/3.10/library/traceback.html#traceback.clear_frames).
No upgrade de Python/dependencias a partir de esta consulta.

No cambia cancel_delivery: el trabajo termina normalmente, el slot sigue
ocupado hasta la señal queued, no SQL abort/transaction cancel. Callbacks y
finished siguen Qt, sin entrega tras destruir owner. Los errores que se
vuelvan a lanzar pueden adquirir traceback nuevos. args/atributos propios
pueden retener datos; no saneamiento universal ni liberación de resultados
que la UI aún necesita. Las causas pueden seguir formando ciclos entre
excepciones, pero no conservan los frames del trabajo por este port.

## Evidencia y continuidad

Siete pruebas propias con GC desactivado/restaurado por fixture: callable
retenido/resultado intacto, fallo con metadata y frames liberados, grafo
cause/context compartido/cíclico, queued antes de processEvents con weakref
liberada, cancel sin reentrada ni entrega y owner destruido sin callbacks.
Primera ejecución tuvo un error de teardown del fixture ya destruido; se
corrigió el fixture, seis regresiones siguieron fallando antes del fix y
las siete pasaron después. No GC global desactivado en producción.

710/710 oficiales Core v7/MariaDB temporal/cleanup PASS antes del ajuste de
gutter nativo; 417/417 focales Linux vendor y venv tipo Jetson cada uno.
Windows nativo: 416/417, único fallo sidebar 1.5 px, reproducido idéntico en
7407771 y actual tras 20/100 ms; no retención ni timeout/SIGSEGV. Causa:
gutter Qt11 vs compensación fija10, corregida por separado sin debilitar
tolerancia. 11 focales finales Windows de retención/centrado/lifecycle PASS.
Compile/pip/diff PASS. Unit añadida a ambos jobs/triggers y guard CI.
Después, 36/36 finales Windows nativo y cada perfil Linux, incluido gutter
con fallback0 ante layout ausente, responsive/visual/Home/renderer/retención;
11/11 packaging Windows/Linux. Fix gutter separado38cfeb8, tolerancia intacta,
VisualFollowup/Home smoke añadidos ARM/guard: DESKTOP_SIDEBAR_NATIVE_GUTTER.md.
QA perf01-background-retention fuera Git: source7407771 + mounts explícitos,
sin red/.env/wheel común. No DB persistente/hardware/secretos.

0dc3b51/7407771 publicados y propia CI 38333106002 SUCCESS ambos intento 1,
SHA7407771: 564/504 UI/API (un skip cada uno), cinco page-volume confirmadas
en ambos, 15 scripts y ambos 27 media/renders/runtime/upgrade/remove/artifacts.
No acredita este sucesor local. Publicación/CI propias pendientes.
Seguimiento: dd605e3/38cfeb8/86100f5 publicados, 38372793520 SUCCESS ambos
intento1, SHA86100f5: 572/527 UI/API (1 skip cada uno), siete retención/nueva
gutter confirmadas ambos, 15 scripts y ambos27 media/renders/runtime/artifacts.
ERR-04 Mi cuenta local2e5aab1: DESKTOP_PROFILE_ERROR_BOUNDARY.md; nueva CI pendiente.
Draw Qt/volumen total/SQL paging/metadata disco/escrituras/manuales/aceptación
siguen abiertos en #27/PERF-01; CTRL-01/OPS-01 siguen gated, no deployment,
Jetson/servidor/hardware/ACK fingido. Web/Mobile sin cambios.
