# Smart Rules — creación pausada fuera de Qt

2026-10-16. Código5d486d2 publicado con044939d, propia CI38936085755 verde.
Fase31 / PERF-01 / HD-022 / Desktop #27 OPEN. Solo la creación
pausada de SmartRuleView(defer_load=True), ruta Home. Sin SQL, dependencias,
contratos, permisos o política física nuevos.

## Auditoría y diseño

Tras aceptar el editor, create_rule llamaba al servicio en Qt. El editor nuevo
ya produce is_enabled=False, claves de catálogos, umbral/histéresis Decimal y
creador capturado en el contexto actual. SmartRuleService valida/normaliza;
SmartRuleRepository abre su conexión/transacción, inserta, hace commit/cierra
y después consulta get_rule. Fallar esa última lectura no prueba rollback.

SmartRuleCreateSnapshot frozen copia pares de claves str/valores planos mediante
el helper existente, sin QWidget/getter de sesión/conexión Qt. Secuencias se
copian recursivamente a tuplas; repr oculta campos. Solo admite is_enabled=False
o su default existente. Una definición activa o no plana se rechaza antes de
despachar mediante el error boundary actual. No sustituye la validación del
servicio. El worker captura solo puerto y snapshot; no recaptura el creador.

Se reutiliza el writer de Reglas, no se crea un slot paralelo. Pending permanece
hasta resolver la READ de reconciliación; bloquea las demás mutaciones y coalesce
Actualizar. Una READ anterior no libera el slot ni publica filas obsoletas.
Usuario/epoch se verifican antes de aceptar y al presentar. Cerrar, ocultar,
cambiar sesión o destruir la página descarta delivery viejo, pero no aborta una
escritura ya aceptada, incluso pendiente de comenzar en el pool.

El resultado que cruza a Qt es bool/mensaje público, no fila ni excepción
privada. Confirma solo fila con UUID canónico, pausa False/entero0 estricto y
versión entera positiva. No exige next_run_at: Smart Rules tiene versionado,
no el calendario de Automatizaciones. La allowlist/logs conservan componente
smart_rules. No retry automático, rollback fingido ni confirmación inferida
de una relectura coincidente. READ/render/dispatch de reconciliación fallido
tras creación confirmada tiene aviso separado, sin segundo WRITE.

Standalone/defer_load=False sigue síncrono. No cambian edición, expected_version,
activación, eliminación, motor de reglas ni control físico. Servicios y SQL
conservan creador, validaciones y transacciones anteriores.

## Regresión

19 pruebas nuevas: Nueva regla/catálogos/editor/Guardar reales, progreso Qt con
WRITE retenido y thread/delivery; definición/creador inmutables incluso en pool;
rechazo de QWidget y creación activa; estados/versiones/errores privados y
validación pública; bloqueo cruzado y refresh; hide/show/actor/destrucción;
READ anterior/lenta/fallida/render/dispatch; guardas antes/después de editor y
antes de aceptar; cancelación, hide durante reconciliación y compat standalone.
Caso con servicio/repository reales y conexión inyectada comprueba Decimal,
creador7/pausa y commit/cierre una vez antes de get_rule fallido, sin rollback.
No hereda tests de la fixture ni duplica discovery. El primer pase intermedio
58 tuvo una aserción nueva con índice SQL incorrecto: se corrigió de [5:7] a
[4:6] para umbral/histéresis; producto/SQL no cambiaron por ese fallo.
166 focales intermedias offscreen PASS. El módulo se añade a triggers/comandos
de ambos jobs Linux y a su guard de cobertura.

**907/907 oficiales PASS**, fresh Corev7/MariaDB10.6 temporal. Verificador,
cleanup y ausencia del contenedor exacto
hydrobox-automation-repository-test-20261016104744-75db0c confirmados.
**197/197 finales PASS por perfil** Windows Qt windows explícito, Linux vendor
y Linux venv system-site-packages; Linux offline/network none sobre imagen
existente, no JetPack/HIL. Compilación/pip check/diff/staging completo PASS.
QA ignorado .hydrobox-review-20261016/smart-create/, sin .env/DB persistente.

## Continuidad y límites

Push autorizado ca8a0e8/8bd1201 cumplido. Su CI38933934180 SUCCESS ambos jobs,
intento1, SHA8bd12017b9d62203fa49846b654803aad7d3a6c7:749/704 UI/API (1 skip
OpenAPI cada uno),15 scripts y ambos27 media; runtime/renders/artifacts verdes.
Ese run valida el ajuste visual previo, NO esta creación nueva.

Después, push autorizado5d486d2/044939d cumplido: propia CI38936085755 SUCCESS
ambos jobs intento1, SHA044939dd35f8596e77ddb16440d382b689b99a3a:768/723 UI/API
(1 skip OpenAPI cada uno),19 creación Smart confirmadas en cada arquitectura,
15 scripts y ambos27 media; runtime/renders/artifacts verdes, sin rerun.
No atribuir esa CI al sucesor de edición.

Tras su propia CI, auditar edición por operación/estado: el editor Smart
conserva is_enabled de la fila; update_rule usa UUID/expected_version, lock y
version+1, mantiene creador y hace get_rule posterior al commit. Editar una regla
activa no es equivalente a crear una pausada. No aplicar a toda edición el
snapshot que rechaza is_enabled=True ni cambiar versionado/política de activación.
Automatizaciones tiene calendario/next_run y un contrato de actualización
distinto. Esta auditoría se retomó en el sucesor1970225 publicado con48aea7a,
DESKTOP_SMART_RULE_EDIT_RESPONSIVENESS.md: CI38938948050 SUCCESS ambos intento1,
787/742 UI/API y19 edición Smart ambas. No rehacerlo; edición Auto tiene guía propia.
Activar/eliminar/control se mantienen separados.

Sin cancelación SQL/durabilidad extra/SLA DB/red/Jetson. Volumen/paging/draw/disco,
otras WRITE, CI-01, manuales y aceptación integral siguen pendientes. No inicia
ni cierra issue; #27/PERF-01/CTRL-01/OPS-01 abiertos. Sin .env/DB persistente,
secretos, hardware, Jetson/servidor, deployment ni cambios Web/Mobile.
