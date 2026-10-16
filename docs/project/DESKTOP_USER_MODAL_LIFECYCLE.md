# Usuarios — propiedad de diálogos y escrituras

2026-10-15. ERR-06 / HD-022 / Desktop #27, Fase 31. Código `1546073` publicado
con7f20ae9; CI propia verde. No SQL, permisos, transporte ni dependencias nuevos.

## Auditoría

Gestión de usuarios ya tenía READ en BackgroundCall, pero abría edición y
desactivación con diálogos sin parent ni propiedad de sesión. Una confirmación
podía seguir abierta después de ocultar la página o cambiar la identidad. El
registro era hijo de la página, pero no comprobaba la sesión antes de persistir.
Mi cuenta ya usa otro writer; no se rehace. Este bloque es una guarda previa,
no una migración de las escrituras a worker.

## Contrato aplicado

- La página conserva un único contexto raíz: usuario de la lista confirmada y
  epoch de la apertura de la página. Se exige identidad disponible y lista ready
  del mismo usuario, incluso en desarrollo; no se inventa un principal.
- Editar/desactivar toman una copia del target; no conservan el diccionario de
  la lista como referencia mutable. El repositorio mantiene sus validaciones,
  transacciones y protección del último administrador, sin cambios.
- Los diálogos pertenecen a la página; la segunda confirmación de desactivación
  pertenece al primero. Ocultar la página invalida antes de rechazar todos los
  diálogos y bucles anidados. Reabrir con el mismo ID no revive una intención.
- Cerrar un hijo invalida solo ese hijo; su slot antiguo no escribe ni cancela
  una confirmación posterior. Solo se permite una cadena raíz simultánea.
- Se comprueba el contexto al entrar, después de hash y antes de SQL, después
  de SQL y tras mensajes anidados antes de emitir éxito/refrescar/cerrar.
  `clicked(bool)` se descarta explícitamente en el wrapper de acciones sin args.
- Una llamada síncrona en curso no se aborta ni se revierte al cambiar la sesión;
  se descarta su presentación antigua. No se reintenta automáticamente ni se
  afirma rollback. La guarda writing impide despacho duplicado reentrante.
- Si caduca una sesión aún visible, se descartan lista/READ obsoletos y se pide
  Actualizar. Error de constructor libera la intención y elimina hijos parciales
  con mensaje fijo; no se propaga el diagnóstico al slot Qt.
- `RegistrationView(..., interaction=None)` y los diálogos standalone conservan
  compatibilidad explícita, incluido bootstrap con rol fijo. Esto no acredita la
  propiedad de todos los demás entrypoints de identidad/recuperación.
- No hook `destroyed` conectado a Event ni llamadas QWidget desde workers.
  Destrucción Qt detectada con sip, parentage y DeferredDelete ordinarios.

## Evidencia

19 tests nuevos: aceptación real de confirmación editando en otra sesión;
hide dentro de exec; hide/show mismo ID; desactivación por clic real y target
copiado; reentrada; hijo cancelado/nuevo; registro normal válido/rol y hash;
hash con cambio de sesión; cambio durante SQL o mensaje de éxito; registro
exec cerrado por hide; una raíz; identidad ausente/error; constructor parcial;
destrucción de página. No heredar el TestCase fixture ni duplicar discovery.

75/75 focales en Windows Qt nativo y en cada perfil Linux (vendor y venv con
system-site-packages), sin red/.env/DB persistente. **784/784 oficiales** sobre
fresh Core v7/MariaDB 10.6 temporal; cleanup y ausencia de contenedor exacto
`hydrobox-automation-repository-test-20261015184409-f3ce3f` confirmados.
Compilación, pip check y diff/staging check PASS. CI incorpora módulo/triggers
en ambas arquitecturas y la guarda de tests ejecutados. QA fuera de Git:
`.hydrobox-review-20261015/user-modal/`.

Durante desarrollo se corrigieron fixtures nuevos (etiqueta Aceptar y observación
de señal conectada antes del patch; también se simulan las relecturas reales).
Otro fallo es anterior: ThemeCompatibility seguido de DesktopUx deja aplicada
la paleta, pero la aserción de formularios esperaba QSS raw #30EACE en vez de
#60D4B8 ya tematizado. Se reprodujo igual en un archive limpio de `a7cd978`:
17 tests, un fallo. El orden oficial/CI pasa. CI-04 registra esa dependencia;
no se debilitó ni omitió la aserción, no se atribuye a esta guarda ni a Qt/OS.
Sucesor039d07d publicado con9964f0a corrige el contexto del test y comprueba ambos
órdenes en procesos frescos; propia CI38835196285 SUCCESS ambos intento1,
646/601 UI/API y regresión CI-04 en ambos. DESKTOP_VISUAL_TEST_ISOLATION.md.

Push autorizado1546073/7f20ae9 cumplido: propia CI38832353569 SUCCESS ambos
jobs, intento1, SHA7f20ae9. 645/600 UI/API, logs confirman19 lifecycle Usuarios
en cada arquitectura, 15 scripts y ambos27 media/renders/runtime/upgrade/remove/
artifacts. Sin rerun/SIGSEGV nuevo; no acredita039d07d ni latencia de los WRITEs.

## Continuidad

No rehacer la guarda publicada ni usar38830040398 como su CI propia.
Sucesor publicado16c9fae mueve desactivación Home defer_load a worker, con snapshot,
single-flight por página/relectura/contexto/resultado ambiguo sin retry o abort
de una escritura aceptada. Con4cf69c4: propia CI38836808930 SUCCESS ambos
intento1, 662/617 UI/API, 16 nuevas en cada arquitectura y ambos27 media/
renders/runtime/artifacts; sin rerun/SIGSEGV nuevo. DESKTOP_USER_WRITE_RESPONSIVENESS.md.
Sucesor publicado1bf954d de edición/hash comparte slot/pending hasta relectura, conserva
estas guardas y no entrega fila privada. DESKTOP_USER_EDIT_RESPONSIVENESS.md;
propia CI38876751940 SUCCESS ambos intento1,681/636 UI/API y18 nuevas ambas.
Alta gestionada sucesora local99d2baf comparte slot/pending/guardas, sin fila
privada en delivery; DESKTOP_USER_REGISTRATION_RESPONSIVENESS.md, propio push/CI
pendientes. Bootstrap y compat standalone siguen síncronos;
latencia/rendimiento global,
WRITEs de Reglas/control, volumen de Historial, manuales y aceptación siguen
pendientes. #27/PERF-01/CTRL-01/OPS-01 abiertos; no acción Jetson ahora.
