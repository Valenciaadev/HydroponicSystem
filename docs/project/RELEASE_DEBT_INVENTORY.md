# Inventario inicial de deuda antes del piloto

2026-10-10 — HD-022 / Desktop #27, Fase 31. Auditoría del código real de
Desktop `0dc2fd1`, Web `be7e19b` y Mobile `698dda9`; no deployment ni hardware.
No es una declaración de release listo. Los hallazgos históricos de Fase 7
se contrastaron: README ya describe Core v7, exports y logging existen y
Desktop ya no posee serial/cámara. No se reabren como defectos esos cambios.

P1 bloquea la capacidad afectada del piloto; P2 es deuda de robustez/UX/docs;
P3 es mantenimiento. «Pendiente» no equivale a bug reproducido ni a compromiso.

## Reconciliación del inventario — 2026-10-17

Se detectó una discrepancia: PERF-01 aún decía «factory no activada/Main Qt» y
el orden inferior pedía publicar PDF ya publicado. Git/Main/CURRENT_STATE
tienen prioridad. Wiring `4ed09a8` + `28b56be` ya publicados; no rehacer owner,
controller, telemetría, READ global, PDF ni los CRUD asíncronos completados.
La auditoría original de ese corte está en DESKTOP_ALERT_RUNTIME_AUDIT.md;
CURRENT_STATE conserva el siguiente bloque vigente, no esas instrucciones históricas.

- Control activo: UN owner afín, producción Disabled/DEV Simulated, READ global
  y espera visible; la CI propia se registra en CURRENT_STATE. No acredita HIL.
- Avisos: tick publicado9a23814/efe8bfa con CI39112802554 verde ambos intento1;
  ACK humano e22e0f9/77e785b publicado, propia CI39144022656 verde ambos intento1.
  **PERF-01 GLOBAL PENDIENTE**; no son READ
  cancelables ni trabajo del owner de control.
  Diagnóstico e9f344a publicado cona38b2ab/CI39107628390 verde ambos intento1.
  Preparación posterior aislada (2026-10-18): AlertTickController/Job,24 nuevas
  sin DB +una Core, código f8aa729; fix CI-07 test-only20dd1b3.1264 oficiales/
  cleanup y115 focales por perfil PASS, publicada condd926e4/CI39109315217 verde
  ambos intento1. Wiring posterior publicado Main/lease ACK/cierre compuesto,
  20 nuevas sintéticas +segundo Core activo, código9a23814;1285 oficiales/cleanup
  y149 focales por perfil Linux PASS; resultados finales CURRENT_STATE,
  propia CI verde arriba. Extensión publicada de ACK worker conserva lease/contexto/
  join/relectura/cierre y etiqueta aviso con generación;27 nuevas sin DB +un
  Core ACK real;27 nuevas confirmadas en ambos jobs. DESKTOP_ALERT_REVIEW_RESPONSIVENESS.md.
- Historial: auditoría2026-10-18 en DESKTOP_HISTORY_RESIDUAL_AUDIT.md. Periodo
  completo en RAM aunque tabla use15 filas, gráficas por agregados y tres draws
  síncronos y rename Qt en el corte auditado.117 focales Windows PASS. Sonda
  sintética no mide latencia de disco real/RSS/SLA. Sucesor70ab7c3/2d8ce87 publicado implementa
  draw cooperativo Qt,18 nuevas sin DB/293 finales por perfil Windows/Linux PASS;
  propia CI39147802369 SUCCESS ambos intento1. DESKTOP_HISTORY_GRAPH_COOPERATIVE.md.
  DEC-084 Accepted: job PDF puro af9cb77 publicado con0119da5/cac269b y propia
  CI39150496148 SUCCESS ambos intento1. Coordinador92a0fb0/e256be6 ya publicado,
  propia CI39152302086 SUCCESS ambos intento1,1246/1201 UI/API:
  DESKTOP_HISTORY_PDF_CONTROLLER.md. Wiring activo39cb56c/da07c43 Main/Home/
  HistoryView/selector/contexto/barrera PDF/control/avisos implementado, matriz
  final corregida391 por perfil Windows/Linux PASS y propia CI39176573535 verde
  ambos intento1,1277/1232 UI/API. DESKTOP_HISTORY_PDF_RUNTIME.md,
  DESKTOP_HISTORY_PDF_JOB.md y DESKTOP_HISTORY_PDF_COMMIT_POLICY.md.
  Auditoría posterior130df9a de retención sin runtime nuevo, ocho guardas/226
  finales por perfil Windows/Linux PASS: DESKTOP_HISTORY_ACTIVE_RETENTION.md.
  No fuga persistente demostrada en la sonda, no garantía/RSS global.
  Memoria end-to-end/paging SQL/disco siguen abiertos;
  no cancelación de draw/syscall ni SLA.
  Guardas130df9a/e8e7a5a publicadas por autorización2026-10-19; propia CI39224834906,
  conclusión en CURRENT_STATE. DEC-085 RETIRADA/Superseded2026-10-19 por petición
  del usuario: nunca implementada. No spool/cache/pager nuevo sin problema medido.
  Auditoría65 archivos/35 grupos en DESKTOP_ISSUE27_FUNCTION_AUDIT.md,112 regresiones
  y3 comprobaciones focales Windows PASS; límites de refresco/reintento/PDF explícitos.
