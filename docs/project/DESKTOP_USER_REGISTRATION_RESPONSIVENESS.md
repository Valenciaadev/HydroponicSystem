# Usuarios — alta gestionada aceptada fuera de Qt

2026-10-16. PERF-01 / HD-022 / Desktop #27, Fase31. Implementación99d2baf
publicada con d61316f; propia CI38880774819 SUCCESS ambos intento1,700/655
UI/API y19 nuevas en cada arquitectura,15 scripts y ambos27 media/renders/
runtime/upgrade/remove/artifacts. Sin rerun/SIGSEGV nuevo. Sin SQL, dependencias,
permisos o contratos nuevos.

## Auditoría / aceptación

RegistrationView.register_action calculaba hash y create_user en Qt. El repository
abre su conexión/cursor, resuelve rol/estado, inserta users/user_profiles y hace
commit; después get_by_id puede fallar aun existiendo la cuenta. Se conserva ese
contrato, sin retry de alta/hash ni promesa de rollback tras fallo post-commit.
Este slice solo cambia Gestión de usuarios con contexto y defer_load=True (ruta
de Home); standalone/bootstrap/defer_load=False permanecen síncronos explícitos.

La validación local se conserva y antecede al despacho. El contexto comprueba
usuario/epoch al entrar y antes de aceptar. UserRegistrationSnapshot frozen
captura nombre/apellidos, correo, teléfono, contraseña y rol como valores planos.
Correo/teléfono/contraseña no aparecen en repr. El worker solo recibe snapshot,
puerto create_user, hasher y función pura registration_failure_message; no
QWidget, diálogo, getter de actor, on_cancel ni conexión/cursor creados en Qt.
Rol seleccionado y status_key="active" se conservan, sin nueva autoridad DB.

El despacho es aceptación, incluso en espera de QThreadPool. Cerrar/ocultar,
cambiar sesión o destruir la página después no cancela ni revierte la escritura.
El hash y SQL aceptados siguen juntos aunque cambie la presentación durante el
hash. Una intención caducada antes de aceptar no calcula hash ni crea cuenta.

## Slot / presentación

- Alta, edición y desactivación comparten el mismo BackgroundCall y pending por
  página hasta resolver la relectura. No son tres writers que puedan solaparse.
  Se bloquean otros formularios, escrituras cruzadas y refresh síncrono; refresh
  async se coalesce. Una READ previa no libera busy ni publica datos antiguos.
- Al aceptar se limpia la contraseña y deshabilita Aceptar (Registrando…). No
  promete borrado seguro de memoria. Un segundo envío se descarta ANTES de
  validar el campo limpiado, también durante reconciliación. Una prueba inicial
  detectó ese falso modal de validación; se corrigió la guarda de entrada, no se
  omitió el caso ni se forzó la liberación del slot.
- Solo un dict con ID entero estricto positivo confirma el alta. Bool/int suelto,
  None/fila ausente/ID inesperado/excepción no confirman. No se entrega a Qt la
  fila completa ni una excepción privada: solo bool/mensaje público. La lista
  posterior no convierte un WRITE ambiguo en confirmado ni prueba causalidad.
- El resultado actual cierra la cadena mediante cancel/reject de contexto y
  finished coordina una relectura. No llama al on_cancel de éxito síncrono ni
  abre un mensaje de éxito anidado; el aviso se entrega en la página después de
  la READ, comprobando usuario/epoch. El resultado del diálogo no representa
  rollback/estado DB. Si el usuario usa Cancelar (close_dialog acepta), la ruta
  exec_ existente puede pedir refresh, pero queda coalescido y no duplica SQL.
- Registro confirmado y lista fallida se presentan separados. Error desconocido
  usa mensaje general y log tipo/operación/outcome, sin perfil/hash/SQL/diagnóstico
  privado. Duplicado de correo y validaciones allowlist mantienen texto público.
  No retry automático ni liberación forzada de una operación en vuelo.
- Hide/show mismo u otro actor no revive un aviso viejo. Se relee para la página
  visible actual; si quedó oculta, al mostrarla. Destruir desconecta delivery Qt,
  no aborta el callable. No nuevas señales de éxito en otra sesión.

## Verificación

19 nuevas sobre UserManagementView(defer_load=True), no un fixture Home completo:
exec_ real y clic Aceptar; exec_/Cancelar con alta aún pendiente; snapshot/rol,
hash/SQL worker, progreso y delivery Qt; hash demorado/fallido; errores privados,
filas/IDs inesperados, duplicado/validación fija; duplicados y escrituras cruzadas;
actor/hide/show, cierre/destrucción, pool pendiente sin captura de widgets,
snapshot frozen/repr acotado; READ previa/reconciliación lenta/fallida tras alta,
dispatch rechazado/fallido; dos guardas antes de aceptar y validación local;
get_by_id fallido tras commit usando repository real con conexión inyectada;
hide durante READ. Helpers delegados, sin heredar tests ni duplicar discovery.

19/19 nuevas PASS; la matriz98 focales offscreen anterior no incluía todavía el
caso exec_/Cancelar. **142/142 finales Windows Qt nativo, Linux vendor y Linux
venv system-site-packages PASS**. **839/839 oficiales** fresh Corev7/MariaDB10.6
temporal, verificador/cleanup PASS; ausencia del contenedor exacto
`hydrobox-automation-repository-test-20261016030043-112ee9` confirmada.
Compile/pip check/diff/staging revisados PASS. Ambos triggers/jobs y guard de cobertura
incluyen el módulo. QA ignorado `.hydrobox-review-20261016/user-registration/`;
sin .env, DB persistente ni hardware. No test de bootstrap async: no se implementó.

## Continuidad / límites

Push autorizado b8f78b7/1bf954d/8da5d43 cumplido: propia CI38876751940 SUCCESS
ambos intento1, SHA8da5d43690af00ec196f68cb793f4b4188d2d860. 681/636 UI/API,
regresión edición/sonda lenta confirmadas ambos,15 scripts y ambos27 media;
renders/runtime/upgrade/remove/artifacts verdes. Sin rerun/SIGSEGV nuevo. Ese run
valida edición/CI-05, NO esta alta nueva.

No single-flight global entre clientes/procesos, cancelación SQL, durabilidad
extra, menor latencia/RSS demostrada o SLA DB/red/hash/Jetson. Una interrupción
de proceso/conexión puede dejar resultado ambiguo. Relectura no evita cambios
concurrentes posteriores. Snapshot sigue en memoria hasta terminar el callable;
no saneamiento universal ni autorización DB nueva.

Push autorizado/CI propia cumplidos. Duplicar Automatizaciones, copia pausada/
sin próxima ejecución/creador original, es sucesor local fuera de Qt;
DESKTOP_RULE_DUPLICATE_RESPONSIVENESS.md, propio push/CI pendientes.
Después auditar WRITEs restantes de Reglas/control por
fronteras, sin mover operaciones físicas de golpe ni cambiar actor, transacción,
retry, desired/reported o sent/ACK. Volumen/paging/disco/draw Historial, CI-01,
manuales y aceptación real siguen pendientes. #27/PERF-01/CTRL-01/OPS-01 abiertos;
sin acción Jetson, secretos, servidor, despliegue ni cambios Web/Mobile.
