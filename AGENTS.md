## Coordinación IA — 14 de noviembre de 2026

El dueño solicita paquete para colaborador independiente; NO reanuda #27 por
esta entrega. Leer docs/project/AI_WORKSTREAM_COORDINATION.md antes de asignar
tareas IA o modificar superficies compartidas. Integración/piloto conserva #27
y sus CURRENT_STATE/ROADMAP/DECISIONS; IA mantiene docs/ai/*_AI.md y propuestas
en INTEGRATION_REQUESTS.md en su rama propia. No tomar tareas del otro frente
por instrucciones históricas «continúa». Las autorizaciones de ramas/SSH de
esta sesión no se transfieren al colaborador. Paquete sin secretos en entregables.
CI cd820e6/43249776504 consultada hoy SUCCESS; ninguna instalación remota hoy.

ENTREGA NANO12nov: fuente5513840 CI43247332541 SUCCESS,14NanoPASS confirmados.
ZIP3b4504d2… listo;4AVR+UBSan locales PASS. cd820e6 filtroCI publicado,
run43249776504 aún IN_PROGRESS: consultar próximo turno, sin otro watcheractivo.
Fuente/default bloqueado no cambió. Próximos drivers necesitan modelos/wiring.
JetsonAPAGADA/NO SSH; no flash ni cámaraTLS desplegados. Solo2MDpostpush locales.

CHECKPOINT CI12nov: cd820e6 publicado/SHA exacto, filtro firmware/** cubre
cambios futuros.16contratos PASS. CI43249776504 IN_PROGRESS, anterior43247332541
también pendiente. ZIP/firmware permanecen EXACTOS a5513840. Sin SSH/hardware.

CHECKPOINT12nov: Nano5513840 publicado/SHA remoto exacto; Ecosystem43247332541
IN_PROGRESS. ZIP fuente default verificado en .artifacts/deliverables/
HydroBoxNano-candidate-20261112.zip (SHA3b4504d2…); sin HEX/config ficticia.
14tests/4AVR PASS, drivers4sensores/modelos/wiring/HIL pendientes.
Jetson APAGADA, NOintentar SSH. CámaraTLS0b no instalada. CURRENT_STATE detalle.

REANUDADO12nov2026 - TAREA NANO: dueño solicita preparar código local para
compilar a partir de11fotos, pines desconocidos al principio y nombres claros.
JETSON APAGADA: NO SSH/intentos de acceso. Si hace falta, paro completo y pedir
encenderla. No hace falta para este candidato. No flash ni cargas por esta tarea.
Nuevo firmware/arduino/HydroBoxNano: perfil ATmega328P provisional, todos pines-1,
polaridades-1/maxon0/confirmaciónfalse/bootnamespace0. HBX1/storagefijo, noSTLheap;
control/heartbeat/expiry/dedupe4/QUERY/safety +ph/orp ADC opt-in. Otros4sensores
sin driver hasta modelo/interfaz, no inventarlos. README/guía explican límites.
4compilacionesAVR1.8.6/CLI1.6.0 (2configs x2bootloaders) PASS;max16808flash/
1509SRAM/noheap. Verificadorhostcompleto PASS14casosNano+boot+disabled+coreprevio;
UBSan14 PASS, negativoalloffreplayreproducido/corregido. Commit/push/CI propios
pendientes. Memoria/stack/HIL
pendientes reales. 3MDprevios propios preservados. Cámara0b CIambasSUCCESS,
NOdesplegado, no reanudar instalación con Jetson apagada. CURRENT_STATE detalle.

HISTÓRICO - PAUSA EXPLÍCITA - 2026-11-11: dueño se va a dormir; continuar mañana solo tras
nueva instrucción. Confirmó «Recuperación mantiene video y LED estables» en la
prueba solicitada de3min. Aceptación recovery del perfil instalado completada;
login normal sigue con cortes, no atribuir causalidad completa ni cierre #27.
TLS0b064f4 publicado/probado, NO instalado; mañana consultar CI42985304255 y
42985304145, verificar estado real y retomar overlay exacto/aceptación normal.
No SSH/trazas/tests/watchers locales activos al checkpoint anterior. Solo MD
actualizados por esta pausa; no push, instalaciones ni reinicios ahora.

HISTÓRICO - UNIDAD CÁMARA - 2026-11-11: Desktopf97 instalado y modal logout aceptado por
dueño. CHECKPOINT espera recuperación3min+CI: SSH68100 cerrado0, sin trazadores/
tests activos; ghwatch30776 detenido localmente (-1), NOActions canceladas.
Ops18679 CI42983747471 SUCCESS. TLS0b CI42985304255/42985304145 aúnIN_PROGRESS,
NOinstalado; overlay/plan/CIgate listos. Cámara9610/Core798 activosNRestarts0.
Cuota87%5h/44%sem, regla90 sigueactiva. Reanudar con resultadoUI y CI reales,
sin repetir helpers instalados; CURRENT_STATE guarda hashes y siguiente paso.

HISTÓRICO inmediato: Desktopf97 instalado y modal logout aceptado por
dueño. TLS0b064f4 PUBLICADO/SHA remoto exacto; CI Package42985304255 y
Ecosystem42985304145 IN_PROGRESS. Ops18679 CI42983747471 IN_PROGRESS.
Overlay113/solohttps preparado, helper7d6c6adc…; builderCIgate, NOtransferido ni
instalado. Fuente sigue937/cámara9610/Core798. Traza180s terminó/detached,
STREAMOFF/ON separados7.927s. Pregunta recuperación3min pendiente para comparar
con API; no afirmar estabilidad. Cuota84%5h/43%sem, parar90. CURRENT_STATE rutas.

HISTÓRICO inmediato: Desktopf97 instalado y modal logout aceptado por
dueño. Fix TLS LOCAL: separar cierre de respuesta válida, sin cambiar250ms/1s;
regresión originalTimeout,41Linux PASS9.287s/19Win1.295s finales conTLS/Unix reales.
Diff revisado, listo commit/push/CI/instalación. DESKTOP_CAMERA_TLS_RETIREMENT detalle.
Traza180s terminada/detached:343HTTPS/1sobre230ms/1cierrepareado87.6s, previo
HTTPS233.97ms; dueño confirma LED. No causalidad completa ni estabilidad aceptada.
18679f1 publicado/SHA remotoexacto; CI42983747471 enprogreso. Cámara9610/Core798.

HISTÓRICO inmediato: Desktopf97 instalado y modal logout aceptado por
dueño. Cámara overlay937/base5a instalada,113hashes PASS; CI42979086246 y
42979086433 SUCCESS. Fase3 udev/BindsTo/After aprobada y aplicada, v4resultpassed,
cámara9610/Core798 active; Core/source905/SDK/config/permisos intactos.
PERO dueño confirma que el vídeo aún se corta/vuelve: estabilidad NO aceptada.
Traza60s terminada:119HTTPS/1sobre230ms/0cierres V4L2, dueño sigueviendoLEDcortes.
Traza180s connect/close/ioctl(raw sin buffers)9610 en SSH68100, recoger/detach.
Boot/hotplug físico NO comprobados. Tres intentos previos con rollbackrestored;
guardas de listas systemctl corregidas usando shlex, resultado exacto en
CURRENT_STATE. No repetir helpers con backup existente. HomeV4 opt-in0, no
activada: suite ampliada18/19, timeoutV4 pendiente. Nano/sensores diferidos.
Cuota69%5h/41%sem, parar90. Templates/tests/docs locales aún por publicar,
3Linux+verify real249 PASS. Web/infra ajeno intacto. CURRENT_STATE tiene hashes.

HISTÓRICO — UNIDAD LOGOUT — 2026-11-11: fix local revisado y listo para push ordinario.
Owner oculto durante logout rápido; aviso solo si sigue pendiente350ms, sin
recuperación/reintento. Dos tests Qt fallan en original;51Win(4skips)/51Linux
con4nativos PASS. No Core/contrato/captura alterados. Commit/push/CI propios
pendientes; no instalar todavía. SSH68100 traza90s del nodo en cámara5361,
sin read/write, resultado pendiente; dueño mantiene Inicio normal con vídeo.

REANUDADO — 2026-11-11: dueño pide continuar #27 y resolver los reportes.
Cuota inicial2%5h/30%semanal consumido: flujo normal, parar al90%. Prioridad
cortes LED/captura, permisos al arrancar y modal fugaz de logout. SSH68100
Jetson abierto solo diagnóstico, cámara5361/Core798 sin reinicios adicionales.
Arduino/sensores/conexiones siguen diferidos. Pregunta async para dejar Inicio
normal abierto con vídeo; respuesta pendiente. No iniciar otra instalación aún.

HISTÓRICO — CIERRE README — 2026-11-11: tarea terminada, excepción de cuota finalizada.
Publicados Desktopcd99a5c, Web3782797, Mobilea4d2b7d; SHA exactos en CURRENT_STATE.
Guía AI_INTEGRATION_HANDOFF publicada, no YOLO/contrato IA implementados.
22e0995 Package42950908765 y Ecosystem42954058245 SUCCESS; Web3782797
baseline42955205245 SUCCESS. Docs-only Desktop/Mobile no generan CI por filtros.
Sin commits de código pendientes de push, sin despliegue. Web/infra ajeno intacto.
Checkpoint postpush local; no otro push solo para registrarlo. Vuelve flujo normal,
sin reanudar #27 automáticamente. Reportes de cámara y modal siguen pendientes.

HISTÓRICO — EXCEPCIÓN ACOTADA — 2026-11-10: dueño solicita actualizar README de los tres
repos y publicar lo ya probado, sin detener esta tarea por cuota. Solo docs,
handoff IA y verificación/publicación existente; no reanuda desarrollo #27,
hardware ni despliegues. Después vuelve la pausa/regla normal de cuota.
README auditados contra manifiestos/config/código; nueva guía AI_INTEGRATION_HANDOFF
distingue prototipo paralelo de contrato/runtime aún pendientes. No YOLO integrado.
22e0995 Package42950908765 SUCCESS; Ecosystem42951010854 falló solo por pin
Mobile histórico ausente en checkout manual3fc shallow. Repetición42954058245
usa los pins canónicos Web648023b/Mobile196229b, pendiente resultado.
No código local sin publicar; solo MD propios. Web/infra ajeno queda fuera.

REPORTE POSTPAUSA adicional — 2026-11-10: al cerrar sesión del login normal,
aparece fugazmente un modal intermedio; dueño distingue «recuperación» y «cerrar»
sin alcanzar a leerlo completo. Desaparece y abre el login normal inicial.
Anotado en CURRENT_STATE; causa no diagnosticada. Mantener pausa, no corregir aún.

REPORTE POSTPAUSA — 2026-11-10: dueño observa corte cada minuto o menos:
LED físico de cámara se apaga y vuelve a encenderse aproximadamente un segundo
después; el corte también aparece en la aplicación. Causa NO determinada.
Vídeo recuperado no implica estabilidad aceptada. Guardado únicamente; mantener
pausa. Al reanudar correlacionar demanda/autorización/captura, servicio y USB.

PAUSA POR CUOTA — 2026-11-10:90%5h/29%semanal consumido. Contexto guardado;
no iniciar desarrollo, suites, pushes ni despliegues hasta margen restaurado.
22e0995431b429c2f4043a46c85cad1d3a9b73e1 publicado/SHA exacto comprobado.
CI Package42950908765/Ecosystem42951010854 IN_PROGRESS a última consulta;
reanudar verificando resultados propios, sin repetir push. SSH18903 cerrado;
cámara5361/Core798 activos al cierre, dueño confirmó vídeo. Boot persistente y
HomeV4 instalados NO: solo borrador/preparación. Tres MD locales postpush.

HISTÓRICO INMEDIATO — fix22e0995 publicado/SHA remoto comprobado.
Package42950908765/Ecosystem42951010854 IN_PROGRESS para22e0995. No atribuir
CI verde de otro SHA. Solo MD locales postpush, no reenviar solo por documentar.
SSH cerrado; cámara instalada recuperada. Boot persistente pendiente de plan.
Cuota última lectura89%5h/28%sem: no iniciar nuevas unidades; verificar CI mientras
haya margen y guardar/parar al90%. Borrador de boot documentado en SERVICE_PLAN,
no aplicado; exige validar systemd instalado y activación sin cámara antes de
crear candidato instalable. No abrir Nano/sensores; siguen diferidos por dueño.

HISTÓRICO INMEDIATO: checkpoint previo al push de correcciones SOLO tests.
Diff revisado; 73 Linux con pytz2026.5 y 52 Windows PASS. No cambio productivo.
SSH18903 cerrado exit0; no quedan trazas ni comandos remotos activos. Cámara
instalada recuperada y confirmada; arranque persistente pendiente de plan revisado.
Publicar fix en feature/db-v2 y verificar su CI propia, sin desplegar Home V4.

HISTÓRICO INMEDIATO — cámara instalada recuperada; arranque aún pendiente.
Dueño reportó ambos modos sin vídeo en5a74. Traza acotada confirmó openat del
by-id autorizado -> EPERM. Restart SOLO cámara aplicó permisos: PID5361 abre
/dev/video0 y dueño confirmó vídeo; Core798/source905 intacto. No ampliar permisos
ni atribuir arreglo persistente de boot. udev no etiqueta systemd ese video;
preparar seguimiento/order exacto y revisar antes de aplicarlo. SSH18903 ya cerrado;
strace temporal sin instalación en /root/hydrobox-camera-
readtrace-20261110. Observador gráfico ya no necesario. CURRENT_STATE detalles.
6b1fa59 Home publicado, CI Package42946590279/Ecosystem42946590476 FAILURE:
tres fixtures sin _local_ports y barrera de reingreso. Fixes SOLO tests locales,
52Win/52Linux y73Linux con TZpin PASS; pendiente commit/push/CI nueva. Discovery
en imagen sin DB/TZpin falló: no declarar verde. Nueva UI NO instalada.

HISTÓRICO DE LA REANUDACIÓN:
La pausa anterior queda levantada. Conexiones, sensores y Arduino se difieren
hasta que el propietario entregue el inventario; no pedirlo de nuevo ni activarlos.
La cámara normal 5a74 tiene aceptación visual de continuidad y calidad. La prueba
de recuperación con ese perfil está pendiente; hay una pregunta async enviada.
Regresión Qt publicada 5580919; CI 42940115156 SUCCESS en ambas arquitecturas.
Lectura V4/cliente 8bfa34b: CI Package 42942038918/Ecosystem 42942038658 SUCCESS.
9da11e4 opt-in/controller LOCAL. Home local preparado sin publicar: misma shell,
cinco vistas, identidad local explícita y mismo visor/control; no Core/API legacy.
146 Windows,150 Linux y seis E2E sintéticos de UIDs/Gst/Unix/PyAV/Qt PASS.
Default 0 mantiene tabla/V2/V3; no se ha desplegado ni aceptado la nueva UI.
Próximo: revisar diff/checkpoint, publicar los dos commits y su CI, preparar plan
de actualización Core V4/DEB/flag. Deployment requiere revisar ese plan; no tocar
Jetson/SDK/cámara/Core reales sin cubrir el gate. #27 abierta; A19–A21 después.

HISTÓRICO:
PAUSA EXPLÍCITA10nov: dueño confirmó«Ya funciona» enmenú/loginNORMAL con5a74
(continuidad/calidad) ypidióparar hasta restaurar cuota. NOtrabajar/publicar ahora.
CURRENT_STATE registraaceptación parcial ypausa manual; retomar con cuota disponible
ynueva instrucción. No reabrirSSH/reinstalar/resetear. TodosSSH/watchers cerrados.
Aceptaciónnormal ya NOpendiente; recovery conesteperfil/cortes/API/multivisor y#27
siguenpendientes. MDlocales conservar hasta próximocheckpointnormal autorizado.

HISTÓRICO:
STOPCUOTA91%usado5h/14%sem: contexto guardado, NOcommit/push/trabajo nuevo.
5a74 Desktop+camera YAinstalados/resultpassed;10+113hashes/SDKPASS. Cámara15402,
Core5736/current905 ySDK/config intactos. Backup/root/hydrobox-camera-quality-
20261110-5a74bf3 existe: NOrepetirhelper. SSH40454/todoswatchers cerrados exit0.
Dueño puedeabrir DESDEMENÚNORMAL: preguntaGUI decontinuidad/calidad1min enviada,
respuesta PENDIENTE. Noatribuir vídeoaceptado.368 anterior visualRECHAZADO.
HEAD/origin5a74,CI42896651353/42896651487SUCCESS/evidencia9PASS. MDlocalespendientes
porumbral. CURRENT_STATE rutas/hashes/rollback/pendientes. Reanudar con cuota
restaurada+instrucción, sin repetiráprobar deploy ni reutilizar excepciónantigua.

HISTÓRICO:
ACTUAL5a74: publicado/CI42896651353+42896651487 ENPROGRESO; GUI cerrada por dueño.
Helperlocalapply-camera-quality-5a74bf3.py listo/ASTPASS, NOtransferido niaplicado.
DEBARMnuevo pendiente, hashNone enmanifestbloqueahelper. Rollback4ff+camera368.
Instalado todavía368/14766/Desktop4ff/Core5736, visualRECHAZADO porblank/calidad.
NoSSHabiertas, watchers49482/81196 activos. CURRENT_STATE guardaetapa exacta.
Cuota80%5h/13%sem: consultarcada~1min ypararal90 guardandocontexto, sinexcepción.

HISTÓRICO:
ACTUAL10nov: dueño RECHAZA calidad/estabilidad368 (blankcada5–6s/calidadhorrible).
Segundo fix LOCAL: bitrate8000/caps720p30 iguales ydecoderpreservaRGB SOLOal
reemplazar SPS/PPS+IDR completo, condeadlineRGBoriginal sin extensión. Guards
error/stop/expiración/Pframe intactos.35Win/38Linux incl3MainE2E y13Gst PASS.
CURRENT_STATE/diseño registranfallosanteriores ymediciónincompleta deUI. AÚN no
commit/push/CI nuevo niinstalación. Instalado368/14766/Desktop4ff/Core5736.
SSHs cerrados. Próximo publicar/verificarCI yDEBARM+fuente cámara conrollback;
pedir cerrar SOLODesktop antesreinstalar cuando estélisto. Permiso vigente.
Cuota76%5h/12%sem, regla90 sigueactiva; no consumirreservaniusar excepciónvieja.

HISTÓRICO10nov: perfil independiente368923e YA instalado SOLOcámara, resultpassed.
CI Package42892255938 ambas/Ecosystem42892255858 SUCCESS,9pasosverificados.
CámaraPID14766/start52571482262/NRestarts0/active; Core5736/current905 yDesktop4ff/
config/SDK1420 intactos. Backup/root/hydrobox-camera-independent-20261110-368923e
YAexiste: NOrepetirhelper; pre-counters/post-measurement/source.conf/result allí.
Después30s:754AU/38gaps/0esperasIDR/0live-to-wait,CPU49.95%UNnúcleo. Antes:
768AU/33gaps/497esperas/13live-to-wait,CPU49.86%. Decodificador/TTL/colas intactos.
Aceptación VISUAL normal yrecovery todavía pendiente; pregunta async enviada al
dueño para observar1min enMISMAventana. Observador temporal no cambia imágenes.
SSH80550 ytodoswatchers cerrados exit0. CURRENT_STATE detalla evidencia antes
de continuar; no atribuir30fps/piloto ni esperar aprobación de push ordinario.

HISTÓRICO10nov: diagnóstico GUI recogido: en56s/1511AUs hubo70gaps y839esperasIDR,
34transiciones live→wait,0permisos vencidos al llegar. Problema de cadenaH264
con colas1/drop ykeyint30 confirmado; no atribuir USB sin prueba eléctrica.
Fix LOCAL keyint1/SPS-PPS-IDR porAU, sin relajar decoder/TTL/colas/contratos.
Repro anterior38subcasosFAIL;33decoder Windows/Linux+13GstMJPEG/NV12+3MainE2E PASS.
DESKTOP_CAMERA_INDEPENDENT_FRAMES documenta diseño/pruebas/rollback. Próximo
push ordinario/CI propia y release SOLOcámara, preservandoDesktop/Core/SDK.
SSH80550 abierta, app diagnóstica del dueño abierta; fuente instalada aún8cefa42.
CURRENT_STATE para baseline/CI/instalación; no pedir autorización repetida.

HISTÓRICO10nov: dueño confirma vídeo normal al REABRIR, pero parpadea~1s también
recovery; no atribuir cable ni aceptar estabilidad. SSH49385 cerradaexit0, Core5736/
cámara13471 activos sinrestart; kernel1h sin eventosUSB/video. Hipótesisdecoder:
gap>50ms/seqgap invalida hastaIDR (keyint30), cola1/dropAU. Sin fix de producto.
Diagnóstico temporal yaen~/Projects/jetson-camera-cadence-diagnostic.py; pregunta
async pide cerrarapp yejecutarlo en terminalGRÁFICA/loginNORMAL/cámara30seg.
Solo contadores, sin imágenes/credenciales ni captura adicional; reporte600en
~/.local/state/hydrobox/camera-cadence-diagnostic.json. CURRENT_STATE hash/pasos.
Esperar reporte del dueño, no inventar datos ni relajar TTL/resetH264 por intuición.

HISTÓRICO:
ACTUAL 10nov: corrección nosniff8cefa42 DESPLEGADA SOLO cámara, resultpassed.
Package42884590039 SUCCESS ARM/AMD; Ecosystem42884589798 SUCCESS/evidencia9PASS.
113fuentes comparadas, cambia solohttps_local_verifier.py. CámaraPID13471/start
50285344699/NRestarts0/enabled/active; Core5736/start4264704825/current905 intacto.
Desktop4ff/config/SDK1420 conservados, sin cambio servidor ni credenciales.
Backup /root/hydrobox-camera-nosniff-20261110-8cefa42 YAexiste; NOrepetirhelper.
Dueño recibió pregunta async sobre vídeo normal/reconexión; aceptación pendiente.
No atribuir vídeo por active: lectura posterior tenía0fd video, app abierta o
cerrada no confirmada. SSH83524/28327 ywatchers cerrados exit0.
CURRENT_STATE para resultados antes continuar; esperar prueba GUI del dueño.

HISTÓRICO 10nov: dueño probó loginNORMAL y reportó «Sin imagen autorizada».
Diagnóstico: MEDIA2 hello válido y HTTP POST201/200 del proveedor; respuesta real
duplica X-Content-Type-Options: nosniff por Laravel+Nginx. Parser4ff rechazaba
cualquier cabecera duplicada. Fix local acepta SOLO nosniff idéntico repetido;
framing/content-type/conflictos/otros duplicados siguen fallando, TLS/TTL intactos.
Repro nuevo falló antes;28Linux incluidos5TLSreales PASS y28Windows/12skips PASS.
Próximo publicar/verificar CI propia y release SOLOcámara corregida con rollback,
sin reinstalar Desktop ni tocar Core/SDK/password/DB. Permiso de corrección dentro
del despliegue y pruebas vigente; no pedir de nuevo ni atribuir vídeo todavía.
SSHJetson83524 yVM28327 abiertas para diagnóstico; CURRENT_STATE exacto.

HISTÓRICO 10nov: despliegue autorizado de cámara nativa normal COMPLETADO técnicamente.
Backend Web648 healthy/Core12, Desktop y fuente SOLO cámara4ff instalados.
Jetson cámaraPID12797 enabled/active; CorePID5736/start4264704825/current905
sin cambios. SDK1420 archivos y launcher preservados, nueve hashes Desktop PASS.
Backup Jetson final /root/hydrobox-native-camera-20261110-4ff1446-r2 resultpassed.
Primer intento APT falló ANTES de desempaquetar; backup sin-r2 conserva incidente.
R2 usó dpkg local con Depends iguales; no descargas/migraciones/secretos nuevos.
NO repetir helpers: consultar CURRENT_STATE/resultados antes de cualquier acción.
Aceptación humana loginNORMAL/vídeo PENDIENTE, pregunta async enviada; no asumirla.
Core/recovery/DeviceAllow/SDK/password conservados. Web/Mobile remoto y Nano/HIL
pendientes; #27 abierta, A19–A21 siguen después Desktop. SSH38240 cerrada exit0.
Cuota restaurada; parada previa levantada por «Puedes continuar» del dueño.

HISTÓRICO STOPCUOTA10nov:90%5h/57%semanalusado; contexto guardado, sin commit/push nuevos.
Backend648 YA instalado yverificadohealthy/Core12/403inválido, DBPID1222igual;
backup/root/hydrobox-native-camera-20261110-4ff1446 resultpassed, NO repetirhelper.
TODOSSSH/watchers cerrados. Jetson AÚN f499/7f/905 intacta ysintransferir4ff.
Próximohelper/aplicarJetson+aceptaciónnormal; permisoDEPLOY/SSH YAaceptado, no pedir
de nuevo. CURRENT_STATEcontiene hashes64corregidosyjsonerratasv1bundle/preflight.
HEADa4f docs/4ffcódigoCIambasSUCCESS.3MDlocalespendientes porumbral; reanudar
concuota disponible y nueva instrucción. No secretos guardados/SDK/Core cambiados.

HISTÓRICO ACTUAL10nov: DEPLOY AUTORIZADO «Sí, aplica el plan verificado». VMSSH3361ABIERTA,
helper /home/hydrobox/apply-normal-camera-vm-4ff1446.py corriendo stageBUILD,
backup/root/hydrobox-native-camera-20261110-4ff1446 YAexiste, NOrepetirhelper.
CURRENT_STATEhashes corregidos/result/logs. Jetson intacta, faltaactualizarla.
Cuota86%5h/56%semanal: terminar faseVM segura, comprobar yparar si>=90. No pedir
otra aprobación despliegue ni exportarcontraseñas/keys. CI4ff todaSUCCESS.

HISTÓRICO ACTUAL10nov:4ff1446 TODACIverde Package42873569186 ambos/Ecosystem42873569252,
evidenciadescargada9checksPASS. Bundle4ff local29679558bytes/hash5517e647... y
planconcretoincluyendo preflight/rollback/reinstall listos; NO instalado. SSHs
CERRADAS, Core/SDK/password intactos. CURRENT_STATE exacto. Próximopublicardocs
plan/inventario y pedir aprobación DEPLOY específica; no asumirla por claveSSH.

HISTÓRICO ACTUAL10nov: inventarioSOLOLECTURA VM/Jetson terminado, SSH61715/52813 CERRADAS0.
Core5736/905 y cámara8148/7f intactos. Package4ff CI42873569186 SUCCESS ambos,
ARMdeb9hashes comparadosPASS. Ecosystem42873569252 sigueen spine, aúnnoverdefinal.
Planconcreto actualizadoen DEPLOYMENT_PLAN, bundlefuentes/PHP/DEB sininstalar.
CURRENT_STATE hashes/rutas; NOcredencialesguardadas, NOdeploy/red/Coresdkcambiados.
Próximo recogerCI y plan/bundleantes solicitaraprobaciónDEPLOY; SSHacceso resuelto.

HISTÓRICO ACTUAL10nov:4ff1446 Package42873569186 SUCCESS ambos, Ecosystem42873569252 enspine;
roles/Gst/Laravelreal PASS. INVENTARIO SOLOLECTURA VMSSH61715 ABIERTA autenticada,
sin deploy/cambiossecretos/red. C02activo fuenteWeb8e1dc coincidehashes, proveedor
ausente; CURRENT_STATE rutas/hashes/CI. No repetirautorizarSSH ni exportarkeys.
Falta Jetsoninventario/bundle/planconcreto+permisoDEPLOY. Core/SDK/password intactos.

HISTÓRICO ACTUAL10nov: Consumer4ff1446 publicado origin/feature/db-v2 y remotoSHA verificado;
CIpropia primera consulta[] todavía pendiente. Ver CURRENT_STATE/logs antesde
atribuir verde/descargarbundle. No deploy/red/SDK/Core/password. PreguntaSSH
publickey pendiente al dueño para preflight; no claves copiadas niSSH abiertas.

HISTÓRICO ACTUAL10nov: Consumer normal-local LOCAL verificado;2339Desktop y1176Edge por
plataforma PASS,3E2Enativos/4TLS/2Laravelreal-Python y57focales finales PASS.
Código/docs/templates/workflows listos sincommit aún; CURRENT_STATE logs exactos.
Próximo commit/push ordinario/CI propia, luego bundle/preflight/permiso deploy.
SSH BatchMode VM falló publickey: sincomando remoto ni claves copiadas. NoSSH
abiertas. NOdeploy/red/credenciales/hardware con permiso local. Historial abajo.

HISTÓRICO ACTUAL10nov: reanudado con cuota disponible. Web648023b CI42808961717 SUCCESS.
Consumidor normal-local MEDIA2/HTTPS/native/Home YA local;17Desktopfocales y
3E2ELinux Main/H264/PyAV/Qt PASS. Regresiones completas en curso, consultar
CURRENT_STATE para sesiones/logs antes de repetir. No deploy/red/SSH/secretos;
no pedir aprobación local otra vez ni cambiar Core/password/SDK. Historial abajo.

HISTÓRICO STOPCUOTA10nov:90%usado5h/42%semanal, contexto guardado. Web648023b publicado,
CI42808961717 in_progress (no verde atribuible aún).881Laravel/66focales PASS.
Autorización diseño local SIGUE vigente. Próximo verificarCI y despuésMEDIA2/
HTTPS/receptor/Home; aún sin consumidor ni deploy. No repetir permiso ni tocar
masterpassword/Core/redreal. DocsDesktop locales sincommit; Web/infra ajeno intacto.

ACTUAL normal-local10nov: DISEÑOAPROBADO explícitamente para implementación local,
pruebas y pushes ordinarios; NOdeploy/red/secretos. No repetir autorización.
ProveedorWeb opt-in preparado,66focales PASS, suitecompleta pendiente. Contrato
Web/docs/api/LOCAL_CAMERA_GRANTS.md; MEDIA2/receptor/Home pendientes. CURRENT_STATE.

ACTUAL normal-local10nov: dueño solicita continuar y acepta pausar visor normal
si API no verifica, ofreciendo recovery explícita (DEC-103 funcional accepted).
DESKTOP_NORMAL_LOCAL_CAMERA_DESIGN concreto preparado; autorización async de su
nueva fronteraauth/HTTPS PENDIENTE. Esperar antes implementación; nada desplegado.
CURRENT_STATE exacto. Mantener Core sinred/restart y password existente intacto.

ACTUAL layout10nov: f499603 publicado/CI42803185834 SUCCESS ambosarches y DEB
YA instalado en Jetson. Tabla ajustada a filas, vídeo alineado arriba y headers
legibles.6hashes/SDKreal PASS, config/API/local/launcher/password conservados.
CorePID5736/cámara8148 SINrestart; dueño YA CONFIRMÓ ambas correcciones y vídeo.
Cámara NATIVA también con loginAPI NORMAL es requisito registrado en #27 y
DESKTOP_NORMAL_LOCAL_CAMERA_AUDIT, TODAVÍA no implementado. No suplantar sesión
de recuperación ni pedir su password como atajo. CURRENT_STATE exacto.

ACTUAL cámara local aceptada10nov: dueño confirmó vídeo vivo, cierre/reentrada
y reconexión automática MISMA sesión tras restart SOLOcámara. Enabled/active
PID8148/NRestarts0; CorePID5736/fuente905 sin restart. No password/SDK/.deb
nuevos ni Nano/MQTT/actuadores/relay. A15 PARCIAL, no offline/piloto completo.
CURRENT_STATE y matriz actualizados; conservar incidenteQt CI abierto.

ACTUAL NV12 Jetson10nov: SHA7fdfdfa publicado, Package42793586642 SUCCESS ambas,
Ecosystem42793586544 attempt2 SUCCESS9pasos (attempt1 Qt timeout conservado,
causa NO demostrada ni corregida). Camera release7fdfdfa SOLO mediante source.conf;
Corecurrent905/PID5736/NRestarts0 intactos, SDK/.deb2dc/password/config conservados.
HelperYAejecutado una vez: /root/hydrobox-camera-nv12-20261110 existe, NOrepetir.
Cámara activePID7837/NRestarts0, NV12 explícito, MEDIA992:994750/660; disabled
hasta aceptación. PreguntaGUI async enviada, vídeo humano PENDIENTE. SSH19978
abierta. CURRENT_STATE exacto. No pedir permiso físico otra vez niresetpassword.
# HydroBox Desktop — Continuidad para agentes

Edge local YA instalado/activo en Jetson por autorización actual: UID993/GID993,
grupo lector994, transports disabled, SQLite privado. Dueño YA estableció contraseña
local; statusprovisionedtrue. API+local Desktop válidos, backup600, sin cámara.
Dueño reportó fallo GUI al acceder (Enter/clic), ventana detrás y arrastre.
Fix local: TitleBar sin autoDefault, Acceder default, dueño oculto antes forma,
login compacto y botón «Recuperación local». 2318 no-DB Windows PASS; Linux
snapshot incompleto se corrige en harness,206 finales/módulos afectados PASS.
No atribuir Linux2318 verde. Render6 revisado. Fix2dcf4c3 publicado; Package
42760885560 SUCCESS ambas arquitecturas, ARM2150/90SDK/8E2E. YA instalado SOLO
Desktop en Jetson;6hashes PASS, API/local/launcher/SDK y Edge intactos. Rollbackd8
conservado. ACTUAL10nov: dueño CONFIRMÓ ingreso local tras reinicio completo;
abre tabla sensores/actuadores. UX final requerida es MISMA interfaz habitual con
Inicio/Sensores/Actuadores/Automatizaciones/Reglas compatibles; tabla provisional.
Posponer integración visual hasta cierre bloque offline de ESTA#27; no después
issue ni adelantar A19–A21. Mantener contratos/permisos locales, sin edición
central offline implícita. REQUIREMENTS/MATRIX/PROGRESS/CURRENT_STATE actualizados.
No repetir password/reset/reinicio por fallo anterior; no hardware aceptado.
Los datos de grupos siguientes son HISTÓRICOS (previos al reinicio confirmado).
Dueño había aceptado visual pero login daba untrusted.
SSH8211 verificó socket993/994750/660 y cliente instalado sin login PASS; GNOME
7411/user-manager4159 siguen SIN994, SSH nueva sí. Varias sesiones mantienen
permisos viejos pese logout. Pedida REINICIAR Jetson por dueño guardando trabajo;
NO reinicio por agente ni password/reset/chmod/SDK/reinstalación. Tras respuesta,
verificar grupos gráficos/Edge/peer y aceptación GUI. CURRENT_STATE exacto. Ecosystem42760885318 SUCCESS9pasos; evidencia por SHA descargada. No repetir instalación ni password; CURRENT_STATE exacto.
Ingreso/tabla GUI aceptados por dueño10nov; interfaz habitual offline y capacidades físicas pendientes. #27 body actualizado/verificado OPEN; CURRENT_STATE exacto.
No repetir init/rotate ni pedir contraseña. API Desktop/SDK/launcher intactos.
PID1 real exigió corregir SGID y admin RuntimeDirectory: lector0750 grupo primario,
admin /run/hydrobox-edge-admin/private/admin.sock con subdir0700. Mantener
RestrictSUIDSGID=yes. Fix9ff2e9d publicado/CI42741848894 SUCCESS;
CURRENT_STATE conserva evidencias, backups y pregunta GUI async pendiente; SSH5951 cerrada.

ReanudaciónNV12: cuota restaurada y permiso anteriorvigente. Selector
CAPTURE_FORMAT=mjpeg|nv12(defaultmjpeg), grafosestáticos, sincambiarcontratos.
37focalesLinux PASS17.774s;1149Edge Windows126.592s/Linux77.836s PASS.
Próximo publish/CI y release rootowned SOLOcámara mediante drop-inPYTHONPATH,
Corecurrent905 sigueactivo sinrestart. SSH19978 abierta, cámara parada y sin
override diagnóstico. No password/SDK/.deb/grupos ni permisosnuevos. Consultar
CURRENT_STATE paraSHA/CIydeploy; contexto operativoanterior abajoeshistórico.

ACTUAL cámara10nov: instalación/prueba autorizadas y aplicadas. UID992, authCore,
configDesktop listos; fuente905/.deb2dc/SDK intactos y password preservada.
GUI mostró sinimagen: MJPEG MMAPsize1092266<negociado1638400(Gst1.20). V4L2nativo
3cuadros720p30 PASS mismoUID/sandbox, USB5000M. NV12real720p30 anunciado: MISMO
backend/Gstpipeline con SOLOentradaNV12 produce H26423870bytes PASS(1cuadro).
No previewhumano ni30fps sostenido. Integrarfix probado/repositorio/CI después,
NO parchear srcinstalado ni debilitar permisos/GPU/SDK. Diagnósticoruntimeoverride
se RETIRA; cámara PARADA/DISABLED por defectoMJPEGfallido, EdgeACTIVE/credencial
intacta. SSH57002 se cierra. Autorización física SIGUE vigente; no pedir otra vez.
CURRENT_STATE detalla todo. STOP CUOTA confirmado90%usado5h(10%resta), semanal28%; contexto guardado, SSH57002 cerradaexit0/override retirado/cámara inactive-disabled/Edgeactive. No códigoNV12 parcial. Consultar cuotas al reanudar.

Cámara10nov: candidato FINALc547b1d publicado/CI42768827632 SUCCESS9pasos;
unit+sysusers+DeviceAllow puntual sin runtime Python cambiado. Fallos previos
8971(snapd ajeno)/5fc(checkoutprivado) corregidos SOLOfixtures;24focalesLinux
PASS14.152s y2unitscheckoutprivado PASS0.448s; pipelinefinalverde.111 hashes
RuntimeJetson iguales a905 instalado; no actualizarCore source/.deb/SDK/password.
Bundle .artifacts/camera-local-service-c547b1d.zip con CIverde/manifiesto listo.
PREGUNTA ASYNC de permiso deployment/hardware ENVIADA: instalar cámaraUIDnuevo,
unit+by-idMXBrio705, auth mismoCore/restartUNAvez, dosvarsDesktop/startlocal.
RESPUESTA10nov: SÍ instalar/probar cámara local. Autorización específica vigente,
NO volver a solicitarla. SSH57002 abierta; preparehelper en curso, consultar
CURRENT_STATE antes de repetir; stagebackup exclusivo impide reaplicación ciega.
Plan revisable
DESKTOP_LOCAL_CAMERA_SERVICE_PLAN.md. ACTUAL cámaraINSTALADA autorizada: UID992 nologin, unit+by-id puntual,
authCore+configDesktop, Edge restartUNAvez/generationpreservada. Cámaraactiveidle
PID5749, MEDIA/auth750/660, NO enable todavía ni vídeo humano confirmado.
Pregunta GUIenviada, SSH57002 abierta para observar. No reejecutar helper(stage
backup existe), resetearpassword ni reinstalarSDK/source. CURRENT_STATEexacto.
Nada de Nano/actuadores/relayWebMobile activado. SSHs previas cerradas. GNOMEgroup994 y Edgearranque real comprobados. CURRENT_STATE exacto.

Servicio local en preparación9nov: CLI --run-local-recovery reutiliza mismo
Core/store/IPC con tres transports disabled y admisión antes SQLite (Linux,
no root, UID lector separado, sin fake/DB alternativa; auth cámara opcional). Plantillas
único hydrobox-edge.service no instaladas, sin cámara/serial/credencial real.
DESKTOP_LOCAL_SERVICE_PREPARATION y CURRENT_STATE guardan pruebas/CI y próximo.
No confundir este perfil read-only de preparación con cultivo offline activo.

Intervención9nov autorizada: VM/Jetson unidas, DNSJetson true/VMfalse. Política
central HTTPS acotada aplicada por dueño; TLS real desde Jetson PASS200Core12,
401me/422login vacío/200login sin-k. Admin+membresía creados y contraseña YA
establecida por dueño, verificada por versión de cuenta y token de reset
consumido. No reemitir/leer enlace inicial ni pedirpassword; ya no es utilizable.
DesktopAPI configurado0600/site autorizado, backupperuser y launcher con SDK
existente; summaryapi=valid/local=absent. Dueño CONFIRMÓ login Desktop y cambio
de cultivo vía API; no implica cámara/Edge/Nano físico ni toda la aceptación. No repetirbootstrap/secretos/update-app-url/instalador
Nginx inicial. CURRENT_STATE tiene fuentes/rollbacks/pendientes y estadoactual.

Producción sin API/local selecciona ventana compartida Configuración pendiente,
sin construir Core/API/Home ni sesión/órdenes; compatibility legacy solo con
development explícito sin settings.121 focales Windows finales exit0 y Linux,
render Ubuntu100/125 sin recortes. Invalid settings siguen fail-closed y rutas
API/local válidas intactas. DESKTOP_UNCONFIGURED_STARTUP/CURRENT_STATE para CI.
Jetson SDK13 wheels PASS real; foto9nov confirmó GUI d8afdc3 sinconfig. Ahora
API válida y launcher de usuario ya configurados; no reinstalar SDK/paquete.
Cámara física/recuperación local y cierre GUI del usuario siguen pendientes.
Servidor privado Laravel/MariaDB11.4/Core12/Nginx verificado HTTPS desde Jetson;
intervención VM/Jetson autorizada en este alcance. No activar hardware ni asumir
publicación pública Web/Mobile por este acceso privado.

Fixture Gst carga GI en worker real, no antes de asyncio. READY3s conserva
semántica listener; barrera prueba telemetría cero sin bloquearse mientras espera
carga; primer cuadro frío10s separado de expiración<=1s intacta.19 locales PASS
14.637s, solo tests. Padre0f20947 preflight instalado ARM/AMD PASS pero package
ARM falló READY; no ocultar ni entregar kit de ese run fallido. CI propia y kit
final deben verificarse por SHA en CURRENT_STATE; Jetson no instalado.

Jetson reportó Python3.10.12/glibc2.35 y fkppl UID/GID1000; no repetir consultas.
Candidato prepara receptor opcional aislado usando PYTHONPATH del launcher YA
existente; activar venv no cambia /usr/bin/python3. Verificador instalado decodifica
fixture1280x720 sin Edge/captura/red/DB; lock ARM64 con13 hashes sin cambiar pins.
Guía DESKTOP_JETSON_RECEIVER_PREPARATION y CURRENT_STATE registran pruebas/CI.
No se instaló Jetson ni se asignaron roles de servicios; Nano/HIL siguen gated.

Fixture Gst vivo integrado sin hardware:19 finales PASS11.865s y39 guards PASS.
Main sin API muestra1280×720 por mismo auth/MEDIA/PyAV/Qt, una captura y cleanup
local sin parar Core. Package CI opt-in en ambas arquitecturas; dependencias
solo runner, .deb sin captura. No código producto ni despliegue/aceptación Jetson.
CURRENT_STATE registra SHA/CI propias; antes de activar falta inventario y roles.

Aceptación adicional sin API/reinicio Core: dos nuevos casos nativos, siete
finales PASS13.507s. Credencial/telemetría persisten en mismo SQLite; sesión/grants
no reviven, RGB/password se limpian y requieren login explícito. Valor cero vivo
válido; salir no detiene captura/publicador remoto SIMULADO ni Core. Solo tests,
no código producto/contrato. CI propia y siguiente fuente Gst sintética viva en
CURRENT_STATE. Nano/Jetson/HIL siguen gated; A19–A21 después Desktop.

CameraAssembly preparada opt-in en proceso cámara existente: ports explícitos,
constructor sin I/O; CameraConfig pide MEDIA/viewer UIDs/auth/Core UID completos.
Arranque/fallo local aislado/stop/cancel repetido drenan runtime+MEDIA/auth.1124
Edge enumeradas/plataforma PASS y5 nativos Linux Qt/PyAV PASS, incluido Core
compuesto→cámaraUID distinto→Desktop. Cerrar UI no cambia fuente/publicador remoto
SIMULADO y deja serial/otro lector. CLI físico sigue gated. Matriz A13–A18 puesta
al día sin cerrar aceptación; A19–A21 después Desktop. Diseño PROCESS_COMPOSITION
/CURRENT_STATE para CI propia y timeout previo documentado sin causa afirmada.

Core compone permiso local de cámara SOLO opt-in: nuevo par auth socket/UID
requiere readers explícitos/roles y directorios separados. LocalReadWorker crea
autoridad sobre MISMO access/store/scope; callback admin la inicia al provisionar.
Fallo auth aislado, cleanup drena todos antes de store, cancel/start-stop cubiertos.
15 casos nuevos (3 LinuxUID real) y suite1111 enumerada; ver resultados finales/CI
en CURRENT_STATE. Sin settings reales/Jetson/SQLite nuevo. Proceso cámara/MEDIA
composición aún pendiente. DESKTOP_LOCAL_CAMERA_CORE_COMPOSITION.md.

Vista local opcional preparada: LocalReadConfig selecciona IPC3 SOLO con socket/
UID cámara explícitos y separados. LocalCameraPlayback usa ticket de MISMA sesión,
reconecta sin Actualizar/login extra,50ms Qt/100ms reserva RGB y gate tras escalado.
Main espera limpieza nativa sin bloquear sensores.210 focales/plataforma y22
finales PASS;4 E2E Linux real Core→UID cámara→Qt/PyAV PASS con vídeo sintético,
outage/restart automático sin otro login. Sin composición productiva/Jetson.
DESKTOP_LOCAL_CAMERA_PREVIEW.md/CURRENT_STATE; validar CI propia tras publicación.

Consumidor MEDIA Desktop preparado opt-in: cliente IPC3 comparte login/conexión
original, ticket separado; receptor Unix con peer/boot/scope y deadline absoluto,
un worker/PyAV y mailbox RGB que vence aun sin progreso nativo. Stop no cierra la
sesión humana/captura/remoto. 152 focales Linux,151 Windows+51 tras fix,3 E2E nativos
Linux PASS;1095 Edge/plataforma PASS con skips previstos. Paquete temporal probado,
no instalado. Default IPC2/UI/runtime siguen sin activar; reconexión y composición
pendientes. Ver DESKTOP_LOCAL_CAMERA_RECEIVER.md/CURRENT_STATE y CI propia.

Productor MEDIA preparado opt-in en cámara: UnixLocalMediaServer implementa
LocalPreview,4 streams/1 AU pendiente cada uno y auth separado500ms/1s; no espera
I/O en offer. Core→cámara UID distinto transporta H264 sintético por socket real,
logout/replay/outage/restart y lector atascado probados.1092 Edge por plataforma
PASS con skips previstos. NO compuesto CLI/runtime, sin receiver/UI/HIL todavía.
Ver DESKTOP_LOCAL_CAMERA_MEDIA_PRODUCER.md/CURRENT_STATE y su CI propia.

Framing local puro preparado, aún sin transporte: prefix4/header512/payload2MiB,
scope/boot y deadline monotónico ABSOLUTO<=1s del mismo host/time namespace.
Revalida tras payload;39 focales Windows/Linux PASS. No autoriza captura ni acredita
borrado E2E. Ver DESKTOP_LOCAL_CAMERA_MEDIA_DESIGN.md/CURRENT_STATE antes de componer.

Cliente async cámara→Core preparado: verifica filesystem/inode/peer antes de
ticket, RPC total250ms y lease desde INICIO+TTL<=1s, una consulta/sin cola/retry.
Close invalida y drena propia consulta. Falta media/renovador500ms/cliente3/UI/
composición. No atribuir cota de IMAGEN1s a este cliente solo. Evidencia/CI propia
en CURRENT_STATE y DESKTOP_LOCAL_CAMERA_AUTH_CLIENT.md.

Contratos/adapters camera-auth1 e IPC3 preparados opt-in: solo autoridad explícita
habilita3; IPC1/2 intactos. Auth Unix reutiliza endpoint, un UID servicio distinto
de viewers y capacidad separada4 humanos+1 servicio. No compuesto/configurado;
cliente3/auth/media/UI todavía pendientes. Pruebas/CI propias en CURRENT_STATE y
DESKTOP_LOCAL_CAMERA_AUTH_IPC.md. No confundir permiso socket con vídeo E2E1s.

Autorización de cámara local: DEC-102 aceptada (500ms/1s). Modelo preparado en
LocalCameraAuthority: cuatro slots efímeros hash, ticket5s de un uso y lease<=1s
ligados a sesión/canal originales, UID y scope; no control de actuadores. Todavía
sin wire/listener/CLI/UI compuestos ni hardware. Ver diseño/CURRENT_STATE antes
de integrar: IPC1/2 permanecen cerrados, cámara no recibe bearer humano/SQLite.

## Autonomía vigente — autorización2026-11-04

El usuario autorizó trabajo continuo y push ordinario sin confirmar cada
checkpoint: Desktop origin/feature-valencia; Web/Mobile origin/feature-valencia,
solo dentro de la tarea vigente y con pruebas/revisión/contexto por publicación.
Consultar cuota real5h/semanal y parar si alguna queda en10% o menos. La orden
«para» exige checkpoint seguro y pausa hasta nueva instrucción de continuar.
No detenerse solo por terminar subfase/CI o tener un push ordinario listo.
Detalles y excepciones: Desktop/docs/project/CODEX_AUTONOMOUS_POLICY.md desde
la raíz del workspace (en Desktop: docs/project/CODEX_AUTONOMOUS_POLICY.md).
Esta autorización satisface las menciones genéricas de «push con autorización»
de este archivo; no autoriza force push, merge/deploy, secretos, hardware o
cambios incompatibles fuera de su gate. No crear agentes/threads adicionales
por esta política ni prometer ejecución tras apagar/suspender la laptop.

## Inicio obligatorio de cada sesión

1. Leer `docs/project/CURRENT_STATE.md`.
2. Leer `docs/project/DECISIONS.md`.
3. Consultar `docs/project/ROADMAP.md`.
4. Consultar `docs/project/ARCHITECTURE.md`.
5. Consultar `docs/project/PROJECT_CONTEXT.md` cuando se necesite contexto amplio.
6. Ejecutar `git status --short`.
7. Ejecutar `git branch --show-current`.
8. Ejecutar `git log -5 --oneline --decorate`.
9. Preservar todos los cambios locales del usuario.
10. Continuar desde el punto exacto de `CURRENT_STATE.md`, contrastándolo con Git/código real.
11. Actualizar `CURRENT_STATE.md` al cerrar una etapa importante.

Si Git/código contradice la documentación, el repositorio describe el presente: documentar la discrepancia antes de modificar y no resolverla silenciosamente.

## Flujo obligatorio

```text
AUDIT → DESIGN → IMPLEMENT → TEST → VERIFY → COMMIT → CHECKPOINT → AUTHORIZED PUSH → CI → CONTINUE
```

No hacer commit ni push sin el alcance/autorización correspondiente. No ejecutar migraciones destructivas ni borrar cambios locales. Revisar diff y staging explícito; nunca asumir que `git add .` es seguro.

## Historial de descartes por política — 2026-11-06

Web8e1dc41 receptor Sync2/Core12 publicado y CI SUCCESS. Productor local en mismos
planner/journal/outbox/Sync verificado856 Edge por plataforma; variante cerrada
por razón, acción/proof/tiempo originales y autoridad causal antes del LIMIT.
SQLite14/Core12 intactos; no comando/ACK físico ni otra API/cola/worker. Runner
preparado publicado ec22f3c/CI SUCCESS aún sin composición global. Ver diseño
DESKTOP_CALENDAR_POLICY_SYNC_DESIGN.md y CURRENT_STATE para SHA/CI propia y siguiente.
Retención30d confirmados/nunca pendientes permanece requisito no implementado.

## Calendarios compuestos localmente — 2026-11-07

Feed/tick en tareas EXISTENTES: smart-rule-feed descarga ambos catálogos, UTC de
recepción tras última página; CommandRecoveryWorker llama runner hasta1Hz con
link listo/recovery anterior terminado. 869 Edge/plataforma PASS, misma cantidad
de tareas. Flujo offline/restart simulado sin COMMAND duplicado ni ACK inventado.
Serial real/HIL y aislamiento de fallo remoto permanente antes de aceptación
siguen pendientes. Ver DESKTOP_CALENDAR_RUNTIME_COMPOSITION.md y CURRENT_STATE.

## Aislamiento remoto preparado — 2026-11-07

Solo PermanentAdapterError API/MQTT/Synch/feeds queda contenido con diagnóstico
y pendientes conservados; núcleo local sigue ready/degraded_remote. Supervisor
serial conserva default fatal; store/cleanup/Protocol/Conflict/bugs NO se absorben.
877 Edge/plataforma PASS. Close usa primitivo de cancelación existente y mismo
límite. Ver DESKTOP_REMOTE_FAILURE_ISOLATION.md; clasificar protocolo remoto vs
local aún pendiente antes de aceptación. No nuevas tareas ni contratos/SQL.

## Respuestas remotas y datos locales — 2026-11-07

RemoteProtocolViolation conserva validación cerrada con backoff automático SOLO
para HTTP/feeds recibidos. Pure request/scope/cache local/StoreError/bugs conservan
fallo crítico. Helper validate_remote_value nunca envuelve store ni solicitudes.
Health muestra fallo hasta respuesta válida, no lo limpia durante idle sin recibo.
887 Edge/plataforma PASS; wire/Core12/SQLite14/locks/tareas intactos. Ver
DESKTOP_REMOTE_PROTOCOL_BOUNDARY.md y CURRENT_STATE para publicación/CI propia.
Retención30d aún no implementada: sent sin receipt no es confirmado, terminal_at
es fecha original Core; mantener pendiente y prueba causal/recuperación activa.

## Transporte serial preparado — 2026-11-08

PySerialTransport Linux preparado/validado PTY,950 Edge enumeradas por plataforma
con skips esperados. No activado/composición: pyserial sigue rechazado en CLI.
No escoger puerto/perfil DTR/RTS ni conectar hardware sin gate explícito. Un
os.write no bloqueante tras guarda sin cola adicional; partial/EAGAIN inciertos.
Ver DESKTOP_NATIVE_SERIAL_TRANSPORT.md y CURRENT_STATE para SHA/CI propia.

## Stack y límites actuales

CameraRuntime.run ya no duerme intervalo HTTP entre cuadros; poll monotónico
limitado, misma consulta/publicación acotadas y captura única. Stop/demanda tras
open/read y ownership de recurso hasta close confirmado.993 Edge enumeradas por
plataforma PASS y11 Gst1.20 sintéticos PASS; sin activar CLI/hardware/auth/media.
Consultar DESKTOP_CAMERA_RUNTIME_CADENCE.md/CURRENT_STATE para CI y siguiente.

Decoder local de cámara preparado sin composición: services/camera_local_decoder
usa PyAV16.1.0 opcional existente y mailbox RGB compartido, sin captura/otro
listener/autenticación. Fixture sintética GStreamer1.20/35AU, hash PIPELINE,
95 regresiones Windows/Linux PASS. No habilitar cámara por esta preparación ni
confundir poll1s/2s de CameraRuntime con30fps. Auth/transporte/composición/HIL
pendientes; evidencia/CI propia en CURRENT_STATE y DESKTOP_LOCAL_CAMERA_DECODER.

Retención de telemetría compuesta LOCALMENTE en SyncWorker existente con gate de
lectura systemd, UTC/monotónico y lote pequeño bajo writer físico desocupado.
Sin otra tarea/DB/esquema, sin desplegar en Jetson. Reloj incierto retiene, no
detiene cultivo/cámara. Inventario recibido Nano sin variante/sketch y placa NO
disponible al operador; HIL espera, no pedir comandos USB repetidos ni elegir
perfil/flashear. Pruebas/publicación/CI reales en CURRENT_STATE y
DESKTOP_RETENTION_RUNTIME.md; #27 abierta.

- Python 3.10 + PyQt5; usar `./.venv/Scripts/python.exe` en Windows o el venv 3.10 del proyecto, no Python global.
- MariaDB 10.6; DB v2 canónica `hydrobox`; fuente de verdad SQL en `database/`.
- Domains 1–7 están implementados sobre DB v2; el Core canónico está en schema
  version 12 (Sync v2/omisiones temporizadas; ingreso físico v2 integrado con peer simulado). Una DB DEV existente puede permanecer en una versión anterior hasta
  aplicar sus migrations de forma explícita y no destructiva.
- HD-016 añade alertas durables y ACK humano. `open`, `acknowledged` y
  `resolved` son estados distintos; ACK humano no resuelve ni equivale a ACK
  físico. Web usa identidad `api_user`/`api_uuid`, no IDs numéricos Core.
- Domain 7 Automation y la retirada del scheduler legacy terminaron en `04b8eb3`; la fase actual se consulta siempre en `docs/project/CURRENT_STATE.md`.
- `models/hardware_thread.py` es LEGACY/inactivo: conserva serial, PoolKit/GPIO y
  dosing state machine solo como referencia transicional; `main.py`, Views y
  Services ya no lo importan ni ejecutan.
- Views presentan; repositories persisten; services aplican dominio; Edge/Firmware ejecutan lo físico.
- Edge SQLite v16 es independiente de Core v12: historial/recibos de autoridad
  en inbox/outbox/Sync existentes. La procedencia local_recovery histórica sola
  NO permite envío o recuperación física. Admisión local autenticada interna
  preparada en el mismo coordinador: solo set_state reversible; registro/autoridad/
  hold/intento atómicos dentro del escritor. Recuperación de esas admisiones
  exclusivamente QUERY, nunca COMMAND. Temporizador/devolución causal integrados
  en el worker existente, con ancla monotónica en journal, época de arranque y
  resto UTC original después de otro arranque. Reglas reevalúan nueva generación.
  IPC v2/cliente/UI compuestos localmente en el MISMO socket/acceso/coordinador:
  solo set_state fan/led_lamp/water_pump con scope explícito, estado pendiente y
  consulta READ después de respuesta perdida, sin reenvío automático. V1 conserva
  grant/shape read-only; canal fija versión. Desktop nuevo requiere Edge v2, sin
  downgrade/replay de contraseña. EOF antes de admitir revoca; después drena sin
  OFF. No activar hardware por metadata. Ver DEC-095,
  DESKTOP_LOCAL_CONTROL_IPC.md y DESKTOP_LOCAL_AUTHORITY_TIMER.md.
- El inbox MQTT/HTTPS integra recepción v2 con precondición original y rechazo/
  expiración terminal durable; conecta submit_fenced por UUID del inbox, NO al
  ingreso físico v1 que perdería la precondición. Referencia original, guarda
  dentro del escritor, admisión/intento atómicos; tras incertidumbre solo QUERY
  si cambia autoridad. V1 remoto excluido para actuadores reversibles con cabeza
  de autoridad, incluso con otro UUID. Sin adapter físico real, WRITE humano ni
  despliegue por esta integración. Ver DESKTOP_FENCED_PHYSICAL_ADMISSION.md.
  Productor local command.rejected
  implementado en el mismo inbox/journal/outbox/Sync; recupera terminales antiguos
  desde la decisión original, nunca desde la cabeza/reloj actuales. Core10/receptor
  compatibles primero; ese productor no exige schema adicional. Evidencia corrupta falla explícitamente.
- Cámara: CameraRuntime prepara captura única con demanda local por port interno
  y publicación remota separadas; HTTP/relay lento no bloquea port local, TTL se
  revalida antes de publicar. Cierre drena captura/HTTP iniciado sin entrega
  tardía. No transporte/decoder/auth local ni captura/WHIP reales compuestos.
  Adaptador GStreamer opcional preparado con el inventario recibido: MJPEG720p30
  aH264 software, cola1 y cancelación drenada; aún sin composición/activación real.
  Ver DESKTOP_GSTREAMER_CAPTURE.md para pruebas sintéticas y límites.
  No abrir captura en Desktop ni elegir perfil sin datos JetPack/GStreamer.
  Ver DESKTOP_LOCAL_CAMERA_FANOUT.md; simulación no acredita A10/A15 físicos.
- Calendarios: feed/lector READ y copia local transaccional preparados en la
  misma API/HTTPS/store. SQLite10 añade definiciones versionadas y11 el registro
  de ocurrencias;12 añade cursor/reserva transaccionales preparados, sin runner
  compuesto ni actor físico nuevos. Reserva bajo
  transacción del owner, única por UUID/instante (sin versión en identidad),
  definición/revisión originales y sin replay. Descarga completa antes de instalar; revisión/
  journal atómicos, bajas inactivas y última versión conservada. Sin composición
  automática aún. No usar smart_rule/external para eludir contrato. Pytz2026.5
  igual a Desktop en locks Edge; Core10 intacto. Ver DESKTOP_AUTOMATION_FEED.md
  y DESKTOP_AUTOMATION_OCCURRENCES.md. Registro no equivale a admisión física.
- DEC-097: primera recepción/versión editada empieza al recibir, incluyendo el
  instante exacto, sin recuperar anteriores. Cursor ya instalado conserva su
  tolerancia/reinicio. Cálculo UTC/DST compartido y pasos puros preparados en
  Edge domain; services/schedule_calculator.py conserva import Desktop y el
  builder Debian instala el archivo canónico. AutomationPlanner persiste cursor
  y reserva en la transacción del owner, con CAS y sin replay/WRITE físico;
  aún sin composición del worker. Recepción completa con microsegundos; igual
  versión no renueva installed_at. Ver DESKTOP_AUTOMATION_CURSOR_STORAGE.md
  y DESKTOP_AUTOMATION_PLANNING_DESIGN.md antes de conectar runner.
- DEC-098 aceptada: entre calendarios set_state opuestos para el mismo actuador/
  instante UTC gana OFF; otro queda omitido sin replay. Prioridad humana/safety
  intactos. Aplicación en runner todavía pendiente. AutomationRegistration v2
  prepara SOLO validación de hechos, identidad de calendario/ocurrencia/orden y
  autoridad originales, con espejo PHP y v1 intacto. Receptor Web0bdeef9
  preparado en MISMA API/Core10: intent/registro/ocurrencia atómicos e historia
  original sin despacho. Publicación/CI en CURRENT_STATE; productor/admisión
  Edge: store/Sync de hechos preparados en SQLite13 (ampliación CHECK origin),
  mismo outbox/Sync; metadata automation excluida de recuperación física.
  Ingreso interno set_state preparado en MISMO coordinador/escritor: planner/
  reserva/intent/intento atómicos al salir de espera, originales y solo QUERY
  tras incertidumbre. Metadata sin evidencia sigue excluida. No runner
  global compuesto todavía. Guarda OFF/empates y omisión original en journal
  atómicas con ganador ya preparadas; proyección central aún pendiente.
  Ver DESKTOP_CALENDAR_STATE_ARBITRATION.md. Contrato/recibo no autorizan WRITE. Ver
  DESKTOP_CALENDAR_PHYSICAL_ADMISSION.md,
  DESKTOP_AUTOMATION_FACT_SYNC.md y
  DESKTOP_AUTOMATION_ADMISSION_DESIGN.md y Web sync/local-command/v2/README.md.
- Automation Engine nunca escribe serial. `sent != ACK`; `desired_state != reported_state`; no fake ACK.

## Historia central de omisiones preparada, aún no activada

Contrato puro de13 campos PHP/Python y fixtures/schema en automation-omission/v1.
Sync v1 permanece cerrado y rechaza el tipo nuevo. Core11 prepara solo los dos
CHECK necesarios, verificado fresh/upgrade sobre DB efímera. Receptor/batchv2
publicado Webd8e6cbd con CI verde, pin consumidor explícito en Ecosystem;
productor set_state preparado en mismo Sync con journal/outbox originales;
runner global aún pendiente. SQLite14 agrega solo índice journal(event_type,id).
Mantener namespace batch separado e historia
original del ganador. No relajar v1 ni representar omisión como command/ACK. Ver
DESKTOP_CALENDAR_OMISSION_SYNC_DESIGN.md y CURRENT_STATE para SHA/CI/siguiente.

## Historial temporizado v3 preparado — 2026-11-05

Formato explícito para run_for de los tres actuadores reversibles; no relajar
v1/v2 ni usar set_state ficticio. Mismo store/outbox/Sync/HTTPS, definición,
duración, autoridad y recibos originales. Receptor Web usa columnas Core11
existentes; SQLite14 intacto. Metadata no entra a admisión ni recuperación física:
submit_calendar admite internamente run_for reversible con prueba durable/
capacidades/límites originales; metadata sola falla antes de sender/sesión. DEC-100 aceptada: OFF gana y duraciones distintas se omiten sin ganador.
Selector/resolución y admisión interna run_for preparados; runner global aún pendiente.
DEC-101: ON indefinido+temporizada sin OFF omite ambos y registra conflicto.
No ampliar dosing/Smart Rules ni copiar calibraciones provisionales. Ver
DESKTOP_TIMED_CALENDAR_FACT_SYNC.md y CURRENT_STATE para pruebas/SHA/CI exactas.

## Core12: omisión temporizada explícita

Solo CHECK de payload_version de sync_ingest_events:2 exclusivamente para
omisión,1 intacto. Fresh34 tablas/1 vista y upgrade11 real verificados25 casos;
cadenas históricas vigentes verificadas. Migration012 requiere despliegue/DB
real autorizado, no aplicación automática. Receptor/SDK payload2 pueden estar
locales todavía: leer CURRENT_STATE antes de publicar productor o activar
admisión. Ver DESKTOP_TIMED_OMISSION_SYNC_DESIGN.md; conflicto sin ganador no
es comando ni ACK. Core conserva techo de versión, no archivo de definiciones
antiguas; distinguir hechos originales declarados por Edge de comprobación de
registro/autoridad inmutables de un ganador. No reinterpretar acción actual.

## Productor de conflictos sin ganador preparado

Proveedor Web656c029/CI42066483787 y Core12b1554ed/CI42062889882 SUCCESS.
Payload de evento2 explícito en batch2, espejos19 y pin del consumidor actualizados.
Planner encola metadatos con resolución original dentro de misma transacción;
Sync recupera el journal anterior con índice14 y sin comandos/autoridad ficticios.
V1 intacto. Mapper compara contra original y health posterior sigue batch1.
Admisión interna run_for y omisiones con ganador preparadas en mismo escritor/
Sync, sin activación/runner global;
ON indefinido+temporizada aceptado DEC-101, omitir ambos; proveedor/pin nuevo
antes de publicar consumidor. Ver CURRENT_STATE. Ver diseño y CURRENT_STATE
para pruebas/SHA/CI del consumidor antes de publicar. No hardware/DB real.

## Supresiones terminales de calendario internas

Journal/planner/escritor preparan misfire/prioridad/cambio causal durables y sin
replay; cursor y decisión atómicos antes del rechazo, nunca comando/ACK ficticio.
Getter conserva acción/revisión/prueba/fecha originales. Wrapper y helper dentro
de transacción separados; store no permite anidación. Estas razones NO están
publicadas por Sync1/2: diseñar representación central compatible antes de
extender mapper/contratos. Runner global aún no compuesto; no interpretar journal
como permiso de WRITE. Ver DESKTOP_CALENDAR_PHYSICAL_ADMISSION.md y CURRENT_STATE.

## Runner de calendarios preparado, NO compuesto

AutomationRunner.tick usa copia local/planner/coordinador existentes, sin loop/
worker/transporte nuevos. Bootstrap comparte constructor de autoridad con control
local y verifica scope, sin comando ficticio. Prioridad actual/histórica y sus
renovaciones consumen fechas cubiertas; retorno exacto permite nueva generación,
UTC incierto falla cerrado. Lotes32 ceden fuera de transacción y no escriben idle.
StoreError se propaga; incierto no repite COMMAND. No conectar arranque antes de
resolver publicación central de policy y composición. No dosing/calibración/HIL
por esta clase. Detalle/pruebas/SHA/CI en diseño de admisión y CURRENT_STATE.

## Protección vigente

- Los antiguos puertos temporales de `main.py` fueron retirados con el flujo
  físico en HD-010. No reintroducir puertos, pins ni aliases físicos en Desktop.
- No ejecutar ni modificar `../Legacy-Reference/` ni `../Firmware/` desde tareas Desktop comunes.
- No usar ni destruir `hydrophonic_sys`; es legacy.
- No leer/publicar `.env` ni secretos. Documentar solo nombres como `HYDROBOX_DB_PASSWORD=<secret>`.
- Antes de SQL nuevo, verificar tanto upgrade como fresh install y revisar los instaladores/verificadores reales.

## Verificación proporcional

Usar scripts existentes y el venv cuando el alcance lo autorice. Para cambios Python: compilación/tests relevantes. Para DB: contenedor/DB temporal aislado, nunca una DB del usuario. Siempre ejecutar `git diff --check` y revisar exactamente qué cambió.

## Flujo autónomo y de recuperación de Codex

HydroBox utiliza dos archivos de instrucciones operativas a nivel del
workspace:

- `CODEX_AUTONOMOUS_MODE.md`
- `CODEX_RECOVERY_PROMPT.md`

Estos archivos se encuentran en la raíz del workspace de HydroBox,
fuera de los repositorios individuales.

### Modo autónomo

Para el trabajo normal de desarrollo, Codex debe seguir:

`CODEX_AUTONOMOUS_MODE.md`

Utilízalo cuando corresponda:

- continuar una fase ya definida del roadmap;
- implementar subfases normales;
- ejecutar pruebas;
- corregir bugs relacionados;
- crear commits locales;
- actualizar documentación de continuidad;
- avanzar automáticamente a la siguiente subfase definida.

El flujo esperado de ejecución es:

AUDIT
→ DESIGN
→ IMPLEMENT
→ TEST
→ VERIFY
→ REVIEW DIFF
→ COMMIT LOCAL
→ UPDATE CURRENT_STATE
→ CONTINUE

No detenerse entre subfases normales salvo que se alcance un HARD GATE.

### Modo de recuperación

Si la ejecución anterior pudo haber sido interrumpida por cualquiera de
las siguientes causas:

- límite de uso/tokens;
- cierre de la aplicación Codex;
- suspensión o apagado de la laptop;
- interrupción manual;
- timeout;
- comando bloqueado;
- pérdida de salida de terminal;
- ejecución incompleta de una herramienta;
- estado de ejecución incierto;

NO continuar basándose en memoria.

Primero leer:

`CODEX_RECOVERY_PROMPT.md`

y seguir completamente su procedimiento de recuperación.

El flujo esperado de recuperación es:

RECOVER
→ VERIFY REAL GIT/PROCESS STATE
→ CLASSIFY INTERRUPTED WORK
→ COMPLETE OR CLOSE THE SAFE UNIT
→ RUN NEEDED TESTS
→ UPDATE CURRENT_STATE
→ CONTINUE AUTONOMOUSLY

Git, el código, el estado de la base de datos y los archivos actuales
son la fuente de verdad.

No asumir que la última operación tuvo éxito o falló únicamente porque
la conversación anterior fue interrumpida.

### Regla de inicio de sesión

Al comenzar una sesión normal:

1. Leer este `AGENTS.md`.
2. Leer la documentación canónica de continuidad de HydroBox.
3. Revisar el estado Git.
4. Si existe evidencia de que la sesión anterior terminó normalmente,
   continuar utilizando `CODEX_AUTONOMOUS_MODE.md`.
5. Si existe evidencia o indicación del usuario de que la sesión
   anterior fue interrumpida, utilizar primero
   `CODEX_RECOVERY_PROMPT.md`.

### Atajos de lenguaje del usuario

Si el usuario dice algo equivalente a:

- "continúa HydroBox";
- "sigue con el proyecto";
- "continúa desde CURRENT_STATE";

utilizar el flujo autónomo normal.

Si el usuario dice algo equivalente a:

- "se acabaron los tokens";
- "se cortó Codex";
- "se apagó/suspendió la laptop";
- "reanuda donde quedó";
- "recupera la sesión anterior";

interpretarlo como una instrucción para utilizar:

`CODEX_RECOVERY_PROMPT.md`

antes de realizar cambios.

### Los HARD GATES siguen vigentes

Ni el modo autónomo ni el modo de recuperación sustituyen los
HARD GATES.

Codex debe detenerse para:

- publicación fuera del alcance/ramas de push ordinario ya autorizados;
- merge hacia ramas protegidas;
- deployment real;
- operaciones destructivas;
- secretos o credenciales reales;
- acciones sobre hardware físico;
- flasheo de Arduino;
- cambios arquitectónicos importantes;
- cambios incompatibles en contratos compartidos;
- decisiones de producto importantes que sigan sin resolverse.

La implementación local, pruebas, compilación, bases de datos
temporales aisladas, contenedores temporales de pruebas, documentación
y commits locales normalmente NO requieren aprobación del usuario,
salvo que otra restricción de seguridad lo exija.

### Preservación de contexto

No pedir al usuario que vuelva a explicar el contexto de HydroBox.

Recuperar el contexto del proyecto desde:

- `AGENTS.md`
- `docs/project/CURRENT_STATE.md`
- `docs/project/DECISIONS.md`
- `docs/project/ROADMAP.md`
- `docs/project/ARCHITECTURE.md`
- `docs/project/PROJECT_CONTEXT.md`
- `HYDROBOX_CODEX_MASTER_CONTEXT.md`

Actualizar `CURRENT_STATE.md` después de cada etapa significativa
completada y, cuando sea posible, antes de detener intencionalmente una
sesión larga de trabajo.