- CI-01 sigue pendiente; CTRL-01 y OPS-01 siguen gated. Fases32–34 no terminadas.

Los slices históricos inferiores describen sus commits, no el estado actual de
las rutas que ya tienen sucesor. No reinterpretar sus pruebas como CI de cambios
posteriores ni como pendientes que deban reimplementarse.

| ID | Prioridad / frontera | Evidencia actual | Salida verificable / estado |
|---|---|---|---|
| UI-01 | P1 apertura de editores / P2 paletas Desktop | Revisión humana del 2026-10-15: TypeError clicked(bool) en create_rule decorado de ambas vistas; acentos locales fijos y variantes superadas por QSS legacy. | **PUBLICADO / CI PROPIA VERDE**. `c51fc54` adapta la señal sin relajar guardas; `01b9d5b` corrige contornos/Actualizar/registro/distintivo y selección/clave/logins. Publicados con4bb4512: 38697424027 SUCCESS ambos intento1, 585/540 UI/API (1 skip cada uno), ocho temas/clics confirmadas ambos; sin HIL o aceptación humana nueva. Ver DESKTOP_THEME_REVIEW_20261015.md. |
| UI-02 | P2, Desktop/interacción | Revisión humana 2026-10-16: Agregar sin identidad dev mostraba aviso de sesión/lista engañoso, cursores guardados al cargar, botón Cultivos de 56 px dentro de frame fijo de 48, logout azul/gris fijo. | **3652ffe Y PROPORCIONES ca8a0e8 PUBLICADOS / CI PROPIAS VERDES**. Con28eccb6, CI38889298917 SUCCESS ambos intento1,748/703 UI/API,12 revisión por arquitectura,15 scripts y ambos27 media/runtime/renders/artifacts. Clave/login/guardas conservados; cursor EnabledChange, frame autoaltura, salida temática. Seguimiento ca8a0e8 centra Actualizar/Cambiar y homogeneiza tamaño sin recortes:13 en módulo,88 focales finales Windows Qt windows explícito/Linux vendor/venv PASS, compile/pip check/diff/staging PASS. Con8bd1201, propia CI38933934180 SUCCESS ambos intento1,749/704 UI/API,13 revisión ambas,15 scripts y ambos27 media/runtime/renders/artifacts; sin rerun. Los887 oficiales históricos pertenecen al fix previo; DESKTOP_REVIEW_20261016.md conserva evidencia. No valida creación Smart sucesora ni SQL/hardware/contratos nuevos o cierre de #27. |
| CAM-01 | P1, Desktop/auth | DEC-080 Accepted; sesión y UI humana separada publicadas hasta `dda4fd1`, sin mapping Core↔API, incluida cancelación de trabajo aún en cola. | **PUBLICADO / CI LINUX Y SPINE VERIFICADAS**. `a87724a` actualiza pins; `38105257873` SUCCESS. No presentar usuario local como principal API. Ver DESKTOP_CAMERA_RECEIVER.md. |
| CAM-02 | P1, Desktop/media | Receiver WHEP recvonly aiortc conectado a preview/fullscreen Qt5; extra opcional, sin captura. H.264/VP8 sintéticos pasaron en Windows y runners Linux amd64/ARM64. | **PUBLICADO / SOFTWARE VERIFICADO; MEDIA REAL GATED**. CI `38104538905` verde en ambas arquitecturas. No equivale a JetPack/HIL, capacidad ni relay físico. Ver DESKTOP_CAMERA_RECEIVER.md. |
| CAM-03 | P1, Web/media; P2 Mobile/defensa | Web `4f24b43` publicado confina URLs media/Location, CSP SCADA, límites/TTL y cleanup. Mobile `7edf927` publicado añade guardas equivalentes conservando CSP, policy nativa/parser y JSON seguro. | **CI PROPIETARIAS Y SPINE `38116391101` SUCCESS**. Web `38115890458` sobre `c5c7b8d`: 223 Laravel + 13 Node cámara/build; Mobile `38107521544`: 12 Node, JVM/lint/APK. Artifact transversal confirma refs exactas y seis fronteras. No explotación ni media física demostradas. Ver docs WB_009/MB_009_CAMERA_MEDIA_HARDENING en sus repos. |
| SEC-WEB-01 | P1, Web/CI build | DEC-081 Accepted; Web `c5c7b8d` publicado retira compiler v3, conserva paleta/Figtree/cascada y UI. Run `38115890458` backend/frontend SUCCESS. | **RESUELTO A NIVEL BUILD/CI DE ESTE COMMIT**. Composer audit sin avisos, npm audit 0/build, 223 Laravel + 20 Node; 40 pares UI sintéticos locales coinciden en métricas declaradas. Cadena vulnerable ausente; sin force/omitir audit. Spine `38116391101` SUCCESS; no garantía futura/integral ni browser/hardware físicos. Ver Web/docs/FRONTEND_TAILWIND4_IMPLEMENTATION.md. |
| CTRL-01 | P1, Desktop/producción | Main activo selecciona `CoreControlPortsFactory` con Disabled en producción/Simulated en DEV; `_create_default_edge_gateway` queda standalone, no otro gateway activo. | Transporte real autenticado y journal/receipts correlacionados. No habilitar fake ni convertir publish en ACK. **PENDIENTE**, requiere diseño/frontera con Edge/API. |
| ERR-01 | P1, Desktop/identidad | Carga/edición/desactivación de usuarios exponían `str(error)` y el lector imprimía diagnóstico completo. Regresiones nuevas reprodujeron la exposición con error sintético. | Mensajes públicos allowlist/generales, duplicado legible, log solo operación/tipo/outcome. **PUBLICADO** `a01b578`, 4 regresiones; no cambia permisos ni CRUD. |
| ERR-02 | P2, Desktop/presentación | Reglas/cierre/PDF publicados hasta `835d59a`; `38176226791` SUCCESS ambos jobs. Logout/cámara invalidan antes de cleanup; PDF staging/replace/cleanup y TypeError ReportLab colWidths corregidos. | **SLICES PUBLICADOS/CI VERDE; NO SANEAMIENTO UNIVERSAL**. 227/167 UI/API (1 skip cada uno), 16 cierre/PDF incluidos y writer real, 27 media/controller por arquitectura. Local 379 Python/cleanup y PDF de 4 páginas revisado. PERF/ownership/PDF async pendientes; ver DESKTOP_EXIT_EXPORT_ERROR_BOUNDARY.md. |
| ERR-03 | P1, Desktop/identidad | `411918b` publicado con `12c45ea`: recuperación/password, login/sesión de ambos roles y registro normal/bootstrap con allowlists/logs acotados. ERR-01 solo cubrió Gestión de usuarios. | **PUBLICADO / CI `38170104376` SUCCESS amd64/ARM64**. 148/98 UI/API (1 skip OpenAPI por runner), incluidos 16 identidad/auth security; 27 media/controller por arquitectura. Local 328 Python/MariaDB temporal/cleanup. No política/SQL/permisos nuevos ni retry/rollback fingido; no certifica recuperación/todo entrypoint. Ver DESKTOP_IDENTITY_ERROR_BOUNDARY.md. |
| ERR-04 | P1, Desktop/cuenta propia | SettingsDialog mostraba cualquier ValueError del writer, exposición SQL/correo/clave sintéticos reproducida queued con ProfileService real en ambos roles. | **FIX 2e5aab1 PUBLICADO / CI PROPIA VERDE**. Con4bb4512: 38697424027 SUCCESS ambos intento1, 585/540 UI/API (1 skip cada uno), cinco regresiones propias confirmadas ambos. Allowlist seis mensajes/fallback no confirmado/log tipo/operación/outcome. Actor/CRUD/writer intactos, no retry automático/rollback fingido o saneamiento universal. Ver DESKTOP_PROFILE_ERROR_BOUNDARY.md. |
| ERR-05 | P1, Desktop/cultivos | Callback de selección podía ejecutarse tras hide/show del mismo usuario; guard retenido/replay/refresco obsoleto reproducidos. | **FIX4cee604 PUBLICADO/CI PROPIA VERDE**. Con78fcf9b/38828001544 SUCCESS ambos intento1, 614/569 UI/API y12 nuevas ambos. Usuario+epoch/request one-shot/timer hijo y confirmación de contexto. 753 oficiales/cleanup y74 focales Windows/Linux por perfil PASS. Variante local con hook destroyed descartada tras comparación; no causa Qt/OS demostrada, sin nuevo fallo nativo en propia CI. Sucesor WRITE async d1a661c publicado cona7cd978/propiaCI38830040398 verde; no atribuirlo al run anterior. Ver DESKTOP_CROP_SELECTION_LIFECYCLE.md y DESKTOP_CROP_WRITE_RESPONSIVENESS.md. |
| ERR-06 | P1, Desktop/Usuarios | Diálogos editar/desactivar sin parent/contexto y registro sin guarda podían persistir tras cambiar sesión/vista. | **FIX1546073 PUBLICADO/CI PROPIA VERDE**. Con7f20ae9: 38832353569 SUCCESS ambos intento1, 645/600 UI/API, 19 nuevas confirmadas en cada arquitectura y ambos27 media/renders/runtime/artifacts; sin rerun/SIGSEGV nuevo. Usuario/epoch, una raíz/hijas, target copiado y no reentrada. 784 oficiales/cleanup y75 focales Windows/Linux por perfil PASS. Esa guarda conservaba hash/SQL sync, bootstrap compatible; sucesor16c9fae publicado/CI38836808930 verde mueve desactivación; edición/hash1bf954d publicada/CI38876751940 verde y alta gestionada99d2baf publicada/CI38880774819 verde comparten slot/pending hasta relectura, sin fila privada en delivery. Bootstrap/standalone sync; DESKTOP_USER_EDIT_RESPONSIVENESS.md y DESKTOP_USER_REGISTRATION_RESPONSIVENESS.md. No SQL/permisos o rollback/retry automático nuevos. Ver DESKTOP_USER_MODAL_LIFECYCLE.md y DESKTOP_USER_WRITE_RESPONSIVENESS.md. |
| ERR-07 | P1, Desktop/dosis manual | Modal de7 enviaba con9, hide/show reutilizable, reentrada duplicada y raíz modal sobrescrita. | **FIX c6b24cb PUBLICADO / CI PROPIA VERDE**. Con2474542/1add2a9, CI38976160243 SUCCESS ambos intento1,871/826 UI/API (1 skip por job),17 dosis/1 retenida catálogos/23 eliminación ambas;15 scripts y ambos27 media/runtime/renders/artifacts PASS. Guardas de actor/ciclo de vida/busy/READ y raíz única, sin cancelar solicitud aceptada ni afirmar ACK.1009 oficiales/135 por perfil antes de fix CI-06,153 finales por perfil tras él. No generación global ni control async nuevo. DESKTOP_DOSING_MODAL_LIFECYCLE.md. |
| ERR-08 | P1, Desktop/toggle manual | Tres negativos reproducen adopción de sesión7→9, reactivación observada7→9→7 y dos solicitudes opuestas por reentrada. | **FIX d242de9 PUBLICADO / CI PROPIA VERDE**. Con673dbc0, CI38979082421 SUCCESS ambos intento1,890/845 UI/API (1 skip por job),19 nuevas toggle/17 dosis/1 retenida catálogo/23 eliminación ambas;15 scripts y ambos27 media/runtime/renders/artifacts PASS, sin rerun. Guardas actor/contexto/busy/revisión; None DEV y SAFE_OFF conservados.1029 oficiales/cleanup,154 por perfil y69 finales PASS. No serialización global, cancelación/retry, generación global ni envío fuera de Qt. DESKTOP_ACTUATOR_TOGGLE_LIFECYCLE.md. |
| PERF-01 | P2, Desktop/UX | Wiring PDF39cb56c/da07c43 publicado/CI39176573535 verde ambos. Guardas130df9a/e8e7a5a publicadas; propia CI39224834906 verde ambos. | **CIERRE ACOTADO PENDIENTE, NO REESCRITURA POR DEFECTO**. DEC-085 RETIRADA/Superseded, nunca spool/pager/SQL implementados. DESKTOP_ISSUE27_FUNCTION_AUDIT.md inventaría35 grupos/65 archivos,112 regresiones/3 comprobaciones focales Windows PASS. No fuga persistente demostrada ni RSS/SLA global; falta medir uso representativo y corregir solo defectos concretos, conservando refresco automático. ReportLab/volumen no obligan a implementar otra capa sin evidencia. Límites de reintento manual/cambios externos/PDF auditados, no resueltos silenciosamente. Sin runtime/transporte/hardware nuevos. |
| TZ-01 | P1, datos horarios/calendario Desktop | 8a6e596/34e3bf9 publicado: pin común pytz 2026.5/IANA2026e da México central 2026-10-12T12:00Z→06:00/-06, tres perfiles. CI 38284259117 SUCCESS ambos jobs primer intento, import vendor y 21 horarios/6 calendario; 416/356 UI/API (1 skip cada uno), ambos 27 media/renders/runtime/artifacts. | **DATOS PUBLICADOS / CI VERDE**. Local 558 oficiales/cleanup y 53 focales Windows/Linux. No offsets fijos ni migración UTC; calendarios/cursors existentes requieren revisión operativa antes de uso físico. No reemplaza datos OS ni algoritmos de periodos. Ver DESKTOP_TIMEZONE_DATA.md. |
| TZ-02 | P1, periodos de Historial/telemetría | 1e526d8/3cfc6a6 publicado: endpoints civiles relocalizados, clipping anclado al final original y fuente OS de reglas, sin unificar con Automation/IANA. CI 38292151664 SUCCESS ambos jobs intento 1: 443/383 UI/API (1 skip cada uno), 27 periodos y ambos 27 media/renders/runtime/artifacts. | **ALGORITMO PUBLICADO / CI VERDE**. Local 585 oficiales/cleanup y 120 focales Windows/Linux. Gap/fold calculado falla READ explícitamente; no fechas guardadas ni reglas Automation modificadas. Alineación OS/sitio/históricos OS siguen revisión operativa, no exactitud universal. Ver DESKTOP_TELEMETRY_PERIOD_TIMEZONE.md. |
| DOC-01 | P2, operación | `DESKTOP_LINUX_PACKAGING.md` aún decía implementación en curso y OpenCV para Desktop, contradiciendo manifests y CI. | Corregir guía con baseline publicado, Python/Qt y sin captura Desktop. **CORREGIDO EN ESTE CORTE DOCUMENTAL**; manuales completos de fases 32–34 siguen pendientes. |
| CI-01 | P3, CI | Upload-artifact fijado a Node 20 genera aviso de deprecación en runs Linux, que siguen verdes. | Actualización pinned y verificación de artifacts en slice independiente; no upgrade incidental de todas las dependencias. **PENDIENTE**. |
| CI-02 | P2, CI/reproducibilidad | `38172760558` primer renderer amd64 139 sin stack; rerun mismo SHA verde. `38178177732` / `0a8d90c` repite SIGSEGV tras tests OK; sin rerun. Stack sitúa salida. Sonda deja 11 previews vivos tras close/main: ownership defect confirmado. | **FIX `219a8a9` PUBLICADO / `38179656840` SUCCESS ambos jobs, primer intento**. QApplication vivo hasta cleanup explícito widgets/DeferredDelete, también ante error. 2 lifecycle incluidas en 253/193 UI/API (1 skip por runner), renders/runtime/artifacts verdes. Defecto de ownership corregido; mecanismo nativo exacto no demostrado, conservar fallos/vigilancia. Sin upgrade, bypass ni retry silencioso. Ver DESKTOP_RENDERER_LIFECYCLE.md. |
| CI-03 | P2, cobertura ARM64 | 6b16b41 omitió cuatro módulos/34 tests del comando ARM: sensor_read_responsiveness, sensor_info_lifecycle, operational_status_views, alert_view. 38325214996 SUCCESS 528/434 no implica cobertura conservada; suite oficial local sí los incluía. | **FIX 1dc30d2/60f3086 PUBLICADO / CI PROPIA 38327422582 SUCCESS AMBOS INTENTO 1**. SHA87d78f5, 549/489 UI/API (1 skip cada uno), logs confirman guard y los cuatro módulos restaurados. Conservar run defectuoso/contexto; sin rerun ni atribuir fallo Qt/OS. Ver DESKTOP_HISTORY_STREAM_READ.md. |
| OPS-01 | gate, infraestructura/hardware | No hay evidencia de relay/SFU/TURN, captura/encoder/publicador Jetson, PKI ni HIL/deployment reales. | Inventario/runbooks y autorización para cada sesión real. **PENDIENTE / GATED**; offscreen y arm64 no acreditan JetPack o vídeo real. |
| CI-04 | P2, aislamiento de tests visuales | ThemeCompatibility→DesktopUx reproduce un fallo en la aserción raw #30EACE: el campo ya tiene tema #60D4B8. Misma reproducción en archive limpio a7cd978: 17 tests, un fallo. | **FIX039d07d PUBLICADO/CI PROPIA VERDE**. Con9964f0a: propia CI38835196285 SUCCESS ambos intento1, 646/601 UI/API, regresión confirmada en ambas arquitecturas, 15 scripts y ambos27 media/renders/runtime/artifacts; sin rerun/SIGSEGV. Paleta explícita/ThemeFilter local, borde2px/token/geometría conservados; control negativo/ambos órdenes. Local 76 focales Windows/Linux por perfil, 29 invertidas Windows y17 invertidas por perfil Linux PASS; compile/pip check/diff PASS. Sin runtime/SQL nuevos ni independencia universal. Ver DESKTOP_VISUAL_TEST_ISOLATION.md. |
| CI-05 | P2, aserción temporal de tests | Primera suite oficial819: un fallo del test anterior de Cultivos, 2 pulsos en60ms cuando exigía3; 18 nuevas edición pasan. Control negativo con intervalo40ms reproduce la aserción; no mecanismo nativo exacto demostrado. | **FIXb8f78b7 PUBLICADO/CI PROPIA VERDE**, con8da5d43/CI38876751940 SUCCESS ambos intento1,681/636 UI/API y13 Cultivos (sonda40ms) en cada arquitectura, ambos27 media/renders/runtime/artifacts, sin rerun/SIGSEGV nuevo. Test-only: wait acotado existente, mínimo3 pulsos Qt mientras WRITE sigue retenido, controles/thread/señal/relectura intactos; caso permanente40ms más original5ms. No runtime/SQL nuevos ni SLA de60ms. 47 focales offscreen y123 Windows/Linux por perfil,820 oficiales/cleanup/ausencia de contenedor restante, compile/pip check/diff/staging PASS. Evidencia en DESKTOP_QT_PROGRESS_PROBE.md. No rerun remoto que oculte fallo. |

