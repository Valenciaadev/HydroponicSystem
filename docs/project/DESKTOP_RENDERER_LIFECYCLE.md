# CI-02 — Finalización del renderer Qt

2026-10-11. Corrección local 219a8a9; CI del nuevo código pendiente.

## Evidencia y límites del diagnóstico

38172760558 / 769080b: primer renderer responsive amd64 termina 139 tras
tests verdes, sin stack. Rerun amd64 del mismo SHA pasa; ARM64 pasó desde
el primer intento. Once renders locales entonces no reprodujeron el fallo.
Eso no demostró un fix ni una causa.

38178177732 / 0a8d90c: vuelve a fallar amd64 después de 235 UI/API verdes
(1 skip OpenAPI por ausencia del repo Web en checkout). ARM64 SUCCESS.
PYTHONFAULTHANDLER ahora informa Segmentation fault con único frame Python
en scripts/render-desktop-ux.py:440, `raise SystemExit(main())` del SHA
publicado. Localiza el incidente en la fase de salida/finalización; no prueba
por sí solo el mecanismo nativo ni qué recurso Qt concreto causó SIGSEGV.
No se hizo rerun de este segundo fallo.

Una sonda Linux sobre fuente publicada 0a8d90c, reteniendo QApplication
externamente, encontró 11 top-level widgets aún vivos tras main(): close()
oculta, no destruye. Se confirma un defecto de ownership/orden de destrucción
de previews. Es compatible con el fallo de finalización, pero su relación
causal con SIGSEGV queda pendiente de comprobar en CI propietaria.
Sonda con PyQt5 5.15.6, Qt compilado 5.15.2/runtime 5.15.19; no upgrade Qt/OS.

## Corrección

main retiene QApplication durante render_previews y un finally explícito.
dispose_previews detiene timers, cierra widgets, programa deleteLater y procesa
DeferredDelete mientras siguen vivos recursos QApplication/estilos. Exige cero
top-level widgets al finalizar, también en camino de error. No se usa os._exit,
no se ocultan excepciones ni se suprime el renderer, perfiles o artifacts.
La lógica/capturas existentes se conservan, incluidas instancias reutilizadas
entre screenshots. Este helper pertenece al proceso aislado de QA, no al
cierre de la app del usuario.

## Verificación

Dos regresiones en subprocess aislado: previews cerrados aún vivos después de
render y cero después de cleanup; error de render sigue propagándose pero no
deja widgets nativos. 2/2 Windows y 2/2 Linux PASS; responsive produce las ocho
PNGs y manifest. Diez ejecuciones Linux consecutivas del programa completo
terminan 0. Además incluido en 95 focales Windows/Linux y 405 Python oficiales.
Workflow incorpora ambas pruebas en amd64 y ARM64 con sus Python nativos.

Validación local no equivale a CI nueva verde. Mantener CI-02 abierto hasta
publicar 219a8a9 junto al siguiente bloque y examinar ambos jobs sin retry
silencioso. Si reaparece, conservar salida nativa y ampliar diagnóstico; no
atribuirlo a DB, hardware, OS o dependencias sin evidencia.
