# HydroBox — Estado actual

Actualizado: **2026-09-27**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad.

## Repositorios y protección

| Repo / rama | Baseline funcional publicado | Estado |
|---|---|---|
| Desktop `feature/db-v2` | `24d5607` | HD-021 baseline y corrección Linux publicados; CI verde; validación gráfica real pendiente |
| Web `feature-valencia` | `be7e19b` | feed HD-019 publicado y CI verde; limpio |
| Mobile `feature-valencia` | `698dda9` | limpio; MB-008 publicado |

HD-018 está publicado: Desktop/Edge `3f57e60`–`55e6a10`, Web
`3af4c52`–`1f38eee` y Mobile `a301406`–`698dda9`.
`../Firmware/` y `../Legacy-Reference/` siguen **READ-ONLY**. No hubo deployment,
secretos, hardware real ni migración sobre DB persistente.

## Fase y subfase exactas

- Última fase publicada: **Fase 29 / HD-019 — Smart Rules deterministas**.
- Fase actual: **Fase 30 / HD-021 — Responsive / HiDPI multiplataforma**.
- Estado: **AUDIT/DESIGN/IMPLEMENT/TEST locales completos; VALIDACIÓN
  MULTIPLATAFORMA EN PROCESO. No afirmar compatibilidad final sin evidencia
  gráfica real**.
- Issues recién cerradas: Desktop #24 (`HD-019`) y Epic #37 (`HD-E05`).
- Issue actual: Desktop #26 (`HD-021`).
- `DEC-074` está **Accepted**: WebRTC cifrado, WHIP/WHEP mediante
  relay/SFU/TURN universitario, Edge saliente, sesiones efímeras, sin grabación;
  Admin/Operator permitidos y Viewer denegado inicialmente.

## Última implementación confirmada

- **Edge:** proceso de cámara separado, contrato v1, lifecycle cancelable,
  buffer latest-frame acotado, fakes, config fail-closed y adapter HTTPS para
  obtener grants WHIP efímeros sin persistir credenciales. Captura/encoder,
  publicador WHIP y servicio Jetson reales siguen **HARDWARE/DEPLOYMENT GATED**.
- **Web:** broker de sesiones persistidas, tokens solo hasheados, límites/TTL,
  revocación, scopes `camera:read`/`camera:publish`, demand plane para Edge,
  OpenAPI y SCADA WHEP sin URL fija ni stream público.
- **Mobile:** operaciones v1 create/close, pantalla Cámara y receptor WHEP en
  WebView con storage/cache/cleartext desactivados, SSL fail-closed y cleanup al
  salir o expirar.
- **Desktop:** ya no abre Picamera2, OpenCV, V4L2 ni GStreamer. La vista muestra
  estado remoto explícito; OpenCV y el toggle de cámara se retiraron de runtime,
  launchers y paquetes. Desktop aún no contiene un receptor WHEP propio.
- **Smart Rules/Core:** schema v7 con `smart_rules`, migration v6→v7,
  Repository/Service con optimistic concurrency y prohibición de dosing.
- **Smart Rules/Edge:** SQLite v5 conserva snapshot, runtime, reported state,
  intents y hold externo; `SmartRuleRunner` headless aplica hysteresis,
  debounce, freshness, cooldown y prioridad mediante `CommandCoordinator`, sin
  serial directo ni cambios incompatibles en MQTT/Sync v1.
- **Smart Rules/Web:** feed Edge read-only con scope/site/device, cursor firmado,
  revisión SHA-256, ETag/304 y snapshot inmutable durante paginación.
- **Smart Rules/Desktop:** vista administrativa separada, CRUD con optimistic
  concurrency, formulario básico compacto, ajustes avanzados plegados, estados
  vacíos/error y exclusión explícita de bombas dosificadoras.
- **Responsive/HiDPI local:** `880d745` configura píxeles lógicos antes de
  `QApplication`, centra login, adapta sin scroll los formularios largos,
  reorganiza Inicio y añade scroll de seguridad a navegación/contenido. La
  matriz y sus límites viven en `RESPONSIVE_HIDPI_VALIDATION.md`.
- **Responsive/HiDPI CI:** `9f3620d` mantiene el fake de usuarios durante toda
  la prueba de recarga y valida separación positiva sin depender del redondeo
  geométrico interno de cada plataforma Qt.