CI-06 (P2, sincronización de fixture): run38973294768/11166b2 amd64 FAILURE
en assert_called_once antes de que el worker de edición ejecute; ARM SUCCESS.
GeneratorExit secundario, no crash nativo. Control retenido reproduce también
en archivefd07e8a anterior a eliminación. FIX TEST-ONLY PUBLICADO2474542: esperar
writer/pending/READ y teardown, conservar payload/una llamada y añadir ruta
retenida crear/editar × ambas familias.153 focales finales Windows/Linux por
perfil PASS; propia CI38976160243/1add2a9 SUCCESS ambos intento1,871/826 UI/API
(1 skip por job), nueva prueba retenida presente ambas arquitecturas y resto
del pipeline verde. Sin rerun remoto ni run fallido reinterpretado.
DESKTOP_RULE_CATALOG_TEST_SYNC.md. Suite1009 del producto precede nueva prueba.

## Primer corte implementado

CI-07 (P2, aserción temporal local de Usuarios,2026-10-18): oficial1199/306.673s
falla al observar2 pulsos/mínimo3 en80ms. Test byte-idéntico al publicado a38b2ab;
control100ms reproduce en Windows y archive limpio Linux sin el nuevo owner.
Fix test-only usa wait acotado mientras READ sigue retenida, sin reducir mínimo3,
conserva thread/delivery/filas/busy y añade caso100ms.115 focales por perfil PASS;
1264 oficiales finales/cleanup PASS, publicado20dd1b3 condd926e4; propia
CI39109315217 SUCCESS ambos intento1,9 UserRead incluido100ms ambas. No fallo nativo ni mecanismo
exacto de scheduling demostrado; no atribuirlo al nuevo código de avisos ni
presentar como verde la suite parcial. DESKTOP_QT_PROGRESS_PROBE.md.

