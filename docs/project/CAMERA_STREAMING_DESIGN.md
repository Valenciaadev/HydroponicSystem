# HydroBox — Cámara y streaming seguro

Estado: **28.0A AUDIT COMPLETA / 28.0B DISEÑO EN HARD GATE**
Actualizado: **2026-09-26**

Este documento consolida la auditoría estática de HD-018, WB-008 y MB-008. No
acredita cámara, Jetson, red, servidor ni deployment reales. Durante la auditoría
no se abrió ningún dispositivo, puerto o stream.

## 1. Alcance e invariantes ya aceptadas

- La cámara pertenece al sitio/Edge y corre en un proceso opcional separado de
  `hydrobox-edge-core` (`DEC-036`). Un fallo de media no debe comprometer serial,
  comandos, Automation, sync ni safety.
- Clients → cámara cruza una frontera autenticada y autorizada; queda prohibido
  un stream público directo (`EDGE_SYSTEM_ARCHITECTURE_DESIGN.md`).
- Web y Mobile consumen contratos del backend/API; no reciben una IP fija, un
  secreto permanente ni acceso directo a MariaDB/MQTT.
- Desarrollo y tests deben funcionar sin cámara. Hardware, certificados,
  networking y deployment reales permanecen gated.
- No se graba ni retiene vídeo por defecto. Introducir grabación requiere una
  decisión separada de privacidad, retención, almacenamiento y auditoría.

## 2. Inventario real

| Superficie | Estado real | Lifecycle / seguridad | Conclusión |
|---|---|---|---|
| Desktop `views/summary_view.py` | **IMPLEMENTADO / TRANSITIONAL.** Abre Picamera2 o OpenCV V4L2/GStreamer dentro del proceso GUI y refresca cada 30 ms. | `HYDROBOX_CAMERA_ENABLED` controla el arranque. No hay auth porque la captura es local. Existe un bug: `release_camera()` comprueba un atributo `picam` inexistente y puede retornar antes de liberar `camera_capture`. No hay reconexión/backpressure ni tests de lifecycle. | Contradice el aislamiento objetivo; debe migrar a un consumer de sesión, no conservar ownership físico. |
| Desktop packaging | **IMPLEMENTADO PARCIALMENTE.** `.deb` incluye `python3-opencv`; no declara Picamera2 ni un runtime de cámara aislado. | ARM64 compilado no equivale a JetPack/cámara validada. | El runtime media necesita manifiesto/lock y servicio propios después de elegir transporte. |
| Edge moderno `edge/` | **NO IMPLEMENTADO.** No contiene paquete, port, adapter, CLI ni servicio de cámara. | `hydrobox-edge-core` es independiente de cámara y usa `NullCamera` solo como frontera conceptual documentada. | Buena frontera de fallo, pero HD-018 debe crear el proceso aislado. |
| Edge legacy `camera_stream.py` | **LEGACY / READ-ONLY.** Picamera2 → OpenCV JPEG → Flask MJPEG `/stream.mjpg`, bind `0.0.0.0:8000`. | Inicializa al importar; no se observan auth, TLS, autorización, límites, reconexión o cleanup explícito. Codec JPEG multipart, 640×480; versiones y servicio desplegado no confirmados. | No ejecutar ni copiar. Sirve solo como evidencia de hardware/UX histórica. |
| Web SCADA | **IMPLEMENTADO / LEGACY INSEGURO.** `<img>` apunta directamente a una IP privada fija por HTTP y abre esa URL en otra pestaña. | La página exige sesión Web, pero el stream no recibe autorización API; mixed content fallará bajo HTTPS y el endpoint puede quedar accesible fuera de Laravel. `load/error` se usa como supuesto estado online. | Debe eliminarse el endpoint fijo y consumir una sesión autorizada. |
| Web API/OpenAPI | **NO IMPLEMENTADO.** No hay rutas, scopes, persistence ni contrato de cámara. | Los headers Web bloquean acceso a cámara/micrófono del navegador; eso no protege un `<img>` remoto. | Debe brokerizar autorización/sesión sin transportar secretos fijos al HTML. |
| Mobile | **NO IMPLEMENTADO.** No existe pantalla, ruta, player o dependencia de vídeo. | Solo declara `INTERNET`, bloquea cleartext y el manifest de operaciones excluye cámara deliberadamente. `CameraAlt` corresponde a foto de perfil. | Debe consumir el mismo contrato de sesión y respetar foreground/background/cleanup. |

No pudo confirmarse qué cámara física, codec acelerado, resolución, FPS, JetPack,
topología NAT/firewall, ancho de banda o servicio legacy están desplegados.

## 3. Discrepancias que no deben resolverse silenciosamente

1. `DEC-036` exige cámara Edge aislada, pero Desktop todavía posee el dispositivo.
2. La arquitectura prohíbe stream público directo, pero Web conserva una URL
   HTTP privada fija sin sesión de media.
3. El contexto histórico dice “decidir streaming hacia Web/Mobile”; el código no
   contiene una decisión posterior que seleccione transporte o relay.
4. El Desktop pretende habilitar cámara automáticamente en producción Jetson,
   mientras el target separa Desktop y `hydrobox-edge-camera`. Mantener ambos
   owners podría causar exclusión del dispositivo.

## 4. Amenazas y requisitos

