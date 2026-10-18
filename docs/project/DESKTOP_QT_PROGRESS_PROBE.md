# CI-05 — progreso Qt sin promesa de 60 ms

2026-10-15; verificación actualizada2026-10-16. Test-only, Fase31 / #27.
Fixb8f78b7 publicado con8da5d43; propia CI38876751940 SUCCESS ambos intento1,
681/636 UI/API,13 Cultivos (incluida sonda40ms) en cada arquitectura, ambos27
media/renders/runtime/artifacts. Sin rerun/SIGSEGV nuevo; no rehacerlo.
No runtime/SQL nuevo ni cambio de la semántica WRITE de Cultivos.

La primera suite oficial del slice de edición ejecutó819 tests: una única
aserción falló en CropWriteResponsivenessTests.test_blocked_write_keeps_qt_alive_
and_delivers_on_qt_after_reconciliation: **2 pulsos, mínimo3**, tras qWait(60).
Las18 pruebas nuevas de edición pasaron. Cleanup del contenedor exacto
`hydrobox-automation-repository-test-20261015195315-0acc87` confirmado y ausencia
verificada. El run fallido se conserva en QA/official.log, no se considera verde.

El test de60ms es idéntico al publicado4cf69c4: el cambio de edición no modificó
esa espera. Qt puede coalescer timers y la suite no tiene un SLA que garantice
tres pulsos en60ms. Esto identifica la dependencia de la aserción, NO demuestra
el mecanismo exacto de planificación ni atribuye el fallo a Qt/Windows/CPU.

Control negativo sobre el test sin modificar: sustitución local del timer de
ese módulo por QTimer.start(40). Reproduce la misma aserción (0 pulsos observados
en esa ejecución), sin tocar runtime ni SQL. Esa prueba artificial muestra que
la ventana fija rechaza progreso más lento; no reproduce toda la carga original.

El fix usa el wait acotado existente (3s), mientras la operación sigue retenida
por Event (límite del fixture5s), y conserva mínimo3 pulsos del hilo Qt,
writer.running, release aún no activado, controles busy, cero READ hasta terminar,
thread WRITE distinto, delivery Qt, señal una vez y relectura exacta. No cuenta
ticks posteriores a soltar la operación ni se omite la comprobación. El timer
se detiene en finally. Se añade un caso permanente con intervalo40ms; el caso
original conserva5ms. No se modifica la frecuencia de la interfaz productiva.

47/47 focales offscreen (Cultivos13 + edición18 + desactivación16) PASS tras el
fix. Matriz final **123/123 Windows Qt nativo y cada perfil Linux vendor/venv**;
**820/820 oficiales** fresh Corev7/MariaDB10.6 temporal, verificador/cleanup y
ausencia del contenedor exacto
`hydrobox-automation-repository-test-20261015195920-c3e590` confirmados.
Compilación/pip check/diff/staging
PASS. QA ignorado `.hydrobox-review-20261015/user-edit/`; logs separados
official.log (fallido) y official-fixed.log. No rerun de CI remota ni retries que
oculten un fallo. #27/PERF-01 siguen abiertos; no garantía universal de tiempos,
ausencia de flakes ni rendimiento real de DB/red/Jetson.

## CI-07 — extensión a la lectura de Usuarios (2026-10-18)

La primera suite del ejecutor aislado de avisos se detuvo tras1199 casos,
306.673s: UserReadResponsivenessTests exigía mínimo3 pulsos tras qWait(80),
observó2. Las24 nuevas de avisos y su Core real habían pasado. No se trata
esa ejecución parcial fallida como suite verde ni como defecto del nuevo owner.
Contenedor hydrobox-automation-repository-test-20261018013219-30ff40 eliminado
por el verificador; ausencia comprobada. QA alert-tick/official.log preservado.

El archivo anterior es byte-idéntico a a38b2ab publicado (blob Git
d4f335264ecdb0313074483dd2ca3c1f2821e760). Control negativo con QTimer.start(100)
reproduce la aserción,0 pulsos, en Windows nativo y en archive limpio a38b2ab
Linux offline, sin los archivos nuevos. Demuestra la dependencia del test de
la ventana80ms; no demuestra la planificación exacta de los2 pulsos originales
ni culpa a Qt/Windows/CPU o a los nuevos avisos.

Fix exclusivamente test-only: wait acotado existente3s hasta mínimo3 pulsos,
timer detenido en finally y gate de fixture5s. Se comprueba que READ continúa
retenida/reader.running, un solo hilo de consulta distinto de Qt, loading y
Actualizar deshabilitado. Tras release se conserva delivery Qt y filas exactas
sin el actor actual. Teardown suelta la operación antes de esperar su cierre,
también ante fallo. No contar pulsos después de terminar READ ni reducir el
mínimo de3. El caso original conserva5ms; nueva regresión permanente100ms.
Sin cambio UserManagementView/BackgroundCall/SQL ni frecuencia UI productiva.

115 focales finales por perfil PASS (Windows9.802s, Linux vendor6.043s/
venv5.801s), incluidos9 UserRead y24 preparación de avisos. La matriz106
anterior no incluía el test nuevo de100ms. Se repite la suite oficial con
Core temporal y fuente congelada:1264/1264 finales PASS,363.965s, sin skips/fallos.
Cleanup/ausencia del contenedor
hydrobox-automation-repository-test-20261018014054-8ab036 confirmados, siete SHA
coinciden con overlay verificado. Fix test-only20dd1b3, componente aislado de
avisos f8aa729, ambos locales; propio push/CI pendientes.
No se reejecutó CI remota ni se ocultó la ejecución oficial fallida.