ERR-01 (`a01b578`, publicado): se preservan únicamente mensajes ValueError fijos conocidos y conflicto
1062 de correo; el resto recibe un mensaje español genérico y recuperable. No
se pasa la excepción completa ni datos personales al logger, y se mantiene la
ventana tras un fallo sin emitir señales de éxito. CI Linux incluye las nuevas
regresiones. La suite oficial sobre MariaDB temporal pasa **207/207**, fresh
Core v7 y cleanup confirmado. No se cambió SQL ni DB persistente.

DOC-01 solo corrige instrucciones falsas; no instala paquetes ni cambia el
perfil Jetson. El aviso CI-01 no acredita vulnerabilidad ni fallo de artifact.

## Decisión CAM-01 aceptada y primer módulo

**Aceptada explícitamente por el usuario (DEC-080):** mantener el login Core actual y
añadir una sesión API humana explícita para cámara, únicamente en memoria y
con expiración/refresh/logout del contrato ya publicado. La identidad API y su
sitio deben ser visibles y separados; un ID o email Core no se trata como
principal API. No recordar contraseña ni escribir tokens en QSettings/.env.
Cerrar cámara/logout Desktop elimina secretos y solicita revocación/cierre;
API inaccesible deja cámara no disponible sin romper la operación local.

Alternativa: migrar el login Desktop a la API central. Cambia operación
offline, perfil, identidad y permisos de todas las vistas; exige diseño de
mapping/migración y no se implementa incidentalmente como parte de cámara.
Esa alternativa no fue aceptada. CAM-01 ya no es gate pendiente; sustituir todo
el login o framework continúa requiriendo una decisión distinta.

