# Política operativa vigente de autonomía HydroBox

Aceptada por instrucción explícita del usuario:2026-11-04.
Resumen versionado para preservar esta autorización aunque los archivos de la
raíz del workspace no pertenezcan a ningún repositorio Git. Detalle local en
CODEX_AUTONOMOUS_MODE.md y CODEX_RECOVERY_PROMPT.md de la raíz del workspace;
en un checkout sin esos archivos, aplicar este resumen y los AGENTS.md.

## Alcance y publicación

Continuar desarrollo seguro según CURRENT_STATE/ROADMAP, probando y revisando
cada unidad. No solicitar autorización en cada push ordinario ya cubierto:
Desktop origin/feature-valencia; Web origin/feature-valencia; Mobile
origin/feature-valencia únicamente cuando corresponda al trabajo aprobado.
La autorización es persistente hasta que el usuario la cambie/revoque; «para»
suspende ejecución/publicación hasta una instrucción explícita de continuar.
No cambia prioridad Desktop/#27 ni adelanta A19–A21.

Antes de CADA push: consultar cuotas, comprobar pausa/alcance/Git/diff/tests y
guardar contexto .md que acompañe los commits: trabajo hecho/parcial, pruebas,
commits conocidos, pendientes y siguiente paso. Después: comprobar SHA remoto y
guardar inmediatamente resultado/run IDs/CI pending o resultado real. No atribuir
verde de otro SHA; no enviar otro push solo para documentar el push anterior.
El siguiente checkpoint normal incorpora el resultado durable. Mantener orden
proveedor→consumidor. No incluir cambios ajenos ni unidad incompleta como probada.
No hace falta modificar todos los .md en cada push: actualizar los pertinentes.

Continúan requiriendo autorización específica: force push/tags/ramas protegidas/
otras ramas o remotes, merge importante, despliegue/DB persistente, operaciones
destructivas, secretos, hardware/flasheo, cambios arquitectónicos importantes,
contratos incompatibles y decisiones funcionales realmente pendientes. Se
conservan las restricciones nativas del entorno y la pausa para pedir información
que solo el usuario pueda aportar. No crear otra API/DB/servicio por esta política.

## Consulta de cuota y umbral

Herramienta disponible en esta sesión: mcp__codex_app__get_usage_limits, read-only.
Preferir rateLimitsByLimitId sobre rateLimits; identificar bucket aplicable y
ventanas de300 y10080 minutos. usedPercent es porcentaje consumido;
restante=clamp(100-usedPercent,0,100). Dato ausente/null no significa0 ni ilimitado.
Es cuota compartida por la cuenta, no contador exclusivo de tokens de este chat.

Consultar al comenzar/reanudar, antes de subfase costosa/push, al acabar unidad
y aproximadamente cada cinco minutos de trabajo sostenido. Con20% o menos,
consultar aproximadamente cada minuto/entre lotes cortos. Son lecturas puntuales:
no se garantiza detectar el instante exacto del10% ni salvar trabajo tras un
corte abrupto. No usar contador de contexto/token o reloj para estimar la cuota.

Si CUALQUIERA tiene10% restante o menos: no iniciar desarrollo/suites/pushes;
usar la reserva para guardar checkpoint seguro, porcentajes/hora última lectura,
pruebas realmente ejecutadas/pendientes, operaciones en vuelo, Git y siguiente
paso. Puede haber trabajo parcial sin commit: documentarlo fielmente. Detenerse.
Si no hay lectura fiable, un reintento acotado; si persiste, checkpoint e informar
la falta de dato. No consumir resets, comprar créditos o cambiar modelo/cuenta
para seguir. No gastar saldo por gastar si el objetivo ya está terminado.

## Orden «para» y recuperación

Ante una orden explícita «para», no admitir trabajo nuevo. Buscar el punto seguro
más cercano, guardar progreso y .md y pausar. Cerrar/rollback de transacciones
propias; confirmar resultado de push iniciado o marcarlo desconocido; conservar
IDs/logs de tests/CI y cancelar solo tareas propias reversibles si corresponde.
Nunca matar procesos ajenos, detener cultivo/cámara o fingir éxito por pausar.
Una cita/ejemplo con la palabra «para» no activa esta orden.

Registrar motivo/pausa activa en CURRENT_STATE. Esperar un «continúa» explícito;
cuota restablecida/red recuperada/reinicio de app no levantan una pausa manual.
Antes de reintentar operaciones tras un corte, inspeccionar Git/remoto/procesos/
logs. No repetir suites solo por salida perdida. Guardar antes de operaciones
largas y después de cada unidad para limitar pérdidas por cierre/descarga.
Compactación de contexto no es cuota: recuperar archivos y continuar autorizado.
No se garantiza ejecución con laptop/app apagadas ni se instala monitor externo.
