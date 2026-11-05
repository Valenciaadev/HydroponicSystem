# Hechos temporizados de calendario — formato explícito v3

Preparación 2026-11-05. SHA, pruebas y CI reales se registran en CURRENT_STATE.

## Alcance

Automation v1 ya admite run_for lógico para fan, water_pump y led_lamp.
El contrato local v2 representaba exclusivamente set_state; no se relaja su
forma cerrada para añadir duración. V3 declara run_for y duration_ms en lugar
de target_state, manteniendo actor automation, ocurrencia, hash de definición,
autoridad histórica, identidad física de sesión y TTL originales.

La duración debe ser un entero múltiplo de1000 entre1000 y86400000 milisegundos,
porque el calendario original expresa segundos enteros. No se redondean floats.
El máximo es el límite del protocolo, no permiso para superar la capacidad
negociada real del actuador. TTL limita la admisión, no sustituye la duración.
Las bombas dosificadoras siguen excluidas: requieren nutrient_dose, calibración
y evidencia física. No se portan constantes provisionales de Desktop a Edge.

La identidad de comando continúa derivándose de la ocurrencia, sin versión ni
duración en su UUID. Intentar cambiar una ocurrencia set_state a temporizada, o
cambiar su duración una vez importada, produce conflicto de contenido; no otra
ejecución ni una reescritura del historial.

## Receptor y almacenamiento existentes

La MISMA ruta sync/local-commands con principal Edge/scope sync:write selecciona
el formato explícito; v1/v2 mantienen validación cerrada. Se comprueba autoridad
automática ORIGINAL, scope y versión histórica conocida. Pausa, edición, baja o
una cabeza de autoridad posterior no reinterpretan el hecho pasado.

Core11 ya dispone de duration_ms en actuator_commands y duration_seconds en
automation_executions. Se importan comando pendiente/registro/ejecución histórica
atómicamente, target_state NULL, segundos exactos y precisión UTC6. No hay otra
migración Core ni publicación MQTT, orden de catch-up, desired/reportado o ACK
fabricado. Los duplicados conservan el recibo original antes de la ventana de edad.
La validación del duplicado comprueba también la duración original almacenada.

Edge usa el mismo dispatcher de contratos, transporte HTTPS, owner SQLite14,
outbox y Sync. Solo se admite persistir el hecho con definición/ocurrencia,
duración, solicitud y autoridad originales concordantes. Se publica después de
guardar el recibo original de autoridad. Un fallo al guardar el recibo vuelve a
intentar únicamente metadata con el mismo UUID; nunca una actuación física.

Metadata v3 no habilita submit_calendar ni recuperación física. La guarda actual
sigue admitiendo solo set_state. Las pruebas lo demuestran tras reiniciar, con
ceros intentos físicos y sin llamadas al sender/sesión. No hay runner nuevo.

## Decisión funcional pendiente

La política DEC-098 aceptada cubría set_state. Se consultó al usuario qué hacer
si dos temporizadas de distinta duración coinciden para el mismo actuador e
instante: omitir ambas y avisar / elegir menor / elegir mayor; se propuso asimismo
que Apagar venza a temporizada y no recuperar luego lo omitido. Una opción
preseleccionada no equivale a respuesta. No implementar arbitraje o admisión
física dependientes antes de la respuesta explícita.

El receptor de HISTORIA es independiente de esa elección: valida un hecho
original; no decide qué orden debe ejecutar el hardware. La composición de
runtime, otras omisiones, dosing/calibración/HIL y retiro legacy siguen pendientes.
No declara A17 o #27 terminados ni adelanta A19–A21.

## Verificación local

Laravel679/5621 aserciones PASS36.17s; MariaDBWindows11/109 PASS13.71s y perfil
LinuxAll50/362 PASS277.00s (concurrencia real v2/v3, rollback y compatibilidad).
Linux solo warning Pest cache readonly, exit0. Edge734 enumeradas por plataforma:
Windows679 ejecutadas/55 skips PASS103.753s; Linux725 ejecutadas/9 skips PASS
38.845s. Python33 focales PASS1.342s.17 comprobaciones espejo/Mobile28 operaciones
intactas;14 guardas root PASS2.375s con proveedor fijado. Pint/diff checks PASS.
No hardware, servidor/Jetson o DB persistente modificados. Publicar proveedor y
verificar CI antes del consumidor; estado final en CURRENT_STATE.
