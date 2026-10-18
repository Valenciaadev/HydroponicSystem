# PDF — coordinador de proceso preparado

Seguimiento2026-10-18:92a0fb0/e256be6 ya PUBLICADOS, propia CI39152302086
SUCCESS amd64/ARM64 intento1,1246/1201 UI/API. El cuerpo conserva el corte
aislado y su evidencia, no describe el wiring posterior. Integración activa
39cb56c publicada conda07c43 y propia CI39176573535 SUCCESS ambos intento1,
1277/1232 UI/API: DESKTOP_HISTORY_PDF_RUNTIME.md. No reutilizar CI39152302086
como evidencia del wiring ni la del wiring para guardas posteriores de retención.

2026-10-18. Desktop #27 / Fase31 / PERF-01 OPEN. DEC-084 Accepted.
Job af9cb77 publicado con0119da5/cac269b por autorización explícita del usuario.
Propia CI39150496148 SUCCESS amd64/ARM64 intento1, SHA completo
cac269b90f2d16de2857958146bd2e295b3b57de.1208/1163 UI/API (1 skip OpenAPI por job),
29 PDF job/18 graph_cooperative/27 alert_review/20 application_alerts/
27 application_control confirmadas ambas;15 scripts, ambos27 media/controller,
runtime/renders/lifecycle y tres artifacts PASS. Sin rerun. Warning Node20 de
upload-artifact sigue CI-01 separado. Esa CI NO cubre este coordinador nuevo.

Coordinador LOCAL implementado AISLADO en controllers/history_pdf_controller.py.
36 pruebas nuevas de coordinador +dos de logging worker sin DB,78 focales
Windows PASS;360 finales por perfil Windows/Linux PASS, sin skips/fallos.
No conectado aún a Main/Home/HistoryView ni al selector/cierre reales.

## Responsabilidad y fronteras

Una instancia de proceso retendrá un slot desde ANTES del selector hasta su
retorno o hasta resultado/cleanup/join del job. El wiring posterior debe crear
exactamente una instancia en Main, nunca una por HistoryView. Este corte no
modifica la vista/selector reales ni instala esa instancia de proceso.

El proveedor Qt de sesión devuelve el token opaco emitido por autenticación/
ControlController, no solo un ID de usuario. Cada login recibe token nuevo,
incluso para el mismo actor/rol o DEV sin ID. No autenticar de nuevo ni inventar
roles/permisos. El worker no recibe ese proveedor ni widgets. Si el proveedor
falla o cambia el token, negar admisión y retirar el contexto original.

Un contexto emitido enlaza token de sesión, página débil, generación READ y
filtro. No retener filas/destino/widget en estado público ni callbacks worker.
Invalidar antes de refresh/filtro/hide/logout; destrucción QObject invalida
automáticamente. Nueva página puede registrar otro contexto, pero no adquirir
el slot del trabajo anterior hasta terminar realmente. Reabrir o relogin no
reactiva tokens retirados.

## Protocolo implementado, todavía no seleccionado por Main

1. Bind de contexto vigente, reserva exclusiva y revalidación después de señales.
   Solo entonces el caller abre el selector. Cancelación/error del selector
   libera SU reserva exacta en finally. Si cambia sesión o se pide salir durante
   su event loop anidado, mantener busy hasta retorno/liberación real.
2. Submit de request puro compatible con filtro exacto, sin copiar/recorrer filas
   ni tocar filesystem en Qt. El caller revalida también su snapshot. Capturar
   lease/contexto antes de lanzar job; timer Qt recoge sin bloquear/join vivo.
   Submit=True significa intento aceptado, no archivo guardado. Fallo de
   construcción puede entregar resultado síncrono antes de retornar: preparar
   estado UI ANTES del submit y usar state/contexto después, no encender un busy
   antiguo después de que su resultado ya se recogió.
3. Ready se ofrece una sola vez SOLO al contexto/lease actuales. La vista futura
   comprueba snapshot/estado original y llama admit; el controller revalida sesión,
   página/generación/filtro/lease inmediatamente antes de job.admit, sin señales
   en medio. Después del permiso cancel no revoca rename, incluso si un handler
   procesa eventos y cambia el contexto antes del syscall.
