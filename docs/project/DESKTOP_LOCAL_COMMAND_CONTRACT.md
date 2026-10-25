# Registro local sin replay — contrato preparado

Actualización2026-10-24: este contrato ya fue publicado (Web591f9f9/Desktop5527208)
y CI propia funcional pasó; uploader Desktop sigue fallando por cuota. Core v8 y
guardas d92f07c/c3a538a ya publicados/verificados. Web66b1333 PUBLICADO implementa
endpoint/transacción de registro, Desktop53aa1df valida recibo real con Python.
Desktopb9a11f0 PUBLICADO conserva procedencia de reglas antes de I/O usando inbox
existente/SQLite v7. ecc259d LOCAL integra productor HTTP, recibo durable y gate
de resultados con outbox/Sync existentes; SQLite Edge v8 añade enlace nullable,
sin tabla nueva ni actores inferidos.397 Edge ambos/harness real4 PASS, sin WRITE
manual ni cambios al contrato compartido. Detalle actual:
DESKTOP_LOCAL_COMMAND_STORAGE.md.
El resto de este archivo conserva la evidencia del corte contractual previo.

2026-10-24. #27/Fase31 abierta. Alcance autorizado: registrar la intención
original y su actor al reconectar, nunca volver a ejecutarla. DEC-094 registra
ese alcance; no activa control local ni acepta hardware por pasar pruebas.

## Unidad completada localmente

Web591f9f9 y Desktop5527208 preparan `hydrobox.local-command-registration.v1`:
JSON Schema, dos ejemplos válidos con digests compartidos,46 mutaciones negativas
y validadores puros PHP/Python. El recibo solo admite registered/duplicate y liga
UUID+SHA-256 del contenido original. Actor de recuperación propio/generación o
regla/versión/evidencia; nunca cuenta/rol API inventados ni secretos. Primera
superficie set_state reversible para water_pump/led_lamp/fan; dosing/calibración/
all_off/calendario no se agregan por analogía. No inferir ACK de admisión/registro.

Especificación completa: Web `docs/sync/local-command/v1/README.md`; schema y
fixtures espejo en `protocol/local-command/v1/`. OpenAPI declara POST sync/local-commands
como CONTRACT_ONLY, sin registrar la ruta (prueba de Route real lo verifica).
Ningún validador llama HTTP, store o serial; no schema SQL nuevo, dependencia,
servicio o configuración real en este corte. Sync/MQTT v1 previos quedan intactos.

La CI existente ahora comprobará ambos mirrors y el pin Web exacto, y ejecutará
los tests de contrato/ausencia de ruta. Requiere publicar Web antes de Desktop.
El filtro de paths incluye protocolo nuevo, sin añadir otro workflow.

## Evidencia

- Laravel completo Windows:423 PASS/3992 aserciones24.38s, sin skips.
- Focal Laravel/Sync/OpenAPI/ausencia de ruta:43 PASS/1485 aserciones Linux sin
  red41.23s. Storage/cache solo tmpfs, código read-only. Corte previo42/1473
  Windows PASS1.80s; la suite completa final incluye la regresión adicional.
- Edge nuevo contrato+Sync/mapper/HTTPS/reglas/ingress:38 PASS Windows1.437s y
  Linux2.355s. Ambos orígenes/46 negativos, hash idéntico pese a reordenar claves,
  recibo ajeno/mutado/ACK falso, fecha/UUID/tipo/propiedades inválidas y anclaje
  de regex sin newline final. Validar forma no prueba autorización efectiva.
- Contratos/pins7 PASS0.368s; mirrors byte-idénticos y entrada PS ContractsOnly
  PASS. Pint, py_compile/compileall y diff PASS. Sin deps/framework nuevo.
- Una ejecución quiet Windows quedó sin salida; se cerraron SOLO sus procesos
  propios24804/4600 tras comprobar PID/commandline. Mismos38 casos PASS con TEMP
  explícito; probe verbose acotado15s SIN ese override también38 PASS1.286s.
  Causa de esa espera no reproducida; no atribuirla a TEMP/producto ni cambiar
  timeouts/retries/skips para ocultarla. No queda ese proceso activo.

CI del checkpoint PREVIO publicado: Web40122680835 SUCCESS backend/frontend,
416 Laravel/3877 aserciones,12 MariaDB/100 aserciones,20 frontend, build/audit0.
Desktop40122687575 sobredd944b7: verificación ecosystem PASS; job/global FAILURE
solo cuota uploader19:08:10Z. Protocol18, Edge354/7 skips7.099s, peer2,
Desktop2353/9 skips234.643s, Web131/2152, Android BUILD SUCCESSFUL9m28s,
harness Edge/Laravel2 PASS0.825s y mirrors/Sync/MQTT mTLS/contrato7/ecosistema6
pasos PASS. No cubre contrato local nuevo; sin rerun/borrado/pago ni verde integral.

## Próxima unidad exacta

Tras publicación/CI propia, revisar install/upgrade/verificadores Core v7 y
preparar evolución aditiva con MariaDB temporal fresh+upgrade, sin DB del usuario.
Proveniencia inmutable por comando, identidad/cuerpo/recibo atómicos y exclusión
por origen de TODA vía de despacho (feed/MQTT y entrada Core transicional) antes
del endpoint. No fabricar sent/ACK/expired para ocultar pending ni actualizar
desired_state al importar historia. El productor Edge guardará proveniencia
antes de I/O y liberará resultados solo tras recibo exitoso persistido; no
reconstruir actores viejos ni bloquear telemetría. Implementación aún pendiente.
Arbitraje WRITE, cámara/calendarios/aceptación real conservan sus gates.
