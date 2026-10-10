# Inventario inicial de deuda antes del piloto

2026-10-10 — HD-022 / Desktop #27, Fase 31. Auditoría del código real de
Desktop `0dc2fd1`, Web `be7e19b` y Mobile `698dda9`; no deployment ni hardware.
No es una declaración de release listo. Los hallazgos históricos de Fase 7
se contrastaron: README ya describe Core v7, exports y logging existen y
Desktop ya no posee serial/cámara. No se reabren como defectos esos cambios.

P1 bloquea la capacidad afectada del piloto; P2 es deuda de robustez/UX/docs;
P3 es mantenimiento. «Pendiente» no equivale a bug reproducido ni a compromiso.

| ID | Prioridad / frontera | Evidencia actual | Salida verificable / estado |
|---|---|---|---|
| CAM-01 | P1, Desktop/auth | `controllers/auth_controller.py:login_user` consulta Core y devuelve ID/nombre/rol; no bearer API. `main.py:set_authenticated_user` mantiene esa identidad local. Cámara API exige Sanctum, `camera:read`, sitio y estado activo. | Decidir cómo obtener una sesión humana API sin inventar equivalencia Core↔API ni tokens. **DECISIÓN PENDIENTE**. |
| CAM-02 | P1, Desktop/media | Summary solo QLabel/fullscreen; `tests/test_desktop_camera_boundary.py` confirma ausencia de captura. `requirements/desktop.txt` no declara renderer WebRTC; QtWebEngine no está instalado en este venv. | Cliente create/close, receptor WHEP, errores/expiración/logout y transporte HTTPS fail-closed, con matriz Windows/Linux/ARM. No copiar captura dentro de UI. **PENDIENTE**, depende de CAM-01 y diseño/runtime. |
| CAM-03 | P1, Web/media; P2 Mobile/defensa | Web SCADA interpreta `Location` WHEP como URL arbitraria y la usa para DELETE con bearer; `SecurityHeaders` no restringe connect-src. Mobile hace resolución similar, pero su CSP limita connect-src al relay. | Probar Location adversarial y confinar cleanup a HTTPS/origen autorizado, sin credenciales o redirects arbitrarios. Es riesgo de frontera por análisis estático, **NO explotación real demostrada**. No eliminar la defensa CSP Mobile. **PENDIENTE**. |
| CTRL-01 | P1, Desktop/producción | `main.py:_create_default_edge_gateway` devuelve Disabled en producción; el bridge in-process está marcado simulado. | Transporte real autenticado y journal/receipts correlacionados. No habilitar fake ni convertir publish en ACK. **PENDIENTE**, requiere diseño/frontera con Edge/API. |
| ERR-01 | P1, Desktop/identidad | Carga/edición/desactivación de usuarios exponían `str(error)` y el lector imprimía diagnóstico completo. Regresiones nuevas reprodujeron la exposición con error sintético. | Mensajes públicos allowlist/generales, duplicado legible, log solo operación/tipo/outcome. **CORREGIDO LOCALMENTE**, 4 regresiones; no cambia permisos ni CRUD. |
| ERR-02 | P2, Desktop/presentación | Otros prints crudos permanecen en rangos de cultivos y refrescos/gráficas de Historial. | Migrar por frontera y probar errores sin SQL/PII ni traceback en UI/log. No afirmar redacción universal por ERR-01. **PENDIENTE**. |
| PERF-01 | P2, Desktop/UX | Carga inicial de usuarios/cultivos, cambio de cultivo, refresco Historial y PDF aún realizan trabajo síncrono. QTimer difiere, pero no mueve SQL a otro hilo. | Snapshots y entrega Qt queued; exportación con ownership seguro de figuras, límites y limpieza. Inyectar demora y demostrar que el event loop responde. No atribuir ms reales de DB/Jetson a mocks. **PENDIENTE**. |
| DOC-01 | P2, operación | `DESKTOP_LINUX_PACKAGING.md` aún decía implementación en curso y OpenCV para Desktop, contradiciendo manifests y CI. | Corregir guía con baseline publicado, Python/Qt y sin captura Desktop. **CORREGIDO EN ESTE CORTE DOCUMENTAL**; manuales completos de fases 32–34 siguen pendientes. |
| CI-01 | P3, CI | Upload-artifact fijado a Node 20 genera aviso de deprecación en runs Linux, que siguen verdes. | Actualización pinned y verificación de artifacts en slice independiente; no upgrade incidental de todas las dependencias. **PENDIENTE**. |
| OPS-01 | gate, infraestructura/hardware | No hay evidencia de relay/SFU/TURN, captura/encoder/publicador Jetson, PKI ni HIL/deployment reales. | Inventario/runbooks y autorización para cada sesión real. **PENDIENTE / GATED**; offscreen y arm64 no acreditan JetPack o vídeo real. |

## Primer corte implementado

ERR-01 (`a01b578`, local): se preservan únicamente mensajes ValueError fijos conocidos y conflicto
1062 de correo; el resto recibe un mensaje español genérico y recuperable. No
se pasa la excepción completa ni datos personales al logger, y se mantiene la
ventana tras un fallo sin emitir señales de éxito. CI Linux incluye las nuevas
regresiones. La suite oficial sobre MariaDB temporal pasa **207/207**, fresh
Core v7 y cleanup confirmado. No se cambió SQL ni DB persistente.

DOC-01 solo corrige instrucciones falsas; no instala paquetes ni cambia el
perfil Jetson. El aviso CI-01 no acredita vulnerabilidad ni fallo de artifact.

## Propuesta para resolver CAM-01

**Recomendación acotada, NO aceptada aún:** mantener el login Core actual y
añadir una sesión API humana explícita para cámara, únicamente en memoria y
con expiración/refresh/logout del contrato ya publicado. La identidad API y su
sitio deben ser visibles y separados; un ID o email Core no se trata como
principal API. No recordar contraseña ni escribir tokens en QSettings/.env.
Cerrar cámara/logout Desktop elimina secretos y solicita revocación/cierre;
API inaccesible deja cámara no disponible sin romper la operación local.

Alternativa: migrar el login Desktop a la API central. Cambia operación
offline, perfil, identidad y permisos de todas las vistas; exige diseño de
mapping/migración y no se implementa incidentalmente como parte de cámara.
Es un HARD GATE de decisión de producto/arquitectura, no un problema de DNS.

Tras decidir autenticación, diseñar el renderer y su compatibilidad antes de
agregar una dependencia pesada. El trabajo software puede probarse con API y
media fakes acotados; captura/relay reales siguen en OPS-01.

## Orden siguiente

1. Registrar la decisión CAM-01 y el diseño de runtime/CAM-02.
2. Corregir guardas CAM-03 con tests adversariales en el track propietario,
   preservando contratos/scopes y sincronizando evidencia Web/Mobile.
3. Tratar CTRL-01, PERF-01 y ERR-02 en slices con criterio y tests propios.
4. Completar manuales/checklist/trazabilidad de HD-022, WB-009 y MB-009.
5. Ejecutar hardware/deployment únicamente al llegar a sus gates; #27 no se
   cierra ni el piloto se declara listo por el inventario o un receptor vacío.
