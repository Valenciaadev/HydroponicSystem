# Cámara local: renovación sin pérdida falsa de demanda

2026-11-11. Corrección software preparada para ambos modos de sesión.

## Incidencia y diagnóstico

El propietario observa apagado/encendido del LED y corte de vídeo cada minuto o
menos. La medición del proceso instalado registró cierres de los descriptores de
vídeo sin restart del servicio y sin resets/desconexiones USB en el intervalo
filtrado del kernel. Los tiempos de conexiones TLS también mostraron respuestas
ocasionales próximas al límite de RPC: eso se conserva como causa posible de
otros cortes legítimos, no se eliminan las verificaciones por comodidad.

El análisis encontró una carrera independiente de latencia: `authority.renew`
reemplaza su objeto lease autorizado, pero el servidor MEDIA publicaba ese objeto
en `viewer.lease` después de retornar de `asyncio.wait_for`. Entre ambas acciones
puede ejecutarse la tarea de captura. Esta observa la referencia antigua como
inválida, cuenta cero espectadores y cierra el dispositivo aunque la renovación
acaba de tener éxito. Afecta tanto permiso API normal como recuperación local.

## Corrección

`UnixLocalMediaServer._renew_viewer` realiza renovación y asignación al visor en
la misma tarea hija, antes de completar el wrapper de timeout/lock. No hay un
`await` entre la publicación del reemplazo en la autoridad y el visor. Captura
ve la referencia antigua mientras sigue siendo válida o el reemplazo ya unido,
sin el falso estado intermedio.

No se extiende el deadline anterior, no se aceptan leases antiguos y no se
modifican RPC timeouts, intervalos de renovación, scopes, UID/canal/nonce ni el
máximo de un segundo de autorización. Un fallo, expiración o revocación real
sigue cerrando únicamente ese stream. Otros espectadores y Core son independientes.
No se añaden capturas, puertos, tablas, workers ni credenciales.

## Pruebas y límites

- Dos regresiones con Unix real y frames sintéticos ejecutan un paso de captura
  justo al terminar el wrapper de autorización, antes de reanudar su llamador.
  Seis renovaciones conservan un espectador, una apertura y cero cierres.
- Ambas fallan contra el handoff original: demanda observada0 frente a1. También
  se comprobó restaurando únicamente el comportamiento antiguo en memoria.
- 91 pruebas Linux de MEDIA, autoridad API/local, cadencia y fanout PASS22.201s.
  Incluyen expiración, revocación, EOF, canales separados y publicación remota
  simulada independiente. El reloj sintético usa fracciones binarias exactas para
  no introducir redondeo artificial en el framing de milisegundos.
- Composición nativa con GStreamer/PyAV/Qt y CI propias: registrar resultado final
  en CURRENT_STATE antes del despliegue. No atribuir verde de otro SHA.

Instalación y prueba física aún pendientes. Este fix no resuelve por sí solo el
DeviceAllow ausente al boot ni acredita estabilidad bajo cualquier latencia API.
Al probar, observar ambos modos durante varios minutos, LED y continuidad, sin
trazador. Si persiste el corte, correlacionar demanda/timeout y captura antes de
cambiar límites de seguridad. El plan persistente de dispositivo es una unidad
separada en DESKTOP_LOCAL_CAMERA_SERVICE_PLAN.md.
