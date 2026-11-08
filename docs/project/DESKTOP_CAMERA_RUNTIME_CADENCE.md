# Cadencia de cámara y control remoto

2026-11-08, #27, unidad interna sin activación de media. Baseline decoder9f5d530
publicada y CI42528863295 SUCCESS en amd64/arm64. Implementación local preparada;
evidencia/publicación/CI propias en CURRENT_STATE.

## Problema comprobado

CameraRuntime.run duerme poll_seconds después de cada step, que lee solo un AU.
Default1s/config2s no permite consumir la captura candidata30fps. Appsink conserva
solo el último AU, así que se descartan referencias H264 antes de numerarlas.
Reducir simplemente poll_seconds provocaría hasta30 consultas HTTP/s porque
_poll_demand inicia otra petición en cada step. No se debe resolver con otra
captura ni un publisher síncrono que frene la vista local.

## Corrección mínima

- Mismo proceso de cámara separado del core (DEC-036), mismas tareas acotadas de
  demanda/publicación, captura única y latest buffer. Sin otro daemon/cola/API.
- run consume captura según disponibilidad de read, sin sleep de consulta tras
  un cuadro. El propio GStreamer read espera una muestra y se mantiene cancelable
  con drenaje ya preparado. Yield cooperativo entre iteraciones.
- poll_seconds limita SOLO inicio de consulta remota mediante monotónico,
  incluyendo fallos y respuestas lentas. Máximo una en vuelo, procesar respuesta
  terminada sin esperar el siguiente intervalo y sin ticks atrasados/replay.
- step directo conserva avance explícito/manual, útil en tests existentes;
  parámetro interno permite no iniciar consulta nueva pero sí drenar la actual.
- Sin demanda, esperar intervalo de consulta; si existe port de preview local,
  comprobar su contador con espera acotada100ms para no retrasar apertura local.
- Stop/close interrumpen espera idle/retry. Tras open/read iniciados revalidar
  parada antes de leer/entregar/publicar. Drenar captura antes de cerrar, sin frame
  tardío y sin apagar cultivo. Impedir dos run sobre el mismo owner.
- Permisos/TTL/grants y conteo local se revalidan como antes; no renovaciones ni
  permisos de cámara implícitos. CLI sigue check-config/self-test, no abre media.
- Se revalida demanda también DESPUÉS de open para no iniciar read si venció el
  grant o hubo logout local mientras abría. Captura poseída se distingue de lista:
  un close fallido/partial open conserva referencia y error hasta limpieza exitosa;
  no se declara DISABLED limpio ni se pierde el recurso por poner opened=False.

## Evidencia requerida

Fuente sintética con30 cuadros por segundo de reloj simulado: todos llegan al
port local, consulta solo a poll_seconds, HTTP lento sin parar preview. Expiración
de grant con consulta en vuelo, stop durante open/read y durante idle/retry,
close concurrente y guard de doble owner. No asegurar30fps/latencia Jetson con
simulación ni cambiar perfil de dispositivo. Integración auth/transporte/WHIP
y HIL continúan pendientes. Core12/SQLite16/contratos/requirements intactos.

38 focales iniciales PASS1.446s:17 nuevas de cadencia/cierre/errores más21 previas.
Se corrigió un cleanup de fixture que cambiaba el stop antes de comprobar que
close no lo había alterado; no se relajó el comportamiento del producto.
GStreamer nativo y suites completas todavía pendientes al escribir esta sección.

## Verificación final local

993 enumeradas por plataforma: Windows918 PASS/75 skips129.319s;
Linux983 PASS/10 skips52.186s.17 nuevas incluidas, más ampliación del caso nativo
existente. Fuente congelada camera-cadence-final-20261108.tar; logs en workspace
camera-cadence-{windows,linux}-final-20261108.log. Sin source cambios tras suites.

11 casos GStreamer1.20 real con videotestsrc/JPEG/encoder/parser/sink y runtime
continuo PASS1.930s, sin cámara/red/dispositivos. Se drenan15 lecturas reales,
14 llegan al port local de pruebas autorizado, última detenida no se entrega;
consulta fake espaciada y captura liberada. No es una medida de FPS/CPU Jetson.
Log camera-cadence-gst120-final-20261108.log.

Simulación de91 lecturas con33ms de reloj por muestra:90 ofertas y3 consultas
en3003ms, sin sleep de poll por cuadro; un salto UTC no cambia esa cadencia.
API lenta conserva una petición; grant vencido deja de publicar aunque siga la
vista local. Idle/retry de60s se interrumpen al parar/cerrar sin cambiar el evento
del llamador. Errores de reloj/cierre no se ocultan como desconexión remota.
Partial open y close fallidos mantienen ownership hasta cierre exitoso probado.

CI propia/publicación todavía pendientes; CI del decoder9f5d530 SUCCESS no se
atribuye a este cambio. Auth/transporte local, WHIP, composición/CLI y HIL siguen
pendientes, y no se cambiaron contratos, permisos, dependencias ni esquemas.
