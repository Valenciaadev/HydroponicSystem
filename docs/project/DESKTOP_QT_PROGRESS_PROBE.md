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
