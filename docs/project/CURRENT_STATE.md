# HydroBox — Estado actual

Actualizado: **2026-09-27**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad.

## Repositorios y protección

| Repo / rama | Baseline funcional publicado | Estado |
|---|---|---|
| Desktop `feature/db-v2` | `64ee095` | HD-021 baseline y matriz Linux verde; publicación del checkpoint y validación gráfica real pendientes de este cierre |
| Web `feature-valencia` | `be7e19b` | feed HD-019 publicado y CI verde; limpio |
| Mobile `feature-valencia` | `698dda9` | limpio; MB-008 publicado |

HD-018 está publicado: Desktop/Edge `3f57e60`–`55e6a10`, Web
`3af4c52`–`1f38eee` y Mobile `a301406`–`698dda9`.
`../Firmware/` y `../Legacy-Reference/` siguen **READ-ONLY**. No hubo deployment,
secretos ni operación de hardware real. La DB DEV local fue actualizada de Core
v4 a Core v7 mediante las migraciones incrementales 005, 006 y 007, después de
crear un respaldo comprimido recuperable fuera del repositorio.

## Fase y subfase exactas

- Última fase publicada: **Fase 29 / HD-019 — Smart Rules deterministas**.
- Fase actual: **Fase 30 / HD-021 — Responsive / HiDPI multiplataforma**.
- Estado: **AUDIT/DESIGN/IMPLEMENT/TEST locales completos; VALIDACIÓN
  MULTIPLATAFORMA EN PROCESO. No afirmar compatibilidad final sin evidencia
  gráfica real. Desarrollo pausado por solicitud del usuario mientras reúne la
  matriz Windows/Linux/Jetson, un `.txt` de hallazgos y capturas**.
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
- DB DEV local: upgrade incremental **v4→v5→v6→v7** completado sobre
  `hydrobox-mariadb-dev`; se confirmaron versiones 1–7, 30 tablas, 1 vista,
  dominios Sync/Alerts/Smart Rules y conexión real de Desktop. Respaldo previo:
  `%TEMP%\hydrobox-core-pre-v5-20260927-224945.sql.gz` (30,150 bytes).
- Configuración DB Desktop: **10/10** pruebas focalizadas y `compileall` sin
  errores después del upgrade operacional.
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

El primer intento directo de la suite Desktop había apuntado a la DB DEV
desactualizada y falló solo por tablas Core v6 ausentes. No era corrupción ni
una regresión; la DB persistente ya está en Core v7 y Desktop confirmó conexión.

## Riesgos y pendientes

- Relay/SFU/TURN, PKI, DNS, reverse proxy, servidor universidad, Jetson, cámara,
  codec acelerado, capacidad, HIL y secretos reales continúan **GATED**.
- Sin relay real no puede acreditarse media end-to-end ni estados `live` de
  producción. Los tests actuales prueban contratos, auth, lifecycle y fakes.
- El respaldo pre-upgrade de la DB DEV queda retenido temporalmente hasta que el
  usuario confirme el arranque y la revisión visual; no contiene código ni está
  versionado.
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

1. **Esperar** el `.txt` y las capturas del usuario; no iniciar otra fase mientras
   se completa la revisión Windows/Linux/Jetson solicitada.
2. Al recibirlos, clasificar cada hallazgo contra el checklist de
   `RESPONSIVE_HIDPI_VALIDATION.md`, reproducirlo y corregirlo sin mezclar scopes.
3. Repetir 170/170 + 42/42, actualizar la matriz real y cerrar Desktop #26 solo
   cuando sus criterios se satisfagan. No conectar, flashear ni accionar hardware
   para pruebas puramente visuales.