Adapter HTTPS + lifecycle publicados en `d697c7d`; seguimiento local ya conecta
UI/owner/timer y receiver nativo opcional, publicado hasta `dda4fd1`, sin migrar Qt. El análisis de runtime
condujo a aiortc y PyAV, con versions/wheels completos resueltos en Windows y
Linux amd64/arm64. Codecs/UI locales Windows/Linux y audit del extra pasan;
CI `38104538905` ya valida runtime/codecs ARM64, no JetPack/HIL. CI histórica `38099983599` pasó amd64, falló ARM64
por seleccionar Python Actions sin Qt apt: fix local usa `/usr/bin/python3`.
Ver `DESKTOP_CAMERA_RECEIVER.md`. Captura/relay reales siguen en OPS-01.

## Orden histórico (no instrucciones vigentes de publicación)

1. Publicación receptor/fix/pins cumplida; ambos runners y spine
   `38105257873` verdes. Web `4f24b43` y checkpoint `dee0148` publicados.
   Su bloqueo frontend fue histórico; el baseline siguiente ya tiene CI verde.
   No confundir codecs sintéticos/wheels con cámara/JetPack reales.
2. DEC-081 aceptada; Web `c5c7b8d` y checkpoint Desktop `b9fbeca` publicados
   con autorización. Web CI `38115890458` SUCCESS permite preparar pins nuevos
   Web/Mobile `c5c7b8d`/`7edf927`; 6/6 tests de contratos y mirrors PASS.
   Publicación autorizada `1fa25e6`/`248985d` cumplida; spine `38116391101` en
   SUCCESS con artifact de refs/seis fronteras; no evidencia de cambios ERR-02 locales.
