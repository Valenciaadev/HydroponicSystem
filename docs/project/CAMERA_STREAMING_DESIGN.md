# HydroBox — Cámara y streaming seguro

Estado: **IMPLEMENTADO / VERIFICADO / PUBLICADO (SOFTWARE); MEDIA REAL GATED**
Actualizado: **2026-09-26**

Seguimiento 2026-10-10 / HD-022: DEC-080 acepta sesión humana API separada para
cámara Desktop, manteniendo Core login. Adapter/lifecycle local probado en
`DESKTOP_CAMERA_SESSION.md`; el seguimiento local conecta UI + receiver WHEP
nativo opcional, ver `DESKTOP_CAMERA_RECEIVER.md`. No
altera el checkpoint publicado de HD-018 ni acredita media física.

Este documento conserva la auditoría y registra la implementación software de
HD-018, WB-008 y MB-008. No acredita cámara, Jetson, relay, red institucional ni
deployment reales. No se abrió ningún dispositivo, puerto o stream.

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
| Desktop `views/summary_view.py` | **RECEPTOR IMPLEMENTADO LOCALMENTE.** No abre Picamera2/OpenCV/V4L2/GStreamer. | Sesión API humana explícita, peer recvonly, frames Qt en memoria, TTL/cleanup; LIVE solo con frame. | Ownership físico sigue en Edge. CI nueva/compatibilidad Jetson y media real pendientes; ver DESKTOP_CAMERA_RECEIVER.md. |
| Desktop packaging | **IMPLEMENTADO.** Se retiraron OpenCV, el toggle y dependencias de cámara del `.deb`, launchers y CI. | El paquete Desktop no configura ni posee cámara. | El runtime media pertenece a Edge, no al cliente Desktop. |
| Edge moderno `edge/` | **IMPLEMENTADO EN SOFTWARE / MEDIA REAL GATED.** Proceso/CLI separado, contrato v1, config, ports, lifecycle, latest-frame buffer, fakes y demand adapter HTTPS. | Default disabled, grants en memoria, TLS/hostname/CA, timeout, respuesta acotada y errores tipados. | Captura/encoder/publicador WHIP y servicio Jetson reales continúan pendientes. |
| Edge legacy `camera_stream.py` | **LEGACY / READ-ONLY.** Picamera2 → OpenCV JPEG → Flask MJPEG `/stream.mjpg`, bind `0.0.0.0:8000`. | Inicializa al importar; no se observan auth, TLS, autorización, límites, reconexión o cleanup explícito. Codec JPEG multipart, 640×480; versiones y servicio desplegado no confirmados. | No ejecutar ni copiar. Sirve solo como evidencia de hardware/UX histórica. |
| Web SCADA | **IMPLEMENTADO / PUBLICADO.** La IP fija se sustituyó por create/close de sesión y receiver WHEP. | Estados/error explícitos; bearer efímero solo en memoria y cleanup al cerrar. | Requiere relay/API desplegados para media real. |
| Web API/OpenAPI | **IMPLEMENTADO / PUBLICADO.** Sesiones, demand plane Edge, scopes, TTL/límites, revocación, persistencia y OpenAPI v1. | Solo hash del token en servidor; logout/suspensión cierran sesiones; default disabled. | Configuración productiva falla cerrado si relay/key/límites son inseguros. |
| Mobile | **IMPLEMENTADO / PUBLICADO.** Operaciones v1, pantalla Cámara y receiver WHEP en WebView. | Cleartext/SSL fail-closed; storage/cache desactivados; cierre al salir/expirar. | Unit/lint/assemble confirmados por CI `36290989457`; media real requiere relay. |

No pudo confirmarse qué cámara física, codec acelerado, resolución, FPS, JetPack,
topología NAT/firewall, ancho de banda o servicio legacy están desplegados.

## 3. Discrepancias auditadas y resolución

1. Ownership Desktop vs `DEC-036`: **RESUELTO Y PUBLICADO** retirando captura y
   dependencias físicas de Desktop.
2. URL MJPEG fija Web: **RESUELTO Y PUBLICADO** mediante sesión API/WHEP.
3. Transporte/relay sin decidir: **RESUELTO** por `DEC-074` Accepted.
4. Implementación física ausente: **PENDIENTE / GATED**; no se presenta la
   simulación como captura o publicación real.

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

La frontera siguiente es **ACCEPTED / IMPLEMENTADA / PUBLICADA** y permite que el
transporte media evolucione sin exponer IPs o hardware:

1. Cliente autenticado solicita `POST /api/v1/sites/{site_key}/camera-sessions`.
2. API verifica usuario, `camera:read`, sitio, disponibilidad y límites.
3. API crea una sesión efímera y devuelve `session_uuid`, `transport`, datos de
   negociación, `expires_at` y estado; nunca una credencial fija del dispositivo.
4. El cliente negocia media cifrada y mantiene la credencial solo en memoria.
5. El contrato implementado ofrece create/close, **no renew**. Una nueva sesión
   requiere nueva creación autorizada; refresh humano no extiende TTL de media.
   Background/logout/timeout ejecutan cierre idempotente. La extensión in-place
   de una sesión era objetivo de diseño, no una ruta implementada.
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

## 6. Transporte aceptado

### WebRTC con relay/SFU/TURN en infraestructura universidad — ACCEPTED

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

La selección fue aceptada explícitamente. El deployment real del componente
media, sus certificados, capacidad y networking conserva el HARD GATE G/D/E.

## 7. Autorización y límites aceptados

- Scope nuevo `camera:read`; negación por defecto y site scope obligatorio.
- Admin y Operator pueden ver; Viewer queda denegado inicialmente.
- TTL, FPS/resolución y concurrencia se configuran y se validan con capacidad
  real; no se fijan números “definitivos” desde simulación.
- Una sesión se revoca en logout, suspensión de usuario, pérdida de site access
  o cierre explícito. El proceso no escribe imágenes a disco.

## 8. Trabajo restante después del checkpoint software

1. Componer capture/encoder/publicador WHIP sobre la Jetson solo después de
   confirmar cámara, JetPack, codec acelerado y recursos.
2. Provisionar relay/SFU/TURN, PKI, DNS, reverse proxy, credenciales y límites
   en infraestructura autorizada.
3. Ejecutar pruebas E2E/HIL de pérdida de cámara/red, concurrencia, restart,
   revocación y ausencia de fugas.
4. Publicar/validar el receptor WHEP Desktop local, extra de runtime/matriz y
   compatibilidad del equipo real; nunca restaurar captura local dentro de GUI.

## 9. Criterio de salida de HD-018

- ningún cliente contiene IP/URL/credencial fija de cámara;
- cámara y Edge core tienen ownership/lifecycle separados;
- auth, autorización, expiración, límites, backpressure y cleanup tienen tests;
- Desktop, Web y Mobile representan estados reales sin falsos “LIVE”;
- no existe bind público por defecto, cleartext, grabación implícita ni secreto
  persistido/logueado;
- pruebas simuladas pasan y la falta de validación física se declara sin
  convertirla en éxito productivo.

El checkpoint publicado satisface estos criterios a nivel de software salvo la
reproducción WHEP propia de Desktop en aquel corte. El seguimiento HD-022 ya
tiene receptor local software, no media real. CI Web
`36290575986`, Mobile `36290989457`, Linux `36290572707` y ecosistema
`36290572717` están verdes; Desktop #23, Web #9 y Mobile #9 están cerradas. El
cierre productivo requiere deployment/HIL posteriores.
