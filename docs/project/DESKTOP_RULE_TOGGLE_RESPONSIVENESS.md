# Reglas — habilitar y pausar fuera de Qt

2026-10-16. Código24e2501 publicado confd07e8a, propia CI38949242042 verde.
Fase31 / PERF-01 / HD-022 / Desktop #27 OPEN. Solo botones
Activar/Pausar de AutomationView y SmartRuleView(defer_load=True), ruta Home.
Sin SQL, permisos, calendario, dependencias ni contratos nuevos. No opera hardware.

## Auditoría y diseño

Ambas vistas llamaban set_enabled en Qt. Las dos operaciones guardan
configuración de reglas, no envían una orden física directamente. Pueden afectar
ejecuciones futuras según el motor existente: no equivalen a encender/apagar
equipo ahora, cancelar ejecuciones en curso ni confirmar ACK.

AutomationService al habilitar lee calendario y calcula próxima ejecución con
su hora normal de procesamiento; once vencido falla antes del WRITE. Al pausar
no necesita esa lectura/reloj. Repository bloquea fila, actualiza estado y
versión+1, actualiza next_run_at (None al pausar), hace commit/cierra y luego
get_rule. NO recibe expected_version: no inventar concurrencia optimista.

SmartRuleService conserva expected_version. Repository bloquea fila, verifica
versión antes de cambiar y solo incrementa versión si el estado realmente
cambia. Un no-op con versión actual válida es éxito y conserva versión. Hace
commit/cierra antes de get_rule. No toca calendarios. Conflicto/not-found siguen
públicos y no se convierten en retry. Servicios/repositories no cambian.

Snapshots frozen capturan UUID canónico y estado deseado bool antes de encolar;
Smart también versión entera positiva. No se vuelve a invertir el estado de una
tarjeta mutable desde el pool. Solo puerto y snapshot entran al worker, sin
QWidget/getter de sesión/conexión Qt. La aceptación y delivery conservan usuario/
epoch en Qt. El writer y pending comunes con crear/editar/duplicar evitan
reentrada hasta reconciliar la READ; una READ anterior no libera ese estado.

Resultado acotado bool/mensaje, sin fila DB en delivery. Se comprueba mismo UUID
y estado bool/entero0–1 solicitado. Auto exige versión positiva y next_run_at
explícito: None pausada, datetime UTC naive habilitada. Smart acepta versión
observada o +1, no exige siempre +1 como edición. Esto no es un snapshot DB
global ni prueba que otro cliente no haya cambiado después el registro.

Ocultar/cerrar/cambiar sesión/destruir descarta delivery viejo, no aborta WRITE
aceptado, incluso aún en pool. Error o resultado ambiguo no repite la operación,
no finge rollback; puede fallar get_rule después del commit. READ/render/dispatch
fallido después de confirmación se comunica por separado. El aviso dice
«Estado de habilitación confirmado. No confirma la ejecución del equipo.»
Standalone defer_load=False mantiene contrato síncrono previo.

## Regresión y trazabilidad

22 nuevas sin herencia que duplique discovery: clic real Activar/Pausar en ambas
familias/estados, progreso Qt con WRITE retenido, thread/delivery acotado, captura
frozen en pool y mutación de UUID/estado/versión/actor; tipos inválidos antes de
dispatch. Resultados UUID/estado/versión/next_run ambiguos, once vencido,
conflicto/not-found, no-op, errores privados, guardas de sesión y no retry.
Slot compartido, hide/show/destrucción/actor, READ vieja/lenta/fallida/render y
dispatch/rechazo; aceptación no cancela persistencia. Servicios y repositories
reales con conexiones inyectadas comprueban calendario/reloj, lock, versión,
commit/cierre una vez, fallo post-commit y conflicto antes del UPDATE. Ninguna
prueba envía órdenes físicas. Triggers/comandos/guard CI incluyen el módulo
en amd64 y ARM64 sin quitar cobertura previa.

La primera matriz de74 tuvo cuatro fallos por tests READ que aún suponían toggle
síncrono; los GeneratorExit adicionales eran secundarios a esas aserciones.
Ahora esperan writer/pending/READ; los dos escenarios de bucle modal/reentrada
del decorador usan eliminación, que sigue síncrona. No se ejecutan callbacks Qt
desde un fake de worker. Al adaptar teardown se usó inicialmente _writer en vez
de _rule_writer, causando AttributeError del fixture; corregido sin cambio del
producto. La matriz final74/74 pasó. No atribuir esos errores a Qt/Windows ni
ocultarlos con rerun remoto. La suite completa posterior prueba el conjunto final.

969/969 oficiales PASS, fresh Corev7/MariaDB10.6 temporal con verificador
existente; cleanup y ausencia del contenedor exacto
hydrobox-automation-repository-test-20261016114141-8f8a2a confirmados.
259/259 finales PASS por perfil: Windows Qt windows explícito, Linux vendor
y Linux venv system-site-packages. Linux offline/network none sobre imagen
existente, sin JetPack/HIL. Compilación/pip check/diff/staging completo PASS.
Publicación/CI propia verificadas abajo, no acreditadas por CI del bloque anterior.

Push autorizado b97bb4f/9beb14e cumplido: propia CI38940720034 SUCCESS ambos
jobs intento1, SHA9beb14e64f144ce2527f5bbac1f2564b5077da4a:808/763 UI/API
(1 skip OpenAPI cada uno),21 edición Auto confirmadas en cada arquitectura,
15 scripts y ambos27 media/runtime/renders/artifacts. Sin rerun. Esa CI cubre
edición Auto, NO habilitar/pausar.

Push autorizado24e2501/fd07e8a cumplido: propia CI38949242042 SUCCESS ambos
jobs intento1, SHAfd07e8a82608be796b44540e7d42927a2d69ef2b:830/785 UI/API
(1 skip OpenAPI cada uno),22 toggle confirmadas en cada arquitectura,15 scripts
y ambos27 media/runtime/renders/artifacts; sin rerun. No acredita eliminación
sucesora, descrita en DESKTOP_RULE_DELETE_RESPONSIVENESS.md.

## Continuidad y límites

Después de propia publicación/CI, auditar eliminación de ambas familias por
separado: confirmación en Qt y contexto tras el modal, borrado lógico/historial,
expected_version solo donde existe y resultado posterior al commit. No cambiar
política física ni presentar eliminación como cancelación/ACK del equipo.
Auditoría y slice eliminación publicados en17a1578/11166b2; propia CI38973294768
ARM verde/amd64 roja por CI-06. Fix test-only2474542 publicado con1add2a9:
propia CI38976160243 SUCCESS ambos intento1,871/826 UI/API (1 skip por job),
23 eliminación/17 dosis/1 retenida catálogo ambas;15 scripts y ambos27 media/
runtime/renders/artifacts PASS. No rehacer habilitar/pausar ni presentar el run
rojo anterior como verde. Sucesor toggle manual locald242de9 es otro slice:
DESKTOP_ACTUATOR_TOGGLE_LIFECYCLE.md, propia publicación/CI pendientes.

Sin cancelación SQL, durabilidad extra, bloqueo global entre clientes, menor
RSS/latencia medida ni SLA DB/red/Jetson. Otras WRITE/control, volumen/paging/
draw/disco, CI-01, manuales y aceptación integral siguen pendientes. #27/PERF-01/
CTRL-01/OPS-01 abiertos. Sin .env/DB persistente/secretos/Web/Mobile/Jetson/
servidor/hardware/deployment. QA ignorado .hydrobox-review-20261016/rule-toggle/.