3. Primer slice ERR-02 publicado en `8640143`; Linux `38118120722` SUCCESS
   amd64/ARM64. Web `04ea933` CI `38118123216` backend/frontend SUCCESS.
   Gráficas `e56dae9`/`88874c7` publicadas con autorización; CI `38119646178`
   SUCCESS. Catálogos/selección `614b6a6`/`88a2533` publicados: Linux
   `38121107833` SUCCESS ambos jobs. ERR-03 `411918b`/`12c45ea` publicados,
   Linux `38170104376` SUCCESS. Control `f261f39`/`769080b` publicado,
   Linux `38172760558` intento 2 SUCCESS; CI-02 abierto, conservar primer SIGSEGV.
   Reglas `fd2bc51`/`a8b24cb` publicado: `38174275713` SUCCESS primer intento,
   sin reaparición CI-02 ni causa/fix demostrado. Cierre/PDF `aa0c326`/`835d59a`
   publicado: `38176226791` SUCCESS ambos jobs. Usuarios `087d16d`/`0a8d90c`
   publicados: `38178177732` global RED por renderer, ARM64 SUCCESS. Push
   `219a8a9`/`a2dd80c`/`03d6d1b` cumplido, `38179656840` SUCCESS ambos jobs.
   Push `5d4319b`/`14b8dbb` cumplido, `38195887145` SUCCESS ambos jobs.
   Push `e49a67c`/`cd13bbc` cumplido, `38200350594` SUCCESS ambos jobs.
   Push `bb67569`/`a7537d3` cumplido, `38202311514` SUCCESS ambos jobs.
   Push `394f17b`/`dc15548` cumplido, `38207086514` SUCCESS ambos jobs.
   Push `be21198`/`b69ee14` cumplido, `38211588255` SUCCESS ambos jobs.
   Push `912b7c0`/`262a3af` cumplido, `38217592720` SUCCESS ambos jobs.
   Push `d686ebb`/`aab4834` cumplido, `38222219355` SUCCESS ambos jobs.
   Push historial `ce582e6`/`81ce1ba` cumplido; `38225873712` SUCCESS ambos jobs.
   Push TZ-01 `8a6e596`/`34e3bf9` cumplido, `38284259117` SUCCESS ambos jobs.
   Push TZ-02 `1e526d8`/`3cfc6a6` cumplido, `38292151664` SUCCESS ambos jobs.
   Push READ Historial `66bc6b0`/`3eb2b02` cumplido, `38297903083` SUCCESS ambos jobs.
   PDF `b692c06` y sucesores ya publicados/verificados como detalla CURRENT_STATE.
   No volver a pedir ese push; el siguiente bloque vigente es el de la
   reconciliación superior y DESKTOP_ALERT_RUNTIME_AUDIT.md.
   Revisar calendarios preexistentes antes de operación real. CTRL-01 requiere
   diseño de transporte real, sin habilitar fake productivo incidentalmente.
4. Completar manuales/checklist/trazabilidad de HD-022, WB-009 y MB-009.
5. Ejecutar hardware/deployment únicamente al llegar a sus gates; #27 no se
   cierra ni el piloto se declara listo por el inventario o un receptor vacío.

## Bloqueo gráfico observado en CI de NV12 — 2026-11-10

Ecosystem42793586544 intento1 del SHA7fdfdfa agotó1200s en Root
APIActuatorViewTests.test_transient_catalog_failure_keeps_modal_open_for_automatic_recovery.
Stack detenida en display.sharp_pixmap/scaledToHeight. Esta ruta UI no cambió en
el commit NV12. Módulo completo+guardas de aislamiento:59PASS8.930s enLinux;
ambos paquetes AMD/ARM del mismo SHA pasaron, incluida rutaNV12 sintética.
Causa NO establecida y bloqueo NO corregido por esos pases. Reintento diagnóstico
sin cambios en pruebas/límites, resultado en CURRENT_STATE. Si pasa, conservar
esta incidencia abierta para diagnóstico de estabilidad; no repetir reruns a
ciegas si reaparece ni atribuirlo a recursos/GC sin evidencia. No prueba por sí
solo un bloqueo en la interfaz real de Jetson. No cierra #27/aceptación global.