## Verificación confirmada

- Edge: verificador canónico **183 tests: 179 pass + 4 skips explícitos** y compileall
  con Python 3.10.11.
- Desktop: verificador oficial aislado **170/170 Python**, **42/42 SQL**, fresh
  install Core v7 y upgrades v2→v3→v4→v5→v6→v7; cleanup de contenedores OK.
- UI focalizada: **16/16 en Windows** y **16/16 en Linux amd64 efímero**;
  renderer Linux generó 8 PNG y el manifiesto de los 4 perfiles. El contenedor
  temporal se eliminó después de la prueba.
- CI oficial `36376725105`: paquete/runtime **amd64 y arm64 PASS**; los 16 tests
  UI pasan dentro del paquete amd64 y el artifact
  `hydrobox-responsive-matrix-linux-amd64` contiene 8 PNG legibles más su
  manifiesto. Revisión offscreen sin cortes ni superposiciones.
- Web: suite completa **205 tests / 2,396 assertions** y build Vite.
- Mobile: manifests Web/Mobile byte-identical
  (`CC8BA8E67EF50B4E5B6CF0733151AC60622E56CAD40AEB61688717E8C69F0CB5`).
  El host no tiene JDK (`JAVA_HOME`/`java` ausentes); CI `36290989457`
  confirmó unit/lint/assemble sobre `698dda9`.
- Publicación HD-019: Web CI `36348998650`, paquete Linux Desktop
  `36348998846` (`amd64` y `arm64`) e integración transversal completa
  `36349505082`, todas verdes. Esta última valida contratos, Sync/HTTPS, MQTT
  mTLS/ACL, simulación Desktop–Edge–Firmware–Core, Web y Mobile sobre
  Desktop `9c3db2a`, Web `be7e19b` y Mobile `698dda9`.

El primer intento directo de la suite Desktop apuntó a la DB DEV desactualizada
y falló solo por tablas Core v6 ausentes. No es corrupción ni una regresión; la
verificación oficial aislada pasó y no modificó la DB persistente.

## Riesgos y pendientes

- Relay/SFU/TURN, PKI, DNS, reverse proxy, servidor universidad, Jetson, cámara,
  codec acelerado, capacidad, HIL y secretos reales continúan **GATED**.
- Sin relay real no puede acreditarse media end-to-end ni estados `live` de
  producción. Los tests actuales prueban contratos, auth, lifecycle y fakes.
- La DB DEV persistente puede seguir por debajo de Core v7; actualizarla es una
  operación operacional separada, no requisito para los tests aislados.
- Desktop no reproduce WHEP todavía; esto no reintroduce ownership físico ni
  bloquea los consumers Web/Mobile de HD-018, pero queda como backlog de UX.
- El harness MQTT explícito pasa en CI Ubuntu. Su ejecución manual en este host
  Windows/Herd llega al publisher PHP pero termina en `mqtt.broker_unavailable`;
  no invalida la CI canónica y queda como observación de portabilidad local, sin
  datos persistentes ni secretos implicados.
- HD-021 aún requiere revisión gráfica real en Windows/Linux/Jetson. El
  renderer Windows offscreen genera geometría y
  manifiesto, pero su plugin no rasteriza texto; no cuenta como evidencia
  tipográfica. Jetson permanece **HARDWARE GATED**.
- La ejecución Linux `36373229643` confirmó arm64, build amd64 y smoke de
  runtime, pero se canceló al quedar bloqueado el test de usuarios: el fake se
  liberaba antes de la segunda carga y CI abría un modal al intentar una DB
  inexistente. `9f3620d` corrige únicamente el test y está validado en Linux;
  la ejecución sucesora `36376725105` confirmó la corrección y quedó verde.

## Siguiente acción EXACTA

1. Ejecutar el checklist de `RESPONSIVE_HIDPI_VALIDATION.md` en Windows y Linux
   gráficos reales, registrando resolución, escala, backend y capturas.
2. Durante una sesión de hardware autorizada, inventariar pantalla/escala de la
   Jetson y ejecutar el mismo checklist; hasta entonces no cerrar Desktop #26.
3. Corregir cualquier defecto reproducible, repetir 170/170 + 42/42 y cerrar
   HD-021 solo cuando la matriz real satisfaga los criterios del issue.
