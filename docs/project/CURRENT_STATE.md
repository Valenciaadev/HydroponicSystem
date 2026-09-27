# HydroBox — Estado actual

Actualizado: **2026-09-27**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad.

## Repositorios y protección

| Repo / rama | Baseline funcional publicado | Estado |
|---|---|---|
| Desktop `feature/db-v2` | `55e6a10` | HD-018 publicado; Core v7 de HD-019 implementado localmente |
| Web `feature-valencia` | `1f38eee` | limpio; WB-008 publicado |
| Mobile `feature-valencia` | `698dda9` | limpio; MB-008 publicado |

HD-018 está publicado: Desktop/Edge `3f57e60`–`55e6a10`, Web
`3af4c52`–`1f38eee` y Mobile `a301406`–`698dda9`.
`../Firmware/` y `../Legacy-Reference/` siguen **READ-ONLY**. No hubo deployment,
secretos, hardware real ni migración sobre DB persistente.

## Fase y subfase exactas

- Última fase publicada: **Fase 28 / HD-018 — Cámara/streaming endurecido**.
- Fase actual: **Fase 29 / HD-019 — Smart Rules deterministas**.
- Estado: **AUDIT/DESIGN COMPLETOS; CORE V7 IMPLEMENTADO; EDGE EN CURSO**.
- Issues cerradas: Desktop #23, Web #9 (`WB-008`) y Mobile #9 (`MB-008`).
- Issues actuales: Desktop #24 (`HD-019`) y Epic #37 (`HD-E05`).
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

## Verificación confirmada

- Edge: verificador canónico **167 tests: 163 pass + 4 skips explícitos** y compileall
  con Python 3.10.11.
- Desktop: verificador oficial aislado **161/161 Python**, **42/42 SQL**, fresh
  install Core v7 y upgrades v2→v3→v4→v5→v6→v7; cleanup de contenedores OK.
- Web: suite completa previa al manifest **201 tests / 2,340 assertions**,
  build Vite y contrato manifest focal **3 tests / 230 assertions**.
- Mobile: manifests Web/Mobile byte-identical
  (`CC8BA8E67EF50B4E5B6CF0733151AC60622E56CAD40AEB61688717E8C69F0CB5`).
  El host no tiene JDK (`JAVA_HOME`/`java` ausentes); CI `36290989457`
  confirmó unit/lint/assemble sobre `698dda9`.
- CI adicional: Web `36290575986`, paquete Linux Desktop `36290572707` e
  integración transversal `36290572717`, todas verdes.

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

## Siguiente acción EXACTA

1. Auditar código, schema Core v6, Automation/alertas/commands y tests contra
   Desktop #24. **COMPLETADO** en `SMART_RULES_DESIGN.md`.
2. Core schema version 7, migration v6→v7, integridad SQL y Repository/Service
   de definiciones Smart Rules. **COMPLETADO Y VERIFICADO**.
3. Implementar copia durable y `SmartRuleRunner` headless en Edge SQLite v5;
   después añadir feed Web read-only y UX Desktop, sin cambiar MQTT/Sync v1.
