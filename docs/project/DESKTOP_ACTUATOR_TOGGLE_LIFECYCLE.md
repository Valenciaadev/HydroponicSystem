# Actuadores — sesión, reentrada y entrega tardía del toggle

2026-10-16. Código d242de9 publicado con673dbc0. Propia CI38979082421 SUCCESS
ambos intento1,890/845 UI/API (1 skip por job),19 nuevas toggle/17 dosis/
1 retenida catálogo/23 eliminación ambas;15 scripts y ambos27 media/runtime/
renders/artifacts PASS, sin rerun. Fase31 / ERR-08 / PERF-01 / Desktop #27 OPEN.
Slice UI de Encender/Apagar; no es ejecución de control fuera de Qt.

## Auditoría y negativos

Tres pruebas con servicio/repository/gateway falsos fallaron antes del cambio:
una vista creada con7 envió como9; un cambio observado7→9→7 volvió a permitir
el envío; un click reentrante desde el servicio creó dos solicitudes opuestas.
No se operaron bombas, DB persistente ni transporte real.

El callback usaba la identidad al pulsar y confiaba en el estado visual del
botón. No guardaba reentrada durante request/notificación ni distinguía una
tarjeta retirada o una entrega posterior a navegación/cierre/sesión nueva.

## Corrección acotada

La vista captura actor original, comprueba contexto antes de llamar al servicio
y al entregar resultado, y enclava un cambio observado aunque vuelva el actor.
Getter fallido/ID inválido falla cerrado sin mostrar su error privado. Se
conserva None del contrato existente de set_state y la entrada directa DEV;
no se inventa un usuario Core ni se cambia autorización de servicios. No
extender esa compatibilidad a dosis: su UI sigue requiriendo actor válido.

Un slot local cubre preflight, servicio y aviso; deshabilita controles de esta
vista, evita reentrada incluso por señal emitida directamente, y no deja que
el timer re-habilite controles ni abra una dosis durante el toggle. No es un
slot global compartido con otras vistas, procesos, dosing o Automation.

Cada reconstrucción de tarjetas invalida callbacks anteriores. Hide invalida
la entrega de la acción en curso y desactiva controles; show permite acciones
nuevas en la misma sesión. Close expira definitivamente esta instancia. El
resultado comprueba revisión, identidad, vida Qt y tarjeta actual, también al
volver del aviso modal. Una nueva vista de la sesión nueva funciona.

Si el servicio ya retornó sin excepción, pinta intención antes del aviso de
tracking; así una reentrada no invierte una segunda solicitud. Fallos mantienen
mensaje público acotado, sin retry. Tras cambio de contexto/destrucción se
descarta UI/reconsulta vieja, no se cancela/restaura/repite un comando aceptado.
No hay nueva generación global de sesión: transiciones no observadas del mismo
ID (incluido None DEV) entre comprobaciones no se detectan.

## SAFE_OFF y frontera de rendimiento

main.request_safe_off permanece intacto: seis claves canónicas con OFF, actor
None de sistema y restore_desired_state_on_failure=False. Una prueba invoca esa
ruta con servicio falso durante el retorno manual; verifica los seis payloads
y que el resultado manual viejo no notifica, relee ni reintenta. No demuestra
parada física, entrega a Arduino, ACK, ni serialización de transporte real.

No se alteran servicio, repository, SQL, UUID, orden durable, calibración,
desired/reported, accepted/sent/ACK ni la política de fallo. Las solicitudes
manuales y su refresco posterior siguen síncronos en Qt: PERF-01 sigue abierto.

Gateway no define afinidad/thread-safety. El puente InProcessSimulated posee
un loop asyncio y Main comparte gateway con ticks y SAFE_OFF. Un pool de
callables QWidget sería incorrecto. Un lock SOLO en submit_command tampoco
define el orden de la operación completa/close. La hipótesis previa sobre una
restauración que sobrescriba OFF NO quedó demostrada: el repository ya protege
por estado Y timestamp. Tres nuevas pruebas MariaDB con timestamps distintos
en1520256 caracterizan esa protección y la política sin restore sistémica.
DESKTOP_CONTROL_EXECUTION_DESIGN.md documenta la corrección de esa hipótesis;
no modificar SQL por ella ni generalizar a timestamps idénticos/cross-proceso.

Siguiente diseño (propuesto, no arquitectura aceptada ni implementada):
inventariar todas las entradas y definir ownership/serialización de la operación
completa persistir→submit→tracking/fallo, admisión/cierre y resultado ambiguo.
Conservar actor/UUID y distinción de solicitud aceptada/ejecución confirmada;
definir qué sucede con trabajo admitido al cerrar sin prometer abort/retry ni
prioridad física OFF inventada. Probar las intercalaciones con fakes antes de
elegir mecanismo y someter cambios arquitectónicos importantes a su gate.
Diseño concreto de admisión/cierre: DESKTOP_CONTROL_EXECUTION_DESIGN.md,
DEC-082 Proposed; aún requiere aceptación funcional antes del wiring.

## Verificación

19 pruebas nuevas sin herencia que duplique discovery; 58 focales iniciales
PASS. Tres negativos originales conservados en QA ignorado:
.hydrobox-review-20261016/toggle-lifecycle/. Incluye actor/None/ID inválido,
rol/edge, reentrada en servicio/aviso/otro actuador, modal dosis bloqueado,
timer, hide/show/close, tarjeta retirada, destrucción y SAFE_OFF simulado.
Módulo añadido a triggers y comandos amd64/ARM64 y a su guard de packaging.
1029 oficiales fresh Corev7/MariaDB10.6 temporal PASS; cleanup/ausencia exacta
de hydrobox-automation-repository-test-20261016163340-a68f49 confirmados.
154 por perfil Windows Qt windows explícito/Linux vendor/venv PASS; Linux
offline sobre imagen existente. Revisión de staging detectó indentación del
workflow: corregida antes de commit y guard añadida a prueba packaging existente.
69 finales por los tres perfiles PASS después de ese ajuste test/config;
suite1029/matriz154 preceden ese ajuste, producto no cambió después. Compile,
pip check, diff/staging PASS. Push/CI de este código cumplidos como consta arriba.

Padre publicado c6b24cb/2474542/1add2a9: CI38976160243 SUCCESS ambos jobs
intento1,871/826 UI/API (1 skip por job),17 dosis/1 retenida catálogo/23 delete
confirmadas en ambos.15 scripts y ambos27 media/runtime/renders/artifacts PASS.
Eso valida el padre y corrige CI-06; no acredita remotamente este toggle nuevo.

Sin hardware/Jetson/servidor/deployment, secretos/.env ni cambios Web/Mobile/
Firmware/Legacy. No cierra #27 ni inicia otra issue.
