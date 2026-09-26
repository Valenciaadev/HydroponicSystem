# HydroBox — Estado actual

Actualizado: **2026-09-26**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad.

## Repositorios y protección

| Repo / rama | Baseline funcional publicado | Estado local esperado |
|---|---|---|
| Desktop `feature/db-v2` | `29d5421` + este checkpoint de cierre | limpio tras el commit |
| Web `feature-valencia` | `0a36aa3` | solo cambios Vite preexistentes del usuario |
| Mobile `feature-valencia` | `3f64c67` | limpio |

Cambios locales del usuario en Web que deben preservarse y nunca incluirse:

- borrado `public/build/assets/app-CBXlD_rK.css`;
- modificación `public/build/manifest.json`;
- nuevo `public/build/assets/app-BQgwC3io.css`.

`../Firmware/` y `../Legacy-Reference/` siguen **READ-ONLY**. No hubo deployment,
secretos, hardware real ni migración sobre DB persistente.

## Fase y subfase exactas

- Última fase cerrada: **Fase 27 / HD-017 — Seguridad integral**.
- Fase actual: **Fase 28 / HD-018 — Cámara/streaming endurecido**.
- Subfase: **28.0A AUDIT — PENDIENTE DE INICIO**.
- Issues coordinadas: Desktop #23, Web #9 (`WB-008`) y Mobile #9 (`MB-008`).
- No abrir cámara, puertos ni streams reales durante la auditoría.

## Cierre confirmado de HD-017

- Desktop/Edge `8c78b60`–`29d5421`: threat model, throttling y logging de auth,
  permisos owner-only/symlink checks para secretos y SQLite Edge, runbook,
  supply-chain checks y CI transversal reproducible.
- Web `56e40c0`–`0a36aa3`: auth/rate limits/headers, baseline productivo
  fail-closed, audits y rutas legacy/Chatify API default-off con rollback
  explícito según `DEC-073`.
- Mobile `3f64c67`: cleartext deshabilitado, política de backup/transporte,
  actions inmovilizadas y Dependabot.
- `SEC-001`/`SEC-002` están mitigados; retirar definitivamente código legacy
  sigue requiriendo evidencia operacional de cero consumidores.

## Verificación confirmada

- Web CI `36226234286`: **SUCCESS**; suite completa **195 tests / 2,255
  assertions**, Composer audit 0 y npm audit 0.
- Mobile CI `36226234133`: **SUCCESS**; unit, lint y assemble.
- Desktop Linux package CI `36226228937`: **SUCCESS** en amd64 y arm64.
- Ecosystem CI `36226692936`: **SUCCESS**, seis pasos acotados sobre Desktop
  `29d5421`, Web `0a36aa3` y Mobile `3f64c67`: mirrors canónicos, Sync HTTPS,
  MQTT mTLS, simulación Edge/Firmware/Core temporal, 154 tests Edge (150 + 4
  skips explícitos), 151 Desktop, 83 Web API (1,560 assertions) y baseline
  Android con build exitoso.
- Fixes de CI publicados: `bdb1144` evita construir `WindowsPath` en runner
  Linux; `29d5421` declara Web como `testing` durante Composer y dispara por
  cambios `edge/**`. Prueba focal: **4/4**.

## Riesgos y pendientes

- Servidor universidad, broker/PKI, Jetson, HIL, cámara, restore drill,
  revocación y secretos reales continúan **GATED**.
- La DB DEV persistente puede seguir por debajo de Core v6; no se altera para
  pruebas destructivas. El baseline v6 aislado sí pasó 39/39 y cleanup.
- GitHub emitió aviso no bloqueante porque varias actions fijadas por SHA aún
  usan runtime Node 20 forzado a Node 24; Dependabot debe vigilar sus releases.
- Security alerts de Dependabot puede requerir habilitación manual por owner.

## Siguiente acción EXACTA

1. Auditar sin ejecutar legado todas las rutas de cámara/stream existentes en
   Desktop/Edge, Web, Mobile y `../Legacy-Reference/`.
2. Inventariar ownership, bind/puertos, codecs, lifecycle, reconexión, cleanup,
   consumidores, auth/autorización, transporte, logs y retención reales.
3. Contrastar el inventario con Desktop #23, Web #9 y Mobile #9; documentar
   discrepancias y terminar el diseño HD-018 antes de implementar.
4. Mantener endpoint público, cámara real, Jetson y deployment fuera de alcance
   hasta autorización explícita.
