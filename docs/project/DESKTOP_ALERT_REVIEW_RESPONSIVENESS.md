# ACK humano fuera de Qt y retenido por el proceso

2026-10-18. Código e22e0f9 publicado con77e785b, propia CI39144022656 verde ambos intento1.
Desktop #27/Fase31/PERF-01 OPEN. Alcance autorizado: migrar
«Ya la revisé» conservando admisión, identidad, relectura y cierre compuesto.
No SQL, transporte, política de notificación, hardware o deployment nuevos.

## Baseline y CI propietarios

9a23814/efe8bfa publicados por autorización; propia CI39112802554 SUCCESS
amd64/ARM64 intento1, SHA efe8bfa3ee97122f4d62136cc09fa283a596e38e.
1134/1089 UI/API (un skip OpenAPI por job),20 application_alerts/24 tick owner/
8 runtime/9 UserRead/27 application_control y cobertura previa ambas;15 scripts,
ambos27 media/runtime, renders y tres artifacts PASS, sin rerun. CI-01 separado.
Esa CI acredita wiring periódico/cierre, no el ACK worker posterior ni Core/HIL.

## Camino activo local

AlertView conserva actor/token EXACTO/generación/lease solo en Qt y revalida
tras señales antes de admitir. AlertReviewRequest frozen copia únicamente UUID,
actor Core positivo e idempotency key generada una vez. AlertReviewJob no daemon
crea AlertService/AlertRepository frescos dentro de su worker, invoca acknowledge
existente y no transporta filas, excepción/args/traceback, widgets o token de
sesión. Resultado frozen: confirmed/código/tipo acotado. No retry ni cola.
Un retorno normal acredita el contrato del servicio, no resolución del problema
ni evidencia física. Error después de commit puede ser ambiguo, no rollback.

AlertTickController conserva lease y job hasta terminación REAL/join y entrega
Qt. No permite otro tick/revisión ni liberación prematura durante WRITE/entrega.
Factory/start/aborto del worker producen resultado incierto una vez; el proceso
retiene el contador aunque la vista se destruya o haya recuperación posterior.
No usar BackgroundCall de la vista como propietario de una escritura durable.

La vista activa retorna del click sin esperar SQL/notificador. Bloquea acciones
hasta relectura; READ anterior no libera ese pending. Confirmación y fallo
releen el estado durable sin repetir WRITE. Fallo de READ tras WRITE confirmado
no se presenta como rollback. Hide/relogin/otro actor/cierre descartan la entrega
antigua y no disparan READ para otra sesión. Si se reabre mientras aún se guarda,
al terminar queda disponible Actualizar para una consulta explícita fresca.
Los avisos post-WRITE también llevan generación de la READ: reabrir/refrescar no
adopta un aviso antiguo del mismo actor/token. Fallos de presentación/cleanup
se contienen sin escapar por señal Qt ni deshacer/repetir WRITE.

Main sigue retenido por la barrera compuesta existente: control/OFF/telemetría/
READ Y avisos/revisión/join/entrega. Cierre normal/finally/bloqueo de instancia
no abandonan ACK al cerrar la página; sin abort/timeout/SLA. RAM no garantiza
recuperación tras cierre forzado/fallo DB/proceso. Standalone sin controlador
conserva compatibilidad síncrona; no es la rama seleccionada por Main/Home.

## Evidencia y regresiones

27 nuevas sin DB: request/result frozen, afinidad/factory/servicio real con repo
sustituido, join/liberación, fallos/bounded diagnostics, exclusión/reentrada,
Qt progresa durante WRITE retenido, contexto/actor/destrucción/reapertura,
READ previa/posterior, fallos de READ/presentación y spawn síncrono. Las20 activas
anteriores conservan sus guardas, migrando esperas y fixtures al ACK asíncrono.
Un caso adicional Core temporal verifica ACK real/actor/idempotency key/evento/
intento delivered y conexiones cerradas en hilo worker. acknowledged != resolved.

Primeras matrices76/43 fallan SOLO en fixture nuevo: faltaba repository en el
servicio combinado tick/ACK. Se añade ese atributo, no se debilita la aserción
ni se cambia dominio;93 siguientes PASS. Negativo posterior de una nueva prueba
reproduce aviso de ACK fallido adoptado tras hide/show durante READ; fix etiqueta
generación. Logs fallidos se conservan, no se suman como verdes ni se atribuyen
a CI/Qt/SQL.

Oficial1312/1312 PASS399.924s Windows Qt windows/fresh Corev7/MariaDB10.6.23,
sin skips/fallos. Contenedor hydrobox-automation-repository-test-20261018030107-878495
eliminado/ausencia confirmada. Incluye26 nuevas sin DB +Core ACK real.175 focales
Linux por perfil PASS50.645s/47.409s. Fuente8 archivos congelada/verificada.

POSTERIOR a oficial: prueba27 combina sesión/reapertura y error de redibujado.
Negativo reproduce confirmación antigua desde el catch. Primer fix corrige actor
pero no reapertura: generación+1 también viene de hide/show mientras WRITE sigue
pendiente, no solo de la READ post-WRITE.76 focales/176 Windows65.924s y Linux
vendor58.209s fallan esa variante; se conservan, no se cuentan como verdes.
Fix final exige elegibilidad al ENTRAR y revalida actor/token/generación/cierre
antes de mostrar aviso desde catch.76 corregidas PASS9.716s;176 focales FINALES
por perfil PASS: Windows Qt windows57.522s/Linux vendor42.302s/venv53.232s offline.
Hash final8 archivos coincide con overlay, intacto durante/después de matrices;
respecto a1312 solo cambian View/test de esa guarda, no servicio/owner/Core/CI.
Compile/pip check/diff/staging PASS. No atribuir la suite Core anterior a la última guarda UI ni
repetir DB por un cambio solo de presentación; la validación final es focal
Windows/Linux. Sin SQL, dominio, propietario o política nuevos por ese ajuste.

QA ignorado `.hydrobox-review-20261018/alert-review`; hashes de cada corte se
conservan (frozen-hashes/final-hashes/final2-hashes), con overlay Linux exacto.
Publicación e22e0f9/77e785b autorizada y cumplida. Propia CI39144022656
SUCCESS amd64/ARM64 intento1, SHA77e785b1650446740cf5eacb5598bd923669ee93,
1161/1116 UI/API (1 skip OpenAPI por job),27 alert_review/20 application_alerts
y cobertura previa ambas;15 scripts/ambos27 media/runtime/renders/tres artifacts
PASS. Sin rerun; warning Node20 upload-artifact sigue CI-01. Esta CI sí prueba
la última guarda UI, a diferencia de la suite Core local anterior al ajuste.

## Siguiente unidad exacta

Auditoría posterior completada: DESKTOP_HISTORY_RESIDUAL_AUDIT.md. No cambio
de runtime:117 focales Windows PASS; sonda sintética separa tabla15/periodo
completo, agregados/draw visible y rename final activo Qt. Siguiente implementar
dibujo cooperativo Qt con contexto/generación/cache/errores guardados, no widgets
en workers ni rehacer PDF/READ migrados. Conservar cancelación/destino/overwrite;
si cambiar su política exige elección funcional, presentar gate. PERF-01 y fases
32–34 siguen abiertas; no cerrar #27 ni iniciar otra issue por este checkpoint.
