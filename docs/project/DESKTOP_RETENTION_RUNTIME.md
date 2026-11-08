# Retención de telemetría en el ciclo existente

2026-11-08. Implementación local preparada; ver evidencia al final y CURRENT_STATE
para el resultado real de publicación/CI. No está desplegada en la Jetson.

## Inventario recibido

El operador consultó la Jetson y obtuvo NTP=yes, NTPSynchronized=yes y
TimeUSec=Sun 2026-11-08 14:29:42 CST. Es una observación del momento, no un permiso
permanente para borrar ni evidencia de reloj fiable después de cualquier reinicio.
No se cambia el reloj, NTP ni la configuración de la Jetson.

Arduino identificado solo como Nano; variante/chip/sketch por confirmar. No existe
/dev/serial/by-id/ en la consulta recibida. No se infiere que esté conectado ni se
elige ttyUSB/ttyACM, baud, DTR/RTS o firmware. El operador aclaró después que NO
tiene el Nano en su poder: identificación/pruebas físicas pospuestas hasta tenerlo.
No se requieren más comandos sobre una placa ausente.

## Diseño acotado

- Adaptador de lectura systemd: /usr/bin/timedatectl show con NTP y
  NTPSynchronized, sin shell/sudo/red/hardware. Subproceso con timeout y drenado
  al cancelar; import/construcción sin I/O. Plataformas sin systemd retienen datos.
- Exigir ambas propiedades yes; salida incompleta/duplicada/errónea/no disponible
  retiene. UTC del Clock del proceso, sin interpretar texto CST/TimeUSec.
- Contrastar avance UTC con monotónico durante la consulta y entre comprobaciones.
  Saltos/inversión/época distinta invalidan esa comprobación. No convertir un
  recibo del servidor ni el reloj serial en fuente horaria.
- Antes de la transacción, comprobar de nuevo UTC/monotónico y antigüedad de la
  observación; una espera en el escritor no reutiliza indefinidamente un permiso.
- Una página pequeña por ciclo espaciado, cursor solo en memoria; fallo de DB
  conserva semántica crítica y rollback existentes. Al reiniciar se vuelve a
  recorrer, sin vaciar la DB ni purgar pendientes ni prueba causal/latest.
  Máximo4 lotes vivos por10 segundos, sin acumular ticks atrasados. Se inspeccionan
  también lotes aún jóvenes o pendientes; el cursor no garantiza borrado justo al
  cumplir30d. Protegidos y lotes que se confirmen después se revisan en otra vuelta.
- Integración en SyncWorker existente, tras el intento de Sync (también si el
  fallo remoto es transitorio). No tarea/servicio adicional. Una API deshabilitada
  o con fallo permanente puede posponer limpieza: nunca se purga para forzar cupo.
- Consulta horaria fuera del lock físico; retiro sin await bajo el escritor
  existente. No COMMAND/QUERY/ACK por limpieza ni VACUUM en el ciclo.
  Si está ocupado/no listo o hay envíos pendientes, se omite el turno de limpieza,
  sin encolarlo delante del control. Observación horaria vence tras1 segundo;
  tolerancia de2 segundos conservada también en el cutoff para retener más.
- No modifica Core12/SQLite16, contratos HTTP/MQTT, locks ni firmware.

## Verificación requerida

Estados NTP, errores/timeout/cancelación repetida y salida inválida; reloj con
saltos/retroceso/época, espera de writer y cierre; cursor y fallo/rollback; Sync
transitorio y continuidad física durante consulta lenta; integridad/reinicio y
ausencia de actuaciones. Fixtures temporales Windows/Linux; no DB/hardware real.
Cadencia y coste local se medirán; latencia física Jetson y HIL quedan pendientes.

## Fuente de la comprobación

NTP informa servicio habilitado; NTPSynchronized informa sincronización del kernel.
Esto depende del sistema/administrador NTP, no demuestra precisión metrológica ni
reemplaza validación de RTC/arranque offline. Systemd no emite aviso por todos los
cambios de hora; se contrasta UTC y monotónico antes de cada retiro.

https://manpages.debian.org/bookworm/systemd/org.freedesktop.timedate1.5.en.html

La ausencia de certeza pausa SOLO la limpieza. Retención30d es un umbral mínimo:
pins, marcadores y retrasos del recorrido pueden conservar datos más antiguos.
No afirmar retención total ni #27 cerrada por este bloque.

## Evidencia local inicial

11 pruebas de reloj PASS0.980s y15 integración/mantenimiento PASS1.596s.
43 focales iniciales (runtime/calendarios incluidos) PASS4.564s antes de añadir la
prueba de composición final; suites completas Windows/Linux aún pendientes.
Subproceso real temporal con timeout no bloquea el event loop; cancelación
repetida drena operación y no conserva lease. Prueba con API/serial simulados,
SQLite real temporal y consulta lenta: handshake progresa, mismas8 tareas raíz,
retiro confirmado sin COMMAND/QUERY y cierre drena. No mide hardware Jetson.

Errores iniciales de fixtures corregidos: faltaba session_id_factory y se intentó
reutilizar reloj ya avanzado en subtests; se separaron casos. No se alteraron
las protecciones del producto para hacerlos pasar.

## Verificación completa antes de publicar

976 pruebas enumeradas por plataforma, misma fuente congelada en
.artifacts/retention-runtime-final-20261108.tar:
- Windows901 ejecutadas PASS/75 skips,131.673s.
- Linux966 ejecutadas PASS/10 skips,57.291s.
- Packaging Desktop37 PASS0.037s.

Los26 casos nuevos están incluidos en ambas suites, con prueba de subproceso
real temporal, consulta lenta/cancelación y composición simulada. Sin cambios de
fuente después de suites. Logs retention-runtime-{windows,linux}-final-20261108.log.

Medición sintética Windows del primitivo con límite4:240 lotes+10000 marcadores,
61 páginas; máximo15.800ms/media6.717ms por página.1434 muestras y1673 envíos/
hechos retirados; seis latest iguales,10240 marcadores preservados e integridad
OK. El benchmark invoca el primitivo, no el scheduler/NTP; la composición se
verifica en las pruebas de runtime. No demuestra latencia del hardware/Jetson ni
tamaño fijo de SQLite. Artefacto retention-runtime-page-benchmark-windows-20261108.json.

CI propia pendiente de la publicación funcional; no reutilizar el resultado de
0275e15 ni declarar verde la CI base4c1f76b que falló por descargas externas504.
