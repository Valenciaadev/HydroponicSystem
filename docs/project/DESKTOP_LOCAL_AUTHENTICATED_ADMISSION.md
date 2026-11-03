# Admisión local autenticada — unidad interna de DEC-095

Seguimiento2026-11-03:437b712/072dfa5 PUBLICADOS, Ecosystem41613330059 SUCCESS.
Temporizador/devolución y reglas reevaluadas implementados después LOCAL14de0da;
ver DESKTOP_LOCAL_AUTHORITY_TIMER.md. Composición humana/IPC/UI WRITE siguen
pendientes; los límites siguientes describen el checkpoint de admisión original.

2026-11-03. Continuación de Desktop #27 tras conectar MQTT/HTTPS protegidos.
Alcance: preparar la primera admisión manual reversible en el coordinador
existente. No conectar composición, IPC WRITE ni UI antes del temporizador y
devolución automática verificados. No hardware ni credencial real.

El owner inyecta el MISMO LocalRecoveryAccess; una operación interna valida
token/canal/sesión/generación y obtiene el actor del servicio. El cliente no
proporciona actor, scopes ni generación. El grant y los mensajes IPC existentes
siguen read-only. Volver a validar dentro de la tarea del escritor tras la espera.

Solo set_state de fan/led_lamp/water_pump. La transacción de primera admisión
guarda registro local original, inicialización causal si falta, intervención,
hold de cinco minutos e intento físico antes de I/O. Reutiliza SQLite9, inbox,
journal, historial/outbox de autoridad y Sync existentes. No contrato nuevo.

Una orden contradictoria ya intentada del mismo actuador, incluido ALL_OFF
global incierto, impide la nueva intervención hasta resolver su evidencia.
La comprobación se repite dentro del escritor para cubrir carreras con MQTT.
No cancelar ni fabricar un terminal. Otros actuadores siguen disponibles.

Un UUID duplicado no renueva el hold ni vuelve a emitir COMMAND. La recuperación
del origen local admitido solo consulta evidencia, nunca lo reenvía. Registros
históricos de procedencia sin admisión completa siguen excluidos. Cambio de
sesión física conserva incertidumbre sin replay. Logout/rotación de credencial
antes de admitir bloquea; después no revoca el periodo ni manda apagados.

Las vías remotas/reglas también respetan una intervención local incierta y el
ALL_OFF pendiente; se conserva la política previa de cooldown entre reglas.
La consulta filtra admisiones locales antes de LIMIT; una fila histórica con
solo procedencia no empieza a recuperarse al actualizar. La validación liga
request, envelope físico, hash, actor, scope, intento único y autoridad original.
Un return del writer sin admisión durable no se presenta como éxito.

Siguiente unidad: temporizador/devolución causal y reevaluación de reglas con
evidencia actual, incluyendo reloj/reinicio; después integrar WRITE IPC/UI. No
afirmar control humano offline disponible por añadir estas funciones internas.

Pruebas:22 escenarios nuevos con SQLite temporal, sesión local real/hasher
sintético y peer serial falso. Credencial/canal inválidos, logout/rotación durante
cola, idempotencia/simultaneidad, incertidumbre/ALL_OFF/otro actuador, rollback,
reapertura, fuente corrupta, sender sin guarda/retorno sin prueba y Sync ordenado.
La prueba de retorno usa un heartbeat sintético actual: saltar el reloj falso
cinco minutos sin renovar heartbeat solo provoca watchdog, no prueba el timer.
No se alteraron deadlines, schemas, permisos IPC ni skips.

Verificación final CPython3.10:533 enumeradas por plataforma; Windows487 PASS/
46 skips58.481s y Linux524 PASS/9 skips49.624s, omisiones existentes. Los22
nuevos también pasan aislados en Windows5.354s. Linux usa imagen existente,
sin red, montajes de solo lectura y copia nativa temporal; sin DB persistente.
Compile/diff y ocho contratos/espejos PASS. Logs del workspace:
`.artifacts/recovery-20261103/local-admission-{windows,linux}-final.txt`.

Checkpoint anterior publicado con autorización: Webe73df30 y Desktop41de50f/
cb69547. Web CI41605333478 SUCCESS (backend/frontend/auditorías/MariaDB);
Ecosystem41605332878 SUCCESS. Ningún run nuevo de paquetes se creó para ese
diff Edge: los paquetes AMD64/ARM64 verdes anteriores corresponden af34389d.
Estas CI no prueban esta unidad local posterior ni hardware.