| Riesgo | Control obligatorio |
|---|---|
| Acceso anónimo o cross-site | Auth central, `camera:read`, site scope y autorización en cada creación/renovación de sesión. |
| URL/token filtrado | Credencial efímera, audience/site/session acotados, TTL corto, revocación y nunca logs/referrer/persistencia cliente. |
| Mixed content / MITM | HTTPS/WSS y media cifrada; cleartext falla cerrado. |
| Replay | Nonce/session UUID, expiración y validación de audience; una sesión cerrada no revive. |
| DoS por clientes lentos | Límite de sesiones, bounded queue y política drop-oldest; captura nunca bloquea por un consumidor. |
| Fuga de dispositivo/proceso | Context manager/lifecycle idempotente, timeout, cancelación y cleanup comprobable incluso ante error/red perdida. |
| Cámara ausente o caída | Estados explícitos `disabled/unavailable/starting/ready/degraded/stopping`; no confundir último frame con señal viva. |
| Privacidad | Sin grabación/cache por defecto, indicadores de sesión activa y eventos de auditoría sin imágenes/tokens. |
| Fallo de media afecta control | Proceso, usuario, dependencias, recursos y restart budget separados de Edge core. |

## 5. Contrato funcional neutral al transporte

La frontera siguiente es **PROPOSED**; no es API aceptada hasta resolver el hard
gate. Permite que el transporte media evolucione sin exponer IPs o hardware:

1. Cliente autenticado solicita `POST /api/v1/sites/{site_key}/camera-sessions`.
2. API verifica usuario, `camera:read`, sitio, disponibilidad y límites.
3. API crea una sesión efímera y devuelve `session_uuid`, `transport`, datos de
   negociación, `expires_at` y estado; nunca una credencial fija del dispositivo.
4. El cliente negocia media cifrada y mantiene la credencial solo en memoria.
5. Renovación explícita extiende una sesión viva; background/logout/timeout
   ejecutan cierre idempotente.
6. Edge camera adquiere el dispositivo solo cuando corresponde, limita buffers,
   publica health y libera recursos al quedar sin sesiones o al apagarse.

Estados de sesión propuestos:

```text
requested → connecting → live → reconnecting → live
    │           │          │          │
    └───────────┴──────────┴──────────┴→ failed|expired|closed
```

Un HTTP 2xx al crear sesión no significa que exista vídeo; solo `live` con
evidencia del media plane lo confirma.

## 6. Hard gate de transporte

### Opción A — WebRTC con relay/SFU en infraestructura universidad — RECOMENDADA

- Edge inicia conectividad saliente; señalización/autorización pasan por API.
- Media usa DTLS-SRTP y TURN cuando NAT/firewall lo requiera.
- Baja latencia y adaptación razonable para Web/Mobile; evita publicar la Jetson.
- Requiere agregar y operar un componente media/TURN, validar H.264/aceleración
  Jetson y definir capacidad. No se debe implementar como una conexión P2P
  directa que revele direcciones o dependa de reachability del sitio.

### Opción B — HLS cifrado y autorizado en servidor

- Compatible con clientes y CDN/reverse proxy, tolera redes inestables.
- Introduce latencia notable, segmentos temporales y mayor política de
  almacenamiento/cleanup; es peor para supervisión casi en tiempo real.

### Opción C — MJPEG detrás de proxy/túnel HTTPS autenticado

- Es la migración más corta desde el legacy.
- Consume mucho ancho de banda, escala mal, no se adapta bien a Mobile y obliga
  a mantener conexiones largas mediante un proxy/túnel. No debe ejecutarse desde
  Laravel como URL directa ni considerarse solución final por defecto.

La selección cambia infraestructura, dependencias, operación y experiencia de
producto. Conforme a los HARD GATES A/F no se elige silenciosamente.

## 7. Autorización y límites propuestos

- Scope nuevo `camera:read`; negación por defecto y site scope obligatorio.
- Recomendación inicial: Admin y Operator pueden ver; Viewer queda denegado
  hasta confirmar la política de privacidad del sitio.
- TTL, FPS/resolución y concurrencia se configuran y se validan con capacidad
  real; no se fijan números “definitivos” desde simulación.
- Una sesión se revoca en logout, suspensión de usuario, pérdida de site access
  o cierre explícito. El proceso no escribe imágenes a disco.

## 8. Plan de implementación después del gate

1. Aceptar transporte, roles y ubicación del relay; registrar ADR.
2. Definir OpenAPI de sesión/health y manifest Mobile, compatible y versionado.
3. Implementar `hydrobox-edge-camera` con ports de capture/encoder/session,
   adapter fake y lifecycle determinista; luego el adapter elegido.
4. Sustituir captura directa Desktop por consumer; corregir cleanup y estados.
5. Sustituir URL Web fija por sesión API y estados loading/offline/error/retry.
6. Añadir Mobile screen/player con cleanup en background/rotation/logout y
   cache de media deshabilitada.
7. Probar acceso no autorizado, token vencido/replay, pérdida de cámara/red,
   cliente lento, múltiples clientes, restart y ausencia de resource leaks.
8. Ejecutar integración simulada cross-repo. Jetson/cámara/relay reales siguen
   bajo gates de hardware y deployment.

## 9. Criterio de salida de HD-018

- ningún cliente contiene IP/URL/credencial fija de cámara;
- cámara y Edge core tienen ownership/lifecycle separados;
- auth, autorización, expiración, límites, backpressure y cleanup tienen tests;
- Desktop, Web y Mobile representan estados reales sin falsos “LIVE”;
- no existe bind público por defecto, cleartext, grabación implícita ni secreto
  persistido/logueado;
- pruebas simuladas pasan y la falta de validación física se declara sin
  convertirla en éxito productivo.