4. Resultado guardado por el proceso tras collect/join. Logging del resultado
   ocurre en el propio worker, fuera del lock y antes de collect; si se bloquea,
   el componente sigue ocupado y Qt responde. Si falla/aborta, conservar resultado
   saved conocido y flag diagnóstico acotado. Fallo de arranque sin hilo se retiene
   en memoria; no intentar logging filesystem en Qt como fallback.
   Emitir resultado UI solo para lease/contexto original todavía vigente;
   comprobar otra vez dentro del
   handler antes de efectos UI. Mantener busy durante entrega para impedir
   reentrada. Código/flags/tipos acotados; sin ruta/filas/actor en estado/logs.
   Fallo de diagnóstico no convierte un rename confirmado en fallo/cancelación.
5. Request_exit corta admisión ANTES de invalidar o emitir señales; espera
   selector/job/cleanup/join y entrega en curso. Shutdown_ready solo una vez al
   quedar libre, sin timeout ni retry. La integración posterior añadirá esta
   barrera a control/READ Y avisos en Main, sin compartir su hilo ni retrasar OFF.

## Pruebas requeridas

- Reserva previa al diálogo anidado; no solapamiento/cola, cancel/error/retorno
  tras cierre, reentrada por señales y proveedor que cambia durante la guarda.
- Contexto/lease exactos, generación/filtro/página/identidad de sesión; tokens
  falsificados/reusados/retirados y proveedor fallido no admiten/presentan.
- Destrucción de página y nueva sesión antes/después de permiso, incluyendo
  intervalo admit→syscall; owner retiene resultado y slot hasta join real.
- Render/rename/cleanup bloqueados con eventos Qt progresando, salida que espera,
  arranque/fallo/aborto/timeout ready, resultado público/logs sin datos privados,
  error posterior a rename conocido no lo repite ni lo niega.
- Guardas de thread Qt, regresión PDF/Historial/control/avisos existentes y ambos
  perfiles Linux/Windows. Nuevo módulo ejecutado en ambos jobs CI, sin omisiones.

## Evidencia y límites de este corte

36 pruebas nuevas cubren estos criterios del coordinador con QObject/páginas
débiles, diálogo Qt anidado y archivos temporales. Se comprueba que destrucción
de página no retiene su wrapper, resultado saved sobrevive a fallo de log, contexto
obsoleto observado no revive ni siquiera tras restaurar artificialmente el token,
busy se mantiene durante entrega/cleanup/reserva de selector y hasta salida real del
hilo. Ready se ofrece una vez y solo admite tras guardas exactas; los callbacks
UI deben usar conexión Qt directa y can_present dentro del handler, no reproducir
el resultado en otra sesión desde last_result. Este último es un resultado
acotado de proceso para diagnóstico/cierre, no una orden de presentación.

Revisión posterior a357 PASS por perfil detectó logging de resultado todavía
en Qt. Corregido dentro del mismo bloque: PDFExportJob ahora registra fuera de
Qt/locks antes de publicar resultado y conserva diagnostic_failed si falla o
aborta el handler, sin negar saved conocido. Dos nuevas pruebas del job verifican
hilo/metadatos/fallo/aborto, y una adicional del coordinador bloquea logging y
comprueba eventos Qt/espera hasta join.78 focales Windows PASS. Se conserva matriz
previa solo como evidencia histórica; final corregida sobre6 archivos congelados.
No atribuir al baseline publicadoaf9cb77 el movimiento de logging posterior.

Matriz final corregida de24 módulos:360 pruebas por perfil, Windows Qt nativo
178.114s, Linux vendor171.309s y Linux venv97.614s, todas PASS sin skips/fallos.
No comparar estos tiempos como benchmark de producto/SLA.6 fuentes/tests/workflow
con SHA256 idénticos antes/después y al overlay Linux;5 Python compilados, pip
check y diff check PASS. Linux temporal sin red, archivos temporales/mocks, sin
DB/hardware. No repetir Core/SQL porque no cambian dominio/persistencia. Ambos
triggers y comandos CI incluyen el módulo nuevo y retienen cobertura anterior.

Los casos no son pruebas de wiring activo: falta seleccionar UNA instancia
desde Main, pasar el token de sesión real e invalidar/bindear en READ/refresh/
filtro/hide/logout, conectar reserva/selector y ready/admit en HistoryView,
quitar rename Qt SOLO de esa ruta activa, y ampliar barrera normal/fallback/
finally manteniendo control/READ Y avisos. No cambiar standalone/renderer ni
liberar lock de instancia antes de terminar todos. Matriz final y hashes: QA
ignorado pdf-controller. La CI del controller
queda pendiente de nueva autorización de push, no reutilizar la del job.

No SQL/dominio/renderer/formato PDF, transporte, hardware/Jetson, deployment ni
Web/Mobile nuevos. No afirmar wiring completo o PERF-01 resuelto por este corte aislado.
