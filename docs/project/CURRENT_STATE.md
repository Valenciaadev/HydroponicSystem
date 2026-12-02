## Issue #27 · Integración de la versión de entrega · 1 de diciembre de 2026

- Web publicó `8b8dbc9` en `main` y `feature-valencia`. La integración conserva
  los dos historiales y el árbol validado de la rama de trabajo.
- Mobile publicó `9a01e4f` en `main`, `master` y `feature-valencia`. La CI
  cubre las tres ramas y `master` sigue como predeterminada en GitHub.
- Desktop adopta `feature-valencia` como rama de trabajo e integra la versión
  de `feature/db-v2` en `main`. La CI comprueba las dos ramas con las versiones
  publicadas de Web y Mobile. Pasaron 146 pruebas locales de contratos,
  registro y exportación PDF.

## Issue #27 · Recorrido conjunto en la laptop · 29 de noviembre de 2026

- La CI de Web `3a825de` (`46326762800`) y Mobile `ed359f5` (`46326777625`)
  pasó. En el siguiente corte se tradujeron los estados de SCADA y los
  mensajes de autenticación y validación de Web. Pasaron 888 pruebas PHP y
  23 de JavaScript. Mobile muestra una sola confirmación de dosificación y
  presenta los errores en el formulario. Pasaron pruebas JVM, lint y APK.
  Web `6164dfc` y Mobile `970b00a` quedaron publicados en `feature-valencia`
  en ese orden. Pasaron CI Web `46349625729` y CI Mobile `46349717935`.
- Desktop expone calendarios y reglas para el operador con `automation:read`.
  Conserva los permisos de escritura y muestra el estado que devuelve Core al
  consultar la dosis. Se pulieron fechas, pH, colores del tema, títulos y PDF.
  Pasaron 294 pruebas focales y ocho pruebas de integración con Laravel.
  También pasó `scripts/verify_ecosystem_contracts.py` con los tres repositorios.
  Desktop `0d1638269865ac9b916c3dbec47ebd4af286c782` publicado en `feature/db-v2`.
  El paquete Linux `46350230648` detectó una aserción anterior al formato de
  fechas en español. Ecosistema `46350309572` detectó además que el checkout
  superficial omitía la referencia Web por defecto al usar otro SHA. Se ajustó
  la expectativa de fecha y se fijaron los SHA de Web y Mobile de este corte
  como referencia por defecto. El checkout de Web incluye el historial para
  comprobar la referencia por defecto también en una ejecución manual.
- En la misma API temporal, Web editó «Ventilación de lechuga» y el operador
  consultó el cambio en Mobile y Desktop. Se verificó acceso de mensajería por
  rol, exportación de diez muestras y solicitudes de 1.25 ml pendientes de
  calibración en las tres interfaces. Se usaron cuentas y lecturas de prueba.
  El recorrido final dejó exactamente tres solicitudes pendientes, cero
  órdenes de actuador y cero aplicaciones. Se cerraron el emulador y la API
  temporal después de guardar el resultado.
- Evidencia en `entregables/Evidencia_Issue_27_Tesis`. Para seguir en campo,
  recuperar el servidor y comprobar la cámara en login normal, vídeo remoto,
  calibración y banco Arduino, y la aceptación integral de A21.

## Incorporación del colaborador IA — 14nov2026

Tarea del dueño: preparar paquete portable de forma de trabajo/contexto/herramientas
y separar su sesión IA del frente integración. No reanuda #27 ni usa producción.
Nueva referencia canónica AI_WORKSTREAM_COORDINATION.md: integración conserva
Desktop/offline/cámara/Nano/Core/#27 y A19–A21 después; IA mantiene su propia
docs/ai/ y experiments/vision/ en rama propuesta feature/ia-vision de clones separados.
AI-INT propone contratos/paths compartidos; no hay contrato IA ni despliegue autorizado.
AGENTS/README de3repos y handoff IA enlazan el acuerdo. No código/locks/DB cambiados.

Paquete en entregables/HydroBox_IA_Onboarding_2026-11-14 (raíz workspace): políticas
adaptadas, prompt inicial, contexto fresco, mapa, herramientas y plantillas AI.
Bootstrap PS7 clona3repos desde SHA explícitos y crea ramas locales; sin push,
instalaciones, migraciones o hardware. NOse ejecutó clone real: comprobado con
doble Git sin red en .artifacts/verify-ai-onboarding.py: WhatIf sin escritura,
3clones simulados/ramas conSHA/plantillas, destino existente preservado, rama
integración rechazada y fallo parcial retenido. Parse PS PASS. Primer ensayo
detectó Get-Command devolviendo varios Git; se corrigió el selector y todos pasan.
VALIDACION.json guarda evidencia y límites; builder .artifacts/build-ai-onboarding.py.
MANIFEST/SHA256SUMS/ZIP se regeneran al final con los commits documentales exactos.
No copiar .env, DB, pesos, datasets, SSH/Tailscale, .codex ni skills personales.

READ remoto hoy: Desktopcd820e6/Web3782797/Mobilea4d2b7d coinciden con HEAD;
no existía feature/ia-vision en la consulta. CI43249776504 de cd820e6 SUCCESS.
No suponer que el nombre de rama está reservado o permiso de push heredado.
El colaborador debe confirmar sus ramas una vez; modo continuo luego dentro
del alcance autorizado. Compartir MD/commit/PR explícito: no sincronización viva.
Web/infra ajeno se preserva/excluye. Jetson sigue sin acceso; no SSH ni servicios.
Última cuota6%5h/54%sem, regla90 vigente. Siguiente: revisión selectiva, publicar
solo estos MD en ramas de integración autorizadas y finalizar manifiesto/ZIP.

## Entrega del candidato Nano — 12nov2026

UNIDAD DE FUENTES COMPLETADA para los datos disponibles. Firmware5513840:
Ecosystem43247332541 SUCCESS (13m55s), SHA exacto comprobado. Log guardado
en .artifacts/nano-ci-5513840.log confirma los14testsNano PASS0.149s, además
del verificador completo. Cuatro AVR y UBSan son pruebas LOCALES, no atribuir
su ejecución al workflow. Código/ZIP fuente551 sin cambios desde compilación.

Follow-up cd820e6 (solo filtro firmware/** y contexto) publicado y confirmado;
su Ecosystem43249776504 aún IN_PROGRESS en última consulta. No atribuirle verde
de551. Consultar resultado en siguiente continuación; no despliegue depende de
este candidato todavía. Watcher local33802 terminó0 al éxito de551; no queda
otro watcher, SSH ni operación física propia activa. Git solo2MD postpush propios.

Entregar al dueño ZIP .artifacts/deliverables/HydroBoxNano-candidate-20261112.zip
y HardwareConfig.h/README. Pines12sin asignar, polaridades/límites/namespace sin
provisionar. Aún NO cargar. Pendientes chip/bootloader/mapa/relés y modelos de
agua/aire/nivel; pregunta async de modelos enviada. PH/ORP pendientes calibración.
Cuatro drivers de canales faltan hasta esos modelos. No pedir encender Jetson
para recibir datos o compilar; sigue APAGADA/NO SSH. Cámara permanece pendiente
en checkpoint anterior, sin desplegar TLS0b. No continuar hardware sin dueño.

## Checkpoint postpush CI — 12nov2026

cd820e6fa9bb0907c407acbcca479abe76ba2738 PUBLICADO/SHA remoto exacto.
Ecosystem43249776504 IN_PROGRESS para ese SHA; anterior5513840/run43247332541
también IN_PROGRESS. No declarar verde todavía. Único código nuevo desde551
es filtro firmware/** del workflow; fuentes ZIP siguen idénticas, SHA intacto.
Última cuota54%5h/52%sem. Checkpoint local, no push extra solo para documentar.
Jetson sigue apagada/sin acceso; drivers/modelos/wiring/HIL pendientes.

## Seguimiento CI Nano — 12nov2026

Revisión posterior encontró filtro de Actions limitado al verificador PS: cambios
solo al sketch no dispararían CI. Se amplía UN patrón a firmware/** conservando
ramas/permisos/jobs/pins.16pruebas existentes de contratos/ecosistema PASS2.255s
en Windows. Código y cinco archivos del ZIP no cambian; sigue ligado a5513840.
Diff selectivo/contexto listo para publicar corrección de cobertura CI; no
instalación/hardware. CI43247332541 sigue pendiente; próximo run la sustituye
para comprobar la revisión de workflow. Última cuota53%5h/52%sem; umbral90.

## Publicación Nano — 12nov2026

55138402b9f4a602d31fcfdcc7d3722f9cafcc3f PUBLICADO en origin/feature/db-v2;
ls-remote confirmó SHA exacto. El primer intento sandbox no resolvió github.com;
reintento con acceso de red autorizado terminó0, sin cambiar DNS del host.
CI propia Ecosystem43247332541 IN_PROGRESS, aún no verde. No hay ejecución
Package de este SHA en la consulta; no atribuirle CI de otro commit.
ZIP verificado y fuente publicada detallados abajo.47%5h/51%sem última cuota.
Este checkpoint postpush queda local para próxima publicación normal, sin
otro push solo para registrar el anterior. No operación remota/hardware iniciada.

## Checkpoint Nano — 12nov2026, previo a publicación

Commit local55138402b9f4a602d31fcfdcc7d3722f9cafcc3f listo para push ordinario
a origin/feature/db-v2. Diff/staging selectivo revisado;25archivos propios.
Cuatro fuentes cotejadas exactamente con el perfil AVR reviewed compilado.
ZIP de entrega SOLO fuentes/default bloqueado+README+manifest, verificado por
allowlist, hashes y lectura del ZIP: .artifacts/deliverables/
HydroBoxNano-candidate-20261112.zip,16587bytes, SHA256
3b4504d2dd3434c8248c77e7c9f85b6f98145373ce962b249f7793088f1a23f0.
Builder local .artifacts/package-nano-candidate.py; no binarios ficticios.
Última cuota45%5h/51%sem, regla90 vigente. Push/CI aún no comprobados.
Sin SSH/Jetson/servidor/flash; Jetson apagada se conserva. Web/infra ajeno intacto.

## Reanudación12nov2026 — candidato Arduino Nano a partir de fotografías

El dueño levanta pausa y pide código compilable con pines desconocidos declarados
al principio; envía11fotos del gabinete/sensores. Jetson APAGADA: no intentar SSH;
si hiciera falta, PARO COMPLETO y pedirla. Este bloque se hizo solo localmente,
sin Jetson/servidor/serial/flash/GPIO/EEPROM reales. La excepción de cuota antigua
no aplica; último inicio8%5h/45%semanal, flujo habitual parar90.

### Implementado y comprobado

Nuevo `firmware/arduino/HydroBoxNano` con4fuentes másREADME. HardwareConfig.h
comienza con12pines-1,6polaridades-1,6max-on0, confirmaciónfalse y bootnamespace0.
No se asignó ningún pin por color/posición de relé. Chip/bootloader/procedencia
de sondas aún sin confirmar; ATmega328P es perfil de compilación PROVISIONAL.
El default no toca GPIO/ADC/EEPROM y no anuncia READY/ACK falsos (test del .ino).

NanoRuntime usa mismo HBX1 con CRC, almacenamiento fijo, handshake de12keys,
sesión/HB, comandos/dedupe/query, watchdog/max-on, timers wrap-safe y telemetría.
PH/ORP analógicos deshabilitados hasta confirmar interfaz y calibrar; los otros
cuatro sensores tienen pines reservados pero devuelven missing, requieren DRIVER
tras identificar modelo/interfaz. No prometer que basta llenar esos pines.
Capacidad4/ventana60s/backpressure; hasta3temporizados activos para reservar slot
de apagado. Contador EEPROM8slots0..95/CRC/commit falla cerrado ante registro
incierto/corrupto, sin retroceder ID ni borrado automático. WDT de MCU no activado.
Protocolo/arquitectura central/Edge/Web/Mobile sin cambios.

Arduino CLI1.6.0 oficial en Docker, coreAVR1.8.6/GCC7.3.0: cuatro builds offline
(default/ficticio xatmega328/atmega328old) PASS. Default14470flash/1497SRAM,
ficticio16808flash/1509SRAM,551/539libres. Gate1536SRAM/30720flash y sin símbolos
deheap en los4ELF; fuentes compiladas coinciden con worktree. Log raíz
.artifacts/nano-compile-reviewed.log. No drivers/stack
físico validados, no incluir HEX ficticios en entrega. EXE oficial Windows
bloqueado por Application Control; se usó Linux verificado, sin cambiar protección.

Verificador real firmware/scripts/verify-docker.ps1 final PASS: protocolo core
15+7golden, runtime/application, trace39 pororáculo; nuevo boot(counter14posiciones
de corte/1000rotaciones/corrupción), .ino defaultsinGPIO y14casosNano. Negociación
con PhysicalSession real de Edge +oráculo independiente. UBSan/bounds14PASS2.000s.
PowerShellparsePASS. Logs nano-firmware-reviewed-verify.log/nano-runtime-reviewed-ubsan.log.
Revisión detectó replayalloff consumiendo terminal de otro run pendiente; negativo
en copia temporal reproduce AssertionError, fix/caso nuevo PASS. No desplegado.
Nuevos tests conectados a verificadores existentes; script verify-nano.sh compila
sin instalar ni subir. Guía DESKTOP_NANO_CANDIDATE.md detalla pruebas y límites.

### Próximo punto concreto

Revisar diff/staging selectivo, commit/push ordinario en feature/db-v2 y CI;
preparar ZIP SOLO de fuentes/defaultbloqueado+README+manifest SHA para el dueño.
No publicar binarios de pines ficticios. Antes de completar drivers/integración
faltan chip/bootloader, modelos/interfaces, wiring y niveles/límites confirmados.
No se necesita encender Jetson para entregar este candidato compilable.
Los3MDprevios propios de cámara se conservan; Web/infra ajeno permanece intacto.

Cámara: CI0b064f4 Package42985304255/Ecosystem42985304145 consultadas hoy SUCCESS,
fixTLS NO instalado. Recuperación aceptada estable; normal con cortes residual.
Siguiente despliegue sigue preparado pero diferido por instrucción Jetson apagada.
Core798/cámara9610 son solo última lectura histórica, no estado remoto consultado.

## Histórico — cámara y logout — 2026-11-11

### Pausa explícita del propietario — 11 de noviembre

El dueño confirmó «Recuperación mantiene video y LED estables» tras la prueba
solicitada de unos3min, y pidió parar para dormir/seguir mañana. Registrar esa
aceptación del modo recuperación con el perfil instalado937+device-ready; el
login normal continúa con cortes. La comparación apunta a investigar el camino
de autorización API, pero todavía no prueba la causa completa de cada corte.

Trabajo detenido: no nuevas pruebas, push, SSH, instalaciones ni reinicios por
esta pausa. El checkpoint anterior dejó SSH/trazadores/watchers locales cerrados.
Las CI ya enviadas a GitHub pueden continuar allí; su resultado no se ha vuelto
a consultar al registrar esta pausa. No declararlas verdes por transcurso del tiempo.

Al reanudar con instrucción del dueño: consultar Package42985304255 y
Ecosystem42985304145 para0b064f456bdd0e406b69d0870f1c4c41788fd319; después
comprobar estado real y completar el overlay/plan TLS ya preparado si ambas
pasan. NO repetir instalaciones anteriores con checkpoint existente. Cerrar
aceptación del login normal con prueba visual; recovery estable ya confirmado.
Core798/cámara9610 son el último estado remoto comprobado, no una nueva lectura.
Arduino/sensores/conexiones siguen diferidos. Cuota normal/umbral90 sigue vigente;
un reset de cuota no levanta esta pausa explícita por sí solo.

Checkpoint de espera de aceptación/CI: SSH68100 cerrado exit0; trazadores y
contenedores de prueba terminaron. Observador local gh30776 detenido (-1),
SIN cancelar GitHub Actions: no interpretar su salida como fallo de CI.
Última consulta real: ops18679 Ecosystem42983747471 SUCCESS; TLS0b064f4
Package42985304255 y Ecosystem42985304145 aún IN_PROGRESS. Core798/cámara9610
active/NRestarts0 antes de cerrar SSH. Fuentes/configuración instaladas intactas.
Esperando resultado del dueño de recuperación3min; la pregunta async sigue
pendiente. No asumir estable ni repetir la prueba normal ya rechazada.
No se instaló el candidato TLS. Builder/plan/hashes listos; esperar ambas CI
verdes, reabrir SSH autorizado, comprobar estado real y aplicar overlay exacto
si sigue cubierto el plan, sin repetir helpers anteriores con backup existente.
Cuota real87%5h/44%sem consumido, todavía bajo umbral habitual90. Esta espera
es por información visual necesaria y CI externa; no una nueva excepción de cuota.

Checkpoint postpush TLS:0b064f456bdd0e406b69d0870f1c4c41788fd319 publicado en
origin/feature/db-v2 y SHA remoto exacto confirmado. CI Package42985304255 y
Ecosystem42985304145 IN_PROGRESS; ops18679 CI42983747471 SUCCESS.
No atribuir éxito hasta consultar cada SHA/run. Solo checkpoint MD local ahora.

Overlay siguiente preparado/AST/diff revisados, NO transferido ni aplicado:
.artifacts/build-camera-tls-0b064f4.py genera camera-tls-0b064f4/ con113archivos;
solo https_local_verifier cambia respecto de937-camera-handoff instalado.
Helper SHA2567d6c6adc657612a6eac1361e967095b6f6a8aacbb74e7e86679aed5f4957e664.
Builder bloquea bundle aplicable hasta recibir CI propia verde en
.artifacts/camera-tls-ci-0b064f4.json (sha/package_run/ecosystem_run/ambas
conclusiones). No crear ese recibo basándose en otra ejecución.
Guardas de Core798/cámara9610,113preimágenes, config/SDK/Desktop y archivos
udev/device-ready nuevos; enable de cámara debe seguir retirado. Root staging
/root/hydrobox-camera-tls-stage-0b064f4, backup futuro
/root/hydrobox-camera-tls-20261111-0b064f4. Comprobar que NO existan antes de
reintentar; instalador necesita --apply-approved y política vigente.

Traza180s ioctl raw confirma STREAMOFF seguido de STREAMON7.927s después.
No USB/buffer/frame leído por la instrumentación. Resultado no prueba la causa
íntegra. Pregunta async al dueño: probar recuperación3min para comparar permiso
local con HTTPS (medición normal terminada); respuesta pendiente. Mantener
fuente937/cámara9610 hasta CI/plan del siguiente fix; no ampliar límites.
Cuota última84%5h/43%semanal consumido, umbral habitual90 vigente.

### Siguiente corrección local: cierre TLS separado

Traza180s terminada/detached:343HTTPS,1sobre230ms, una pareja de cierres V4L2
a87.597/87.610s, HTTPS previo233.97ms. Confirma un corte residual con PID9610
sin restart; no demuestra aún toda su causalidad. El dueño confirmó LED apagado
durante cortes. No cerrar aceptación por el anterior minuto sin cierres.

Auditoría encontró wait_closed de TLS hasta100ms dentro del mismo presupuesto
de verificación250ms después de validar completamente el permiso. Regresión
aislada reproduce TimeoutError con respuesta válida/cierre retenido. Fix local
separa retiro acotado, cierra inmediatamente, aborta shutdown>100ms y drena al
cerrar componente; cuatro slots combinados request/retiro. No cambio RPC/TTL,
validación TLS/origin/scope, sesión ni captura. Linux41 PASS9.290s, incluye TLS
y Unix reales. Diff final Linux41 PASS9.287s y Windows19 PASS1.295s, incluyendo
el límite mixto de tres retiros más una respuesta activa. Diff revisado; listo
para commit/push ordinario y CI propios. Diseño/evidencia
DESKTOP_CAMERA_TLS_RETIREMENT.md. Overlay EXACTO sobre fuente937 instalada
pendiente de preparar y validar. NO instalado aún.

### Estado real instalado / aceptación

- Desktopf97 instalado:973archivos/SDK sintético verificados, Core/config/SDK
  intactos. El dueño confirmó que ya no aparece el modal fugaz de logout.
- Cámara overlay937 instalado sobre base5a74:113archivos verificados, solo
  unix_local_media cambia. Core798/current905 no reiniciados/actualizados.
- Fase3 aprobada explícitamente y aplicada: regla udev exacta + BindsTo/After
  del by-id ya autorizado, sin ampliar DeviceAllow. Solo symlink enable de
  cámara retirado; activación por dispositivo. Cámara9610 active/NRestarts0.
- La estabilidad NO está aceptada: dueño confirmó vídeo que se corta y vuelve
  después de instalar ambos cambios. Después confirmó también LED apagándose.
  Dejó Inicio normal abierto. Medición60s connect/close del PID9610 terminada:
  119conexionesHTTPS,1sobre230ms, cero cierres V4L2; trazador separado. Archivo
  privado
  /root/hydrobox-camera-readtrace-20261110/after-handoff-20261111.log.
  Medición180s ampliada connect/close/ioctl(raw, sin buffers) terminada en
  after-handoff-long-20261111.log, misma carpeta privada. No atribuir mejora
  completa ni culpar al cable sin evidencia.
- Boot de Ubuntu y hotplug físicos todavía NO probados. No reiniciar ni
  desconectar sin coordinación; Arduino/sensores/conexiones siguen diferidos.

### Publicación y pruebas

Plantillas/tests/continuidad publicados18679f12871f9330d1dc89e964e898e1baedbfd4,
SHA remoto exacto confirmado en origin/feature/db-v2. CI Ecosystem42983747471
IN_PROGRESS. No otro despliegue de código por ese commit de ops; el cambio de
fuente instalado sigue siendo overlay937 sobre base5a74.

CI propia937 Package42979086246
y Ecosystem42979086433 SUCCESS. f97 CI42974329811/42974329821 SUCCESS.
91Linux de renovación/API/recovery/fanout PASS22.201s, dos negativos reproducen
la carrera original. La asignación del lease ahora ocurre en la misma tarea
que lo publica la autoridad; TTL/RPC/scopes/canales intactos.

Suite nativa ampliada:18correctos de19; Home V4 agota tiempo de imagen/snapshot
inicial. 13GStreamer y cinco composiciones legacy sí pasaron. La suite completa
NO se declara verde. Experimentos prewarm/precondiciones revertidos. HomeV4
opt-in0, Core proveedor no actualizado; esa UI no está activada en la Jetson.

Templates/test de arranque locales:3Linux PASS2.049s. Render privado en la propia
Jetson/systemd249 verify PASS. No confundir ese resultado con boot/hotplug real.
Templates/tests y continuidad ya publicados en18679f1; este resultado postpush
queda local hasta el siguiente checkpoint normal, sin bucle de pushes de docs.
Web/infra ajeno sigue untracked/preservado; Mobile no modificado.

### Artefactos / checkpoints privados: no repetir instalación

Desktop: /root/hydrobox-desktop-logout-20261111-f97e2ca/result.json complete/passed.
Bundle desktop-logout-f97e2ca.zip59110460bytes SHA256
08993fcc339313804043c11099aa50488bea5223ea277b4da112c2f01f9c3ecf.

Fuente: /root/hydrobox-camera-handoff-20261111-937bc4e/result.json complete/passed,
PID8827 tras esa fase. Bundle camera-handoff-937bc4e.zip226117bytes SHA256
41dab5bdd29dc80a125aacebc50c108ebd5c49123bfb2171b09822278e71541f.
Helper SHA25676fb5af1059d67560f6ccad41dfbe1949f2afd0e2ad0197db0183e68caa413a5.
Fuente actual /opt/hydrobox-edge/releases/937bc4e11fc75b4548a91b9a352df081cea7efd4-camera-handoff.

Arranque: /root/hydrobox-camera-device-ready-20261111-v4/result.json complete/passed,
todas ocho guardas PASS: unidad exacta, cámara active, enable retirado, Core,
source, política y configuración/SDK/Desktop intactos. Helper protegido
/root/apply-camera-device-ready-20261111-v4.py SHA256
e325dad8182efd015a301b6a37aa33b2e1cc70e4f6dc620cf93fde3e451e86e3.
Render/preimágenes /root/hydrobox-camera-device-ready-prep-20261111.

Intentos previos de arranque base/v2/v3 fallaron guardas y ejecutaron rollback
restored, conservando sus resultados. V3 confirmó exactamente dos comparaciones
falsas BindsTo/After; las seis guardas restantes PASS. systemctl devuelve listas
con comillas/backslashes, plain split comparaba representación escapada. Se
reprodujo con los resultados guardados: shlex.split recupera identidad exacta
en ambas propiedades, sin relajar permisos. V4 corrigió ese parser; también
espera activación PID1 con plazo15s después de settle de udev. No declarar que
los intentos anteriores fueran exitosos ni repetirlos encima de sus backups.

### Diagnóstico previo y siguiente paso

Antes: mismoPID5361 sin restart, cinco cierres V4L2 en90s y otras seis parejas
en60s. Algunos cerca de timeoutHTTPS250ms, otros con TLS55–66ms. Kernel filtrado
sin resetUSB en15min. Carrera de handoff reproducida y corregida, pero no explica
necesariamente todos los cortes. No aumentar RPC/TTL para ocultar denegaciones.
Trazador180s terminó/detached; metadatos recogidos. SSH68100 aún abierto.
No captura de frames, mensajes API, tickets ni credenciales. Sesión del dueño
permanece abierta normal; recuperación visual todavía pendiente.

Cuota última69%5h/41%semanal consumido: flujo normal, guardar/parar al90%.
A19–A21 después de Desktop/offline; no cerrar #27 por estos fixes.

## Cierre de README / handoff IA — 2026-11-11

Tarea solicitada terminada. README y contexto publicados:

- Desktopcd99a5c3e3a2fa4025948e2db72cb2cd57c2d487 -> origin/feature/db-v2.
- Web3782797aed4d39c3032e63dc0fc5f7163f6e3dab -> origin/feature-valencia.
- Mobilea4d2b7dfb998b5676b180a2cb9aa13456eaa0b8d -> origin/feature-valencia.

SHA remoto exacto confirmado en los tres pushes. Guía nueva
docs/project/AI_INTEGRATION_HANDOFF.md publicada con Desktop; Web/Mobile la
enlazan. Explica código real, límites de captura/control/persistencia y decisiones
de IA pendientes, sin presentar recomendaciones como contrato implementado.
README/documentación revisados: enlaces relativos, fences, codificación, versiones
de locks/manifiestos y diff check PASS. No cambios de código/dependencias/DB.

Verificaciones previas resueltas: Package42950908765 SUCCESS para22e0995;
Ecosystem42954058245 SUCCESS para22e0995 con pins canónicos Web648023b y
Mobile196229b. El intento42951010854 fallido queda registrado históricamente,
no se sustituyeron tests ni se ocultó su fallo de checkout. Web baseline42955205245
SUCCESS para3782797. No CI nueva de Desktop/Mobile para sus commits documentales
por filtros de paths; no atribuirles una ejecución que no existió. La CI Mobile
de código196229b permanece39988975138 SUCCESS.

No quedan commits locales de código pendientes de publicación en las tres ramas.
Web/infra/ continúa untracked y preservado, fuera de esta tarea y sin publicar.
Este cierre queda local como checkpoint postpush; no reenviar solo para registrar
el push anterior. Sin SSH, hardware, migraciones o despliegues por esta excepción.
La excepción de cuota termina con esta tarea: vuelve el flujo normal. No reanudar
automáticamente el desarrollo #27. Al retomar quedan la cámara que apaga su LED
periódicamente, permisos de arranque y modal fugaz al cerrar sesión; HomeV4 no
instalada. Arduino/conexiones/sensores esperan los datos del dueño; A19–A21 después.

## Excepción de documentación / handoff IA — 2026-11-10 (histórico)

Web3782797aed4d39c3032e63dc0fc5f7163f6e3dab publicado en origin/feature-valencia;
SHA remoto exacto confirmado. Solo README/AGENTS; infra/ excluido. CI propietaria
Web baseline42955205245 QUEUED para ese SHA, pendiente verificar resultado.

Primer push de esta unidad: Desktopcd99a5c3e3a2fa4025948e2db72cb2cd57c2d487
publicado en origin/feature/db-v2, SHA remoto exacto confirmado. Incluye README,
guía IA y los reportes/checkpoints MD previos. Ningún archivo de código/lock.
No runs nuevos observados para ese SHA (paths CI excluyen estos MD). No atribuir
CI22e0995 al nuevo commit documental. Web/Mobile aún pendientes de publicar.

Solicitud explícita: actualizar README de Desktop/Web/Mobile y publicar trabajo
ya probado aunque la cuota esté en reserva. Excepción solo de esta tarea; no
reanudar desarrollo offline/cámara ni hardware/despliegues durante ella. Al
terminar vuelve el flujo normal. Los dos reportes postpausa siguen abiertos.

Revisados manifiestos, locks, configuración, rutas y contratos reales. README
ahora describe Core12/SQLite16, MariaDB local compartida, login API/Edge separado,
cámara nativa frente a media remota pendiente, HomeV4 candidata no instalada y
paridad A19–A21 pendiente. ML/YOLO puede iniciar investigación/prototipo paralelo;
sin modelo, contrato de resultados, tabla, endpoint ni runtime integrados.
Guía nueva docs/project/AI_INTEGRATION_HANDOFF.md: límites del propietario de
captura/control/persistencia, decisiones de contrato y entrega sugerida, sin
elegir dependencias de plataforma ni aprobar nueva arquitectura/despliegue.

Auditoría Git: las tres ramas no tienen commits locales sin publicar. Los únicos
cambios previos propios eran MD de continuidad/cámara, que acompañan este
checkpoint documental. Web/infra/ permanece ajeno/untracked y excluido; no hay
evidencia revisada aquí que permita publicarlo como validado.

22e0995: Package42950908765 SUCCESS. Ecosystem42951010854 terminó FAILURE:
2509 tests, único fallo test_default_mobile_ci_pin_matches_the_pinned_web_consumer_contract;
checkout manual3fc no incluye el commit196 requerido en su historial shallow.
No es fallo del producto ni de los fixtures corregidos. Log en raíz workspace
.artifacts/readme-22e0995-ecosystem-failed.log. Repetición42954058245 con pins
canónicos Web648023b/Mobile196229b IN_PROGRESS. No se relajaron assertions ni
se cambió workflow/producto para eludirlo. Falta registrar resultado propio.

Verificación documental final PASS: enlaces relativos/fences/codificación de los
tres README y guía; versiones contra composer/package locks y Gradle; diff check
de los tres repos. Solo archivos MD en diff tracked. No se requieren nuevas
suites de producto por esta unidad documental; la CI previa se sigue verificando.
Publicar primero Desktop con guía, luego Web/Mobile que la enlazan. No hay commits
de código pendientes de push. No se ejecutaron migraciones ni SSH.

## Reporte posterior a la pausa: modal fugaz al cerrar sesión normal — 2026-11-10

El propietario solicita únicamente anotarlo. Secuencia observada en Desktop:
entra mediante login normal, cierra sesión, aparece por un instante un modal
intermedio, este se cierra y enseguida aparece el modal de login normal que se
muestra al abrir la aplicación. Reconoce visualmente el modal que antes quedaba
detrás de las ventanas de login; no alcanza a leerlo completo, pero distingue
«recuperación» y «cerrar», aparentemente en dos botones. No dar esos textos ni
la identidad del modal por verificados en código.

Pendiente al reanudar: reproducir el cierre de sesión normal y revisar el orden
de visibilidad/cierre de ventanas y callbacks de limpieza para evitar que se
muestre una ventana intermedia antes del login inicial. La causa está sin
diagnosticar; no asumir un fallo de autenticación ni relacionarlo todavía con
los cortes de cámara. La corrección debe conservar la limpieza de sesión y
reproducción del usuario sin detener el cultivo o la cámara de otros espectadores.

Este turno solo guarda el reporte. No SSH, diagnóstico, pruebas, cambios de código,
commit, push o despliegue; se mantiene la pausa por cuota. Conservar también la
incidencia anterior de apagado/encendido periódico del LED físico de cámara.

## Reporte posterior a la pausa: cortes periódicos de cámara — 2026-11-10

El propietario pide dejarlo anotado para atenderlo al restaurarse la cuota:
aproximadamente cada minuto o menos la cámara se apaga y alrededor de un segundo
después vuelve a encenderse. Observa apagado/encendido del LED físico de la cámara
y el corte se refleja en la aplicación. No precisó si ocurre en login normal,
recuperación o ambos. No atribuirlo todavía al cable, USB, servidor o código.

La recuperación de vídeo confirmada anteriormente sigue siendo válida, pero NO
equivale a continuidad estable. Investigar esta incidencia antes de dar por
resuelta la estabilidad de la cámara. Mantenerla separada del EPERM al arrancar:
no hay evidencia de que compartan causa.

Al reanudar, correlacionar en una misma ventana temporal la demanda y renovación
de autorización, aperturas/cierres del pipeline, PID/reinicios del servicio y
eventos USB/V4L2. Distinguir captura liberada por el sistema de desconexión física;
no registrar tokens ni imágenes. Comprobar ambos modos y preservar sesiones,
permisos y espectadores. Este turno solo guarda el reporte: no SSH, reinicios,
diagnóstico, pruebas, commit ni push. La pausa por cuota continúa vigente.

## Pausa por umbral de cuota — 2026-11-10

Lectura real final90%5h/29%semanal consumido. Se detiene trabajo según política;
no excepción vigente. Cámara recuperada, dueño confirmó vídeo actualizado (modo
no precisado). Solo cámara reiniciada; Core/SDK/SQLite/config/credenciales intactos.
SSH18903 cerrado exit0, sin comandos/trazador/watchers locales en ejecución.

HEAD/origin feature/db-v2:22e0995431b429c2f4043a46c85cad1d3a9b73e1, comprobados.
Última CI: Package42950908765 IN_PROGRESS, ambos jobs verificando runtime;
Ecosystem42951010854 IN_PROGRESS, paso Verify ecosystem integration spine. No
afirmar éxito ni cancelar CI por cuota; runs remotos pueden terminar después.
Tres MD propios sin commit postpush: AGENTS, CURRENT_STATE, SERVICE_PLAN.
Web/infra ajeno preservado; Mobile limpio. No servicios desplegados por este push.

Reanudar: leer resultados de ambas CI del SHA exacto y corregir solo si fallan;
después validar y concretar el plan de arranque por dispositivo específico antes
de instalar reglas/unidades. El borrador está en DESKTOP_LOCAL_CAMERA_SERVICE_PLAN.
No ampliar DeviceAllow ni reiniciar Ubuntu sin coordinación. Home local V4 sigue
candidata sin instalar; Core sigue905, Desktop/cámara5a74. Nano/conexiones/sensores
siguen diferidos hasta datos del dueño, A19–A21 después de Desktop/offline.

## Push confirmado de correcciones de fixtures — 2026-11-10

Última consulta89%5h/28%semanal consumido. No iniciar nuevas unidades. Ambos runs
del SHA22e0995 IN_PROGRESS: Package42950908765 ya está en runtime empaquetado
amd64 y runtime nativo arm64; Ecosystem42951010854 prepara GStreamer sintético.
Sin watchers locales activos. Borrador del boot agregado al SERVICE_PLAN con
fuente oficial systemd.device y aceptación/rollback pendientes. No archivos
instalables ni reglas aplicadas. Antes de desplegar: validar manuales/versión
instalada y dependencia/activación que no bloquee boot con cámara ausente.

Ecosystem42951010854 solicitado manualmente para22e0995 porque el filtro push no
incluye estos tres tests. Se fijaron Web648023bffbfb7490a94569958ac6a6914f721b44
y Mobile3fc51e2e86c1f0c35c3b682e8701196cbe4734c1; pendiente resultado exacto.
No se modificaron Web/infra ni Mobile.

22e0995431b429c2f4043a46c85cad1d3a9b73e1 publicado en origin/feature/db-v2;
SHA local/remoto exactos comprobados. Linux Desktop package42950908765 IN_PROGRESS.
Ecosystem aún no tiene run de este SHA; revisar filtro/dispatch antes de atribuir
validación cruzada. Los dos runs fallidos de6b1fa59 se conservan como históricos.
Primera tentativa push sin red sandbox falló DNS; segunda autorizada exit0.
No se ha desplegado candidata ni modificado la Jetson desde el restart confirmado.

## Checkpoint previo al push de correcciones de fixtures — 2026-11-10

Revisión final del diff: únicamente tres archivos de tests y contexto MD. No
código productivo. Se preservan las aserciones; fixtures declaran el puerto local
ausente y reingreso espera al botón habilitado tras limpieza asíncrona. Evidencia:
73 Linux con pytz2026.5 PASS11.695s y 52 Windows PASS5.570s. Log real en la raíz
del workspace: .artifacts/local-home-ci-fixtures-pinned-linux.log. No repetir el
discovery en imagen sin MariaDB ni asumir CI verde para la candidata6b1fa59.
SSH18903 cerrado exit0. Cámara5361 y Core798 se dejaron activos sin cambios
posteriores al restart de cámara ya confirmado por el dueño. No hay trazador,
contenedor de prueba ni observador temporal en ejecución. Cuota última lectura:
86%5h/28%semanal consumido; consultar antes de push y parar al90%.
Siguiente: commit/push ordinario del fix y guardar SHA/run IDs/resultados propios.
La corrección persistente de arranque requiere plan específico, no se ha aplicado.

## Incidencia del dueño en recuperación instalada: PRIORIDAD — 2026-11-10

RECUPERACIÓN CONFIRMADA POR EL DUEÑO: respondió «Sí» a si volvió el vídeo y se
actualiza tras el restart. No especificó modo ni confirmó por separado ambos.
Restart SOLO cámara completado: PID5361 active/NRestarts0, DevicePolicy=closed;
fuser confirma su FD en /dev/video0. Core conserva PID798/active, source905.
No source/config/DeviceAllow/SDK/password/API/DB modificados. Cámara/Desktop
instalados siguen5a74; la nueva Home NO está desplegada. El arreglo persistente
del arranque sigue PENDIENTE: dev-video0.device está inactivo pese al nodo presente
y udev solo tiene tags seat/uaccess (sin systemd). No basta añadir After a ese
device sin preparar su seguimiento. Preparar regla específica del by-id autorizado
y dependencia/order, sin ampliar dispositivos, y revisar plan antes de aplicarlo.
No pedir repetir la prueba que acaba de confirmar ni atribuir dos modos probados.

CI fixes locales SOLO tests: fixtures legacy declaran _local_ports=None; reingreso
en test espera a submit habilitado tras limpiar cámara. 52 Windows PASS5.570s y
52 Linux PASS7.831s; con pin pytz2026.5,73 Linux PASS11.695s incluyendo TZ.
No cambio productivo por estos fixes. Intento de discovery Linux2509 terminó con
43errores/15fallos/33skips en536.546s: imagen de cámara NO aporta MariaDB y usa
pytzAPT2022.1. Los errores de Core/alertas requieren DB temporal; 13fallos TZ se
explican por ese pin erróneo. No se declara discovery PASS ni se cambian productos
para acomodar la imagen. CI con DB/pines correctos sigue siendo necesaria.
Renders Linux regenerados con pytz2026.5 montado read-only, evidencia registra
timezone_release; revisada fecha correcta06:00 en Automatización. Sin cambios de
imagen base, librerías de Jetson o configuraciones personales.

CAUSA INMEDIATA CONFIRMADA: traza del proceso de cámara803 registra siete intentos
de openat sobre su by-id autorizado con O_RDWR -> EPERM, cero contenidos de vídeo.
Se descargó strace5.16-0ubuntu3 ARM64 desde APT firmado y se extrajo en Projects,
sin instalar paquetes del SO; copia root0700 y log privado en
/root/hydrobox-camera-readtrace-20261110. Trace limitada a openat/connect durante
8s; timeout124 normal, proceso803 no detenido. No leer datos de sockets, tokens o
imágenes. Esto identifica el bloqueo de acceso, aún no prueba la causa del arranque.

Se avisó al dueño que el observador gráfico ya no es necesario. Siguiente diagnóstico
correctivo autorizado dentro de la cámara existente: reiniciar SOLO cámara con el
MISMO source5a74/config/DeviceAllow/DevicePolicy=closed para reaplicar permisos y
comprobar apertura del nodo. No Core798, SDK, flagV4, credenciales o despliegue de UI.
Antes del restart, Core798/cámara803 activos. Guardar nuevos PID/resultado y pedir
confirmación visual; no declarar un arreglo persistente del arranque por un restart.

El dueño amplió el reporte: tampoco aparece en login normal. SSH18903 abierto y
sudo validado para diagnóstico; NO reinicios o cambios de servicios. Core PID798
active/NRestarts0/current905; cámara PID803 active/NRestarts0/source5a74. Ambos
han arrancado tras un reinicio del equipo (no realizado por este agente). UID
Core993/cámara992/lector1000, sockets660/grupo994 y GUI PID4807 con grupo994
correctos. USB cámara a5000M, nodo81:0. Fuser no mostró captura abierta en la
muestra. No strace/bpftool instalados; no se instalaron. Mensajes de EGL/NvRm
en journal no prueban por sí solos la causa. SDK instalado sintético1280×720 PASS,
13 dependencias correctas; perfiles/capture_format nv12/UIDs coinciden.

Observador temporal copiado a ~/Projects/jetson-camera-unavailable-diagnostic.py,
SHA256 fbb89ac0600d9a414cb0b35d9b61439de795740473e07f85f8e225ffbaf15553 verificado.
No modifica código instalado/servicios/config; reporta solo fases/counters en
~/.local/state/hydrobox/camera-unavailable-diagnostic.json (0600), no vídeo/tokens.
Pregunta async enviada: cerrar app, ejecutar observador desde terminal gráfica,
login normal y dejar Inicio20s; respuesta pendiente. No sustituir por helper de
cadencia antiguo (no mide fallos anteriores al primer AU).

CI6b1fa59: Package42946590279 FAILURE, Ecosystem42946590476 FAILURE. Logs en
.artifacts/local-home-6b1fa59-{package,ecosystem}-failed.log. Tres fixtures legacy
SimpleNamespace sin _local_ports y un test nuevo que pulsa submit antes de terminar
la limpieza de cámara. Corregir fixtures/barrera, comprobar suites y publicar fix;
no atribuir estos fallos a la cámara instalada5a74 ni desplegar candidata fallida.

El dueño respondió a la prueba pendiente de recuperación 5a74: no aparece imagen,
solo «Sin imagen autorizada. La conexión se recupera automáticamente». No aceptar
esa ruta ni atribuir el fallo a la UI nueva: la Jetson todavía tiene Desktop/cámara
5a74 y la tabla previa. Mantener el estado normal previamente aceptado como evidencia
separada. Revisar servicios/permisos actuales y logs acotados, sin cable/Nano ni
leer credenciales. Se pidió dejar la ventana de recuperación abierta.

Trabajo guardado/publicado: 9da11e4 y 6b1fa59c18497b5d9e4e1455c716587d47907b34
ya se enviaron a origin/feature/db-v2; SHA remoto exacto comprobado. Aún faltan
identificar/verificar sus CI propias. NO instalar la candidata Home por este fallo.
8bfa34b conserva Package42942038918/Ecosystem42942038658 SUCCESS. Único cambio
local posterior a 6b1fa59 es este checkpoint; no hay helper de despliegue nuevo ni
se ha abierto SSH hasta iniciar este diagnóstico. Web/infra ajeno, Mobile intacto.
Los contenedores/testwatchers previos terminaron, sin despliegues.

## Home local verificado como candidata, pendiente publicar/instalar — 2026-11-10

Composición explícita LocalHomePorts dentro del MISMO HomeView. Se extrajo el
bloque actual de construcción de páginas a _build_pages, sin alterar su contenido
API/legacy. La rama local valida la sesión/epoch local y crea solamente cinco
vistas de lecturas/estados/políticas; no pasa LocalPrincipal a HomeAPIPorts ni
construye adapters Core/API antiguos. Misma navegación, temas, preferencias de
apariencia y botones. Inicio sin scroll ni históricos inventados; fecha y edad
se etiquetan como evidencia al recibir, no como una medición nueva al navegar.

LocalReadDialog V4 reutiliza el widget de cámara, renderer, receiver y control ya
existentes. Cambiar de vista retira/reanuda solo su viewer con la misma sesión.
Expirar retira Home/datos; reingreso renueva epoch y vuelve a Inicio. Confirmación
vieja no cierra otra sesión. Preferencias no ofrece administración de cuenta.
Con flag predeterminado 0 sigue la tabla V2/V3. No despliegue, SSH, red, SQL nuevo,
credenciales o cambios de SDK/captura/firmware por esta unidad.

Pruebas finales:
- 146 Windows PASS en 33.840 s: Home local, controller, modal/control/cámara,
  preferencias, Home API/root, UX y empaquetado.
- 150 Linux PASS en 70.898 s: mismos casos más cuatro Main/Unix/PyAV/H264 de
  cámara NORMAL. Logs `.artifacts/local-home-regressions-{windows,linux}.log`.
- Seis E2E Core/cámara con UIDs distintos, Unix, Qt/PyAV y GStreamer sintético
  PASS en 37.865 s, incluyendo V4/agua en cero/páginas/vídeo tras navegación/sin
  API/nueva contraseña/OFF. Log `.artifacts/local-home-native-composition-linux.log`.
  Los avisos de iconos en ese ensayo vienen del cwd edge; el launcher instalado
  hace cd al directorio app y la revisión visual desde esa raíz sí carga iconos.
- Diez renders Linux: cinco vistas, paletas grafito100/oceano120, ventana lógica
  1536×824. Inspeccionados Inicio (ambas), Actuadores, Sensores, Automatización y
  Reglas, sin cortes visibles. `.artifacts/local-home-review-linux/evidence.json`
  y PNGs del workspace. El vídeo sólido y datos son sintéticos, no grabaciones.
  Windows offscreen no pintó glifos; esos renders no se aceptaron como QA visual.

Base 8bfa34b publicada con ambas CI SUCCESS; 9da11e4 es commit LOCAL del controller.
Pendiente commit de UI/contexto, publicación ordinaria de ambos y CI del nuevo SHA.
No actualizar Jetson por atribuirle verde de 8bfa34b. Preparar después un plan
revisable con artefactos propios: proveedor V4 del mismo Core primero, DEB ARM64
y flag de Desktop después, sin actualizar cámara5a74/SDK ni abrir hardware.
El despliegue nuevo cambia Core y requiere resolver su gate; el permiso anterior
de cámara exigía conservar ese Core. Preservar SQLite/credencial/config/servicios.

Hardware diferido por el dueño; A19–A21 posteriores. Recuperación con la calidad
5a74 sigue pendiente de respuesta humana ya solicitada, no repetir pregunta.
#27 continúa abierta; no aceptación física/piloto por pruebas sintéticas.

## Home local en revisión; CI del productor verde — 2026-11-10

8bfa34b8ce61d1d38c550fce6e2db6bcd92944e3: Package 42942038918 SUCCESS en ambas
arquitecturas y Ecosystem 42942038658 SUCCESS. Watchers cerrados; sin SSH.
9da11e4 es commit LOCAL del opt-in/controller (44 Windows y 44 Linux PASS), aún
no publicado. Se publicará junto a la unidad visual cuando esta quede verificada.

Trabajo SIN COMMIT en HomeView/local_read_dialog/local_home y session_scope del
controller: composición LocalHomePorts validada, misma navegación/tema Home,
cinco páginas locales y ningún constructor API/Core legacy. Tabla V2/V3 intacta;
nueva UI solo con opt-in V4. Reutiliza el mismo widget de cámara/renderer y los
controles existentes, sin dos receivers ni otra credencial. Caducidad oculta Home,
reingreso renueva contexto y una confirmación vieja no cierra una sesión nueva.
97 regresiones Windows de API/Home/recuperación PASS en 29.580 s; ocho casos
nuevos de Home local PASS en 1.994 s. No aceptación visual o despliegue atribuida.
Pendientes render/QA, Linux (incluido native normal), revisión y publicación/CI.
No ejecutar instalación remota por inferir que el diseño ya está aceptado.

## Consultas locales integradas en el controller existente — 2026-11-10

Unidad LOCAL posterior a 8bfa34b: LocalReadConfig incorpora policies_enabled=False
por defecto y la opción no secreta HYDROBOX_LOCAL_POLICIES_ENABLED=0|1. Solo 1 con
socket/UID completos selecciona LocalPolicyClient V4. Las configuraciones actuales
sin la opción siguen eligiendo los clientes V2/V3; no hay fallback o autodescubrimiento.
No se modificó ningún desktop.env real, Jetson o servidor.

LocalReadController.request_policies usa el mismo BackgroundCall/slot y principal
que sensores/control/tickets de cámara. Una solicitud produce una página inmutable,
no un bucle de descargas o reintentos. `changed` retira solo la colección afectada,
conserva sesión y lecturas; errores de permiso cierran el canal y retiran todos los
datos. Close invalida la generación y descarta resultados tardíos. No llamadas
de red/SQLite en Qt ni otra tarea, sesión o timer. Aún no hay Home offline nuevo.

44 pruebas Windows PASS en 5.262 s y 44 Linux PASS en 4.746 s: opt-in estricto,
selección de versiones anteriores, lectura fuera de Qt/slot único, scopes,
revisión cambiada, cierre en vuelo, permiso denegado y regresiones de login,
control, cámara y modal. Logs del workspace `.artifacts/local-policy-controller-
windows.log` y `-linux.log`. Ambos ensayos usan clientes sintéticos y no hardware.
Pruebas nuevas incorporadas a ambos perfiles de paquete. Pendiente diff final,
commit/push y CI propia; esperar la CI de 8bfa34b antes de publicar otro SHA.

Siguiente preparación: reutilizar HomeView para navegación/tema con una composición
local explícita (sin pasar LocalPrincipal a HomeAPIPorts), cinco páginas que no
construyan adapters Core/API legacy, y el mismo visor/control local existentes.
Conservar la tabla como diagnóstico. No inventar datos históricos, nombres ausentes
o acciones centrales offline. No integrar páginas normales por un fallback a DB.
Hardware sigue diferido; A19–A21 después. No SSH propio o despliegue en esta unidad.

## Lectura de políticas instaladas preparada localmente — 2026-11-10

Publicado como 8bfa34b8ce61d1d38c550fce6e2db6bcd92944e3; remoto exacto verificado.
CI propia Package 42942038918 y Ecosystem 42942038658 en curso. No despliegue.
Siguiente unidad local iniciada: opt-in de V4 en configuración y consultas de
políticas a través del mismo LocalReadController/BackgroundCall. Todavía no UI
habitual nueva ni modificación de los archivos de configuración reales.

Base publicada 5580919648068c04bc2e0b2b04fe6fe594d9824e tiene CI propia Linux
Desktop package 42940115156 SUCCESS (AMD64 y ARM64). No se disparó Ecosystem para
ese cambio de test/MD; no se atribuye verde de otro SHA. La cámara instalada sigue
5a74, normal aceptado visualmente y recuperación actual pendiente de respuesta.

Nueva unidad local completa de lectura: IPC V4 aditivo `policy_page` y scope
`policies.installed.read`. Usa el mismo owner, socket, sesión y SQLite. Páginas
de ocho definiciones validadas; keyset UUID/revisión evita mezclar snapshots.
El cambio de revisión devuelve `changed` sin retirar el login; no se escribe
ningún registro, cursor de ejecución, journal u outbox. Ausente y snapshot vacío
se distinguen; no se confunden habilitación o recepción con estado físico.
V1–V3 conservados; sin SQL nuevo ni cambios de Core 12/SQLite 16.

Cliente Desktop V4 explícito LocalPolicyClient probado contra el servidor y
SQLite reales temporales Linux. Comparte token/conexión/slot del cliente existente,
devuelve DTOs inmutables, rechaza filas malformadas y descarta resultados tardíos.
Reutiliza parsers puros de acciones/horarios, sin identidad API o HTTP. Sus datos
de Smart Rules no contienen un nombre en el feed: no se inventa ese campo.
Las factorías GUI siguen seleccionando V2/V3. No está integrado en pantallas ni
instalado en Jetson. Contrato y límites en DESKTOP_LOCAL_POLICY_READS.md.

Pruebas finales ejecutadas, sin red, dispositivos ni datos reales:
- Linux: 105 casos de productor/Unix/login/control/cámara/runtime y feeds PASS
  en 54.122 s, incluido cliente Desktop real sobre el mismo canal. Log local
  `.artifacts/local-policy-catalog-linux.log`.
- Windows: 43 casos de cliente/compatibilidad y límites de cámara PASS en
  0.181 s, `.artifacts/local-policy-client-windows.log`.
- Linux: 83 casos de clientes/límites/empaquetado PASS en 0.732 s,
  `.artifacts/local-policy-client-linux.log`.
- SQLite/contrato en Windows: seis casos PASS y cuatro Unix omitidos en el corte
  previo de diez casos. La versión final tiene un E2E Linux adicional. Ese E2E se
  omite expresamente si se ejecuta solo con dependencias Edge, sin vendor Desktop;
  aquí sí corrió y pasó. No atribuir PASS a una plataforma que lo omita.
Los dos primeros intentos del ensayo de corrupción fallaron por fixtures que
violaban el CHECK de hash y reutilizaban revisión al restablecerse; corregidas las
fixtures. No fueron fallos de la lectura de producto ni se ocultan como PASS.

CI de paquete ahora incluye tests.test_local_policy_client en las dos arquitecturas
y su filtro por ruta. Pendiente revisión final, commit/push ordinario y CI del
nuevo SHA. No nuevos secretos, red, servicios, credenciales, migración o despliegue.
Web/infra ajeno se conserva; Mobile intacto. No SSH abierto.

Siguiente: configuración V4 explícita y lectura mediante el mismo LocalReadController
y su BackgroundCall, después integración de las cinco vistas habituales. No
activar V4 contra el Edge instalado antiguo sin un plan proveedor→consumidor.
Conexiones, sensores y Arduino siguen diferidos por el propietario. A19–A21 después
de Desktop/offline; #27 abierta. Mantener consulta de cuota y parada al 10% restante.

## Reanudación autorizada: validación de cámara y preparación offline sin Nano — 2026-11-10

Checkpoint de tests/documentación publicado como
5580919648068c04bc2e0b2b04fe6fe594d9824e; SHA remoto comprobado idéntico.
CI propia Linux Desktop package 42940115156 en curso. Ecosystem no fue disparada
por este cambio de tests/MD: no atribuirle un resultado nuevo. No despliegue.

La nueva instrucción del dueño levanta la pausa: continuar #27 y dejar conexiones,
sensores y Arduino pendientes hasta que entregue el inventario. Cuota real al
iniciar: 1% usado en 5 horas / 15% semanal. Base Desktop 5a74 y su CI verde;
los tres MD locales de la parada se conservaron. Web/infra ajeno intacto, Mobile
limpio y sin SSH propio. No reinstalar 5a74 ni pedir permiso o credenciales otra vez.
El dueño ya confirmó vídeo normal continuo y de buena calidad desde el menú;
matriz, progreso y documento de cámara actualizados con esa aceptación parcial.
Pregunta async para comprobar recuperación con 5a74 enviada; pendiente de respuesta.

Auditoría deUI offline: HomeAPIPorts exige identidadAPIhumana; no pasarPrincipal
local como API. IPC1–3 actual entrega snapshot/control/cámara, no catálogos de
calendarios/reglas. Edge ya guarda ambas definiciones. Integración habitual
requiere adaptadores locales yconsultaREAD de políticasinstaladas; no edición
central/despacho nuevo/SQLite desdeDesktop. Preparar después sus interfaces con
contrato explícito; no inventar datos ni adelantar A19–A21.

Unidad de software verificada: prueba nativa Main/Unix/H264/PyAV/Qt observa el
QLabel DURANTE decode retenido tras pérdida de AUs. Asegura imagen hasta el
deadline ORIGINAL del RGB, retiro al vencer aunque el servidor renueve, descarte
del decode tardío y recuperación con cuadros nuevos, sin recovery ni OFF físico.
Esto cubre el intervalo que los contadores post-feed no vieron en 368.
Cuatro casos nativos finales PASS en 15.193 s. Contenedor sin red/dispositivos,
montaje de fuentes read-only, misma imagen hydrobox-camera-gst-preview:local.
Control negativo: restaurar en memoria el reset antiguo falla exactamente en
assertIsNotNone(label.pixmap()), sin errores de setup/cleanup. El runner negativo
confirma EXPECTED_QT_REGRESSION_REPRODUCED=True. Logs locales del workspace:
`.artifacts/native-camera-qt-decode-gap-final.log` y
`.artifacts/native-camera-qt-decode-gap-negative.log` (salidas sintéticas, no vídeo).
No cambios de producto, contratos, SDK o servicios reales. Pendiente revisión,
commit/push ordinario de tests/documentación y comprobación de CI del nuevo SHA.

Después: concretar la lectura local acotada de políticas instaladas usando el
mismo owner/store/IPC; no abrir la SQLite desde Desktop ni fingir sesión API.
La UI habitual sigue pendiente. A19–A21 van después de Desktop/offline y los
datos de Nano/sensores/conexiones quedan en espera sin impedir este trabajo.

## PAUSA EXPLÍCITA DEL DUEÑO; cámara normal confirmada — 2026-11-10

El propietario respondió «Ya funciona, paramos por ahora y continuamos cuando se
restaure el límite de tokens» a la comprobación desde el menú normal: login normal,
un minuto de cámara, continuidad y calidad. Registrar aceptación visual de ese
recorrido con Desktop/cámara5a74. No extenderla a recovery con esta versión,
reinicio completo, pérdida de API, varios espectadores,30fps sostenidos ni cierre
integral de #27. La confirmación reemplaza el estado pendiente del último corte.

PAUSA MANUAL vigente y umbral de cuota anterior91%usado5h. No continuar desarrollo,
pruebas, instalaciones, commits ni pushes ahora. Retomar con cuota disponible y
nueva instrucción del dueño; la restauración por sí sola no dispara trabajo.
Solo se actualizó este checkpoint yAGENTS, sin cambios de runtime ni SSH.
Instalación vigente5a74bf38c7c083c23700af4897ed1dcd0085482b; backup/CI/rollback y
resultados técnicos completos en el corte siguiente. TodosSSH/watchers cerrados.
Conservar cambios documentales locales sin publicar hasta el próximo checkpoint
normal autorizado. Web/infra ajeno intacto.

Al reanudar: comprobar estado real/cuota/Git, incorporar confirmación a matriz y
progreso, publicar contexto ordinario cuando corresponda y seguir desde los
pendientes de cámara/offline de #27. Recuperación con el nuevo perfil y pruebas
operativas restantes siguen pendientes; A19–A21 permanecen después de Desktop.
No repetir instalación, pedircontraseñas ni reiniciar servicios por esta respuesta.

## PARADA SEGURA POR CUOTA:5a74 instalado, aceptación visual pendiente — 2026-11-10

Última lecturaREAL91%usado5h (9%restante),14%semanal. Regla deldueño activa:
NO nuevosdesarrollos/tests/commits/pushes/deploys; solo cierre yestecheckpoint.
No usar excepción antigua. Reanudar con cuota disponible e instrucción explícita.

Resultado5a74: helpercombinado ejecutadoUNAvez complete/passed. Desktop5a74
(10hashes), fuenteSOLOcámara5a74 (113hashes, solo gstreamer_capture cambia frente368),
PID15402/start54620995293/NRestarts0/active, AF_UNIX/INET/INET6. Core5736/start
4264704825/current905 preservado; SDK1420/config/Desktopmain iguales. SDKsynthetic
checker finalPASS. No nuevascredenciales/API/DB/DeviceAllow/Arduino/MQTT.
Backup `/root/hydrobox-camera-quality-20261110-5a74bf3` YAexiste consource.conf368,
result.json/service.log/desktop-install.log/sdk-check.log/rollback-package-path.txt.
NO repetir helper; inspeccionarresult/logs antescualquierreintento. RollbackDesktop
4ffDEB en~/Projects/normal-camera-4ff1446-v2/new-desktop.deb, sourcecamera368.
Fuente yDesktop anteriores368/4ff quedaron preservados para reversión.

CI propia5a74bf38c7c083c23700af4897ed1dcd0085482b: Package42896651353 SUCCESSambas,
Ecosystem42896651487 SUCCESS/evidencia9pasos passed. Descargas locales
.artifacts/camera-quality-5a74bf3-package y-evidence; manifests/JSONfinales ahí.
DEBnuevo SHA256 `b332d28c5c1d6ce47781b6d341ab8a5f050ba6d7538203099413d3eca1d28d78`.
SCP41945exit0; SSH40454cerradaexit0, watchers49482/81196terminaronexit0; ningún
SSH/proceso propio en vuelo. Otroswatchersanteriores tambiéncerrados.

Dueño YAconfirmó cierre deapp/diagnóstico antes instalar. Trasinstalar recibió
preguntaasync: abrir DESDEMENÚNORMAL, loginNORMAL, observar1min continuidad y
calidad, sincomandodiagnóstico. Aceptación todavía PENDIENTE; puedeabrirapp.
No atribuir éxito visual por resultpassed. 368 anterior fue RECHAZADO por usuario:
parpadeo5–6s/calidadhorrible aunque counters0, conservar esehecho.
5a74 aumentaobjetivo8000 manteniendo720p30 yconservaRGBconSUdeadline al reemplazar
IDRindependiente; error/expiración/stop/Pframes rotos siguencerrados. Pruebas35Win,
38Linux incl3MainE2E y13Gst PASS; enJetson solo técnica hastarespuesta deldueño.

GitDesktopHEAD/origin5a74 publicado, codeCIverde yya instalado. MDlocales
AGENTS/CURRENT_STATE ydocumentación de despliegue guardanresultados aún SINnuevo
commit/push porumbral; conservar ypublicar enpróximocheckpointnormal. Web/infra
ajeno intacto; nootrosreposeditados por esta unidad. #27 sigueabierta.
Siguiente trasrestablecer cuota: recibir/registrarpruebaGUI, medircorregido si
necesario, probarrecovery ycontinuidad segúnmatriz; noparchear/cambiarcaptura sin
causa. No repetirinstalación ni pedirmismopermiso/credencial/cierre yaresueltos.

## Aplicación5a74 iniciada UNAvez enSSH40454 — 2026-11-10

CIambasSUCCESS,DEBARMhashb332d28c5c1d6ce47781b6d341ab8a5f050ba6d7538203099413d3eca1d28d78
verificadoy10hashesextraídosporhelperantesinstalar. SCP41945exit0, stageJetsonlisto.
Helperapply-camera-quality-5a74bf3.py--apply-approved YAejecutado enSSH40454;
consultarresult/logs/root/hydrobox-camera-quality-20261110-5a74bf3 antesreintentar.
No repetir si existebackup. Terminarunidad segura/verificarresult/rollback/SDK/Core,
guardarPIDsycerrarSSH. Cuota88última; regla90 exigeparar trascheckpointseguro.
DueñoconfirmóGUIcerrada. DesplieguecorrigeDesktopdecoder ysource8000camera;
no configssecretos/SDK/Core/API. Aceptación visual posterior pendiente.

## CI5a74 completa verde; preparar aplicación combinada — 2026-11-10

Package42896651353/Ecosystem42896651487 SUCCESS, evidenciaSHA5a74y9pasos passed.
DEBARM descargadoen.artifacts/camera-quality-5a74bf3-package, hashahoraenmanifest.
GUIcerradaconfirmada por dueño. Helper5a74localASTPASS yrollbackDesktop4ff/fuente368
listo; aún NOtransferido niaplicado, backupquality NOexiste. SSHcerrados.
Cuota86%5h/14%semúltima: no aplicar si>=90; guardarunitsegura. SiguienteSCP/stage
validarhashes/CIpassed yhelperUNAvez, reportresult oinspeccionarrollback, noSDK/Core.

## Estado antes de esperar CI5a74: GUI cerrada y helper preparado — 2026-11-10

Dueño respondió«si» a cierre deHydroBox+diagnóstico. Mantenercerrados hastaaviso;
no pedir ese estado otra vez salvo drift. Código5a74bf38c7c083c23700af4897ed1dcd0085482b
publicado, CI Package42896651353/Ecosystem42896651487 todavíaenprogreso. Watchers
49482/81196 conlogs.artifacts/camera-quality-*-watch.log. NOgreen final todavía.
Helperlocal.artifacts/apply-camera-quality-5a74bf3.py ASTPASS, SHA256
`75e400cd2219b32afe1ffff2ffd1b66195ff817d6716b8fe0206e28d81d651f5`.
Guardas: ambasCI, SHAarchivo,113fuentes368preimage,10Desktop4ffpreimage/nuevoDEB,
Dependsidénticas/dpkgclean/arm64/GUIcerrada/Core5736/cámara14766/config/SDK1420.
Rollback DEB4ff +source368; SDKsyntheticchecker final. Backup exclusivo previsto
/root/hydrobox-camera-quality-20261110-5a74bf3 AÚN NOexiste; nohelperremoto aún.
Stage previsto~/Projects/camera-quality-5a74bf3. Manifiesto necesita hashDEBnuevo
trasdescargaCI; hoyNone yhelperrechazaaplicar. FuenteZIP SHA
`6e3e3fa5c364bec606a00e815c58abf3b217fd74166cc88b1a51cf346a31a7d2`.
NingúnSSHabierto. Instalado sigue368/cámara14766/Desktop4ff, visualRECHAZADO.
Próximo CI/descargarDEBARM/hashverificar10fuentes/metadatapassed/transferir y
aplicarUNAvez, guardarresult; dueño abrirá desde menú normal paraaceptación.
CuotaREAL80%5h/13%semusado: consultaraprox1min; al90 no iniciartrabajo/push/deploy,
checkpoint yparar coninterfacescerradas todavía oavisar cuándoabrir segúnestado.

## Segunda corrección5a74bf3 publicada; CI en curso, cerrarGUI pendiente — 2026-11-10

SHA5a74bf38c7c083c23700af4897ed1dcd0085482b publicado yremotoexacto. CI propia
Package42896651353/Ecosystem42896651487 enprogreso, watchers ylogs.artifacts
camera-quality-*-watch.log. FuenteZIP camera-quality-5a74bf3.zip preparada;
113Edgehashes: solo gstreamer_capture.py cambia contra368.10hashesDesktop:
solo services/camera_local_decoder.py cambia contra4ff. Manifiestoartifacts
camera-quality-5a74bf3-manifest.json aúnSINhashDEBnuevo, no usarhastaCI/descarga.
RollbackDEB4ff SHA0aa9fb947a8b56d631c7ea9dde208b69ff3180600734e1f5d30f3bbc5de619d6
ya enJetson ~/Projects/normal-camera-4ff1446-v2/new-desktop.deb; no reinstalarf499.

Pregunta async enviada al dueño para cerrar SOLOHydroBox ydiagnóstico, mantener
Ubuntu/servicios, antesDEBreinstall. Dueño YArespondió«si»: GUI ydiagnóstico CERRADOS, conservar asíhastaaviso. Permiso deploy
vigente. Instaladoaún368/cámara14766/Desktop4ff/Core5736, usuario veparpadeo5–6s
ymala calidad. NOse ha instalado segundoarreglo ni aceptadoelprimero. TodosSSH
cerrados. Prepararhelpercombinado dpkg+sourcecámara/rollback, sin secreto/SDK/API.
Consultarcuotaantescadapush/deploy ycada minuto si>=80; deteneral90concontexto.

## Dueño rechaza calidad/estabilidad de368; segunda corrección local probada — 2026-11-10

RespuestaGUI: imagen dura más pero aún parpadea cada5–6s y«resolución horrible».
NOaceptar368 visualmente ni interpretar0live-to-wait despuésfeed como0blankQt:
reset invalidaRGBdurantedecode, antesde que contador registreoutcome. Perfil
independiente1500 sacrifica calidad a720p; resolucióncaps no cambió.

Cambios LOCALES: objetivo8000kbit/s manteniendo720p30/H264/IDRporAU/cola1;
LocalH264Decoder._reset(preserve_frame=...) SOLO paraSPS/PPS+IDR completo después
discontinuidad. ConservaRGBanterior ySUdeadline original mientras decodifica el
nuevo. No extiende lease por metadata; error/stop/corrupción/Pframe/discontinuidad
dependiente siguen limpiando. Dospruebas nuevas verifican estado durante decode,
deadlineoriginal, expiración antes nuevoRGB yerrorcorrupto. Mainrevocación1sPASS.

35Windows PASS1.072s;38Linux (incluye3E2E Main/Unix/PyAV/Qt) PASS14.040s;
13GstMJPEG/NV12 PASS3.931s. Logs.artifacts/camera-quality-{decoder-windows-final,
native-final,gst-final}.log. Intentos previos detectaronfixturehash viejo yreloj
UTC incoherente de nuevasfixtures; corregidos sin debilitar guards. No atribuir
esos intentos a éxito. Fixture real sintético regenerado a8Mbit, hashgrafo vigente.

Instalaciónactual aún368/cámara14766/Desktop4ff; ninguna actualización más aplicada.
SSH80550 cerradoexit0. Docs delresultado368 yesta revisión aúnlocales sincommit.
Próximo commit/pushordinario/CI propia; luego preparar DEBARMnuevo ysourceSOLOcámara
conrollback4ff/368 yconfig/SDK/Corepreservados. Esta vez requiere cerrar Desktop
para reinstalar (nuevo decoder), pedir solo ese estado cuando paquete listo.
Permiso específico de despliegue/corrección vigente; no pedirpush/deploy otra vez.
Calidad/continuidad todavía requieren aceptaciónhumana. Cuota76%5h/12%sem usada;
si>=80 consultarfrecuente, al90 checkpoint yparar según regla deldueño. No excepción.
Web/infra ajeno intacto. #27 abierta.

## Histórico: Perfil independiente368923e instalado: esperaIDR0 en30s; GUI pendiente — 2026-11-10

Helper terminóUNAvez complete/passed. Backup
`/root/hydrobox-camera-independent-20261110-368923e` YAexiste; NOrepetir.
Fuente368923e SOLOcámara, PID14766/start
52571482262/NRestarts0/active, Core5736/start4264704825/current905 intacto.
113hashes verificados yconfig/Desktopmain4ff/SDK1420 iguales. CI propia
Package42892255938/Ecosystem42892255858 SUCCESS; evidencia9pasos passed.
Watchers74117/26569 terminados exit0, SCP19039exit0.

Ventana física posterior30.028s:754AUs/38seqgaps/39capturegaps>50ms,0esperasIDR,
0live-to-wait,0expired-on-arrival/after-feed,0decode>33ms. Live-after-feed755:
input/outcome se incrementan a ambos lados de decode, una AU puede cruzar borde
entre snapshots; no tratarlo como número exacto de cuadros presentados.
CPU49.95%deUNnúcleo/RSS61524KiB, decode5594.530ms acumulados. Antes30.025s:
768AUs/33gaps/497esperas/13live-to-wait; CPU49.86%/RSS109660KiB. Comparación
acredita eliminar espera de referencias en esta muestra; no 30fps sostenidos,
calidad visual ni capacidad multicámara. RSS es fotografía de procesos con
uptime diferente, NO atribuir reducción causal de memoria al arreglo.

Evidencia local.artifacts/camera-independent-installed-result.json yreporteJetson
~/Projects/camera-cadence-after-steady.json600. Pregunta async enviada al dueño
para observar1min en MISMAventana/loginNORMAL yreportar continuidad/parpadeo.
Aceptación visual todavía PENDIENTE, luego probarrecovery ysalir delobservador
volviendo al menú normal. No leer/password ni tocarCore/SDK/API por este check.
Medición guardada además en backup/post-measurement.json600. Core5736/cámara14766
active/NRestarts0 comprobados de nuevo; no cambios adicionales de configuración.
SSH80550 cerrada exit0; sinmedición ni comandos en vuelo.
Guardar resultados/docs antespush; #27 sigueabierta yWeb/infra ajeno intacto.

## Perfil independiente368923e YA aplicado; medición posterior EN CURSO — 2026-11-10

HelperUNAvez complete/passed; backup/root/hydrobox-camera-independent-20261110-368923e
YAexiste consource.conf8cefa42/pre-counters.json/result.json/service.log. NOrepetir.
FuenteSOLOcámara368923e, PID14766/start52571482262/NRestarts0/active. Core5736/
start4264704825/current905 preservado; Desktop4ff/config/SDK1420 iguales.
113fuentes verificadas, cambia solo gstreamer_capture.py. CI ambasgreen/evidencia9PASS.

SSH80550 ABIERTA con Python de observación en ejecución (sleep5+30s), sin cambios
adicionales. No enviarotrocomando hasta terminar. Escribirá reporte600
~/Projects/camera-cadence-after-steady.json yJSONstdout. Baseline30s anterior
~/Projects/camera-cadence-before-steady.json:768AU/497esperas/13live-to-wait,
49.86%UNnúcleo/RSS109660KiB. Noatribuir mejorahastaresultados ypruebaGUI.
Después preguntar estabilidadhumana loginNORMAL/recovery sin cerrar ni resetear
credenciales; mantener backup y no tocarSDK/Core/servidor. TodoswatchersCI cerrados.

## Perfil368923e TODA CI verde; preparar aplicación UNAvez — 2026-11-10

Package42892255938 SUCCESS ambasarquitecturas yEcosystem42892255858 SUCCESS.
Evidencia descargadaen.artifacts/camera-independent-368923e-evidence confirma
SHA368923e651ea4bc0eade01844321aacbc2281df1 y9pasos passed; resultadosfinalesJSON
preservados. SSH80550 abierta, fuente física todavía8cefa42/PID13471/Core5736.
Stage yhelper ya verificados, falta metadataCIpassed yhelper--apply-approved.
Backup/root/hydrobox-camera-independent-20261110-368923e aún NOcreado. Helper
crearábackup/pre-counters yactualizaráSOLOsource.conf/cámara. NO repetir trasbackup;
consultarresult siinterrupción. Trascompletar, esperararranque/medir30s comparar
baseline30s anterior ypediraceptación visual. No cambiarDesktop/Core/auth/SDK.

## Perfil independiente368923e publicado; CI en progreso y baseline guardada — 2026-11-10

SHA368923e651ea4bc0eade01844321aacbc2281df1 publicado origin/feature/db-v2,
ls-remote exacto. CI propia Ecosystem42892255858/Package42892255938 en progreso;
watchers74117/26569 conlogs.artifacts/camera-independent-*-watch.log. No verde aún.
FuenteZIP.artifacts/camera-independent-368923e.zip SHA256
`9d0d7847dfd37eae9a91a5d5afd14910c1df6e3d76067c22bcf2d54c5a8bec8f`.
Manifiesto113fuentes; único cambio contra8cefa42:gstreamer_capture.py.
Helper.artifacts/apply-camera-independent-368923e.py yfuente transferidos
SCP19039exit0/stageJetson verificado, aún SINaplicar. HelperSHA256
`922aa070d62fb22c5e7714ca4a73738a5745fe85c2c78138a57524b7e2cd2387`;
backup exclusivo/root/hydrobox-camera-independent-20261110-368923e NOexiste.
Guardas CI/SHA/Core5736/cámara13471/preimágenes113/config/SDK1420, rollbackfuente8;
antes de cambios comprueba observadorGUI vivo y guarda pre-counters.json.

Medición física30.025s conperfilANTERIOR:768AUs/33gaps/497esperasIDR/13live-to-wait,
0expired-on-arrival, decoder2184.945ms acumulados; cámara49.86%deUNnúcleo yRSS109660KiB.
Reportesafe local.artifacts/camera-cadence-before-steady.json yJetson
~/Projects/camera-cadence-before-steady.json600. Solo contadores, no imágenes.
App diagnóstica sigue abierta por dueño, SSH80550 abierta sin comando en vuelo.
Próximo transferirstage/helper, esperarCIverde, metadataCIpassed/aplicarUNAvez,
medir≥30s recuperado ypreguntarvisual. No tocarDesktop/Core/SDK/auth/servidor.

## Parpadeo medido: fix local de AUs independientes verificado — 2026-11-10

Dueño respondió «Diagnóstico abierto». SSH80550 ABIERTA; se recogieron contadores
sin imágenes/AUs/credenciales. Muestras122.074s y178.116s del observador:
1580→3091AUs,71→141seqgaps,75→145capturegaps>50ms,677→1516esperaIDR,
903→1575live,33→67live-to-wait,0expired-on-arrival ambas; decode7263.783→12408.443ms.
Tramo56.042s:1511AUs/70gaps/839esperas/34transiciones/3.405ms decode medio.
Esto demuestra el efecto de pérdida de referencias con keyint30/cola1. No
demuestra cable perfecto ni identifica cada origen de descarte. Servicio/cable
sin resets USB registrados en lectura anterior. Desktop normal al REABRIR con
vídeo aceptado parcialmente; estabilidad todavía NO aceptada.

Fix solo producto en gstreamer_capture.PIPELINE: key-int-max1, con SPS/PPS cada
IDR. Mismo H264/caps/720p30/bitrate1500/cola1/decoder/TTL/permisos/SDK; no auth
fallback ni pérdida ignorada. Fixture GStreamer1.20 regenerado solo videotestsrc,
35AUs/150720bytes; hash pipeline vinculado. Diseño/evidencia/rollback en
DESKTOP_CAMERA_INDEPENDENT_FRAMES.md.

Pruebas: nuevo ensayo falló38subcasos con perfil anterior. Trasfix:33decoder/
expiry Linux (36enumeradas inicialmente/3E2Eskips porpath faltante),33Windows
PASS1.214s;13Gst nativas MJPEG/NV12 PASS3.476s;3Main/Unix/PyAV/Qt E2E PASS14.240s
con PYTHONPATH corregido para Edge. Logs `.artifacts/camera-cadence-{red,
decoder-native,gst-native,main-native,windows}.log`. No atribuir los3skips a éxito;
los3E2E se ejecutaron aparte y pasaron. Git diff check PASS.

Próximo revisar/commit/push ordinario, CI exacta, release SOLOcámara nuevoSHA con
diff113fuentes/solo gstreamer_capture, backup exclusivo yrollback source8cefa42.
Desktop4ff/Core905/SDK/config/SQLite/servidor preservados. Tomar baseline actual
del observador antes de restart ydelta≥30s después; pediraceptación visual.
Fuente física aún8cefa42/PID13471/Core5736, sin cambios aplicados por este fix.
No tocar archivoInstalled ni aumentardeadline para ocultarparpadeo. Cuota54%/8%
última; consultar antespush y periódicamente. Web/infra ajeno intacto. #27abierta.

## Histórico: Vídeo normal confirmado al reabrir, pero parpadea también en recuperación — 2026-11-10

Dueño abrió de nuevo Desktop (NO fue reconexión con ventana abierta) y confirmó
vídeo que se actualiza con login NORMAL. Reporta alternancia de imagen y
«Esperando imagen autorizada» aproximadamente cada segundo; también ocurría en
recovery y no lo había reportado. Aceptación de arranque normal PARCIAL; estabilidad,
reconexión y resto del piloto pendientes. No atribuir cable o servidor sin evidencia.

Diagnóstico solo lectura: SSHJetson49385 cerrada exit0 al terminar, sin tareas
en vuelo; Core5736 y
cámara13471 siguen active/NRestarts0, fuente8cefa42. Kernel última hora:0entradas
USB/video, sin resets/desconexiones/errores registrados. Esto NO garantiza cable
perfecto. Decoder compartido invalida referencias ante salto de secuencia o
captura>50ms y espera SPS/PPS/IDR; fuente usa key-int-max30 (un IDR/segundo) y
appsink drop=true/cola1. MEDIA también conserva un solo AU por visor y espera
renovación de permiso antes de enviar el siguiente. Son hipótesis verificables,
NO se ha elegido arreglo ni ampliado umbrales/permisos/colas.

Diagnóstico temporal preparado y transferido vía SCP61230exit0:
`/home/fkppl/Projects/jetson-camera-cadence-diagnostic.py`, SHA256
`1d1f8db4ef5658b68ca860a1e0aead57075832aaddc67b782256cb6535b5e868`.
AST local yhashremoto PASS. No modifica archivos instalados: arranca la misma
aplicación/identidad con observador de LocalH264Decoder.feed, agrega solo contadores
(seqgaps, capturegaps, expiraciones, esperaIDR, tiemposdecode) en un hilo aparte.
Reporte600 `~/.local/state/hydrobox/camera-cadence-diagnostic.json`, sin píxeles,
AUs, nonce, grant, token ni password. No abre otra captura ni cambia servicios.

Pregunta async al dueño: cerrarHydroBox, ejecutar en terminal GRÁFICA (noSSH)
`python3 -B ~/Projects/jetson-camera-cadence-diagnostic.py`, loginNORMAL/Inicio,
mostrarcámara30seg yresponder«Diagnóstico abierto», dejándolo abierto. ESPERAR
esa respuesta/reporte antes de decidir fix; no leer memoria de sesión ni tokens.
Después recoger contadores víaSSH y contrastar con ejemplo sintético; conservar
caducidad<=1s y reset seguro de H264 roto. Ningún cambio de producto/commit/push
nuevo por este diagnóstico aún. Web/infra ajeno intacto. Cuota44%5h/7%semanal usada.

## Corrección nosniff8cefa42 instalada; prueba humana normal pendiente — 2026-11-10

Checkpoint documental `41e9a37304c569981523226d82250eb9811f72e7` publicado a
origin/feature/db-v2 y SHA remoto exacto comprobado; consulta CI de ese SHA vacía
(solo documentación, filtros de paths). La CI del código8cefa42 ya está verde.
Desktop limpio tras publicar, Mobile limpio, Web conserva solo infra/ ajeno.
Esta nota posterior queda para el próximo checkpoint normal; no otro push solo
para anotarlo. Todos los SSH/watchers propios cerrados, sin trabajos en vuelo.
Se requiere respuesta del dueño a la prueba GUI antes de acreditar vídeo normal.

CI propia completa: Package42884590039 SUCCESS amd64/arm64 y Ecosystem42884589798
SUCCESS. Evidencia descargada `.artifacts/camera-nosniff-8cefa42-evidence/`
hydrobox-ecosystem-evidence.json confirmaSHA8cefa42663bb15dffa58b4676f6490564b701f84,
Web648 yMobile196 y nueve pasos passed. Watchers15521/37700 terminaron exit0.

Helper `.artifacts/apply-camera-nosniff-8cefa42.py` aplicado UNAvez y terminó
complete/passed. Backup `/root/hydrobox-camera-nosniff-20261110-8cefa42` YAexiste,
contiene source.conf anterior600, service.log yresult.json. NO repetir helper.
Nueva fuente SOLOcámara8cefa42;113archivos comprobados, único cambio de producto
camera/https_local_verifier.py. CámaraPID13471/start50285344699/NRestarts0,
AF_UNIX/AF_INET/AF_INET6, enabled/active. Core5736/start4264704825/current905
sin restart. Hashes de camera.env, Desktopconfig, Desktopmain4ff y1420SDK iguales.
No se reinstaló Desktop, no hubo cambios en servidor, contraseñas, DB ni permisos
del dispositivo. Backup conserva rollback a fuente4ff; no borrar releases.

Pregunta async enviada tras activar para confirmar vídeo vivo con loginNORMAL y
si la app quedó abierta (reconexión) o se reabrió (solo arranque). ACEPTACIÓN AÚN
PENDIENTE. Lectura posterior contó0fd de vídeo; no sabemos si app estaba abierta,
no acredita fallo ni éxito del vídeo. No usar active como prueba de imagen.
Evidencia local `.artifacts/camera-nosniff-installed-result.json`.
SSH83524 cerradaexit0; VM28327 cerradaexit0, sin procesos propios en vuelo. Próximo
guardar/publicarcheckpoint documental y recibir pruebaGUI antes de más acciones.
Cuota última41%5h/6%semanal usada. Web/infra ajeno preservado; #27 sigue abierta.

## Histórico: Nosniff8cefa42: CI completa verde; aplicar SOLO cámara — 2026-11-10

LinuxPackage42884590039 SUCCESS ambas arquitecturas; Ecosystem42884589798 SUCCESS.
Resultados finales exactos guardados en.artifacts/camera-nosniff-*-ci-final.json;
metadata CI aprobada validada porSHA/status/conclusion, sin atribuir otraejecución.
Fuente yhelper ya transferidos/verificados enJetson, stage preparado. SSH83524
abierta, Core5736/cámara12797 todavíaen4ff; backupnosniff NOcreado aún.
Siguiente copiar metadataCIpassed a stage yejecutar helperUNAvez; backup exclusivo
/root/hydrobox-camera-nosniff-20261110-8cefa42, revisarresult si sesión seinterrumpe.
No tocarDesktop/SDK/Core/current/SQLite/servidor. Tras reiniciar solo cámara,
comprobarhashes/PID/preservación ypreguntar porvídeo conMISMOloginNORMAL.

## Corrección nosniff publicada; CI en progreso, Jetson aún4ff — 2026-11-10

Commit8cefa42663bb15dffa58b4676f6490564b701f84 publicado aorigin/feature/db-v2;
SHA remoto exacto comprobado. CI propia: LinuxPackage42884590039 y Ecosystem
42884589798 en progreso. Watcherslocales15521/37700 registran.logs en.artifacts;
no atribuir verde hasta terminación. NO desplegar nuevo código antes de CI propia.
FuenteZIP `.artifacts/camera-nosniff-8cefa42.zip`, SHA256
`d5fceb8a100fbea4bcbbef79b511b64d9547dae2a3fafe9737d1a4b357c30ade`.
113fuentes, diff contra4ff SOLOcamera/https_local_verifier.py comprobado porhash.
Helper `.artifacts/apply-camera-nosniff-8cefa42.py` preparado con guardas CI/SHA,
CorePID5736/cámara12797, source4ff/all113preimages, backup/rollback exclusivo
/root/hydrobox-camera-nosniff-20261110-8cefa42. Transferido y verificado en Jetson por SCP4656exit0; stage preparado, NO aplicado.
Instalará release separada8cefa42 y reiniciará SOLO cámara; Desktop/SDK/servidor,
config/credencial/SQLite/Corecurrent905 intactos. Helper SHA798b79c92d852af1b3f639a6ea4fddd99f87f7207844f87507bf1741c171cd31.
SSHJetson83524 abierta sincomando
corriendo; SSHVM28327 CERRADAexit0, no cambios enVM por diagnóstico. Dueño espera
corrección; loginNORMAL sigue sin imagen, aceptación NO aprobada. Próximo recoger
CIpropia, metadataCIpassed, transferir/checksum/aplicarUNAvez, pedirpruebaGUI.

## Login normal falla: incompatibilidad nosniff reproducida y corregida localmente — 2026-11-10

Dueño confirma login normal, pero imagen ausente y mensaje de conexión/recovery.
La aceptación normal NO pasó. SSH Jetson83524 y VM28327 abiertas, solo diagnóstico.
Core5736 y cámara12797 active/NRestarts0. MEDIA2 hello real responde desafío
válido con29998ms restantes, sin leer credenciales ni capturar una sesión humana.
Nginx registra POST2011086bytes y POST200218bytes repetidos: emite/verifica permiso.
Consulta HTTPS sintética sin permiso devuelve403 y dos cabeceras idénticas
X-Content-Type-Options: nosniff. Código SecurityHeaders Laravel y Nginx C02
confirman ambos emisores. No se imprimieron tokens, cuerpos ni configs secretas.

Parser4ff rechazaba toda cabecera duplicada antes de interpretar el permiso.
Repro nuevo falló antes del cambio (dos variantes, Content-Length/chunked).
Fix mínimo acepta SOLO X-Content-Type-Options repetida con valor nosniff idéntico.
Content-Length, Transfer-Encoding, Content-Type, valores conflictivos y duplicados
desconocidos siguen rechazados. Tamaño máximo, TLS/hostname, origen, nonce, scope,
presupuesto250ms y vencimiento1s intactos. No nueva API, permiso ni dependencia.

Pruebas:28Linux PASS5.600s sin skips, incluyendo5TLSreales y7UnixMEDIA;28Windows
PASS0.984s/12skips de plataforma. Primera imagen Linux gst-preview omitió5TLS por
no tener generador de certificados; se repitieron en imagen camera-verify que
sí tiene OpenSSL, resultado anterior completo. Dos lanzamientos sin escalación
no empezaron y fueron cancelados; no contarlos como resultados de pruebas.

Siguiente: commit/push ordinario a feature/db-v2, CI propia, preparar release
root-owned SOLOcámara con diferencia de un archivo respecto4ff, rollback por
source.conf y reinicio solo cámara. No reinstalar Desktop/SDK ni recrear servidor;
no tocar Core/current/SQLite/password/DeviceAllow. Permiso específico de despliegue
y pruebas ya vigente, corrección dentro del mismo alcance. Tras aplicar pedir
confirmación de vídeo con la sesión normal; no asumir reconexión si app cerrada.
Cuota última26%5h/4%semanal usada. Web/infra ajeno preservado, #27 abierta.

## Histórico: Cámara nativa normal instalada: verificación técnica aprobada, GUI pendiente — 2026-11-10

Checkpoint documental `04e6f0aef40de1d950ddf65ab32aae689f6a0c6a` publicado a
origin/feature/db-v2; ls-remote confirmó el SHA exacto. Consulta de runs del SHA:
ninguno en esa lectura; no atribuirle la CI del código4ff ni generar otra por
esta anotación. Git Desktop limpio tras push; Web solo infra/ ajeno sin tocar,
Mobile limpio. Esta nota posterior queda para el siguiente checkpoint normal.
SSH38240 cerró exit0, sin tareas remotas pendientes. Se espera la respuesta GUI
del dueño para comprobar vídeo nativo normal antes de nuevas pruebas físicas.

El despliegue específico autorizado terminó en Debian y Jetson. El helper R2
registró complete/passed. Backup final de Jetson:
`/root/hydrobox-native-camera-20261110-4ff1446-r2`, con result.json, install.log,
unit-check.log, sdk-check.log, configuraciones anteriores600 y DEB f499 de rollback.

- Desktop4ff: nueve hashes instalados correctos.
- Cámara4ff en release separada: PID12797, inicio monotónico48107079870,
  NRestarts0, enabled/active; AF_UNIX, AF_INET y AF_INET6.
- Core conserva PID5736, inicio4264704825, current905, AF_UNIX y NRestarts0;
  enabled/active, sin reinicio.
- Los1420 archivos del SDK y el launcher conservan sus hashes. Verificador
  instalado: cuadro sintético1280x720 aprobado, Python3.10.12, Qt5.15.3 y13pins.
- Sockets MEDIA992:994 y auth993:994 mantienen modo660.
- Desde el usuario de cámara: TLS válido y prueba sintética inválida rechazada
  con403 en59ms. Este ensayo no autoriza una sesión humana ni acredita vídeo.
- Backend648 ya healthy/Core12; DBPID1222 sin reinicio. Al operar app conservar
  el tercer Compose `compose.native-camera.yaml`.

No hubo migraciones, descargas de dependencias, reset de contraseña ni cambios
de SDK o DeviceAllow. Serial, MQTT y calendarios físicos siguen deshabilitados.
Evidencia local: `.artifacts/normal-camera-jetson-installed-result.json`.

El primer intento APT --no-download falló antes de desempaquetar; el backup
sin-r2 conserva sus logs y resultado. Dpkg audit limpio y preimágenes intactas
se comprobaron antes de R2. R2 verificó ambos logs, todas las preimágenes y Depends
iguales, y usó dpkg --install local. No borrar backups ni repetir helpers.
Paquete Jetson v2:59075569bytes, SHA256
`1bbd35b13a634a176fcd5f910168e305cdc044f36cf2a4a6c5ba26f1078ad04d`.
Helper R2: SHA256
`7bf3648d36ff834fa2680745971838d1ea8450234f450a059a85f4dc7e9bfb40`.

Pregunta async enviada: abrir HydroBox desde el menú, login NORMAL, confirmar
vídeo vivo y dejar la ventana abierta. No atribuir aceptación hasta respuesta.
Después probar vistas/cierre/reentrada, reconexión y caída API con una sesión
preparada. Recovery ya aceptada históricamente; login normal todavía pendiente.
#27 sigue abierta; Nano/HIL y medios Web/Mobile siguen pendientes, A19–A21 después
Desktop. SSH38240 cerrada exit0 al terminar; ningún comando remoto en vuelo.

Próximo checkpoint: publicar únicamente esta documentación revisada a
origin/feature/db-v2 (autorización ordinaria vigente), verificar SHA remoto y
registrar resultado. La CI del código4ff ya está verde; no repetir suites por
cambios exclusivos de documentación. Web/infra ajeno intacto. Cuota17%5h/3%semanal
usada antes del checkpoint. No hay pausa manual vigente.

## Jetson primer intento detenido antes de desempaquetar — 2026-11-10

Helper ejecutadoUNAvez; backup/root/hydrobox-native-camera-20261110-4ff1446 existe.
Resultadofailed/install-desktop: APT --no-download devolvió Internal Error,
Pathname to install is not absolute. Mismo error antes de rollback. Amboslogs
sinPreparing/Unpacking/Settingup; Desktopmainf499 intacto ydpkg audit clean.
Release4ff NOexiste. Core5736 intacto; no restart cámara ni SDKmodificado.
No repetirprimerhelper. R2 conserva backup1, exige ese fallo/ausenciadesempaquetado,
revalida todaspreimágenes y usa dpkg --install sobreunDEB local hashfijo yDepends
idénticas al anterior, sin resolver/descargar dependencias. BackupR2 exclusivo:
/root/hydrobox-native-camera-20261110-4ff1446-r2. Mismaautorización vigente.
SSH38240 abierta. Próximo transferirhelperR2/revalidarhash/aplicarUNAvez.

## Jetson: paquete v2 verificado, listo para aplicar una vez — 2026-11-10

Transferencia SCP93175 terminó exit0. Paquete Jetson v2 independiente del ZIP
histórico:59075569bytes, SHA256
`1bbd35b13a634a176fcd5f910168e305cdc044f36cf2a4a6c5ba26f1078ad04d`.
Incluye DEB4ff, rollbackf499, fuente113archivos ydropin; no SDK/credenciales.
Helper `.artifacts/apply-normal-camera-jetson-4ff1446.py`, SHA256
`0e738eab646bb42a9aefc586ca632d03e7f56d1f0c77e152bbeb80637a93c0ed`.
Selftest preservaciónbytes/duplicados/traversal PASS. SesiónSSH38240 abierta;
stage `/home/fkppl/Projects/normal-camera-4ff1446-v2` verificado remotamente.
Siguiente `sudo python3 -B .../apply-normal-camera-jetson-4ff1446.py --apply-approved`
UNAvez. Backup/root/hydrobox-native-camera-20261110-4ff1446 protege de reintentos;
si existe consultarresult/logs ANTESderepetir. Autorización despliegue YA vigente.
Backend ya completo, CorePID5736/current905 y SDK deben permanecer intactos.

## Reanudado con cuota disponible; preparar actualización Jetson autorizada — 2026-11-10

CuotaREALrestaurada1%5h/0%semanal usado. GitHEADa4f/docs3locales previos conservados,
Web/infra ajeno intacto. No repetirVMya completada ni pedirpermiso. SSHJetson38240
ABIERTA/sudo validado para preflight actual: Core5736/start4264704825/cámara8148
activos, source905/7f, Desktopcerrado, configSHA64correcto ymainf499 igual. Backup
Jetson /root/hydrobox-native-camera-20261110-4ff1446 NOexiste. Helperlocal
.artifacts/apply-normal-camera-jetson-4ff1446.py preparado conbackup/rollback,
oldDEBf499 disponibleen .artifacts/candidate-f499603-arm64 (SHA3d5ecf3...64),
new4ffCIverde ya validado. AÚN sintransferencias/instalaciónJetson.
Próximo selftest/helper/bundle v2 conmetadata64 correcta, transferir/verificar,
aplicarUNAvez yguardarresult/acceptance. SDK/Core/password se conservan.

## Histórico: PARADA SEGURA POR CUOTA: VM terminada, Jetson aún pendiente — 2026-11-10

Última consultaREAL90%usado5h (10%restante),57%usado semanal. Parar según política
del dueño: NO nuevos desarrollos/suites/commits/pushes/instalaciones desdeumbral.
Solo estecheckpoint. No pausa manual; reanudar con nueva instrucción y cuota.

Resultado REAL: BackendPHP648 desplegado/healthy/Core12ready y403pruevainválida,
DBPID1222intacto; appnewimage86eeaae688fe76da720ee97c10f32416795c7b3f8e26e114fd674f67a173e113.
Backup/result.json/root/hydrobox-native-camera-20261110-4ff1446 PASSED; NOrepetir
helper ni volver a crearbackup. Mantener compose.native-camera.yaml aloperarapp.
SSH3361/89247/SCP30616 ytodoswatchersCIs cerrados. No procesos propios abiertos.

Jetson SIN actualizar: Desktopf499603/Camera7fdfdfa/Core9059798, .deb4ff yfuente
todavía NOtransferidos allí, no restarts ni archivos parcialmenteinstalados.
La siguienteunidad es preparar/aplicar helperJetson conbackup/failclosed/rollback:
verificarCorePID5736/start4264704825, cámara8148, Desktopcerrado, SDKpreservado;
revalidar hashes actuales cortos, instalar release4ff SOLOcámara (sin currentCore),
APIURL+AF_INET/6 dropin/SOLOrestartcamera yDEB--reinstall/deviceKeyDesktop.
Después pedir aceptación humana loginNORMAL/video/reconexión/recovery. El dueño
YA AUTORIZÓ TODOeseplan explícitamente: «Sí, aplica el plan verificado». NOpedir
otra autorización despliegue/SSH/password; no exportar ni guardarsecretos.

PREIMAGE Desktopconfig real, confirmada consha256sumenlínea64sinwrap víaSSH89247:
67c6faec36276e9eb48c15b38b1eeb240642313f3b3f2a6b3087d377e2fd8137.
Los4hashespreflight transcritosconchar duplicado enTTY se corrigieron enMDlocal;
`.artifacts/normal-camera-ci-4ff1446/preflight-corrections.json` es autoridad para
el siguientehelper. TODOS64chars comprobados. ZIPde revisiónv1 permanece
INMUTABLE: sus binarios/source/provider/hash/CI son correctos, pero metadataPlan/
cfgSHA65 anteriores deben usarcorrecciones; NO reutilizar esasguardas erróneas.
No modificar v1inplace ni desactivarverificaciones. Puede producirse v2metadata
al reanudar antestransferencia. ScriptVMlocalcorregido ya funciona yquedaenartifacts.

GitDesktopHEAD/origin a4f1d6850f60ebadd31d02bcf06d5248efca09b3; código4ff1446
con TODACIverde Package42873569186/Ecosystem42873569252. MDlocales3modificados
AGENTS/CURRENT_STATE/DEPLOYMENT_PLAN guardan deployment/erratas; NOcommit/push
porumbral. Incorporarlos al próximocheckpoint normal antespush. WebHEAD648/solo
infraC02untrackedajeno intacto; Mobile sin cambios. #27 sigue abierta, A19–A21
despuésDesktop yNano/inventario/calibraciones físicas aún dueñopendientes.

## Histórico: Backend VM YA ACTUALIZADO y comprobado; Jetson pendiente — 2026-11-10

Helper completópassed, readyCore12 y prueba inválida403. DBPID1222 idéntico antes/
después; app/nginx/dbhealthy. SOLO app recreada yNginxrecargado; noDB/credenciales/
migraciones ni CoreJetson tocados. Imagen nueva verificada por2trozos32chars:
sha256:86eeaae688fe76da720ee97c10f32416795c7b3f8e26e114fd674f67a173e113.
Backup/result/logs root /root/hydrobox-native-camera-20261110-4ff1446; NOrepetir
helper. FuentePHP5archivos648 ytercercompose.native-camera.yaml activos, mantener
tercerCompose paraapp futuros. Antiguoapptaglocal/IDc4df... conservado pararollback.
SSH3361 cerradaexit0 trascomprobación. Jetson siguef499/7f/905sinactualizar;
no .debsource4ff transferidos ni cámara reiniciada. Permiso de aplicarJetson
SIGUEvigente, no volver a pedirlo al continuar. Últimacuota88%5h/56%semanal:
consultarfrecuente, no iniciar instalación física si>=90. Guardar faseVMcompleta.

## Histórico: VM helper EN EJECUCIÓN en stage build; backup creado — 2026-11-10

SCP30616exit0 helper corregido/AST yTODOSdigests64PASS. SSHVM3361 ABIERTA con
helperapply ejecutándose, últimoJSON stagebuild. Backup root
/root/hydrobox-native-camera-20261110-4ff1446 YA creado; NO reejecutar. result.json,
build.log yactivate/rollbacklogs allí.5PHP+compose.native-camera.yaml enFUENTE
server preparados; imagen vieja aún sirve hasta stage recreate-app. El helper
terminaapp+reload/ready403+DBPID o restaura fuente/app automáticamente alfallar.
Antes de reiniciartrascorte, inspeccionarresult.json/containers, no repetirscript.
Jetson AÚN SINCAMBIOS, fuente4ff/DEB no transferidos allí.

Dos transcripciones adicionales deTTY también tenían65chars; releídos por
primeros/últimos32 verificables. Valores EXACTOScorrectos:
oldImage sha256:c4df9a0489da749555161ecab206e40af47eec316e2975fa1199c20406043d49
privateoverride57aed9818a88fcd7de47f384dccbc9ae19b09149e70ffe76b911003a6abd0105.
Valoreshistóricosconchar4/9duplicado eran erroresdevisualización/transcripción,
no cambios reales. Helperguardas NO debilitadas; primer intentoabortóantesbackup,
SCP21587canceladoANTEStransferal fallarchecklocal; imágenes/API aúnpreservadas.
Plan/BUNDLEmetadataantigua puedecontenerhashpreflighttranscrito; usarestos64chars
yhelper corregido, manteniendo hashes binariosDEB/source/proveedor/CIverificados.
CuotaREAL86%5h/56%semanal; no comenzarJetson si llega90, cerrar faseVM segura.
Permiso específico DEPLIEGUE SIGUE vigente y no debe pedirse otra vez.

## Histórico: Helper VM abortó ANTES de cambios por hash transcrito; corregido — 2026-11-10

SCP60197 exit0 copió5PHPZIP yhelper a/home/hydrobox. EjecuciónSSH17005 exit1
enassertAppServiceProvider ANTES backup/sourcewrite/build: un carácter6 duplicado
al transcribir salidaTTY. Se compruebaGit8e1dc41 SHA correcto
e0124b526a31b00d164aebf4f1393ad4dbd62db4836f34c014d1d66b829e6bdf (64chars),
noe66bdf (65chars histórico erróneo abajo). Guardaintegridad NO retirada. Helper
localcorregido se retransfiere. Backend/Jetson siguen sin actualizar todavía,
backup/root/hydrobox-native-camera-20261110-4ff1446 aún no creado por ese intento.
CuotaREAL81%5h/55%semanal: consultar entrelotes; permiso deploy vigente.

## Histórico: DESPLIEGUE AUTORIZADO explícitamente; iniciar backend primero — 2026-11-10

Dueño respondió «Sí, aplica el plan verificado» a pregunta específica4a7a63fb:
autoriza5PHP/rebuild-recreateSOLOapp+reloadNginx, DesktopARM--reinstall yrelease/
HTTPS/restartSOLOcamera enJetson, conservando Core/SQLite/SDK/password/Arduino/MQTT.
NO repetir permiso. Plan/BUNDLE verificadosya listos. Código4ff1446 CI ambasverdes;
docs a4f1d6850f60ebadd31d02bcf06d5248efca09b3 publicado/remotoexacto (solo3MD desde4ff).
Cuotaantesdocpush76%/54%usado. Consultarfrecuente y guardar fase segura si>=90.
Últimoestado ambosSSH cerrados, ningún cambio real AÚN. Siguiente prepararhelper
failclosed/sourceZIP y transferir porSSH, backendprimero; registrarbackup path e
IDs/sesiones/resultadosantescontinuarJetson. No reejecutar un helper si su backup
yaexiste sin revisar result.json/logs. No guardarcredenciales. Usuario ya dioaccesos.

## Histórico: 4ff1446: TODA CI verde, bundle/plan listos; despliegue NO autorizado — 2026-11-10

Ecosystem42873569252 SUCCESS21m19s, propioSHA4ff1446, sinrerun. Package42873569186
SUCCESS ambos. Artefacto .../normal-camera-ci-4ff1446/ecosystem/
hydrobox-ecosystem-evidence.json downloadedconfirmaoutcomepassed,9checks passed,
Desktop4ff1446/Web648023b/Mobile196229be. Nuevo contratoLaravel/Python y roles/
Gst tambiénstepsSUCCESS. Demora legítima del harness, NOtimeout en esteintento.
Watch21755 y78374 cerradosexit0; SSHVM61715/Jetson52813 cerradasexit0. No procesos
propios ni cambiosinstalados pendientes. IncidenteQt histórico no se declararesuelto.

Bundle revisión LOCAL .artifacts/hydrobox-normal-camera-4ff1446.zip,
29679558bytes/SHA2565517e64767237eb4d0eb33afdb8caa76b33ce77e82c24578019b09bca38051b7,
13miembros. `.artifacts/normal-camera-release-4ff1446` staging, SHA256SUMS/rootplan/
METADATA conci success/nuevehashesARM/.deb/sourceZIP/proveedor5PHP/templates
aditivos. Zip/testzip y todoshashes internosPASS. NOSDK/credenciales reales.
Plan docs DESKTOP_NORMAL_LOCAL_CAMERA_DEPLOYMENT_PLAN ya contiene comandos C02
exactos ypreflightJetson, rollback y `apt-get --reinstall` obligatorio porversion
0.1.0+ci igual a instalada. No usarrestoredeDB: ningunamigración requerida.

Siguiente: commit/push docs de plan/inventario con contexto (unidadnueva, no push
solo de estadoanterior), comprobarremoto. Después PEDIR aprobación específica
de aplicar plan (PHPapp rebuild/recreate+reloadNginx, DesktopDEB ycameraonlyrelease/
HTTPS/restart, sinCore/SQL/SDK/password/Arduino/MQTT). No ejecutar por permiso
local original ni por provisión de SSH. Dueño solo dio accesoSSHpara estepreflight.

## Histórico: Inventario VM/Jetson completado sin cambios; SSH cerradas — 2026-11-10

SesionesVM61715 yJetson52813 cerradasexit0. SOLOlectura/inventario, sinreinicios,
instalación ni cambio config. SSHfunciona interactivo con acceso del dueño;
NO volver a pedirlo ni guardar/exportarcredenciales. CoreJetson aúnPID5736/
start4264704825/fuente9059798, cámara8148/start17484246762/fuente7fdfdfa, ambos
active/NRestarts0/AF_UNIX. Desktop cerrado en muestra; SDKpresente, config600/
SHA67c6faec36276e9eb48c15b38b1eeb240642313f3b3f2a6b3087d377e2fd8137, sinrelay,
nativeDeviceKeyausente. Sitiohydrobox-site-01/devicejetson-hydrobox-01/socket
/run/hydrobox-camera-preview/preview.sock/UIDcamera992/Core993/visor1000.
APIprivadahttps://hydrobox.tailcf7397.ts.net/api/v1 TLSdesdeJetson PASS401me
sinbearer, sin-bypass ni nuevascerts. No cámaraserialreal probada por estalectura.

VMappC02fuenteWeb8e1dc41 confirmada porSHA route/config; AppServiceProviderSHA
e0124b526a31b00d164aebf4f1393ad4dbd62db4836f34c014d1d66b829e6bdf.
Composeactiveenvpaths images.lock.env,candidate.env, base+private override.
Secretfileapp.env NO leído. Despliegue nuevo puede conservarlos y usar tercer
override solo appIMAGE nuevo/LOCAL_ENABLEDtrue, sin editarsecretos/baseC02.
Plan DESKTOP_NORMAL_LOCAL_CAMERA_DEPLOYMENT_PLAN actualizado coninventario,
cincoPHPexactos, comandosapp rebuild/recreate--no-deps yreloadNginx, releasecámara
aparte/desktopsdkintacto/rollback. AÚN requiere aprobación antes ejecuciónreal.

PaqueteARM64 descargado4ff/CIverde42873569186,29560852bytesSHA
0aa9fb947a8b56d631c7ea9dde208b69ff3180600734e1f5d30f3bbc5de619d6.
.artifacts/normal-camera-ci-4ff1446/package-manifest.json compara9fuentes exactas
en contenedor temporal (sin ejecutarARM ni instalar), PASS. Proveedor5PHPZIP
.artifacts/normal-camera-provider-648023b.zip SHA
7d0a89b6697b8d77bb101e569dcda35aaa6686f1bd0523f4e032bc7d0d9b96f9.
SourceZIP4ff SHA5288c07... ya registradoabajo. Ecosystem42873569252 SIGUE enspine
desde18:19:21UTC; no verde aún (logs/watch21755). Packagewatch78374cerradoexit0.
CuotaREAL70%5h/53%semanal. Continuar CI y bundle/planfinalantespermiso; no deploy.

## Histórico: Paquetes CI verdes, inventario VM de solo lectura en curso — 2026-11-10

4ff1446 Package42873569186 SUCCESS ambosjobs (amd647m38s, arm646m27s), evidencia
.artifacts/normal-camera-package-ci-final.json exactheadSHA. SDK/nativos nuevos
incluidos en pasosverdes. Ecosystem42873569252 aún IN_PROGRESS en spine; roles,
Gst y nuevoLaravelreal/Python YA SUCCESS. No cierre deCIecosistema todavía.
Fuente exacta exportada .artifacts/normal-camera-source-4ff1446.zip245165bytes,
SHA2565288c07eecf7b3e7ac7ee9d98dda6665bf637e9498a0f1be42111ee4571c09a0.

Dueño confirmó accesoSSH habitual y proporcionó otra vez acceso. NO persistirlo.
SSH Windows conTTY permitió autenticar clave cifrada normalmente (sin copiarla),
consulta7605terminóexit0. SesiónVM61715 ABIERTA, sudo timestamp validado por dueño,
SOLO INVENTARIO; no cambios de app/config/red/deploy. BatchModefallaba porque
necesitaba autenticación interactiva, no porque el servidor estuviese inaccesible.
AliasWindowsSSH: ~/.ssh/id_ed25519_hydrobox (ruta, jamás contenido leído/exportado).

VM real: /srv/hydrobox/deploy/workspace/{Desktop,Web} sin.git encomponentes;
C02projectdir .../Web/infra/c02; compose.yaml +compose.private-api.yaml activos.
Dockerapp hydrobox-c02-app-1 imagehydrobox-c02-app:local, nginxlocal, mariadb11.4,
todoshealthy. APIHTTPS privada Tailscale hydrobox.tailcf7397.ts.net, VM100.88.166.23,
Serve->127.0.0.1:18080. NoFunnel. ImageappID
sha256:c4df9a0489da749555161ecab206e40af47eec316e2975fa1199c20406043d49.
Mountsapp: db_socket RO, /srv/hydrobox/secrets/app.env RO (NO leído), storageRW.
Fuente/dentroimagen aún SIN LocalCameraGrantService. Routes/config SHA coinciden
EXACTAMENTE con Web8e1dc41, anterior a648; providerrequiere5archivosPHP (incluido
AppServiceProvider) y rebuildC02, sinmigración ni cambiodeclave. Compose/Dockerfile
SHA coinciden exacto con borrador LOCALWeb/infra preservado. PrivateoverrideSHA
57aed9818a88fcd7de47f384dccbc9ae19b09149e70ffe76b911003a6abd0105.
ConsultaCompose segura SOLO --env-file/dev/null --no-interpolate --no-env-resolution
y JSONfiltrado nombreskeys/network/image, sin envresuelto/secrets. App sigue redes
app/data; nginxfront/app. No permiso paradeploy por esta lectura. Falta inventario
Jetson/paquete descargado/planfinal exacto/aprobación antes instalación.
Cuotaúltima62%usado5h/52%semanal. WatchCI78374(package, probablemente terminado)
y21755(ecosystem) guardar/cerrar al final; no repetirpush ni cuota/reset.

## Histórico: CI propia localizada de 4ff1446 — 2026-11-10

SHA exacto4ff14466ce0e5334eec009e68015a2a4a580eb4d:
- Linux Desktop package42873569186 IN_PROGRESS.
- Ecosystem integration42873569252 IN_PROGRESS.
No éxito atribuido aún. Revisar estado/jobs antes de otro push/rerun/download.
Sigue preguntaSSHpublickey pendiente; no deploy niSSH autenticado. DocsAGENTS/
CURRENT_STATE tienen solo checkpointpostpush local. Continuar seguimientoCI.

## Histórico: Publicado consumidor 4ff1446; CI propia pendiente — 2026-11-10

Commit4ff14466ce0e5334eec009e68015a2a4a580eb4d publicado ordinariamente a
Desktop origin/feature/db-v2; ls-remote confirma SHA exacto. CuotaREAL53%/51%
usado ANTESpush. Primera consulta gh runlist --commit4ff1446 devolvió[]: ninguna
CI atribuible aún, no usarverde f499 ni648Web. Consultar runs por esteSHA antes
bundle/preflight o cierre. Workingtree antes de esta nota limpio; nota duradera
local se incluirá en próximocheckpoint normal, no otro push solo por sí misma.
40archivos3152+/43- de estaunidad encommit, tests finales/diseño/plan/docs incluidos.
NO despliegue ni permisos/secretos/SDK/Core reales cambiados. Pregunta SSH al
dueño pendiente; meanwhile vigilar CI y resolver fallos con evidencia.

## Histórico: Candidato final verificado, publicación ordinaria preparada — 2026-11-10

Edge1176 final PASS Windows148.736s/133skips (71149exit0) y Linux88.139s/9skips
(89321exit0), logs normal-camera-edge-release-{windows,linux}.log. Regresión
causal nueva de cancelación TLS falló antes/PASS dentro de ambas suites después:
writer siempre retirado en finally aun cuando cancelen wait_closed. Sin otros
cambios de runtime desde esas suites. Desktop2339ambos/57focales/3E2E/4TLS/
2Laravel-Python/paquete y render PASS según entradas siguientes. AST24 ydiffPASS.
CuotaREAL52%usado5h/51%semanal antes preparación de commit/push. Guardado este
contexto para publicación, con siguientes: comprobarSHAremoto/CI propia, bundle
noSDKnuevo/preflightSSH resuelto por dueño/permiso deploy. Sin servidor/Jetson
modificados y sinSSH abiertos. Código/docs y cambios solo de esta unidad; staging
explícito. Web/infra ajeno preservado. No dar CI nueva verde antes de observarla.

## Histórico: Cierre TLS adicional y contrato Laravel/Python verificados — 2026-11-10

Revisión final reprodujo una fuga de tracking al cancelar justo durante
wait_closed TLS: normal-camera-close-cancel-before.log falla1test. Se corrige
discard en finally, sin cambiar permisos/presupuestos. Regresión Edge ahora1176:
Linux PASS88.139s/9skips,89321; Windows71149 aún en curso en
.artifacts/normal-camera-edge-release-windows.log. No atribuir1175 como estado
final tras esa corrección. Desktop2339/57focales anteriores siguen válidos:
solo cambió verificador Edge/test, no UI/paquete.
2Laravelreal/Python finales PASS1.830s, añadidos al workflowecosistema opt-in.
Render finalpadding revisado125%; .debtest/importsPASS. Cuota última47%/50%usado,
consultar antespush. Pregunta async sobre SSHpublickey enviada al dueño para
preflight posterior; no bloquea publicación local/CI ni autoriza despliegue.

## Histórico: Consumidor normal-local verificado; listo para commit/push — 2026-11-10

Permiso local/push ordinario vigente; SIN despliegue/SSH autenticado ni red real
modificada. ProveedorWeb648023b/CI42808961717 SUCCESS. Consumer sincommit todavía.
Receptor/Home nativos, MEDIA2 compatiblewatch1/header1, HTTPS sinbearer y lease
<=1s desdeinicio, recovery independiente y elección explícita, mismos propietarios.

Resultados finales ejecutados (no sumar omisiones como cobertura):
- Desktop2339 Windows PASS482.756s/4skips,57352exit0;
  .artifacts/normal-camera-desktop-full-final.log (lista oficial noDB).
- Desktop2339 Linux PASS506.113s/11skips,78675exit0;
  .artifacts/normal-camera-desktop-full-linux.log.
- Edge1175 Windows PASS193.713s/133skips,43862exit0;
  .artifacts/normal-camera-edge-full-windows-final.log.
- Edge1175 Linux PASS107.634s/9skips,51872exit0;
  .artifacts/normal-camera-edge-full-linux-final.log, GStreamer sintético opt-in.
-3E2E Main/MEDIA2/H264/PyAV/Qt PASS8.369s;17focales UI/adaptador PASS2.947s;
  57focales finales incluyendo packaging tras SOLOpadding PASS2.980s.
-4TLS reales temporales dentro de17focales PASS0.698s (93506exit0).
-2Laravel REAL/Python PASS1.830s, normal-camera-laravel-contract-final.log:
  prueba cifrada/envelope real, nonce y revocación familia frente segunda sesión.
  PHP8.3, SQLITE memoria/clave sintética/caches temporales; noCore/DB real/TLSprod.
-Paquete --test-package amd64 construido/extraído/importado sin Edge PASS,
  66767exit0/normal-camera-package-check.log. No instalación ni paquete release.
-2rendersHome sintéticos125% revisados;57finales incluyen UI y codec exacto.

Incidentes conservados: ejecucionesWindows dentro sandbox46651/5708 sinprogreso
se cancelaron SOLOPIDs propios10368/22316/20176/10932/20960; mismas suites fuera
sandbox PASS (causa de cada bloqueo no demostrada). PrimerLinuxEdge1175 tuvo
1fallo fixture systemd: /tmp del contenedor NOEXEC, comprobado statvfs=true y
stuberrno13. Repetición con SOLO /tmp:rw,exec PASS; NO cambiarunits/test para
ocultarlo. Umask022/077 no resolvió el fallo. PrimerharnessPHP sinPATH/cachéWindows
falló SOLOfixture; resolvedPHP83 y prefijoscacheabsolutos en temp antesbootstrap.
No atribuir a esto causa del incidenteQt histórico7fdfdfa de CI.

Workflows incluyen nuevos módulos y proveedor fijado648; docs/protocol/templates
preparados. Nuevo camera-api-network.conf.example es SOLO candidato, no instalado.
Plan DESKTOP_NORMAL_LOCAL_CAMERA_DEPLOYMENT_PLAN exige inventario/comandos backend
exactos y autorización antesdeploy. ConsultaSSH BatchMode a VM falló publickey
(no autenticado, ningún comando remoto ejecutado); NO leer/copiar claves o secretos
para resolverlo. NoSSH abiertas. Será necesario resolver acceso autorizado antes
de un inventario real/despliegue. Web/infra ajeno sigueuntracked sinmodificar.
Siguiente: diff/staging explícito/commit/checkpoint+push con cuotas; CI propia,
bundle/manifiesto y revisar preflight/deploy con dueño. #27 sigueabierta.

## Histórico: Reanudado: consumidor normal-local implementado, regresiones en curso — 2026-11-10

Cuota restaurada y permiso vigente, última lectura29%usado5h/47%semanal.
Web648023b CI42808961717 SUCCESS backend/frontend verificada, proveedor fijado
en ecosystem-integration. No se volvió a pedir autorización ni tocar VM/Jetson.
MEDIA2/HTTPS/lease/Receptor/Home implementados opt-in sobre proceso/SDK existentes.
17focalesDesktop Windows PASS2.947s;3E2E Linux Main/socket/H264/PyAV/Qt PASS8.369s.
Focal Edge37PASS con4TLSskip inicialmente porque faltaba opensslCLI en imagen;
se usó cryptography YA presente para certificados temporales:17finales PASS0.698s
incluidos4TLS reales. Ningún skipTLS se atribuye como prueba ejecutada.

Regresiones EN CURSO, no resultados finales todavía:
- Desktop Windows46651, .artifacts/normal-camera-desktop-full.log (lista oficial noDB).
- Desktop Linux78675, .artifacts/normal-camera-desktop-full-linux.log.
- Edge Windows5708, .artifacts/normal-camera-edge-full-windows.log.
- Edge Linux39087, .artifacts/normal-camera-edge-full-linux.log (Gst sintético opt-in).
Contenedores temporales sinredexterna/devices/volúmenespersistentes; noSSH abierto.
TLS93506 y native44912 terminaronexit0. Primer fixtureNative falló por UIDCore
igual a cámara; corregido SOLOfixture, sin relajar validación. Primera pruebaQt
anterior crash Windows -1073741819 después de fallos; focalcorregida17PASSexit0,
regresióncompleta aún debe terminar antes de afirmar cierre del incidente.

Guía DESKTOP_NORMAL_LOCAL_CAMERA_IMPLEMENTATION detalla cambios/límites.
Siguiente: recoger suites, corregir cualquierfallo, revisar/render/paquete,
documentar/pruebas/commit/push ordinario, CI propia y plan deploy revisable.
No desplegar ni ampliar AF_INET real con aprobación de implementación local.
Core/credencial/SQLite/SDK instalados intactos. Web/infra ajeno preservado.

## Histórico: PARADA POR CUOTA: proveedor Web publicado, consumidor pendiente — 2026-11-10

Cuota REAL última consulta90%usado5h (10%restante),42%usado semanal. Aplicada
política del dueño: no desarrollo/tests/commits/push nuevos tras umbral. Contexto
guardado. No pausa manual solicitada; reanudar cuando usuario indique continuar
con cuota disponible. Autorización del diseño SIGUE vigente, no volver a pedirla.

Web648023bffbfb7490a94569958ac6a6914f721b44 ya remotoverificado. CI PROPIA
42808961717 últimoestado in_progress; NO verde todavía ni atributo de CI anterior.
No watcher/SSH/procesos locales abiertos. RemotaCI continúa naturalmente; consultar
ese run/SHA al reanudar sin repetirpush/rerun ciego.881Laravel PASS6925asserts
33.91s (SQLitememoria),66focales PASS346asserts3.64s; Pint/diffPASS.
Logs .artifacts/normal-local-camera-provider-{full,http}.log;72414exit0.

Proveedor: service/controller/rutas/config y37pruebas nuevas+contrato versionado
Web/docs/api/LOCAL_CAMERA_GRANTS.md, flaglocalfalse. SinDB/migration/secreto nuevo,
sesiónWHEP ni cámara real abierta. Service verifica sesión/familia/scope/membresía,
site/device/nonce/cifrado/expiración; rateverify600/min/IP. APIstateless NO consume
nonce por sí sola: obligación del futuro consumidor de ligarlo al canal/UID/boot.

Siguiente EXACTO: comprobarCI Web propia y resolverfallos sihubiera; luego fijar
SHA proveedor y desarrollar MEDIA2 compatiblewatch1/header1, verificadorHTTPS
aislado en cámara/receptorlocal compartido y composiciónHome con MISMA sesiónAPI.
No bearerhumano ni masterpassword en cámara, no V4L2 desdeGUI, no CoreINET/restart.
PausarvisorAPI<=1s si noverifica y ofrecerrecovery explícita, segúnDEC-103 aceptada.
E2E sintéticos y pruebasnegative/late/logout/replay antes de plan de despliegue.
Permiso actual SOLO implementación/pruebas locales/push ordinario: despliegue,
redreal y secretos NOautorizados por esta aprobación. Jetson/VM intactas en estaunidad.

Git Desktop SOLOdocs locales: AGENTS/CURRENT_STATE/DECISIONS modificados y diseño
DESKTOP_NORMAL_LOCAL_CAMERA_DESIGN.md sintrack; no commitporumbralcupo. Websolo
infra/C02 ajeno untracked, preservado; Mobile sin tocar. No consumidor parcial.
La aceptación anterior de layout/cámara recovery permanece válida; login normal
todavía NOmuestra cámara por este proveedor solo. #27 sigue abierta.

## Proveedor Web publicado; CI propia pendiente — 2026-11-10

Web648023bffbfb7490a94569958ac6a6914f721b44 push/remoto verificados en
origin/feature-valencia. 881Laravel PASS,66focales PASS, Pint/diffPASS. Primer
gh runlist aún mostraba solo8e1dc41 histórico: NO atribuir eseverde a648023b.
ConsultarCI nueva antesconsumidor. Featureflagdefaultfalse, NOdeploy/migrations,
secrets/SSH/Jetson. Websolo infra ajeno quedauntracked. Desktop design/ADR y
continuidad locales pendientes decommit; no código consumidor parcialmentehecho.
Última cuota89%usado5h/42%semanal ANTESpush; consultar de nuevo y parar>=90.

## Proveedor Web normal-local verificado; publicación próxima — 2026-11-10

SuiteLaravel881 PASS6925asserts33.91s, session72414exit0; log
.artifacts/normal-local-camera-provider-full.log. Focal66 PASS346asserts3.64s y
Pint/diffPASS. Rutas/config/controller/service/37nuevas listos, opt-infalse.
No migraciones ni hardware/credenciales/servicios tocados. Contrato stateless
con obligaciones explícitas de consumidor futuro. Publicar primero Web ordinario,
verificarCI propia, luegoMEDIA2/receptor/Home. Web/infra C02 ajeno excluido.
Cuota88%usado5h/42%semanal; no comenzarotraunidadsi>=90.

## Diseño normal-local aprobado; proveedor Web local en verificación — 2026-11-10

RESPUESTA explícita «Sí, implementar y probar ese diseño»: autoriza diseño local,
pruebas aisladas y pushes ordinarios; NO deploy/red real/secretos. No repetirgate.
Web añade LocalCameraGrantService/Controller y dosrutas opt-in(defaultfalse),
CryptAPP_KEY existente, prueba opaca site/device/nonce/familia y verificación de
scope/estado/expiry porlease<=1s. Sin DB/migration nueva ni demandaWHEP. Contrato
Web/docs/api/LOCAL_CAMERA_GRANTS.md documenta obligación anti-replay del futuro
consumidor MEDIA2; APIstateless NO acredita por sí sola esa protección completa.
66 focales PASS346assertions3.64s (incluye37nuevas +cámara remota/auth), PintPASS.
Primer arranque PHPsandbox no podía leer autoloader; ejecución aislada fuera
sandbox funciona. Primer fixture de rol inválido violabaCHECK; se corrigió para
probar transición entrelos2roles reales sin desactivar protecciones.
SuiteLaravelcompleta en curso, log .artifacts/normal-local-camera-provider-full.log.
No SSH ni servicios reales tocados. MEDIA2/receptor/Home aún NO implementados.
Cuota87%usado5h/42%semanal; consultarantespush y detener>=90 trascheckpoint.

## Cámara local/login normal: diseño preparado y aprobación pendiente — 2026-11-10

Usuario pidió continuar explícitamente esta capacidad. Auditoría contrastada con
Web8e1dc41/Desktopf499603: WHEP usa firma HMAC/relay y sesiones existentes; local
solo reconoce recovery; cámara tiene AF_UNIX. No reutilizar bearer humano o key
de firma central en cámara ni abrir V4L2 desde Home. No cambios de producto aún.

Dueño YA aceptó «Sí: pausar y ofrecer recuperación local» si API no verifica:
DEC-103 registra SOLO esa decisión funcional. Documento concreto revisable
DESKTOP_NORMAL_LOCAL_CAMERA_DESIGN.md: grant cifrado LaravelCrypt/APP_KEY existente,
familia/scope/site/device+nonce de canal, verificación HTTPS periódica sin bearer
humano en cámara, handshakeMEDIA2 compatible/watch1 y header1 intactos, Core sin
red/restart, una captura. No DB/migration/secretos nuevos ni deploy por diseño.

AGENTS.md HARDGATE cambios arquitectónicos importantes aplica a esta frontera
de autorización y HTTPS nuevo del proceso cámara. Preguntaasync enviada para
aprobar implementación/pruebas locales y pushes ordinarios; despliegue/red real
siguen separados. ESPERAR respuesta explícita antes código/rutas/contratos nuevos.
Mientras pendiente solo lectura/diseño. Web/infra localajeno preservado; Web sin
cambios. No SSH/jobs/tests/CI activos. Cuota78%usado5h/40%semana última consulta.
Si aprueba, proveedorWeb primero y pruebas aisladas; publicar/verificar antes
consumidor. No repetir preguntas sobre inventarioJetPack ni password local.

## Layout de recuperación aceptado por el propietario — 2026-11-10

Respuesta explícita: «Sí, ambas correcciones se ven bien y hay vídeo».
Aceptados en la Jetson instalada f499603: tabla termina en Bomba de agua sin
recuadro vacío, título junto al vídeo y reproducción viva. Se cierra únicamente
esta corrección visual; no repetir instalación, reset, pruebas o consulta GUI.
Cámara nativa en login API normal sigue pendiente según auditoría y requisito
registrado en #27. No cerrar issue/A15 global ni atribuir aceptación a ese flujo.
Sin cambios adicionales en Jetson/servicios por esta confirmación. Contexto local
actualizado; no push documental recursivo. SSH y trabajos propios cerrados.

## Checkpoint de layout instalado — 2026-11-10

SSH72165 cerrada exit0; watcher99925/transfer85297/render62766 terminados y no
operaciones propias abiertas. Core y cámara permanecen active/enabled sinrestart.
Dueño confirmó después la corrección visual y vídeo; ver aceptación superior.
Git remoto f499603 verificado; soloAGENTS/CURRENT_STATE locales de continuidad,
Web/infra preexistente intacto, Mobile limpio. DiffcheckPASS. Última cuotaREAL
69%usado5h/39%semanal; no parada por cuota ni pausa manual. Siguiente: registrar
respuesta visual; si falla diagnosticar layout sin reset ni reinstalación ciega.
Después retomar #27 respetando inventarioNano pendiente, diseño de autorización
cámara local/loginAPI y UIhabitualoffline al finalbloque. A19–A21 después.

## Layout instalado SOLO Desktop; aceptación GUI pendiente — 2026-11-10

Helper check y posterior install completados en SSH72165. CI42803185834 SUCCESS
ambas, artefacto/hash3d5ecf3b...7f69a47 y6fuentes Git/AST verificados; apt SOLO
reinstaló hydrobox-desktop0.1.0+ci arm64,0upgrades/0removals/0depsnuevas. Mensaje
_apt no pudo leer home privado esperado; instalación y verificaciones completas
PASS, no chmod de home/secretos ni autoremove. Fuente instalada f499603;
local_read_dialog SHA58851b734efb67fec42870a0ec3bc93dc66d5571c58575678ddbaa8ca4e06226.
SDK13pins verificador sintético1280x720 PASS REALinstalado. Config/launcher/SDK
fingerprints intactos; CorePID5736/cámara8148 ystartmonotonic ambos SINcambio,
active/enabled/NRestarts0. Password/SQLite/permisos/captura no cambiados.

Dueño app cerrada autorizado, launcherlock adquirido duranteinstall. Se avisó
ya puede abrir y preguntaasync GUI pendiente: tabla termina últimoactuador,
título junto alvídeo y vídeo vivo. No afirmar aceptaciónvisual antes respuesta.
Rollback2dcDEB sigueProjects, configAPI/local600. SSH72165 abierta de observación.
Issue27 requisito normal-local confirmado cuerpo completo y OPEN; implementación
API→local aún pendiente según auditoría. Único .md localmodificado esCURRENT_STATE
tras push; no push documentalrecursivo ni tests adicionales necesarios.

## Layout: CI propia verde; comprobación previa a instalación — 2026-11-10

Run42803185834 SUCCESS AMBOSjobs del SHA f499603; watcher99925exit0. LogARM
recovery-layout-arm64-ci.log:2150root PASS248.633s,90SDK PASS1.233s y9E2E nativos
PASS14.830s; verificador instalado13pins1280x720 OK. ArtefactoARM descargado,
SHA3d5ecf3b10251a157c6bd68de589a2575ad44f0fd2735f9cb2babf02c7f69a47.
SCP85297exit0 a Projects/hydrobox-desktop_f499603_arm64.deb. SSH72165 abierta,
helper CHECK en curso:6hashes/AST PASS y aptsimulate. Aún NOinstall. Dueño app
cerrada confirmado; rollback2dc conservado. Siguiente checkresultado y install
una vez con launcherlock; preservar fingerprints de ambosservicios/SDK/config.

## Layout: ARM64 CI verde; aguardando último paso AMD64 — 2026-11-10

Run42803185834: jobARM129785640350 SUCCESS; AMD sigue en receptor opcional.
Dueño YA confirmó cerrar soloHydroBox y dejarlo cerrado para instalar. SSH72165
verificó launcherlock libre/config1000:1000600; sudo renovado, no update aún.
SCP21877exit0, helperSHA daf177cd...feb5862 enJetson PASS/bash-nPASS.
DescargaARM en curso a .artifacts/candidate-f499603-arm64. Solo instalar tras
verde global y comprobación de fuente del paquete. Diff runtime instalado2dc
→f499 confirma ÚNICAMENTE views/local_read_dialog.py (10+/4-), sin dependencias
ni launchers/servicios alterados. Cuota64%usado5h/38%semanal.

## Layout: CI en curso y Jetson preservada — 2026-11-10

PackageCI42803185834 de f499603 en progreso ambosjobs; watcher99925activo.
SSH72165 abierta, preflight Desktop2dc instalado y rollbackDEB29M aún enProjects.
CorePID5736/cámara8148 ambosactive/NRestarts0 y mismosstartmonotonic. Sin update.
Helper ignorado jetson-recovery-layout-f499603.sh SHA
daf177cd1c51dce7fbd219d94dbca5b7edfef0b9234b680a8f8b84a98feb5862
y manifest6files preparados; SCP en curso. Helper check verificaGit/DEB/AST y apt
simulate; install exige launcherlock libre y conserva fingerprints de config,
launcher/SDK y AMBOSservicios. No reinicios ni cambios de credencial por layout.
Issue27 ampliada con cámara nativa en login normal como requisito PENDIENTE;
no implementar bypass de recuperación ni afirmar que ya está conectado.

## Layout publicado; paquete nuevo pendiente — 2026-11-10

Push ordinario autorizado realizado y remoto verificado:
f49960301d67b33ace90f129307165a0243dfe3f origin/feature/db-v2. Primera consulta
gh por SHA aún sin run listado; esperar PackageCI propia antes de instalar.
No cambiohost en esta unidad todavía. Se incorporó evidencia física anterior
con la corrección visual; no push recursivo por este registro. Sesiones62766 y
51157 finalizaronexit0. Cuota57%usado5h/37%semana antes de publicar.

## Corrección visual de recuperación y cámara nativa normal — 2026-11-10

Dueño solicita que Desktop/Jetson use reproducción local también en login API
normal; Web/Mobile autorizan medios remotos mediante API. Requisito registrado
en DESKTOP_NORMAL_LOCAL_CAMERA_AUDIT.md: Home exige hoy APICameraPlayback y
LocalCameraAuthority conoce SOLO recuperación. No suplantar sesión ni pedir
password local extra; falta diseño de acreditación API→permiso local antes de
wiring. No se activó este flujo ni se cambió contrato por corregir layout.

Fix visual local_read_dialog: tabla AdjustToContents/altura máxima de filas,
alineada arriba, rowCount exacto; encabezados largos en dos líneas y vídeo
alineado arriba bajo título. Auth/captura/lease/cierre intactos.33regresiones
Windows PASS4.072s y Linux PASS3.660s, sin DB/hardware; cuatro renders nativos
Linux con DPR1.25 exacto (HydroBox/Grafito,1040x740/940x630) revisados, tabla415px
sin filas vacías y título junto al vídeo. Snapshot sintético, no imagen física.
Logs .artifacts/recovery-layout-{focused-windows,linux-125-final}.log y renders
recovery-layout-linux-125-final. Primera rondaDPR1.302/tema inválido no se usa
como evidencia125%; render final corregido. Próximo commit/push autorizado,
PackageCI propia y actualización SOLO.deb Desktop tras cierre de app por dueño.
Preservar Core/cámara/SDK/config/password; no reiniciar servicios por layout.

## Checkpoint seguro tras aceptación de cámara — 2026-11-10

SSH19978 cerrada exit0; no tests/CI/transferencias propias abiertos. Core y cámara
quedan enabled/active en Jetson. Issue27 body completo verificado OPEN tras
normalizar CRLF, con aceptación física parcial y pendientes intactos. Diffcheck
PASS. Git Desktop conserva SOLO ocho Markdown modificados de continuidad y
aceptación, sin commit/push documental recursivo. Web/infra preexistente intacto;
Mobile limpio. Última cuota REAL52%usado5h/36%semanal: no es parada por cuota.

Siguiente bloque físico depende del inventario Nano pendiente del propietario:
variante/chip/firmware, puerto estable, sensores/conexiones y calibración. No
abrir/flashear ni activar control con suposiciones. No pedir de nuevo datos ya
recibidos JetPack/Gst/Python/glibc/UID ni credenciales locales. Interfaz habitual
offline al final del bloque; A19–A21 después Desktop. Captura Web/Mobile y pruebas
de corte/reinicio offline siguen pendientes; no presentar piloto completo.

## Aceptación física de cámara local — 2026-11-10

El propietario confirmó tres recorridos en la Jetson: vídeo que se actualiza,
cierre completo de Desktop y nueva entrada con vídeo, y recuperación automática
del vídeo en la MISMA sesión tras reiniciar únicamente hydrobox-camera.service.
En este último caso no cerró la ventana ni introdujo otra contraseña. Un primer
reinicio con la app cerrada solo probó arranque; no se contó como reconexión.

Fuente de cámara7fdfdfa843b62275e707627be9fc341eb381ff5b, NV12 explícito720p30
en el mismo adaptador GStreamer, sandbox y dispositivo autorizado. PID final8148,
NRestarts0; enabled y active. Core conserva fuente9059798/PID5736/NRestarts0 y
startmonotonic4264704825: no se reinició para esta corrección. Desktop2dcf4c3,
SDK, API, contraseña y SQLite conservados. No Nano/MQTT/actuadores/relay activados.

Al cerrar el visor se comprobó /dev/video0 libre en seis muestras durante26s,
con ambos servicios activos. Durante vídeo, dos muestras separadas10s dieron
44,380,160–44,482,560bytes de memoria del servicio y deltaCPU5.833s (~58% de
un núcleo). Muestra breve, no benchmark/SLA ni medición de30fps sostenidos.
No se guardaron imágenes. Habilitado inicio automático tras aceptación; aún
no se ha probado un reinicio completo del SO con este servicio habilitado.

CI propia7fdfdfa: Package42793586642 SUCCESS ambas arquitecturas; Ecosystem
42793586544 SUCCESS9pasos en intento2. El intento1 agotó1200s en escalado Qt:
causa NO establecida ni corregida por el rerun. Evidencias separadas conservadas.
Diagnóstico local discovery sin DB:2318tests PASS393.557s/11skips, sesión73543exit0.

A15 tiene aceptación física parcial; faltan cortes/reinicio offline reales y
aceptación integrada del alcance. A13/A14/A17/A18 siguen pendientes de integración
física/HIL. A16 tiene provisión e ingreso gráfico aceptados, no toda la matriz.
La interfaz habitual offline se integra al final de ese bloque; A19–A21 después.
Web/Mobile todavía no reciben vídeo de este perfil local. #27 permanece abierta.


## Vídeo real aceptado por dueño; ciclo del visor en comprobación — 2026-11-10

Dueño respondió «Veo vídeo que se actualiza» con NV12 instalado. Esto acredita
preview local real en recuperación, no Web/Mobile ni control físico del cultivo.
Se pidió cerrar SOLO app15s y volver a entrar; respuesta pendiente. MuestreoSSH
10:35:23–49UTC: CorePID5736 y cámaraPID7837 ambosactive/NRestarts0, /dev/video0
libre en las seis muestras, confirma liberación de captura sin parar servicios.
No declarar reconexión visual hasta respuesta. Luego prueba reinicio SOLOcámara
y recuperación automática si sesión sigue activa, y enable según plan aceptado.
No reiniciar Core/Ubuntu ni cambiarpassword/SDK. SSH19978 sigue abierta.

Reproducción discovery NO-DB Linux73543 EXIT0:2318tests393.557s,11skips previstos,
log camera-nv12-discovery-probe.log. Pasó el caso Qt antes bloqueado; no causa
ni arreglo acreditado. No más tests/reruns necesarios por este mismo código.

## Jetson: NV12 instalado; vídeo humano pendiente — 2026-11-10

Aplicación autorizada REAL completada. SCP96732exit0/hashZIP97870dcb...49235b y
helper3293d32b...00c09b verificados. Helper root600 /root/hydrobox-camera-nv12-deploy.py
ejecutado UNAvez,111sources verificados, check-config UID992 PASS, backup privado
/root/hydrobox-camera-nv12-20261110 creado. NO repetir helper (stage existe).
Release root-owned nuevo7fdfdfa; drop-in source.conf selecciona SOLO cámara.
camera.env solo añade formato nv12. SDK/launcher/Desktopenv/Edgeenv/unitCore
comparados intactos. No .deb nuevo, provisión/reset ni lectura de contraseñas.
Warnings systemd ajenos snapd/nvs/nvargus conservados; no atribuirlos a cámara.

Cámara active/running PID7837/NRestarts0/startmonotonic17055538631; MEDIA
992:994750/660. Core conservaPID5736/NRestarts0/startmonotonic4264704825 y
symlinkcurrent9059798; auth993:994750/660. DeviceAllow sigue SOLO by-idMXBrio.
Idle sin espectadores/fuser sin dueño;16,080,896bytes yCPU646,173,000ns acumulada
no acreditan captura/30fps sostenidos. UnitFileState disabled hasta aceptación.
No Nano/actuadores/MQTT ni relayWebMobile, VM/Proxmox intactos.

Preguntaasync enviada al dueño: abrir app desde menú→Recuperación local y
confirmar vídeo actualizado/congelado/error; no Ubuntu reboot ni password aquí.
Esperar aceptación real. Si falla, diagnóstico del mismo UID/sandbox sin guardar
imágenes, sin debilitar lease1s ni reconfigurarCore. Si pasa, medir recursos y
cerrar visor para verificar servicio/Core conservados y liberación del device;
arranque automático según plan. Interfaz offline habitual sigue al finalbloque.

CI definitiva SHA7fdfdfa: Package42793586642 SUCCESS ambosarches; Ecosystem
42793586544 attempt2 SUCCESS9pasos,2459root PASS202.490s y1149Edge PASS37.516s.
Attempt1 timeout Qt original NO corregido/causa desconocida; evidenciafailed
separada de attempt2passed. Reproducción discovery aislada73543 aún en curso,
log .artifacts/camera-nv12-discovery-probe.log. SSH19978 abierta para observación.
Cuota44%usado5h/35%semanal. No push solo para documentar el push anterior.

## NV12 CI verificada; actualización exclusiva de cámara — 2026-11-10

SHA7fdfdfa843b62275e707627be9fc341eb381ff5b ya remoto. Package42793586642
SUCCESS ambas arquitecturas; Ecosystem42793586544 attempt2 SUCCESS9pasos,
evidencia separada camera-nv12-7fdfdfa-ci-attempt2/outcome passed y log completo.
Attempt1 timeout Qt se conserva en carpeta/log originales: NO causa establecida
ni corrección acreditada por rerun. No repetir reruns. Reproducción adicional
orden discovery no-DB en contenedor73543 en curso; no bloquea evidencia propia
ya verde y no omite tests de CI. Cuota39%usado5h/34%semana10:27UTC.

Builder53974 exit0 verificó ambas CI/SHA y111sources; ZIPcamera-nv12-7fdfdfa.zip
228726bytes SHA97870dcbdeac8f2a4f7a3c0f539573f17a76feb8e5edc9b5f837c0a9d849235b.
Meta distingue attempt2 y fallo histórico. HelperSHA3293d32b...00c09b ya en Projects.
SSH19978 abierta/sudo renovado. Próximo SCPzip, verificarhash/helper, aplicarUNAvez
stage /root/hydrobox-camera-nv12-20261110 con backup y dropin SOLOcámara.
Corecurrent905/PID5736 y Desktop2dc/SDK/password se conservan; NO restartCore.
Autorización existente vigente. No Nano/actuadores/MQTT/relay ni cambiosVM.
# HydroBox — Estado actual


## CI NV12: bloqueo Qt no reproducido; reintento diagnóstico — 2026-11-10

Ecosystem42793586544 attempt1 FALLÓ timeout1200s en spine: Root
APIActuatorViewTests.test_transient_catalog_failure_keeps_modal_open_for_automatic_recovery
línea728→display.sharp_pixmap línea20 scaledToHeight, hiloC++ bloqueado. Test/modelos
UI NO cambiados por NV12. No inferir fallo de cámara ni causa exacta(ni afirmar
resuelto). PackageMISMO7fdfdfa AMBOSarchesSUCCESS, incluyeARM9medios/NV12case.
Evidenciafailed .artifacts/camera-nv12-7fdfdfa-ci/hydrobox-ecosystem-evidence.json
(outcomefailed); log camera-nv12-7fdfdfa-ecosystem-failed.log conserva stacks.
No ocultar/reemplazar con posteriorverde ni incrementar timeouts/omitircasos. Stress100repeticiones delcaso con temaHydroBoxreal enLinuxaislado PASS6.738s, camera-nv12-qpixmap-stress.log, session71781exit0; causa sigueNOestablecida. Incidencia añadida RELEASE_DEBT_INVENTORY, no declarar corregida.

Reproducción móduloAPImonitoring +visualisolation en Linuxaislado:59 PASS8.930s,
log .artifacts/camera-nv12-monitoring-probe.log, session14160exit0. Root/private
DBsin tocar, no patch deproducto/tests. RerunFAILED MISMOworkflow/SHA solicitado
como diagnóstico attempt2 REAL confirmadoin_progress porAPI, watcher8742activo; esperarresultadoantesbundle. Builder incluiráci_attempts y referencia al fallo original, no lo ocultará. Si repite, investigar
reproducciónfullsuite/estadoQt, no cadena de reruns ciegos. Watch15668 attempt1exit1,
95279Packageexit0. SSH19978 sigueabierta; cámara detenida, Core905sin cambios.
Última cuota23%usado5h/32%semanal; consultar regularmente. Installer/ZIPgated sin
ejecutar. No push documentalrecursivo para esta evidencia; próximo checkpoint.

## NV12: PackageCI verde; esperando Ecosystem antes de instalar — 2026-11-10

Package42793586642 COMPLETEDSUCCESS ambosjobsAMD/ARM. Watch95279exit0;
logARM .artifacts/camera-nv12-arm64-ci.log disponible al finalizarworkflow.
Ecosystem42793586544 sigueenprogreso, watcher15668 activo. No instalar antes
resultado propio/bundle gated. SSH19978 abierta; cámara parada, Core905activo.
Helperdeploy-camera-nv12.py copiado SCP83890exit0 aProjects y hash3293d32b...00c09b
PASS enJetson; NO ejecutado. ZIPruntime aún no creado(bothCIgated). Meta/protected
backups reciénsecrearán al ejecutar, no stage/root/hydrobox-camera-nv12 previo.

## Reanudación NV12: software probado, publicación pendiente — 2026-11-10

Usuario pidió continuar; cuota REAL restaurada0%usado5h/28%semanal al inicio,
revoca parada previa. Permiso físico/deployment cámara sigue vigente. No solicitar
otra autorización, password ni init/rotate. Se conserva interfazoffline finalpendiente.

Implementado selector explícito HYDROBOX_CAMERA_CAPTURE_FORMAT=mjpeg|nv12,
defaultmjpeg intacto. Dos grafosestáticos720p30; NV12 saltaJPEGdecode y conserva
I420/x264/H264parse/appsink/clock/límites. Sin autodescubrimiento/fallback ni
interpolación de paths/grafos. Config inválida se rechaza antesI/O. LocalRuntime
propaga selección. Templates localNV12 y genéricomjpeg, nuevo doc
DESKTOP_CAMERA_CAPTURE_FORMAT.md. No contratoMEDIA/auth/SQLite/SDK alterado.

Pruebas37focales Linux PASS17.774s con Gst1.20real sintético en ambosformatos,
previewNV12 Main1280x720 cambia y cleanup conservaCore. RegresiónEdge1149
WindowsPASS126.592s(skip122), LinuxPASS77.836s(skip9). SyntaxAST/diffcheckPASS.
Logs .artifacts/camera-nv12-{linux-focused,linux-edge,windows-edge}-20261110.log.
Sesiones40674/15771 finalizadas(segúnlogs, recogerexit). No RootDB real tocada.

SSH19978 ABIERTA: CoreactivePID5736/NRestarts0/startmonotonic4264704825; symlink
current sigue9059798. Cámara inactive/dead; diagnostics.conf AUSENTE. statcameraenv
sin sudo dioPermissionDenied(parentprivado), esperado; no relajarpermisos.
No cambiohost aún. Preflightnuevo read-only, código/credencial anterior intactos.

PUBLICADO7fdfdfa843b62275e707627be9fc341eb381ff5b push/remoto verificados; CIpropias en progreso: Ecosystem42793586544 y Package42793586642. Watchers15668(Ecosystem)/95279(Package) activos, sin otros tests. SSH19978 abierta. ARM64job129752911237 SUCCESS, log aún no disponible hasta terminar TODOworkflow(gh devolvió noavailable, no fallo de tests); AMD64/Ecosystem siguen pendientes. Installer ignorado .artifacts/deploy-camera-nv12.py syntaxPASS SHA3293d32b96b80477a5f7543accf06da7a2012fda6cc101c22e42893c7100c09b, copiaSCPaProjects en curso, NO ejecutado. Exige ZIPpropioCIverde y Core905, crea backuprootnuevo, source.conf SOLOcámara, parseconfigUID992 y start; no restartCore. Si stage/root/hydrobox-camera-nv12-20261110 existe, no reintentar ciegamente. Builder CI-gated .artifacts/build-nv12-release.py preparado; no crea ZIP hasta ambos successes porSHA. No .deb necesario para despliegue. Próximo verificar CI; copiar srcdesdeGit a releaseimmutable
nuevo para SOLOcámara vía drop-inWorkingDirectory/PYTHONPATH. NO cambiar
/opt/hydrobox-edge/current, porqueCoreactivo conserva905 sinrestart/importmixto.
Cámaraenvbackup600 y soloCAPTURE_FORMAT=nv12; todosroles/endpoints/DeviceAllow
sinampliar. PurecheckconfigbajoUID992, startcámara, preguntarGUI y medir sinimágenes.
No .deb/SDK/grupos/password ni restartCore adicionales. Mantenerrollbacksource/env.
Planarchivo explica prueba física original1H264cuadro y límites deaceptación.

## PARADA POR CUOTA — 2026-11-10

Tool real primaryused90%(10%restante5h), secondary28%(72%restante semanal).
STOP solicitado por política del dueño: no desarrollo/tests/commits/push/SSH nuevos.
Contexto guardado. CámaraNOcompletada; NV12 físico1H264cuadroPASS pendiente de
integrar/probar/CI y desplegar sin cambiarcredencial. Autorización anterior vigente.
Cleanup REAL SSH57002 exit0: override /run/.../diagnostics.conf retirado, daemonreload,
ExecStartoriginal camera_main confirmado, cámara inactive/dead y disabled,
Edgeactive/running NRestarts0, fuser sinowner. reset-failed devolvió «unit not
loaded» tras reload de unidadinactiva; show posterior confirma configuración
original/cero proceso, no override activo. No repetirrootprepare(stageyaexiste).
Ninguna SSH/test/CI propios abiertos. Git solo .md continuidad pendiente;
no códigoNV12 parcialmente implementado ni push adicional. Ver bloque siguiente
para evidenciamemoria/formatos/probes/backup/siguientepaso. Web/infra intacto.

## Cámara física: NV12 funciona; integrar corrección pendiente — 2026-11-10

Dueño reportó «Sin imagen autorizada. La conexión se recupera automáticamente».
Autorización de instalar/probar cámara SIGUE VIGENTE: no volver a pedir. Cámara
servicio992 inició pero MJPEGpipeline fallaba capture_start_timeout; no es prueba
completa de preview. Diagnóstico en MISMA unidad/UID/cgroupDeviceAllow/sandbox,
Core SIN otro restart ni password/login por agente. Solo métricas, nada imágenes
guardadas/mostradas. Probe inicial SHA41bc4e3cb700e435ffaa002471de9caca1430d6ae1fcb16c4aa77122eeece534
copiadoSCP76165exit0 a Projects y root /opt/hydrobox-camera-diagnostics/capture-probe.py.
Ese último archivo cambió por diagnóstico y AHORA contiene pruebaNV12. No está
en src111 ni se usa al arrancar servicio normal. No tocar source en /opt actual.

CAUSA OBSERVADA: Gst1.20v4l2allocator MMAP ve buffer1092266 menor que sizeimage
negociado1638400 para MJPEG720p30. BareJPEG sin decoder falla igual, no atribuir a
GPU/NVIDIAwarnings o permisos. Factories todas disponibles, parseok, busNotNegotiated.
USB5000M uvcvideo. IOuserptr falla «No downstream pool to import from», IOrw no
soportado por driver. En mismo unit, V4L2ctl capturó3cuadrosMJPG1280×720@30 a
/dev/null SUCCESS: dispositivo/USB/permisos sirven. No otra captura simultánea.

NV12 es formato REAL anunciado1280×720@30(hasta60). Probe usa MISMO GStreamerCapture
/_GstCapture y pipeline SOLO sustituye entrada:
image/jpeg,width=1280,height=720,framerate=30/1 ! jpegdec ! videoconvert !
→ video/x-raw,format=NV12,width=1280,height=720,framerate=30/1 ! videoconvert !
Mantiene I420/x264/H264parse/appsink/clock/decode contrato. Dentro unidad/UID992 y
permisos intactos: capture-open=ok, readH26423870bytes, image_saved=false, Resultsuccess.
Prueba1cuadro, NO30fps sostenido/previewGUI aceptado. No relajar sandbox/permitirGPU,
actualizarGst/kernel o reinstalarSDK para resolverlo sin evidencia.

SAFE CHECKPOINT: diagnóstico usó override TEMPORAL /run/systemd/system/
hydrobox-camera.service.d/diagnostics.conf Typeoneshot/ExecStartprobe Restartno.
SE RETIRA al cerrarSSH57002, daemonreload/resetfailed, unidad vuelve ExecStart
productivo camera_main --run-local-preview. Cámara se deja PARADA/DISABLED
hasta integrar/probar NV12; NO iniciar con MJPEG que aún falla. Edge quedaACTIVE,
auth/sensores/loginAPI/local y credencial intactos, un único restartCore durante
instalación. NingunaordenArduino/actuadores/MQTT/relay ni secretos nuevos.
Backups rootprivados /root/hydrobox-camera-prep-20261110 y configuración lista.

SIGUIENTE: adaptar captura de forma explícita y validada a NV12 existente (o
selector acotado conservando MJPEG donde corresponda), revisar fixtures que
sustituyen v4l2src y dependencias/contrato de test; pruebasLinux sintéticas/roles/
CPU/H264 + CI propia. No monkeypatch del src instalado ni .deb/SDK nuevos.
Después actualizar SOLO releaseEdge rootowned de forma controlada, preservar
SQLite/password/units/config, reiniciar SOLOcámara y pedir pruebaGUI con misma
sesión/credencial. Permiso físico ya otorgado; no pedirlo otra vez por la corrección.
Enable tras aceptación segúnplan. UIhabitualoffline al finalbloque, #27ABIERTA.
Cuota al último corte89%usado5h/28%semanal: consultar antes de iniciar nueva unidad;
si>=90 detener tras guardar y reportar, no empezar suites/commits/push nuevos.

## Cámara instalada y activa idle; prueba GUI del dueño pendiente — 2026-11-10

Autorización específica recibida y APLICADA. HelperSHA d47c80da...55c6b8 copiado
SCP1640exit0, verificado y copiado root600 /root/hydrobox-camera-apply-c547b1d.py.
Ejecutado prepareUNAvez: bundlec547 hashes/111sources/9ffunit/fuser/lockPASS;
creó usuario hydrobox-camera UID/GID992 nologin. Backupsroot0700 en
/root/hydrobox-camera-prep-20261110: edge.env.before, desktop.env.before,
edge.service.before(600), candidate/, verification.json. No leer/exportar backups
ni generation/password; solo comparacióninterna. No reejecutar helper: stageexiste.

Config camera.env root600 con SOLO site/device aprobados/endpoint/by-id roles,
Edgeenv añade SOLOauthsocket/serviceUID992; Desktopenv propietario1000:1000 600
conservaAPI+READ y añade SOLO MEDIA/UID992. FuenteEdge905/.deb2dc/SDK/launcher
intactos. Unitcámara root644+device.conf solo by-idMXBrio705video-index0→video0
81:0rw. DropinCorecamera-auth agrega RuntimeDirectoryauth, sinreemplazarunit9ff.
SystemdanalyzeverifyPASS; warnings AJENOS snapd/NVIDIA preservados, nofalsearfix.
Daemonreloadhecho. Core REINICIADO UNAvez y activo; statusIPC posterior confirmó
provisionedtrue/generationidéntica internamente, sin contraseña/hash leído.
Authpadre993:994750/socket660 listo; statinicialantesreadydioausente, luegoPASS.

Cámara START(no enable todavía): active/running PID5749 NRestarts0, UID992/GID994,
grups44,994; AF_UNIX/DevicePolicyclosed/by-idrw/NoNewPrivileges/ProtectHome según
unit real. /proc/5749/root/var/lib/hydrobox-edge aparece directorio000 oculto.
MEDIApadre992:994750/socket660, tras arranqueinicialbreveausente luegoPASS.
Idle sin espectadores: fuser/video0 sinowner; MemoryCurrent15646720(~15MiB),
CPUUsage545456000ns acumulada SOLOidle, no rendimiento físico ni30fps probado.
SSH57002 SIGUE ABIERTA para observar pruebas; no apagarEdge/cámara por cierreGUI.

Preguntaasync enviada: abrir menúHydroBox, Recuperaciónlocal, passwordprivada,
esperar vídeo y confirmar live/congelado/mensaje(sinsecretos). No reiniciarUbuntu.
Aún NO imagenrealaceptada ni captura por agente; depende de demanda dueñologin.
Mantener cámara start con restartonfailure; enable tras aceptar arranque segúnplan.
No Arduino/actuadores/MQTT/relayWebMobile habilitados. Próximo respuestaGUI;
si falla, logs acotados/estado de demanda/puertos/permisos, sin grabar imágenes
ni pedirpassword. Credential NO init/rotate; backup privado para rollback.
Última cuota78%usado5h/26%semana; consultarantes próxima subfase.

## Activación cámara autorizada; preparación en curso — 2026-11-10

Respuesta explícita recibida «Sí, instalar y probar la cámara local». Autoriza
plan c547b1d: usuario/unidad cámara/by-id puntual, auth mismoEdge/restartUNAvez,
dosvarsDesktop/startbajo demanda, pruebaGUI. NO volver a pedir este permiso.
SSH57002 ABIERTA; Edgeactive/NRestarts0, Desktoplocklibre/cerrado, videonode81:0
660rootvideo y fuser sinowner. Bundlefinal c547 transferido(SCP90012exit0).
Helper ignorado .artifacts/apply-jetson-camera-c547b1d.py preparado/syntaxPASS,
SHAd47c80da0588250691fa461a63b9487b9a28e1e1602b6f2b67877f27bd55c6b8.
Copia a Projects en curso. Helper verificaZIP111runtime/9ffunit, credentialstatus
(solo generación interna), accountabsent/fuser/lock, crea backupsrootprivados y
config/unidades; NO reinicia/arranca. Raízstage /root/hydrobox-camera-prep-20261110
se crea duranteejecución, no reintentarhelper siexiste sin revisar estado parcial.
No password/hash leídos; no source/SDK/paquete actualizados. Siguiente confirmar
resultadoprepare, verificarunits/config, restartEdgeuna vez/auth+status misma
provisión y startcámara. Luego preguntaGUI con passwordprivada deldueño.
Última cuota75%usado5h/26%semanal; consultarantes de otra subfase costosa.

## Cámara: candidato verificado; aprobación física solicitada — 2026-11-10

PUBLICADOc547b1dc1d74053bfa23e751a94834d06a454bda, remoto verificado. CI propia
Ecosystem42768827632 COMPLETED SUCCESS, job129671597163. RolesLinux PASS;
spine9pasos passed, DesktopSHA exacto/Web8e1dc41252a969bfa11b96915d79e1c2c59e67a4/
Mobile196229be074f44ecd33f9e4022531ff7f96438a6. Evidencia estructurada real
.artifacts/camera-service-c547b1d-ci/hydrobox-ecosystem-evidence.json. Watch32706
exit0. Fallos8971 y5fc eranfixtures, registrados abajo; no atribuirles verde.

Bundle FINAL construido desde Git solo tras comprobar CIcompleted-success:
.artifacts/camera-local-service-c547b1d.zip13799bytes SHA256
ffebf6f8650b258db3682d64db95ec79a3873e12ec7f6f10dc6a179530e4fc8b.
10archivos de manifiesto+SHA256SUMS;111 hashesRuntime; ZIPpaths/hashes PASS.
METADATA incluye CIpropiaSUCCESS. Fuente runtime idéntica a9059798 instalado.
No requiere sourceEdgeupdate ni .deb/SDK/password. Bundlefinal NO copiado aún a
Jetson; solo candidato8971 previo(FAILEDtest) en Projects, NO usarlo para instalar.
Script builder ignorado .artifacts/build-camera-service-bundle.py exige SHA/CI
verdes; resultJSON .artifacts/camera-local-service-c547b1d-result.json.

PREGUNTA ASYNC ENVIADA: autorizar instalar usuario hydrobox-camera nologin+unit,
DeviceAllow solo MXBrio705 by-id índice0, auth en MISMO Edge y restartCore UNAvez,
dos variablesDesktop para MEDIA/UID y start cámara local bajo demanda. Conservar
API/contraseña/SDK; serial/MQTT/órdenesdisabled. Sesiónlocal actual vencerá;
dueño reingresa y confirma imagen. No habilitar publicaciónWeb/Mobile ni hardware
Nano/GPIO. AGENTS575/578 exige deploymentreal/hardwarefísico: ESPERAR RESPUESTA,
no inferir permiso del continúa previo. Plan DESKTOP_LOCAL_CAMERA_SERVICE_PLAN.md
concreto probado/reversible; revisar archivos+hashes antes de intervención.
No iniciar captura antes de consentimiento, no pedir password ni resetear.

No SSH/CI/tests propios activos. Última cuota72%usado5h/25%semanal(consultar al
reanudar). Solo continuidadMD postpush pendiente: incluir en próximo checkpoint
normal, no push documental recursivo. #27abierta; UIhabitualoffline al finalbloque,
A19–A21 despuésDesktop. Web/infra preexistente intacto.

## Fixture UID cámara independiente de checkout privado — 2026-11-10

5fc3faf CI42768073822 FALLÓ en mismo test más adelante: warning snapd ya
resuelto, pero subproceso UIDcámara no importaba hydrobox_edge desde ancestros
privados del checkout del runner(ModuleNotFoundError). Otros30 casos de roles
pasaron; spine no se ejecutó ni generó artefacto. No atribuir verde. Log
.artifacts/camera-service-5fc3faf-ci-failed.log; watcher8577 cerrar/recoger.
Fix SOLOfixture: copia src111 sin pycache a raíztemporal755, PYTHONPATH/cwd allí
para el UID reducido; no chmod del checkout ni host, Corestate/admin siguen700.
Media padre750 explícito también con umask077. Reproducción de checkout privado
con umask077 en harnessaislado:2 pruebas units PASS; ver log
.artifacts/camera-service-private-checkout-20261110.log para tiempo exacto.
Templates/runtime/Jetson inalterados. PUBLICADOc547b1dc1d74053bfa23e751a94834d06a454bda; push/remoto verificados. CI42768827632 Ecosystem en progreso, watcher32706 activo. Paso roles Linux129671597163 SUCCESS (31casos); spine empezó06:31:30UTC, aún en progreso al corte06:40UTC. Builder exige SHA/CIverde antes de crear bundle final. Última cuota60%usado5h/23%semana. No SSH abiertas.
No usar bundles8971/5fc como candidatos verdes ni instalar/capturar hasta CI y
aprobación específica. SSHs cerradas; no procesos físicos nuevos.

## CI del candidato: advertencia ajena aislada en prueba — 2026-11-10

8971c52 CI42767420964 FALLÓ paso roles31casos: aserción nueva NotInUnknown
capturó /lib/systemd/system/snapd.service:23 RestartMode desconocido del runner,
NO hydrobox-camera.service. No reporte ecosistema generado; no atribuir verde.
Watcher91990 exit1. Log .artifacts/camera-service-8971c52-ci-failed.log.
Fix SOLO test: filtrar diagnósticos por unidades candidatas(path o nombre),
y contrastar con unidad temporal realmente malformada HydroBoxInvalidSetting
más warning snapd para comprobar que sigue detectando nuestros errores.
24 focales Linux finales PASS14.152s, log camera-service-linux-final-20261110.log;
9947exit0. Templates/producto no cambiaron. FixPUBLICADO5fc3fafb01028a44b8b6727598fae507d92f20db: push y SHA remoto verificados; CI42768073822 Ecosystem en progreso; watcher recién iniciado, id de sesión consultar salida. Constructor ignorado .artifacts/build-camera-service-bundle.py exige su propio SHA/CI completed-success antes de producir ZIP; no instala/captura. No usar8971fallido.

Bundle8971 enviado a Projects(SCP86562exit0), NO INSTALADO. SHA/manifiesto PASS
SSH39623;111 fuentes ACTUALMENTE instaladas coinciden conmanifest(src9059798).
No hace falta actualizar Edge source. SSH39623 CERRADA exit0. Bundle anterior
NO entregar como verde: crear candidato por SHA corregido+CI propia antes de
proponer activación. No unidad/UID/config/captura modificados en host.

## Candidato de servicio cámara preparado; no activado — 2026-11-10

Retomada cámara local después de aceptación del login. SSH99296 READ-ONLY,
cerrada exit0: Edge enabled/active/running NRestarts0 MainPID833 tras reinicio;
GNOME y user-manager AHORA sí grupo994. MXBrio705 video-index0 estable→video0,
char root:video660. GI3.42.1/GIR1.20.3/Gst1.20.3, seis plugins necesarios
presentes; python3-gst no instalado. /usr/bin/python3 importa CameraConfig y
local_camera_assembly del código instalado sin abrir captura. No usuario/unidad
camera/drop-ins reales creados. Metadatos solo, sin V4L2/Nano/GPIO ni secretos.

Candidato NUEVO hydrobox-camera.service, sysusers opcional y ejemplo de DeviceAllow;
mismo camera_main/local_runtime ya publicado. Runtime edge/src NO cambió desde
9059798(instalado), gitdiff exit0. No requiere reinstalar .deb/SDK ni Core source.
Usuario cámara UIDnuevo distinto, grupoIPC existente+video solo proceso; unit
AF_UNIX/ProtectHome/NoNewPrivileges/capsvacías y Corestate/admin/read ocultos.
DevicePolicyclosed sin DeviceAllow de fábrica; solo by-id índice0 revisado tras
aprobación. Wants/AfterEdge sin dependencia de parada ni segundo Core/SQLite.
Plan completo DESKTOP_LOCAL_CAMERA_SERVICE_PLAN.md define instalación, un restart
Core para auth(sesión local vencerá/password intacta), dos varsDesktop, prueba de
imagen y reversión. No habilitar puertos/relay remoto/MQTT/actuadores.

24 focales Linux PASS16.965s, log .artifacts/camera-service-linux-focused-20261110.log
Docker sin red/dispositivos con snapshotnativo/Gst1.20. Sysusers y systemdanalyze249
reales bajo roottemporal; UIDcámara nuevo no puede leer state/adminCore, socket
660 real creado/retirado. PerfilCLI y vídeo sintético Main conservados. No PID1
ni sandbox nuevo ejecutado: aceptación real debe comprobarlo tras autorización.
Sin motivo para repetir todaRoot/SDK; CI propia aún pendiente de publicación.

PUBLICADO8971c529cbfa5a4f26a4d24ac7575b5061131e4e; push/remoto verificados. CI42767420964 Ecosystem en progreso, watcher91990 activo. No workflowPackage esperado
(unit/testsEdge, sin cambiosDesktop/runtime/paquete). Bundle ignorado listo:
.artifacts/camera-local-service-8971c52.zip13404bytes SHA256
e26797fcb0e635742b1c44685467722e2cb8bff1e58b1fb413efac4ad8d7ff5b;
manifiesto10archivos y111 hashesruntime; verificaciónZIP/path/hashes PASS.
METADATA conserva CI pending-at-creation; no fingir posterior estado dentroZIP.
Próximo: comprobar src actual con bundle sin instalar/capturar y verificar CI;
DESPUÉS pedir aprobación específica del plan concreto para activar cámara real
(e instalar usuario/unit/auth y reiniciar Core una vez). HARD GATE AGENTS deployment/
hardware: no inferir consentimiento del «continúa» general ni capturar sin permiso.
Cerrar solo HydroBox antes de ese restart, nunca logoutUbuntu/resetpassword.
Interfaz habitual offline queda al finalbloque antes cerrar#27; A19–A21 después.
Preservar Web/infra preexistente. Última cuota47%usado5h/21%semanal; consultar
antes push. Ninguna SSH/test propios activos; focal38813 exit0.

## Ingreso local confirmado; interfaz habitual offline pendiente — 2026-11-10

Respuesta del dueño tras reinicio COMPLETO: contraseña abre ventana con tabla
sensores/actuadores. Aceptación REAL humana del ingreso y tabla; no inferir
prueba de password por agente ni control/cámara físicos. No volver a pedir
reinicio, contraseña, init/rotate o reinstalar2dcf4c3 por aquel fallo de grupos.
Aclaró que esperaba MISMA interfaz habitual con Inicio/Sensores/Actuadores/
Automatizaciones/Reglas inteligentes compatibles, no solo tabla separada.
Se reconoce interpretación incompleta de UX. La tabla es provisional; debe
integrarse el shell/componentes habituales con fuentes locales y permisos
existentes antes de terminar el bloque offline/#27. No nueva app/backend/ejecutor,
ni edición central offline implícita. Cámara sigue alcance acordado.
Aceptó posponer esa integración visual hasta cierre del bloque offline, sin
adelantarla a capacidades pendientes y sin desplazarla después de #27/A19–A21.
Criterio añadido a REQUIREMENTS/ACCEPTANCE_MATRIX/ISSUE27_PROGRESS y body REAL
GitHub#27 actualizado/verificado OPEN. Contenido anterior preservado por contraste
antes de editar, UTF8sin reemplazos. Snapshot .artifacts/issue27-after-recovery-ui.json.
No se añadió comentario, cerró issue ni alteraron checks A13–A21 como completados. Código/CI/instalación
2dcf4c3 intactos, solo documentación. SSH8211 cerrada y ningún proceso propio.
Siguiente unidad técnica: cámara local/arranque según candidato y permisos;
activación física pendiente de revisión concreta. Nano/inventario sigue pendiente.
Última cuota45%usado5h/21%semanal. Preservar Web/infra preexistente; sin push
recursivo solo por CI/contexto. Documentación se incorpora al checkpoint normal.

## GUI visual aceptada; ingreso bloqueado por grupos del escritorio — 2026-11-09

Dueño confirmó que2dcf4c3 corrigió TODO lo visual/Enter/modal/arrastre/texto,
pero login local muestra «No se pudo verificar el servicio local». No marcar
recuperación aceptada ni volver a cambiar contraseña. No rebuild/reinstall por
este reporte: diagnóstico operativo SSH8211, sin mutaciones remotas.

Edge real active/running NRestarts0, MainPID6456; padre lector993:994 modo750 y
socket993:994 modo660 correctos. Nueva SSH fkppl incluye994; cliente INSTALADO
UnixReadConnection verificó peer993/socket y cerró sin enviar login/password/RPC.
Esto prueba canal en esa sesión, NO contraseña ni GUI. GNOME-shell7411 y gestor
systemd --user4159 NO tienen994; una gnome-session nueva7285 sí y otra7384 no.
Linger=no, sesiones35/29/20 presentes. Ningún proceso main.py vivo al contraste.
La sesión gráfica conserva permisos previos: evidencia de fallo de acceso al
socket, cuyo OSError se presenta bounded «untrusted». No relajar750/660/peer UID,
añadir chmod777/ACL pública ni cambiar launcher a sudo para ocultarlo.

Pregunta async enviada: guardar trabajo y REINICIAR completamente Jetson desde
Ubuntu para renovar gestor/procesos; luego abrir menú→Recuperación local y probar
password privada. Cierre/reapertura de sesión anterior no renovó user-manager con
otras sesiones abiertas. No reinicio/logout/kill ejecutado por agente. Tras
respuesta, verificar SSH nueva, grupo994 GNOME, Edge enabled/active, socket/peer;
aceptación real sensores/estados pendiente. No pedir password ni init/rotate.
SSH8211 se cierra después de comprobar enable/estado; no procesos propios activos.
Cuota al inicio41%usado5h/21%semana. Solo continuidad .md modificada; código y CI
2dcf4c3 intactos. No push documental recursivo ni hardware/cámara/servidor tocados.

## Corrección de ingreso local instalada; aceptación GUI pendiente — 2026-11-09

Solicitud: Enter/clic devolvía al login API «Inicio de sesión cancelado»; dueño
auxiliar detrás, ventanas sin arrastre y texto excesivo. Botón solicitado
«Recuperación local». NO dar login GUI por aceptado con el status del servicio.

Fix publicado2dcf4c32264faf1c70da8c5534f1019b121f27e7, remoto feature/db-v2
verificado. Enter reproducido con Qt real: close de TitleBar era default/autoDefault,
enviaba Close/Hide/retired. Mouse no reprodujo cierre en contraste; probado
tras arreglo igualmente. Acciones de ventana sin autoDefault; Acceder default,
sin doble returnPressed→click. Dueño oculto ANTES de construir forma; prompt
API nuevo elimina cancelado anterior. Etiqueta TitleBar transparente, native
startSystemMove/fallback/release. Local480×260, textos mínimos y botón renombrado.
No cambios de auth/TTL/IPC/password/SQLite/Edge/firmware/hardware.

Pruebas: cinco regresiones nuevas QTest. Focal96 Windows42.932s/Linux60.723s PASS;
final24 Windows4.093s y206 Linux23.161s PASS. Broad oficial no-DB Windows2318
PASS458.686s(skipped1). Broad Linux2318 tuvo2 fallos/6 errores exclusivamente
por requirements/scripts ausentes del snapshot ignorado; corregido harness,
206 finales incluyen TODOS afectados PASS. No afirmar ese broad verde. CI
posterior sí verificó checkout completo. Render6 UbuntuQt HydroBox100/Grafito125
revisados: login/lecturas sin recorte y una sola forma visible.

CI PROPIA COMPLETED SUCCESS:
- Package42760885560 ambos jobs; ARM129646029385:2150 root/90SDK/8E2E PASS;
  incluye las cinco regresiones. Log .artifacts/recovery-login-ci-arm64-20261109.log.
- Ecosystem42760885318:9 pasos passed, informe estructurado descargado
  .artifacts/recovery-login-ci-2dcf4c3/hydrobox-ecosystem-evidence.json. DesktopSHA
  exacto, Web8e1dc41252a969bfa11b96915d79e1c2c59e67a4 y Mobile196229be074f44ecd33f9e4022531ff7f96438a6.
  No hay jobs/procesos de pruebas propios pendientes. Watch19327/49562 exit0.

Jetson YA actualizada SOLO Desktop desde artifact13738300634 del run propio.
.deb29534724 bytes, SHA2568c92a267e7fcedc2faace76a0045a83c492d2e1b979bd2b3f9ea84806d2c341e,
~/Projects/hydrobox-desktop_2dcf4c3_arm64.deb. Check contenido6 fuentes Git/ast y
apt simulate PASS; apt real0upgraded/0new/1reinstalled/0removed. Lock launcher
libre/adquirido durante update, sin matar procesos/sesiónUbuntu. Seis fuentes
INSTALADAS SHA PASS; configAPI/local y launcher bytes idénticos, SDK inode/stat
idéntico. Verificador instalado ARM64 SDK13/synthetic1280×720 PASS Qt5.15.3,
Python3.10.12/glibc2.35. Edge active/running NRestarts0 e inicio idéntico antes y
después, sin restart. Rollback d8afdc3 conservado y checksum94067dbc...d29ea PASS.
SCP54126/56988 exit0; SSH5951 CERRADA exit0 tras status final. No transports ni
cámara activados. Credencial local YA aprovisionada: NO init/rotate/read/password.

Helper ignorado .artifacts/jetson-recovery-update-2dcf4c3.sh SHA256
bb7c00c32fb80f564183de7d1ec011f4d62f01c6833e536946feb2527b56d6c9;
manifiesto781e6b32e9acaed1a5c617ba0290a0fc0eeb32aa2eb93d693b17c890d9edc730.
Copiados/verificados en Projects; NO repetir instalación por silencio del dueño.

SIGUIENTE: pregunta async enviada para abrir menú→Recuperación local, probar
Enter/botón con contraseña privada, arrastre de ambas formas y ausencia de
ventana detrás. «Sin lectura» normal (Arduino disabled). Respuesta GUI PENDIENTE;
no pedir contraseña/captura de secretos ni repetir logoutUbuntu sin evidencia.
Después aceptación, retomar cámara local según permisos/plan; Nano/wiring aún
pendientes. #27 ABIERTA; A19–A21 despuésDesktop. Última cuota37%usado5h/20%semana;
consultar al reanudar. Estos .md postpush se incluyen en próximo checkpoint
normal; NO push documental recursivo ni cambios de Web/infra preexistente.

## Desktop local configurado; pendiente prueba gráfica del propietario — 2026-11-09

Contraseña local establecida por dueño y status REAL provisioned=true. No leer
hash/password, repetir init/rotate ni volver a solicitar instalación. Helper
b1103e49 ejecutado como fkppl tras checksum PASS: añadió SOLO dos variables
HYDROBOX_LOCAL_READ_SOCKET=/run/hydrobox-edge-read/read.sock y
HYDROBOX_LOCAL_READ_SERVER_UID=993. Conserva bytes API/resto de config y backup
600 ~/.config/hydrobox/desktop.env.before-local-recovery-20261109. File600,
parent700/owner1000. Cámara local NO configurada; launcher y SDK intactos.
Resumen REAL instalado api=valid/local=valid/camera_local=false/mode0o600.
Cliente INSTALADO probó peer993 sin password/RPC; no aceptación de login humano
por ese probe. Edge continúa active/enabled, sin transports/hardware.

Grupo994 presente en SSH nueva, ausente en GNOME actual. Pregunta async ENVIADA:
guardar trabajo/cerrar HydroBox, cerrar sesión UBUNTU y volver a entrar sin
reiniciar, abrir menú HydroBox, elegir «Recuperación local en esta Jetson», usar
la contraseña local privada. Confirmar vista o mensaje, nunca password. «Sin
lectura» esperado porque Arduino sigue disabled. NO ejecutar logout/reboot/UI
por agente ni forzar DISPLAY. Esperar respuesta del dueño antes de dar GUI/login
local por aceptados. No detener Edge al handoff ni cambiar API normal.

SSH99386 CERRADA exit0; SCP67615 terminó exit0. Sin sesiones/comandos/tests/CI
propios en ejecución. Fix9ff2e9d CI42741848894 COMPLETED SUCCESS; artefacto
estructurado descargado en .artifacts/edge-local-service/ci-9ff2e9d. Solo helper
operativo ignorado y docs cambian en esta unidad; no tests producto repetidos,
paquetes/SDK/firmware/DBbackend/cámara activados. Próximo: GUI local, verificar
que servicio siga activo tras cambio de sesión, después preparación/permiso de
cámara real; Nano/wiring siguen esperando inventario. A19–A21 después Desktop.
No push documental recursivo: incluir estas pruebas en siguiente bloque normal.

## Recuperación local aprovisionada y cliente comprobado — 2026-11-09

Verificación REAL Jetson SSH99386: CLI status por IPC devuelve provisioned=true
tras confirmación del dueño. No se solicitó/leyó contraseña/hash/SQLite directo.
Socket lector ya existe UID993/GID994 modo660, padre750. Cliente INSTALADO
UnixReadConnection verificó peer993/socket/path desde usuario fkppl, cerró sin
enviar password/login/RPC. Nueva SSH contiene grupo994; GNOME actual NO (probe
Groups del propio usuario, graphical-group-ready=0). Será necesario cerrar sesión
Ubuntu y entrar otra vez; no hacerlo por SSH ni reiniciar/forzar DISPLAY.

Helper configure-jetson-local.py preparado y ensayado aislado para preservar
API/bytes/backup, idempotencia y conflicto; PASS. Solo añade READ_SOCKET/UID993,
no cámara, y exige config600/parent700/owner1000. Fuente local ignorada
.artifacts/edge-local-service/configure-jetson-local.py, SHA256
b1103e496c9d9994f1dcc9503959bf6caa4b25936b635424527392fc4a59bbef.
SCP67615 terminado exit0 a ~/Projects/configure-jetson-local-20261109.py;
ejecución como fkppl tras SHA en curso. No reconfigurar API ni launcher/SDK.
CI9ff2e9d42741848894 SUCCESS, no se requiere código nuevo para este par local.

## Propietario confirma contraseña local — 2026-11-09

Respuesta recibida «Contraseña local establecida, puedes continuar». No pedir,
leer ni cambiar esa contraseña; verificar solo status por IPC y después añadir
socket/UID a Desktop con backup, preservando API/SDK/launcher. CI del fix9ff2e9d
Ecosystem42741848894 COMPLETED SUCCESS confirmado al reanudar. Cuota restaurada:
0% usado5h/14% semanal. SSH Jetson99386 abierta para status/configuración; sin
hardware, reinicio, init/rotate o nuevos permisos. Grupo994 requiere comprobar
sesión gráfica actual antes de pedir prueba; no forzar logout ni DISPLAY.

## Fix desplegado publicado — 2026-11-09

9ff2e9d8f894cd30bd105a65ed871d8d8b427404 PUBLICADO origin/feature/db-v2,
push exit0/ls-remote exacto. Guarda previa88% usado5h/14% semanal (12%/86%
restante), no se alcanzó reserva10%. Unit Jetson coincidehashlocalya registrado;
Python permanece9059798, ningún cambio de hardware. CI Ecosystem42741848894 in_progress, pendiente
de comprobar, no verde por herencia. Mantener servicios activos y sesiones SSH
cerradas. Esperar respuesta async «Contraseña local establecida» para status y
configurar Desktop local preservando API. No repetir instalación/roles/init.
Solo continuidad post-push queda local; incluir en siguiente bloque normal.

## Corte verificado antes de publicar fix de unit — 2026-11-09

Jetson78237 CERRADA exit0; enabled y active confirmados. Hash unit desplegado
cc89273ace3fb2387bba4cdd0f4a4dfacd2947c46abcf9e522a3aa357f028099 coincide EXACTO
con fichero local normalizadoLF que se publicará. Release Python9059798 intacto.
Fix solo plantillas systemd/env de ejemplo/test y docs; test nativo1 PASS0.101s
y PID1 real/status IPC PASS. No atribuirle CI previa9059798; verificar CI nueva
después del push autorizado. Cuota87% usado5h/14% semanal; resta13%/86%.
Instalación ya autorizada/realizada, no pedirla otra vez. Esperar contraseña
privada del dueño; no ejecutar init/rotate ni añadir configuración local Desktop
antes de su confirmación. No detener el servicio por esta espera.

## Edge instalado y activo; esperando contraseña privada del dueño — 2026-11-09

Instalación autorizada REAL finalizada: código9059798 root-owned en /opt/hydrobox-edge/
releases/9059798f89d45fb3fdd33784a8bbe0484e758482, current y venv CPython3.10 separado,
tres pins offline verificados. hydrobox-edge UID/GID993, hydrobox-local GID994,
fkppl lector añadido. Config root0600 con identidades EXISTENTES y transports
serial/MQTT/API disabled. Sin captura/serial/credenciales API/DB MariaDB tocadas.
SQLite creado por servicio UID993/GID994 modo600, state700. Servicio active/running,
NRestarts0; PrivateDevices=yes, RestrictAddressFamilies=AF_UNIX,
RestrictSUIDSGID=yes conservados. Backend/API y Desktop/SDK siguen intactos.

Dos defectos del unit candidato descubiertos en PID1 real y corregidos sin
relajar seguridad: chmod2750 bloqueado por RestrictSUIDSGID; además systemd
restaura modo RuntimeDirectory0750 entre comandos, invalidando admin0700 directo.
Unit ahora crea /run/hydrobox-edge-admin/private con install -d -m0700; socket
administrativo allí modo600. Lector0750 usa Group primario994 (sin SGID).
Config cambió SOLO esa ruta admin, backup root600
/root/hydrobox-edge-prep-20261109/edge.env.before-private-dir. Unit previo guardado
en unit.before-runtime-mode-fix.service. No cambiar release9059798 original:
solo unit desplegado difiere hasta publicar corrección. Drop-in opcional cámara
también corregido0750 en repo, NO instalado/activado en Jetson.

Test nativo systemd249 final del unit/roles/paths PASS1 caso0.101s. Arranque real
tras fix PASS y CLI status por socket REAL devuelve provisioned=false/generation
null. No sesión/contraseña inventadas. Un primer status antes del diagnóstico
devolvió untrusted; no reintentar init ciegamente. Nunca se creó credencial.

Pregunta async ENVIADA: dueño abre su propia SSH fkppl@192.168.0.22 y ejecuta
sudo env PYTHONPATH=/opt/hydrobox-edge/current/src /opt/hydrobox-edge/venv/bin/python
-B -m hydrobox_edge.recovery_main init --socket
/run/hydrobox-edge-admin/private/admin.sock --server-uid993. Pide password>=15
caracteres dos veces sin eco, distinta Web; NO pedir/leer contraseña/salida.
Esperar solo «Contraseña local establecida», luego status por IPC. NO volver a
solicitar aprobación de instalación ya concedida. Desktop local settings siguen
ausentes hasta confirmación de provisión; API login sigue funcionando.

SSH VM33147 cerrada; Jetson78237 cerrando tras verificar enabled/active y hash
del unit. Dejar servicio activo, no detenerlo por handoff. Cuota última86% usado
5h/13% semanal:14%/87% restante, respetar10%. Fix local de templates/test/docs aún
por commit/push/CI propia: no atribuirle CI9059798 ni perder diff. Siguiente bloque
incluye publicar el fix y configurar Desktop después de provisión, con backup;
grupo nuevo requiere sesión Linux nueva antes de probar acceso gráfico. No forzar
DISPLAY ni reiniciar sistema; coordinar con dueño. Cámara y Nano siguen pendientes.

## Arranque real: incompatibilidad SGID detectada — 2026-11-09

Primer enable/start falló en ExecStartPre chmod2750 por RestrictSUIDSGID=yes.
Tres reintentos agotados, unit FAILED, sin iniciar Python/abrir SQLite. Runtime
dirs retirados por systemd; StateDirectory creado UID993/GID994 modo700. No
secretos/cultivo/cámara afectados. NO desactivar hardening: corrección local
unit/drop-in a chmod0750. Setgid no es necesario: Group=hydrobox-local994 ya
asegura GID del socket; permisos de lectura/control UID permanecen. Test expected
actualizado, validar nativamente y aplicar corrección exacta al unit instalado.
Release9059798 fuente debe conservarse: cambio solo unit desplegado, guardar su
backup/hash y documentar diferencia hasta publicar fix. Cuota83% usado5h/13%
semanal (17%/87% restantes), reserva10% sigue obligatoria.

## Instalación Edge: release/configuración preparados — 2026-11-09

SSH Jetson78237 sigue abierta. Pip offline final PASS paho2.1.0/pyserial3.5/
pytz2026.5 en venv Core separado. Sysusers creó hydrobox-edge UID/GID993 y
hydrobox-local GID994; fkppl añadido SOLO al grupo lector994. Usuario de servicio
sin shell y sin acceso video/dialout/GPIO/Docker. Imports bajo UID de servicio
PASS. /etc/hydrobox/edge.env creado root0600 con solo campos revisados, site/device
existentes reservados, lectorUID1000 y transports disabled; no otros secretos.
Validación REAL de perfil bajo UID993/GID994 PASS antes de abrir SQLite. IDs
borrados de memoria de orquestación una vez escritos; no publicarlos en docs.

Siguiente comando en vuelo instala unit exacto, verify, daemon-reload/enable/start
y consulta status administrativo. Confirmar salida antes de repetir; no otro
owner/self-test contra estado en uso. Contraseña local aún no creada por agente:
esperará acción privada del propietario tras servicio válido. No tocar Desktop
local settings hasta provisión confirmada. Cámara/Arduino no instalados/abiertos.

## Instalación Edge: staging y venv en curso — 2026-11-09

Autorización actual aplicada. SSH VM33147 leyó SOLO config(hydrobox.core_site_key)
y config(hydrobox.core_device_key) mediante bootstrap config Laravel sin consultas
DB; valores se reservan en memoria para configurar Edge, no escribirlos en docs.
No tokens/secretos ni configuración backend cambiados. Docker pidió sudo del
operador ya autorizado; sesión VM33147 CERRADA exit0 después de esa lectura.

Jetson SSH78237 abierta, history deshabilitado y sudo validado. Guardas reales
de roles/unit/rutas/staging ausentes PASS. Copia root600 de ZIP en
/root/hydrobox-edge-prep-20261109/candidate.zip SHA exacto PASS, extracción root
y130 archivos verificados PASS. Preparando release root-owned9059798, current
y venv separado de SDK; pip offline con lock3hashes en curso. No ejecutar otra
instalación ni borrar parcial: consultar salida antes de seguir. Aún sin usuarios,
grupo, unit, configuración Edge, SQLite o activación; fase siguiente tras pip.

## Primera instalación Edge autorizada — 2026-11-09

Tras pedir explicación de cuenta técnica y confirmar que cámara va después,
el usuario respondió «Bien entonces puedes continuar». Autoriza el plan concreto
de primera instalación Core local: hydrobox-edge/hydrobox-local, fkppl lector,
SQLite privado, reutilizar solo site/device existentes sin leer claves/tokens,
tres transports disabled, sin Arduino/cámara. No volver a pedir esta aprobación.
Contraseña local la establecerá dueño en terminal propia después de instalar.
Cuota inicio77% usado5h/12% semanal:23%/88% restante; cumplir reserva10% restante.
Revisar guardas y guardar cada etapa real. No tocar API login/SDK/Proxmox/DBservidor.

## Verificación final y primera instalación pendiente de autorización — 2026-11-09

9059798 tiene AMBAS CI propias SUCCESS: package42735657549 y
Ecosystem42735657361. Evidencia JSON9/9 passed, pins exactos Desktop9059798,
Web8e1dc41 y Mobile196229be. Logs guardados .artifacts/edge-local-service/
package-9059798.log y ecosystem-9059798.log; JSON ci-9059798. CI enumeró1144 Edge
PASS30.657s (incluye guarda final MEDIA),30 native-roles PASS4.579s (incluye CLI
cámara idle real),2454 Root PASS155.813s y Mobile BUILD SUCCESSFUL5m30s.
Paquete AMD64:2199 Root/90 SDK/8 E2E; ARM64:2145 Root/90 SDK/8 E2E. Cada
arquitectura decodificó1280×720 y ejecutó nuevo perfil local con Gst sintético,
fuente sustituida antes V4L2. No hardware real por estos verdes. No reinstalar
Desktop: app actual d8afdc3/API sigue operativa y SDK intacto.

Todos los procesos/sesiones/tests del agente terminados. SSH43120/4530 y
SCP37903 cerrados; no se instaló ningún servicio Edge ni usuario/grupo/SQLite.
Solo se transfirió/extrajo/verificó kit9059798 en carpeta de usuario Projects y
se comprobaron imports ARM64 en temporal ya limpiado. SHA/tamaño exactos en corte
anterior; no sobrescribir/reconstruir en silencio el ZIP ya verificado allí.
Git9059798 publicado; solo este CURRENT_STATE post-push queda local y sin commit,
para incorporar al siguiente bloque normal (no push documental recursivo).

Pregunta async ENVIADA, pendiente de respuesta: primera instalación/arranque
persistente del único Core Edge preparatorio en Jetson; crear hydrobox-edge y
hydrobox-local, añadir fkppl al grupo lector, usar solo sitio/dispositivo existentes
del backend (sin claves/tokens), SQLite privado y transports disabled; sin abrir
Arduino o cámara. Después el dueño establecería contraseña local en terminal
propia, nunca por chat. API login Desktop permanece. Opciones «Sí, instala y
arranca ese perfil local» / «Conserva el candidato sin instalar». No actuar sobre
esos recursos hasta respuesta explícita; continuar después con plan concreto
.artifacts/edge-local-service/JETSON_INSTALL_REVIEW_9059798.md.

Motivo de permiso específico explicado al dueño: CODEX_AUTONOMOUS_POLICY exige
autorización para despliegue/DB persistente; no es otra autorización de push ni
una nueva petición de la contraseña Web/SSH. La autorización anterior acotaba
lectura de sitio para Desktop, no identificador de dispositivo para Edge. No hubo
rechazo automático nuevo en esta unidad: no atribuirle esta pregunta. Preparación
completa/archivos/CI/plan listos antes de pedir esa primera activación.

Última cuota72% usado5h/11% semanal (28%/89% restante), no se alcanzó umbral10%.
Este handoff espera aprobación necesaria; no parar por cuota ni declarar #27
terminada. Si aprueba, revisar plan/roles/IDs y guardas reales antes de instalar;
no instalar cámara ni abrir serial por esa aprobación solo de Core preparatorio.

## Kit ARM64 comprobado sin instalación — 2026-11-09

9059798: package42735657549 COMPLETED SUCCESS AMD64 y ARM64. Ecosystem42735657361
sigue in_progress en integration spine; no adjudicar verde hasta finalizar.
b00e051 Ecosystem42732979712 tiene evidencia estructurada guardada:9/9 passed,
pins Web8e1dc41/Mobile196229be, Desktop b00e051 exacto. Artefacto real se llama
hydrobox-ecosystem-integration-evidence (no hydrobox-ecosystem-evidence).

Kit source-only9059798 construido desde Git (no working-tree),121 fuentes/131
entradas,787484bytes, SHA256ca9f94d5874e9330c4ba8cc7c02ac3629500390ce4c76493ad80fe7d233d54f8.
Ubicación local .artifacts/edge-local-service/hydrobox-edge-local-recovery-9059798.zip.
METADATA CIpending refleja construcción anterior a conclusión; estado real se
consulta por runs anteriores. No reconstruir silenciosamente el mismo ZIP ya
copiado por cambiar solo esa etiqueta; fuentes exactas están selladas por SHA.

Copiado por SCP a Jetson ~/Projects/hydrobox-edge-local-recovery-9059798.zip,
sin sobrescribir existente. Extraído como usuario, umask077, únicamente a nueva
carpeta ~/Projects/hydrobox-edge-review-9059798 tras checksum. Preflight REAL:
integrityok/130files/source9059798/aarch64/Python profiletrue, installedfalse,
hardware_openedfalse. Imports reales de Edge/paho/serial/pytz y timezoneMX en
Python3.10 ARM64 PASS usando wheels en TemporaryDirectory, sin SDK ni venv real,
sin socket/DB/dispositivo; --check-config PASS y never-created sigue ausente.
Temporal limpiado; SSH4530 CERRADA exit0 y SCP37903 terminó exit0. No servicio,
cuenta/grupo, configuración Desktop o captura modificados.

Inventario adicional SOLO metadata de by-id/index0: una cámara estable apunta
a /dev/video0 root:video660. No se abrió el nodo ni se exportó serial USB. No pedir
al usuario conectar de nuevo la cámara que ya está presente. Captura real aún
pendiente de perfil/roles/activación revisada, independiente del preflight.

Plan concreto de primera instalación disponible en .artifacts/edge-local-service/
JETSON_INSTALL_REVIEW_9059798.md: único Core sin transports, roles/paths/copia root,
provisión por dueño y rollback sin borrar estado. Falta resolver permiso de uso
de identificador de dispositivo backend para Edge (anterior permiso específico
era solo sitio para Desktop), primera instalación persistente/roles y contraseña
local del propietario. No activar cámara/Arduino por esta preparación. Continuar
CI propia, verificación de logs y revisión de ese cambio concreto antes de pedir
la acción privada del dueño. #27 OPEN, A19–A21 después de Desktop.

## Segundo checkpoint publicado y CI anterior verde — 2026-11-09

9059798f89d45fb3fdd33784a8bbe0484e758482 PUBLICADO origin/feature/db-v2,
push exit0/ls-remote exacto.22 archivos propios, scan secretos/diff PASS y
contexto incluido. Cuota previa66% usado5h/10% semanal (34%/90% restante).
Ecosystem42732979712 de b00e051 COMPLETED SUCCESS confirmado, sin pasos fallidos.
Segundo SHA requiere sus propios Ecosystem/package; localizar con fullSHA, no
abreviado que devuelve[]. No hay cambios remotos de Jetson/servidor ni captura.
Desktop instalado sigue d8afdc3. Continuar kit source-only y preflight/revisión
antes de activar servicios; registrar CI nueva y SHA del kit antes de entregarlo.

## Arranque local de cámara preparado — 2026-11-09

Segunda unidad LOCAL sobre b00e051: --run-local-preview en CLI cámara existente,
adapter local y captura explícita /dev/v4l/by-id (sin autodetección/interpolación).
Mismo CameraAssembly/Runtime/GStreamer/UnixMEDIA/auth, sin API/WHIP/publicador
remoto. DisabledRemoteDemand devuelve cero sesiones, no grant ficticio; publisher
rechaza open/publish. Defaults/check/self-test no abren recursos. Admisión Linux,
no root, UID distinto de Core/viewers. Producción sigue exigiendo WHIP; perfil
preparatorio explícito, no aceptación física. Fallo de listener local es fatal
solo en este perfil; otros perfiles conservan degradación/publicación remota.

Core --run-local-recovery ahora admite auth opcional existente con UID de cámara
separado del propio Core/lectores, siempre tres transports disabled. Drop-in
camera-auth.conf del MISMO unit administra runtime separado2750. Config ejemplo
camera-local.env.example, sin identidad real, contraseña, servicios ni hardware.
No se creó unidad cámara ni concedieron permisos video: falta revisar dispositivo
y runtime real antes de ello. DESKTOP_CAMERA_LOCAL_RUN_PROFILE documenta alcance.

Regresión1143 enumeradas Windows PASS156.131s/119 skips (sesión7972 exit0), Linux
con GStreamer opt-in PASS86.321s/9 skips (23844 exit0). Se añadió después guarda de
fallo MEDIA:33 focales finales por plataforma PASS (Windows1.213s/Linux12.550s,
81163 exit0), incluyendo unit/drop-in/systemd249, CLI cámara idle real con GI
prohibido/SIGTERM independiente, Core CLI no transports y UID distintos, fuente
Gst sintética720p30 por la fábrica LOCAL hasta Main1280×720, permisos/cierre.
No atribuir1143 a la última guarda extra: total enumerado de código final se
comprobará por CI propia. Logs camera-local-run-*-20261109 en .artifacts.

Fallo previo focal27: fixture nuevo enviaba provision sin status inicial; corregido
el fixture, no el protocolo ni las protecciones.27 finales PASS21.812s antes de
la guarda adicional,33 finales arriba después. Se mantienen pruebas de limpieza
y deadline1s existentes. Ningún acceso USB/Jetson/dispositivo/red en estas suites.

CI de b00e051 Ecosystem42732979712 sigue in_progress en integration spine; pasos
nativos anteriores pasaron. No cancelar ni declarar éxito aún. Bundle de ese SHA
preparado/verificado en Linux (imports sin SDK, integridad y tamper), aún NO
transferido/instalado: .artifacts/edge-local-service/hydrobox-edge-local-recovery-
b00e051.zip, metadata CIpending. Bundle nuevo requiere SHA/CI propios, no reutilizar
ese kit esperando la nueva cámara. Última cuota60% usado5h/9% semanal; consultar
antes de push. SSH43120 CERRADA exit0; inventario fue solo lectura sin secretos.

Falta revisión/commit/push y ambas CI propias (ecosystem/package), kit del nuevo
SHA y revisión de instalación/roles/identificadores antes de activar servicios.
Desktop instalado permanece d8afdc3; login/cultivo API operativos. Nano/wiring/
firmware/calibración y transmisión Web/Mobile continúan pendientes; A19–A21 después
Desktop. No declarar offline físico completo ni cerrar #27 por esta preparación.

## Checkpoint de servicio local publicado — 2026-11-09

b00e0516f0cf31728f16ccb251f75f42b579d654 PUBLICADO origin/feature/db-v2.
Push exit0 y ls-remote exacto;14 archivos propios, scan de secretos/diff PASS.
Incluye contexto previo del primer login/cambio de cultivo confirmado y candidato
Edge. Desktop instalado permanece d8afdc3; no se actualizó ni activó nada remoto.
Quota previa51% usado5h/8% semanal. Consulta CI con SHA COMPLETO encontró
Ecosystem42732979712 in_progress. gh --commit abreviado devolvía[]; usar fullSHA,
no inferir falta de workflow por ese filtro. CI aún por comprobar, no verde.
Continuar bundle offline del candidato y revisión de instalación, sin hardware,
contraseña real ni relajar producción. Guardar run/resultado al aparecer, no push
documental recursivo. Git local posterior solo continuidad hasta siguiente unidad.

Inventario SSH real Jetson (sesión43120 abierta, history deshabilitado): no hay
unidades hydrobox-edge*, cuenta hydrobox-edge, grupo hydrobox-local ni rutas
/opt/hydrobox-edge, /etc/hydrobox/edge.env, /var/lib/hydrobox-edge o runtimes
propuestos. Solo consultas getent/list-unit-files/stat; sin leer secrets, abrir
devices, sudo o crear roles/servicios. Cerrar sesión al terminar preparación.

## Preparación de servicio local retomada — 2026-11-09

Usuario autorizó continuar después de explicar login definitivo API, estado de
cámara/offline y firmware Nano pendiente. Prioridad actual: preparar servicios
locales sin abrir cámara/serial ni activar cultivo. Login/cambio de cultivo API
del propietario ya confirmados; no repetir setup de contraseña ni instalación.

Unidad LOCAL: CLI existente añade --run-local-recovery, admisión previa a SQLite
solo Linux/no root/UID distinto del lector, tres transports disabled, sin fake,
camera-auth o DB alternativa. Misma composición/SQLite/lock/IPC; no otro daemon,
esquema ni cambio de exigencias production. Servicio candidato ES el futuro
hydrobox-edge.service con perfil de preparación, no un Core paralelo. Plantillas
en edge/deploy/local-recovery: unit/sysusers/env sin secretos ni instalación.
RuntimeDirectory y chmod propios preparan admin0700/read2750; PID1 aún no probado.
Guía DESKTOP_LOCAL_SERVICE_PREPARATION conserva carpetas/roles/límites/rollback.

Cinco pruebas de admisión Windows PASS0.012s. Siete focales finales Linux con
scrypt/SQLite/CLI/UIDs reales y systemd249 PASS7.108s: provisión root, seis sensores
sin evidencia viva, scope read-only, owner duplicado rechazado, SIGTERM limpio,
generación persistente/sesión vieja no revive. Unit verify sustituye solo ruta
de intérprete en copia temporal; sysusers --root y chmod bajo UID real. No PID1,
hardware ni Jetson. Workflow ecosystem incorpora ambas pruebas root explícitas.

Regresión Windows final1134 enumeradas PASS166.996s,118 skips previstos,
exit0 (log local-recovery-service-windows-final-20261109.log). Primer intento
Windows sandbox quedó detenido antes de casos asyncio; cancelado, sin atribuirlo
a bug producto. Contraste de24 casos fuera sandbox PASS2.339s, luego suite final.
Primer Linux focal carecía de pytz al omitir /opt/desktopdeps del PYTHONPATH;
corregido harness, sin cambiar pins. systemd249 no admite verify --root: fixture
ajustado de forma explícita y pasó, no se ocultan ambos fallos de preparación.

Regresión Linux final1134 enumeradas PASS71.610s,11 skips previstos, exit0,
sesión53930 cerrada. Harness copia solo código explícito a /tmp Linux nativo,
añade módulos Desktop al PYTHONPATH y extrae tres wheels universales del lock
verificado (sin red), junto a SDK de la imagen. Log local-recovery-service-linux-
final-20261109.log. Primer intento1128/29 errores carecía además de módulos
Desktop/paho/serial; conserva log y fallo exit1, no era evidencia aceptable de
suite completa. Windows26249 terminó exit0. Siete focales también PASS7.108s.
No quedan tests/sesiones propias en ejecución. Tres wheels descargados de cache
con --require-hashes del lock existente, sin cambiar pins. Quota lectura47% usado
5h/7% semanal; consultar otra vez antes de push según política.

Falta revisión final, commit/push autorizado/CI propia y bundle
Edge antes de configurar roles/servicio real. Desktop instalado sigue d8afdc3;
no git pull/reinstall de Desktop para esta preparación. Cámara necesita aún
arranque local explícito/roles/perfil, medios remotos sin resolver; Nano sigue
sin inventario/wiring/firmware de placa. A19–A21 después Desktop, #27 OPEN.

## Primer acceso Desktop y cambio de cultivo confirmados — 2026-11-09

El propietario confirmó que inició sesión desde HydroBox de la Jetson y pudo
cambiar el cultivo. Evidencia reportada por usuario de GUI/login y operación
API; no es simulación ni exige leer contraseña/tokens. Sustituye el pendiente
anterior de primer acceso. No inferir de esto aceptación completa de todas las
vistas, cámara, actuadores, offline o HIL. No repetir alta/reset/instrucciones de
contraseña ni pedirle volver a iniciar solo para verificar lo ya confirmado.

Respuesta a su duda de versión: Desktop instalado es build funcional d8afdc3.
Remoto origin/feature/db-v2 consultado:2ee60c1a4d384177ffbd2aee6d67115f63947ac4,
igual al HEAD local. Diff d8afdc3..HEAD contiene SOLO5 Markdown, ninguna fuente
de producto; no hay una compilación funcional publicada más reciente en esta
rama. No afirmar que Web desplegada tenga todos los commits Web más recientes
por esta comprobación Desktop. No reinstalar mismo0.1.0+ci por docs.

Conectividad privada, contraseña y primer uso Desktop completados. #27 OPEN;
continúan Edge/recuperación local, hardware/cámara/HIL y publicación pública
según sus gates/orden. A19–A21 después Desktop. Solo documentación local cambia
en esta unidad, sin mutaciones remotas ni tests repetidos innecesariamente.

## Contraseña inicial establecida y comprobada — 2026-11-09

El propietario confirmó haber establecido su contraseña mediante el enlace
privado. Comprobación REAL por SSH, seleccionando solo versión de cuenta y
contadores, sin leer hash/password/enlace: single_active_admin=true,
password_established=true, reset_records_remaining=0, api_access_token_count=0.
El enlace inicial quedó consumido. No reemitirlo ni pedir repetir setup; helper
inicial rechaza account_version>1. No contraseña conocida por agente.

Pregunta async enviada para cerrar aviso antiguo, abrir HydroBox desde menú de
Jetson y entrar con correo/password elegidos. Esperar confirmación de panel o
mensaje de error; no pedir credenciales ni volver a mostrar enlace. No está aún
acreditado un login API legítimo por token_count0: las verificaciones anteriores
401/422/TLS acreditan transporte y rechazo sin credenciales, no esa aceptación.

SSH nueva sesión23132 VM solo para estado y snapshot tras configuración de cuenta.
No sesión Jetson abierta por agente. Backup manual tras cambio terminó
Result=success/ExecMainStatus=0. SSH23132 CERRADA ordenadamente exit0, sin parar
servicios. No quedan comandos o pruebas del agente en ejecución. Metadata antigua mostraba password
pending; este corte la sustituye. Cuenta/membresía existentes, no bootstrap,
seeders, migraciones ni reinstall. #27 sigue OPEN, API privada operativa y
público Web/Mobile sinVPN/Edge/cámara/HIL siguen pendientes como documentado.

## Checkpoint documental publicado — 2026-11-09

2ee60c1a4d384177ffbd2aee6d67115f63947ac4 PUBLICADO origin/feature/db-v2,
push exit0 y ls-remote exacto. Solo5 Markdown propios, sin fuentes de producto,
credenciales, emails reales, authURLs o enlaces de reset (scan de líneas nuevas
PASS). Runtime Desktop instalado sigue d8afdc3 con CI propia ya verificada.
Workflows package/ecosystem filtran por rutas de código, no Markdown: consulta
CI para este SHA devuelve[]; NO adjudicar CI verde a este commit documental.
No incluir Web/infra untracked del candidato C02 ni artefactos de laboratorio.

Estado operativo privado verificado y Desktop configurado; dueño aún debe
establecer su contraseña y entrar desde menú de Jetson. SSH47391/92749 CERRADAS ordenadamente exit0 al handoff, sin parar Docker/
Tailscale/VM. No quedan procesos de agente en ejecución ni tests pendientes. La pregunta
async contiene instrucciones para que el dueño lea SOLO él el enlace root0400,
no pedirlo ni imprimirlo aquí. Último READ seguro:password_established=false/reset_records_remaining=1/
api_access_token_count=0. A las18:00CDMX el enlace seguía vigente hasta18:49.
Reporte opaco .artifacts/server-private-api-20261109/private-api-verification-
20261109.json; metadata sin secretos. Último estado y expiry en cortes siguientes;
si responde que terminó, consultar booleans de cuenta/consumo, no password/hash.

## Checkpoint de conectividad privada y cliente — 2026-11-09

Conectividad privada y configuración Desktop completadas/verificadas. Transporte
HTTPSJSONTransport INSTALADO en Jetson devuelve APIError unauthorized401 e
invalid_response422 según contrato, sin enviar credenciales. No solo prueba curl.
Summary instaladoapi=valid/local=absent/launcher=true, config0600+backup600,
SDK intacto. Cuentaadmin+membresía existen; lectura segura posterior indica
single_active_admin=true,password_established=false,reset_records_remaining=1.
Se espera acción privada del propietario mediante pregunta async (enlace60min
root0400,vence18:49CDMX9nov); no leerlo ni reemitirlo por chat ni pedir password.
GUI/login legítimo se validarán al establecerla y abrir el menú HydroBox de Jetson.

Runbook operativo sin secretos SERVER_PRIVATE_API_ACCESS.md añadido. Incluye
paths/alcance/probes/rollbacks y límites reales: externoWeb/Mobile, SMTP aplicación,
backup offhost, Edge/cámara/HIL permanecen pending. El propietario ya autorizó
siteid y DNSJetson; no repetir esas preguntas. No más código de producto cambiado
respecto d8afdc3. Cambios Git de este checkpoint SOLO documentación propia, no
incluir Web/infra preexistente untracked ni copiar artefactos con datos reales.
Revisar diff/sintaxis y ausencia de secretos en líneas nuevas, luego commit/push
documental normal autorizado, guardar SHA remoto. No repetir suites por Markdown.

## Desktop Jetson configurado para API privada — 2026-11-09

Aplicado configurador en Jetson como fkppl/UID1000 tras consentimiento específico
para site. SHA scriptd47f4050 comprobado; conserva bytes previos en backup0600
~/.config/hydrobox/desktop.env.before-private-api-20261109. Solo añade URLHTTPS
/api/v1 y HYDROBOX_API_SITE_KEY existente (no se muestra ni guarda en repo).
Config nueva0600. Runtime opcional permanece intacto; no pip/venv/package nuevo.
Creado override de usuario ~/.local/share/applications/hydrobox-desktop.desktop
mismoID/NombreHydroBox: production+PYTHONPATH runtime existente+/usr/bin/launcher.
No se inicióGUI por SSH ni se forzóDISPLAY; debe cerrar aviso antiguo y abrir
HydroBox desde menú del escritorio. No usar viejo jetson-ui-check sin-config.

Resumen INSTALADO posterior:config_exists=true/api=valid/local=absent/
user_launcher_exists=true/graphical_terminal=false esperadoSSH. No es evidencia
de login válido todavía. HTTP por TLS/DNS desde Jetson ya200ready/core12,
401me/422loginvacío/200login. Ahora se comprueba además transporte HTTPSJSON
real del paquete instalado; no leer password/token del dueño para esa prueba.

Passwordsetup protegido generado23:49:03UTC9nov,vence00:49:03UTC10nov (=18:49CDMX
9nov). Dueño tiene pregunta con comando para leerlo él mismo. Esperar su respuesta
y verificar solo estado(account_version>1 y token consumido), nunca password/link.
No regenerar archivo ni resetearadmin a ciegas si se interrumpe. Servicios VM3healthy,
tailscaled enabled, Servebg privado sinFunnel, DB/FPM no publicados. No reboot/HIL.

## Setup de contraseña protegido y sitio autorizado — 2026-11-09

Usuario aprobó explícitamente leer SOLO site del servidor y guardarlo para
Desktop Jetson. Leído mediante bootstrap Laravel sin exportarlo al chat; valor
solo en memoria temporal de orquestación para configurar HYDROBOX_API_SITE_KEY.
No leer deviceid/DBpassword/tokens ni repetir permisos ya autorizados.

Fixture password-setup final26checks PASS,26/26 lista en
.artifacts/server-private-api-20261109/password-setup-fixture-results.json,
terminó23:43:26UTC. Cubre HTTPS/expiry60, solo hashDB, consumo único con broker,
account_version incrementada y rechazo de volver a inicializar tras passwordset;
incluye bootstrap rollback/backup/restore en DB efímera. No datos reales allí.

EJECUTADO helper real en VM (SHAs de2fuentes comprobados). Enlace generado SOLO
en archivo root0400 /root/hydrobox-prep-20261109/admin-password-setup-url.txt.
No valor/link/token exportado al agente/chat/Git. Meta segura en mismo directorio
admin-password-setup-meta.json. Creado2026-11-09T23:49:03Z, vence00:49:03UTC10nov
(18:49:03CiudadMéxico9nov). Pregunta async entregó al propietario comandos SSH+
sudo cat para leer él mismo, abrir formulario y establecer password sin compartir.
NO leer ese archivo mediante herramientas. No ejecutar helper de nuevo porque
existen archivos y debe inspeccionarse estado/caducidad. No repetir alta admin.

Configurador Jetson genérico probado en HOME Linux efímero/UID1000/sinred:
dotenv parsea2campos, conserva datoajeno/backupbyteigual, launcherlegible,
repetición no duplica. Sin reinstalar SDK. Se copia script a
/home/fkppl/Projects/configure-jetson-api-20261109.py, hashd47f4050..., y se aplica
URLprivada/api/v1 + site autorizado. Ver resultado siguiente de ejecución y
summary antes de declarar aplicado. Menúusa override mismoIDhydrobox-desktop
con PYTHONPATH del runtime opcional ya instalado, production, no GUI forzada.
Script viejo jetson-ui-check-d8afdc3.sh es SOLO prueba sinconfig y ya no sirve
como launcher normal tras configurarAPI. Para usuario: cerrar aviso anterior y
abrir HydroBox desde menú una vez termine passwordsetup; no forzarDISPLAY.

## HTTPS real desde Jetson confirmado — 2026-11-09

Usuario guardó política fusionada. VM recibe1regla de filtro y rules_availabletrue.
Laptop GETHTTPS /_c02/ready200/core12/TLSverify0. Jetson con DNS normal y SIN-k:
ready200/core12, TLSverify0,time_appconnect5.131983s; /api/v1/me401, POSTauth/token
vacío422, /login200, todos TLSverify0. Bloqueo TCP central RESUELTO por política
aplicada por propietario, no por abrir puertos públicos. No afirmar login válido
ni operación física por estos probes. URL privada https://hydrobox.tailcf7397.ts.net.

Preparado initial-password-setup.php genérico, sin email/contraseña reales.
Usa broker Laravel existente para ÚNICO admin activo con account_version1,
retornaURL/expiry solo para almacenamiento protegido dentro de VM. NO ejecutar
con stdout al chat ni abrir el enlace como agente. Dueño lo leerá en su terminal.
Fixture aislado rehearse-password-setup en ejecución; registrar resultado antes
de ejecutar helper real. Cuenta+membresía ya existen; no repetirbootstrap.
Pregunta async para leer únicamente site existente y escribirlo en configuración
Desktop Jetson sigue pendiente: revisión previa bloqueó extracción deidentificadores.
No deviceKey/password/token trasladados. Sesiones SSH47391/92749 siguen vivas.
No nuevas acciones CUA: navegadorguard anterior no permitió verificarURL.

Siguiente: concluir fixture/setup seguro y pedir al dueño que establezca su
contraseña en formularioHTTPS. Configurar Desktop cuando autorice siteid, sin
modificar venv/cámara/Edge/Arduino. Público Web/Mobile sin VPN aún pendiente.

## Política central recibida y fusión preparada — 2026-11-09

Usuario entregó JSON real: hosts admin-laptop100.113.226.19/proxmox-host100.87.157.74;
único grant laptop->PVE TCP22/8006 y2 tests que preservan prohibición PVE80/443
laptop y PVE->laptop22/445. Esto confirma por qué VM no recibía permiso443.

Preparados en .artifacts/server-private-api-20261109/:
TAILSCALE_POLICY_BEFORE_20261109.json (respaldo del JSON aportado),
TAILSCALE_HYDROBOX_HTTPS.json (propuesta COMPLETA para pegar en panel).
Añade aliases hydrobox-vm100.88.166.23/jetson-hydrobox100.73.5.85 y SOLO1grant:
laptop+Jetson -> VM TCP443. Mantiene intactos2hosts/1grant/2tests originales.
Añade2 tests: ambos aceptan VM443 y deniegan VM22/80/3306/9000; Jetson también
rechaza PVE22/8006. SintaxisJSON/roundtrip y preservación exacta verificados.
NO afirmar validación de Tailscale ni política aplicada; dueño debe Guardar en
panel y comprobar tests del servicio. Evitar reemplazar con solo un fragmento.
No navegaciones/inputs UI en esta unidad: control Brave acabó antes por guard
que no pudo verificar URL, no insistir como workaround. No cuenta API de
Tailscale ni token real solicitado/creado. No borrar política anterior.

Siguiente: entregar JSON completo, propietario lo pega/guarda en Access controls
y avisa. Después READ de filtro VM (antes vacío), HTTPS desde Jetson con DNS
normal sin-k, ready200/core12, me401, auth inválido422, y /login200. URL privada
https://hydrobox.tailcf7397.ts.net; no publicarla como Internet sin VPN.
Administrador existe, setup de contraseña aún pendiente; no repetir bootstrap.
#27 OPEN; ningún cambio adicional de servidor/Jetson o producción en esta unidad.

## Corte seguro: política central bloquea HTTPS privado — 2026-11-09

Unión VM y Jetson AUTORIZADA y CONFIRMADA Running/online en misma tailnet.
VM:100.88.166.23, https://hydrobox.tailcf7397.ts.net (Serve configurado privado).
Jetson:100.73.5.85; laptop100.113.226.19. DNSJetson true aprobado explícitamente
y aplicado; nombre de VM resuelve correctamente. VM DNSfalse, RunSSHfalse,
ShieldsUpfalse; no routes/exit-node/Funnel. PingTS directoLAN4ms PASS.

BLOQUEO REAL comprobado: tailscale debug netmap devuelve PacketFilter=[] y
PacketFilterRules=null (campos confirmados existentes). Ningún TCP443 llega al
INPUT aceptador tailscale0 (contador0); tanto Jetson como laptop timeout TCP5s.
No es evidencia de certificado inválido: NO hubo TLS handshake. No usar -k ni
abrir router ni cambiar permisos globales como rodeo. Falta editor de política
central del propietario. Pregunta async solicita SOLO grants/acls de
https://login.tailscale.com/admin/acls para fusión exacta, no credenciales.
Propuesta NO APLICADA en .artifacts/server-private-api-20261109/
grant-https-private.fragment.json y PERMISO_HTTPS_PENDIENTE.md:
permitir solo laptop+Jetson -> VM TCP443, preservando demás secciones.

Backend REAL sigue saludable:3 contenedores healthy, /_c02/ready ready/core12,
/api/v1/me sin auth401 y POST auth/token vacío422, probados por loopback. No
atribuir esos resultados a conexión HTTPS desde Jetson (todavía bloqueada).
Nginx listener18080 SOLO127.0.0.1, DB3306/FPM9000 no publicados. Overrides y
APP_URL real aplicados (imagen Nginx/PHP conservadas, DB jamás recreada).
APP_KEY/otras líneas secretas preservadas bytea byte, copia app.env ANTES en
/root/hydrobox-prep-20261109/app.env.before-private-api root0400.

Cuenta administradora + membresía real creadas en transacción usando email que
el dueño proporcionó; no copiar correo a docs/Git. Password aleatorio descartado:
NO hay contraseña inicial conocida/guardada. Falta setup con broker Laravel
existente y un enlace que SOLO el dueño vea en su terminal segura cuando HTTPS
funcione; no generar/mandar token/password por chat. No repetir alta ni resetear
por reanudar. Fixture22 PASS cubrió rollback y duplicado, no fue DBproductiva.

Backup se ejecutó de nuevo después de alta y servicios backup/backup-check
success/exit0. Último checksum se consultó antes de cerrar. Copias externas siguen
pausadas; no certificarRPO/RTO. Guard de espera DB180s instalado y validado, no
probado aún con reinicio real. No parar/reiniciar VM/Proxmox para esa prueba ahora.

NO quedó trabajo remoto pesado ejecutándose. Cerrar propias SSH47391/92749
antes de handoff (no tailscale down ni docker stop). Servicios quedan activos.
Nginx: instalador HOME VM previo a corrección no rerunnable (flag inválido y
assert archivos existentes); no ejecutarlo de nuevo. Reanudar con Compose activo:
base /srv/hydrobox/deploy/workspace/Web/infra/c02/compose.yaml +
compose.private-api.yaml, env images.lock.env + candidate.env.
No ejecutar C02 fresh/bootstrap/migrate ni seeder contra esta DB.

Siguiente READ: política central que envíe propietario y cuota. Fusionar permiso
TCP443 acotado sin alterar SSH/otrasreglas. Después verificar filtro recibido,
TLS real sin-k/401/422/login200 desde Jetson, preparar contraseña y configuración
Desktop con autorización para cualquier identificador que revisión marque como
sensible. Core/Edge/MQTT/cámara/Nano/calendarios físicos NO activados. Público
Web/Mobile sinVPN todavía pendiente. #27 OPEN. Documentación post-push local
hasta próximo checkpoint normal; preservar Web/infra untracked preexistente.

## DNS Jetson aprobado y HTTPS en diagnóstico — 2026-11-09

Usuario aprobó accept-dns=true SOLO Jetson. Aplicado tailscale set y getent
hydrobox.tailcf7397.ts.net resuelve100.88.166.23. VM conservaDNSfalse.
APP_URL real escrito en secreto app.env sin exportar valores: TODAS las otras
líneas se compararon iguales; backup root0400 en
/root/hydrobox-prep-20261109/app.env.before-private-api. Solo app recreada con
--force-recreate (misma imagen), Nginx recargado; DB intacta. Ready loopback sigue
ready/core12. No repetir update-app-url: backup/tmp guards esperan primera ejecución.

Serve configurado y escucha100.88.166.23%tailscale0:443 en VM, proxyloopback18080.
Problema real: curl HTTPS desde Jetson Y laptop expira conectando TCP443, sin TLS
negociado (NO declarar certificado verificado por ssl_verify_result0 sin conexión).
Jetson route get100.88.166.23 usa tailscale0/source100.73.5.85 correctamente;
tailscale ping directoLAN4ms funciona. Nft INPUT policyaccept IPv4/6, salto ts-input;
reglaacceptiif tailscale0 tiene contador0 aún tras intentosTCP. No se halló firewall
host bloqueante; diagnosticar política/prefs filtro de Tailscale antes de cambiar.
No relajar ACL global/SSH ni anunciar rutas; no abrir puertos públicos como rodeo.
Login legítimo/certificado/HTTP401/422 y acceso desde universidad todavía pending.

SSH47391/92749 siguen abiertas. Cuentaadmin+membresía creada con pwd aleatorio
inaccesible, setup pendiente. Backup de DB tras alta todavía pendiente ejecutar.
Cuota debe leerse cada minuto cuando quede20% o menos; parar/guardar al10%.

## Serve HTTPS privado habilitado — 2026-11-09

Estado Serve PREVIO vacío {}, no configuración ajena reemplazada. Ejecutado
solo tailscale serve --bg --https=443 http://127.0.0.1:18080 tras autorización.
CLI confirmó privado https://hydrobox.tailcf7397.ts.net/ y persistencia background.
No Funnel. Nginx override aplicado, solo Nginx recreado. Cuenta+membresía creadas,
password pendiente. Prueba HTTPS Jetson iniciada (resolución SOLO por solicitud
curl --resolve mientras DNS permanente aún espera aprobación; sin -k).
No afirmar todavía TLS/appURL/API completa antes de resultados.
Siguiente: APP_URL real conservando secretos en VM, recrear solo app/reloadNginx,
HTTP401/422/login200 y certificado verificado, DNSJetson solo tras aprobación.
Si cuota llega10% restante, guardar/cerrar sesión propia sin detener servicios.

## Ambos nodos unidos y preparación Nginx aplicada — 2026-11-09

Usuario confirmó VM autorizada y Jetson autorizada. Ambos Tailscale Running/
online verificados; peer Jetson visible en VM. VM DNS hydrobox.tailcf7397.ts.net,
VPN IPv4 100.88.166.23. tailscale ping Jetson->VM PASS directo LAN4ms.
Todavía no prueba desde universidad. DNS de ambos permanece accept-dns=false.
Usuario preguntó «Nos conviene?» a DNS: NO es aprobación. Se explicó utilidad,
se verificó MagicDNS activo/no resolutores globales personalizados y se envió
nueva pregunta explícita para accept-dns=true SOLO Jetson; esperar respuesta.

Nginx: archivos nuevos instalados nginx/private-api.conf y compose.private-api.yaml
en /srv/hydrobox/deploy/workspace/Web/infra/c02. Base hash567a547 sin cambiar.
Primer instalador dejó archivos y config-q PASS, pero test run falló por flag
--no-build no admitido en compose run. NO hubo recreation antes de ese fallo.
Corregido localmente el instalador: run sin --no-build (pull never), up lo conserva.
Test REAL nginx-t con override PASS; luego up --no-deps --no-build --pull never
nginx aplicado exitosamente. Solo Nginx recreado, DB/PHP sin tocar, puerto sigue
loopback18080. Script de instalación original en HOME VM tiene hash5484527d y
versión previa del flag: NO reejecutarlo por rutas existentes; resume por comandos
Compose revisados. Fuente local corregida .artifacts/server-private-api-20261109/.
Cuenta admin+membresía real ya creadas; password_setup_pending. No repetiralta.

Siguiente: comprobar Serve vacío antes de habilitarHTTPS privado, AppURL real con
backup secreto local root antes de cambiar, readiness/401/422/cookies TLS desde
Jetson. Sigue pendiente DNS autorizado, preparación de contraseña por dueño y
refresh backup tras cuenta. SSH47391 VM/92749 Jetson abiertas; fixture88998 terminó
exit0/22 PASS y recursos de laboratorio propios limpiados.

## Nodos esperando login y administrador preparado — 2026-11-09

VM y Jetson por SSH sesiones47391/92749; sudo válido, echo e historia desactivados.
Tailscale1.104.5 instalado en AMBOS desde repos oficiales firmados (trixie/jammy),
solo1 paquete nuevo por nodo, sin upgrades/autoremove/reinicios de sistema.
up ejecutado en ambos con accept-dns=false/accept-routes=false tras autorización
explícita. Generó URLs de login entregadas al propietario por preguntas async;
NO copiar auth URLs/tokens a Git. Aún no se verificó Running ni misma tailnet.

Otro auto-review rechazó accept-dns=true en Jetson; NO aplicado. Alternativa
conserva DNS. Pregunta async independiente para DNS Jetson/MagicDNS pendiente:
no modificar resolver, hosts ni DNS por un rodeo hasta aprobación explícita.
VM mantendrá accept-dns=false. Jetson encendida y SSH real confirmado, sin abrir
Arduino/cámara ni tocar Desktop/runtime de vídeo ya instalado.

Bootstrap administrador probado solo fixtureC02 efímero:22 checks PASS, incluidos
fallo de INSERT membresía -> rollback cuenta, UUID/rol/status, rechazo de repetición,
Core users intacto y backup/restore. Report/log en .artifacts/server-private-api-
20261109/admin-fixture-results.json/admin-fixture.log. Local image86ff32a difiere
por build del remoto, pero3 fuentes de identidad/recuperación remotas comparadas
con fuentes locales SHA256 y coinciden. PHP-l PASS.

EJECUTADO en servidor: primera cuenta administradora + membresía activa creadas
en UNA transacción, usando correo elegido por propietario y site existente SOLO
internamente (sin extraerlo). Respuesta true/true/password_setup_pending=true.
La contraseña inicial fue aleatoria criptográfica y se descartó sin exportar ni
guardar; todavía falta que dueño establezca su contraseña mediante broker Laravel
existente cuando HTTPS esté operativo. No repetir bootstrap (rechaza usuarios
existentes), no resetear cuenta por reanudar sesión. No email real en .md/scripts.

Privado HTTPS/Nginx override/APP_URL todavía no aplicados; falta login nodos,
Serve/HTTPS y DNS autorizado para uso permanente del cliente. Después probar
401/422/TLS y login legítimo del propietario. Refresh backup tras alta pendiente.
#27 y acceso público Web/Mobile sin VPN siguen pendientes separados.

## Unión privada autorizada expresamente — 2026-11-09

El usuario aprobó EXPLÍCITAMENTE unir VM Debian y Jetson a la red Tailscale
existente después de aclarar acceso público/privado. Esta autorización satisface
el rechazo automático previo de tailscale up. Se permite aplicar el plan privado
Serve HTTPS, sin Funnel ni subredes/exit-node/TailscaleSSH, mismo backend/DB.
Jetson encendida en192.168.0.22 según usuario; SSH fkppl y sudo proporcionados,
no guardar credenciales. Retomar auditoría real de ambos nodos antes de cambios.
La publicación pública Web/Mobile sin VPN continúa como etapa distinta pendiente.
No pedir otra aprobación genérica para estos mismos dos nodos/alcance.

## Aclaración pendiente sobre acceso privado y público — 2026-11-09

El usuario respondió a la solicitud específica de Tailscale preguntando cómo
accederían Web/Mobile y si sería provisional. NO es aprobación. NO ejecutar
up/login/Serve ni unir VM/Jetson hasta contar con consentimiento explícito.
Aclarar dos accesos al MISMO backend y DB: privado para Jetson/admin, público
HTTPS para Web/Mobile con login y SIN VPN. La publicación pública sigue pendiente;
preparar solo el privado no termina la disponibilidad pública del piloto.
No asumir que el usuario renunció al requisito SaaS de Web/Mobile sin VPN.

Última verificación remota: backup nuevo
hydrobox-20261109T225142Z.sql.gz.age,18,117bytes, SHA256SUMS check exit0.
Backup y backup-check: Result=success/ExecMainStatus=0/inactive (oneshot normal).
Guard de espera DB instalado/verificado; prueba de reinicio pendiente, sin
reiniciar VM/PVE. Tailscale1.104.5 instalado pero BackendState=NeedsLogin.
No APP_URL cambiado, no override Nginx aplicado, no cuenta creada, ninguna
migración/creación de token/Edge/MQTT/dispositivo. Correo admin recibido por chat,
no copiarlo a .md ni a los scripts versionados.
Sesión SSH Debian83447 CERRADA ordenadamente al aclarar el alcance; no comandos
en ejecución a este corte. Docker/VM permanecen funcionando. Reautenticar por
alias hydrobox cuando se retome; no credenciales en archivos.
Nginx local propuesto pasa nginx-t; plan/rollback revisables en artefactos ya
indicados. Completar aclaración del alcance de red antes de activar el enlace.

## Debian: respaldo y preparación privada — 2026-11-09

Acceso/alcance autorizados por usuario para completar servidor y API desde Jetson.
Auditoría REAL: Laravel12.69.2 production,54 rutas API, site/device configurados
(solo presencia; valores NO extraídos),0 usuarios/0 membresías. MQTT/cámara false,
sesiones Secure/encrypt true. Credenciales corregidas funcionan; no persistirlas.
Administrador solicitado con correo proporcionado directamente por usuario, NO
reproducirlo en documentación; cuenta/contraseña aún NO creadas.

Backup y monitor estaban failed tras boot. Journal del backup: socket MariaDB
no disponible(2002); último archivo previo7nov08:00UTC. Ejecución MANUAL del
servicio autorizado terminó success/exit0. Añadidos SOLO estos archivos nuevos:
/usr/local/sbin/hydrobox-c02-wait-db (root0755), espera estado healthy máximo180s;
/etc/systemd/system/hydrobox-c02-backup.service.d/10-wait-for-db.conf.
Unidad original conservada /root/hydrobox-prep-20261109/backup.service.before.
bash-n, systemd-analyze verify, daemon-reload y preflight con DB sana PASS.
No reinicio para probar carrera real; no cambiar dump/cifrado/retención/SMTP.

Tailscale1.104.5 instalado en Debian desde repo oficial firmado para trixie:
/etc/apt/sources.list.d/tailscale.list + keyring; tailscaled activo. Ningún upgrade
ajeno(1 paquete nuevo), Docker no reiniciado. NO unido aún a tailnet. Auto-review
RECHAZÓ tailscale up: exige consentimiento específico para incorporar VM a red.
Pregunta async enviada para VM+Jetson y Serve HTTPS privado, SIN Funnel/subnet/
exit-node/TailscaleSSH. Esperar respuesta antes de esa mutación; no workaround.
Plan revisable .artifacts/server-private-api-20261109/PLAN_PRIVADO_API.md.
private-api-nginx.conf/compose.private-api.yaml preparados LOCALMENTE, nginx-t
PASS con imagenC02 local. Aún no instalados ni APP_URL real cambiado en VM.

Otra revisión automática rechazó auditoría que exportaría ids site/device y
membresías; alternativa ejecutada SOLO booleans/presencia y cantidades. No extraer
esos valores después mediante un rodeo. server-audit-masked-20261109.json contiene
metadatos seguros. Sitio existente puede usarse internamente en backend sin
imprimirlo para el bootstrap administrador, cuya provisión está pendiente.

SSH Debian sesión83447 sigue abierta, sin echo/historia; privilegios sudo enTTY.
Session97266 Proxmox terminó abortada; no cambios PVE. Jetson192.168.0.22 apagada
al último reporte; usuario recibió indicación de encender sin cámara/Nano.
Siguiente: completar verificación backup/checksum, autorización tailnet pendiente,
login de nodos por propietario, probar HTTPS sin -k y API sin auth401, luego
bootstrap admin usando broker Laravel existente sin password/token por chat.
Persistir códigos/scripts operativos sin secretos; ninguna DB migrada/volumen
borrado ni orden física. #27 OPEN; no declarar piloto completo.

## Intervención de servidor autorizada — 2026-11-09

Usuario autorizó acceso SSH y terminar la preparación necesaria para una API
accesible desde Jetson. Accesos por aliases existentes de la laptop; credenciales
solo en la sesión/autenticación, NUNCA guardarlas ni reproducirlas en archivos.
La clave SSH se desbloquea con su passphrase; sudo Debian es una credencial
separada proporcionada por usuario. Un intento sudo inicial falló y se abortó;
la credencial sudo corregida funciona. No restablecer passwords ni permisos.

SSH Debian conectado en sesión83447 (tty, HISTFILE=/dev/null, sin echo). Proxmox
consultado: pve-server y VM100 running, acababan de arrancar; no cambios PVE.
Sesión97266 adicional de PVE abortada sin autenticar al dejar de necesitarse.
VM confirma /_c02/ready ready/core12,3 contenedores healthy, Nginx SOLO
127.0.0.1:18080; DB3306/FPM9000 privados. Compose activo:
/srv/hydrobox/deploy/workspace/Web/infra/c02/compose.yaml.
App image c4df9a0489da749555161ecab206e40af47eec316e2975fa1199cc20406043d49;
Nginx d16fc005c643339bedb44c058e983778c3c7735eb030a597facbfded96caaefa5.
Timers backup y backup-check existen/activos; no prueba restore/RPO/RTO aquí.
Tailscale NO instalado en VM; laptop y Proxmox ya están en la misma tailnet.
Solo auditoría remota realizada hasta este punto, sin cambios de infraestructura.

Usuario confirmó Jetson actualmente en casa, apagada y dirección192.168.0.22;
se le indicó encenderla para pruebas. Acceso fkppl por SSH, no guardar password.
No tiene dominio comprado. Preparar acceso PRIVADO HTTPS aprovechando Tailscale
existente, sin Funnel/exposición pública ni exigir VPN a futuros usuarios Web/
Mobile: publicación pública es una etapa separada. Revisar config/rutas/site y
rollback antes de cambios; inscripción de nodos podría requerir login del dueño.
No activar MQTT, Edge, cámaras, calendarios o dispositivos por habilitar API.
A19–A21 y #27 siguen su orden; no declarar todo el piloto operativo.

## Apertura gráfica confirmada en la Jetson — 2026-11-09

El usuario siguió JETSON_UI_CHECK_d8afdc3.txt y aportó fotografía del monitor:
WhatsApp Image 2026-11-09 at 4.20.35 PM.jpeg. Los checks de main.py y
views/api_application.py INSTALADOS muestran OK. El helper anuncia cliente
correcto y sin API/local; el log muestra HYDROBOX_MODE=production. Se observa
ventana real con mensaje completo de configuración pendiente y botón Salir,
sin recortes visibles. Apertura GUI nativa CONFIRMADA por evidencia del operador;
no es solo render de contenedor ni simulación de SDK. No repetir instalación,
venv, wheels ni consulta de versiones. Paquete corresponde al hash d8afdc3 ya
verificado por el helper; el kit c47fcca se conserva como rollback.

El primer comando de la foto omitió $ en HOME y falló por ruta; el usuario lo
corrigió a "$HOME/..." y ejecutó correctamente. No falta Python ni el script.
La fotografía no acredita por sí sola el cierre limpio mediante Salir, conexión
API, login de recuperación, sensores/cámara físicos ni funcionamiento del cultivo.
El mensaje pendiente es el comportamiento esperado sin configuración; no activar
development como bypass ni inventar API/local para quitarlo.

Siguiente: cerrar esta ventana con Salir. Para acceso normal falta enlace seguro,
HTTPS/API y sitio reales validados desde Jetson, trabajo del operador del servidor.
Core/cámara locales, roles/provisión y Nano/HIL siguen pendientes separados.
No se tocó servidor, configuración real, dispositivo ni secreto. #27 OPEN.
Esta unidad solo registra evidencia recibida; no requiere repetir suites ni push
exclusivamente documental. Incluir continuidad en el siguiente checkpoint normal.

## Paquete ARM64 inspeccionado — 2026-11-09

CI package42704955506 y Ecosystem42704955679 SUCCESS completos para d8afdc3.
Logs guardados sin interpretar CP1252. Ecosystem:1127Edge PASS45.696s,2454Root
PASS280.334s, Mobile BUILD SUCCESSFUL9m42s; evidencia estructurada descargada:9/9 pasos passed, SHAs exactos verificados.
Web pin8e1dc41252a969bfa11b96915d79e1c2c59e67a4, Mobile pin196229be074f44ecd33f9e4022531ff7f96438a6
(ningún cambio Mobile local). Fixture captura11 PASS1.810s y roles27 PASS4.023s. Artefacto13712923999
descargado, .deb29,525,628bytes/arm64/0.1.0+ci; SHA256
94067dbc18a5de990888d8690b2904b3028244c34379f19940f459ad949d29ea.
Ocho archivos del paquete coinciden con fuentes d8afdc3, incluidos Main/root;
sin Edge/firmware/.env/SDK vendoreado. Manifest/logs en .artifacts/unconfigured-
startup-*. Nuevo candidato candidate-d8afdc3-arm64; kit c47fcca intacto.
Helper jetson-ui-check-d8afdc3.sh valida UID1000/HOME/terminal gráfica/hashes/
configAPI-local AUSENTE y conserva SDK existente, lanza producción. bash-n PASS,
SSH sin display rechazado con mensaje esperado en contenedor aislado. No ejecutado
en Jetson; no provisiona servicios/cámara/cuentas. Guía JETSON_UI_CHECK_d8afdc3.txt
preparada con SCP desde Windows, SHA256, apt --reinstall, comando GUI y rollback.
Falta GUI operada por usuario. Package:2199AMD64/2145ARM64+90receiver cada uno;
8 E2E nativos PASS14.485s/12.139s. Verificador instalado13 pins/1280x720 statusOK
en ambas arquitecturas, incluido Python3.10.12/glibc2.35/Qt5.15.3 ARM64.
Monitor80666 finalizó por CP1252 al LEER log, no fallo de CI ni suite; reemplazo
56854 guardó bytes UTF8 y COMPLETÓ exit0, no reejecutó pruebas/Actions.
No quedan procesos propios/CI pendientes. Helper/guía/paquete listos para entregar.
Motivo del siguiente handoff: falta comprobación GUI por operador con monitor;
servidor SIN API HTTPS validada desde Jetson y roles/provisión Core/cámara física
todavía gated. No confundir ventana sin configuración con piloto operativo.
Siguiente READ: salida/captura de la GUI y reporte de conectividad cuando exista.
Continuidad post-push local durable; incluir en siguiente checkpoint normal,
sin un push documental recursivo. #27 OPEN, Nano/HIL/A19–A21 siguen pendientes.

## Arranque corregido publicado — 2026-11-09

d8afdc37d83347207a3e8cbda55fda8fbfac7129 PUBLICADO en origin/feature/db-v2,
push exit0/ls-remote exacto; origin/main conserva c47fcca actualizado por usuario,
NO se tocó main aquí. CI propias EN CURSO: Linux package42704955506
y Ecosystem42704955679, ambas head=d8afdc37d83347207a3e8cbda55fda8fbfac7129.
Ambas SUCCESS verificadas (ver corte superior), sin atribuir verde del padre.
Pruebas/alcance en corte siguiente y nuevo diseño.

Siguiente: verificar CI propias y paquete ARM64, inspeccionar hashes, preparar
actualización explícita del .deb MISMA metadata0.1.0+ci con --reinstall, sin recrear
SDK/venv. Mantener c47fcca/kit como rollback inalterados. Nuevo launcher de prueba
solo en terminal del ESCRITORIO fkppl con HYDROBOX_MODE=production, SDK path explícito
y hashes Main/root comprobados; una línea sin backslash para evitar error copiado.
Todavía no instalar/ejecutar candidato parcial en Jetson ni conectar dispositivos.
Servidor informado sigue sin API HTTPS accesible desde Jetson; no pedir contraseñas.

## Producción sin configuración — checkpoint de publicación2026-11-09

Cambio mínimo main/APIAuthenticationWindow: producción sin API/local usa estado
unconfigured de root compartido, texto claro y Salir; no login/API/Core/Home ni
OFF. Development explícito sin settings conserva legacy. ConfigAPI/local válidos
y validación inválida no cambian. No editor de configuración, cuentas/sitios/URL/
sockets ficticios, DB, contrato o captura. Ecosystem trigger ahora incluye Main,
root API y sus tests para verificar realmente este arranque, no solo package.

Pruebas finales:121 focales Windows PASS20.219s EXIT0,121 Linux PASS25.056s EXIT0.
Incluye factories prohibidas, token/login/local ausentes, salida sinOFF, selector
production/development y regresiones API/local/packaging. Prueba unconfigured en
fixture propia sin Home/API ajenos, mocks mantenidos hasta DeferredDelete.
Corridas Windows iniciales121 OK pero exit -1073741819 conservadas en logs
focused/diagnostic; baseline119 EXIT0 y aislados1/26 EXIT0. No ocultar fallo ni
atribuir causa nativa de producto no demostrada. No despliegue aún de este ajuste.
Snapshot unconfigured-startup-final-20261109.tar (856 hashes); log Linux final,
Windows-final y renders con fuentes Ubuntu en .artifacts. HydroBox100/Grafito125
visualmente completos, textos/botón legibles/sin recortes; render/exit PASS.
Windows offscreen sin fuentes no se usó para cambiar tema ni aceptar diseño.

Estado usuario Jetson: paquete c47fcca instalado y receiver13 pins/RGB1280x720
PASS en su Jetson, config_exists=false/api=absent/local=absent/override=false.
Monitor disponible; inicialmente SSH. No Python ausente: comandoSSH ejecutóbien.
No repetir versiones/instalaciónvenv. GUI nueva requiere paquete nuevo; metadata
CI usa0.1.0+ci igual al instalado: identificar porSHA/checksum y proponer apt
--reinstall explícito, conservar kit/.deb c47fcca para rollback. No mutar zip viejo.

Servidor informe9nov: servicios Laravel12/MariaDB11.4/Core12/Nginx healthy SOLO
loopback VM; falta URL HTTPS/rutas/auth accesibles desde Jetson. No pedir URL otra
vez hasta que el operador la prepare ni tocar VM/puertos. Readiness actualizado,
backup30min/monitor10min/correo son reportados; no se auditaron ni acreditanRTO.
A19–A21 después Desktop, #27/Nano/HIL/servicios locales/perfil cámara pendientes.

Unidad revisada para commit/push ordinario autorizado feature/db-v2 (NO main).
Guardar SHA remoto/CI propia al publicar. No nuevas credenciales/DB ni acceso a
hardware. Web/infra untracked preexistente/Mobile preservados. No asumir CI verde
por c47fcca anterior. No repetir Root completo local tras focales si CI cubre el
nuevo SHA y no aparecen más fallos; esperar CI y preparar artefacto de actualización.

## Servidor reportado operativo localmente — 2026-11-09

Usuario transmitió informe de GPT/operador: Proxmox9/DellVostro470, VM100
Debian13.7 192.168.0.17, Docker/Compose, Laravel12+MariaDB11.4/Core12+Nginx,
tres contenedores healthy; /_c02/ready en127.0.0.1:18080 devuelve ready/core12.
Aplicación enlazada SOLO loopback de VM, SIN URL API HTTPS accesible/validada
Jetson; pendientes enlace seguro/HTTPS/rutas/autenticación/pruebas reales.
NO configurar ese127.0.0.1 como API en Jetson. No pedir URL de nuevo hasta que
informe enlace preparado; sitio real/credenciales/provisión siguen pendientes.
Respaldos locales MariaDB cifrados30min, monitoreo10min, correo verificado
reportados; externos pausados. No se auditó VM ni verificóRPO/RTO aquí. Se
actualizó readiness para no decir que VM sigue sin desplegar; no tocar servicios
ni Web/infra preexistente. SHA Web instalado en VM no fue informado.

Unidad local en curso: startup productivo sin settings→root compartido sin
configuración (no legacy), sinAPI/sitios/sockets falsos; development anterior
explícito preservado.121 casos finales Windows PASS20.219s con exit0. Prueba
unconfigured ahora usa fixture GUI propia sin fixture Home/sesión API ajena y
mantiene mocks hasta drenar DeferredDelete. Corridas previas121 OK pero exitAV
Windows (-1073741819) y diagnóstico sin framePython se conservan; baseline119
exit0 y caso1/API26 exit0 contrastados. No atribuir esos AV a una causa de runtime
no demostrada. Linux inicial121 PASS17.804s; verificación final/render aún31712.
Capturas Windows offscreen sin fuentes/texto, no usarlas para aceptar diseño;
render Linux con fuentes Ubuntu pendiente. No modificar temas para ese artefacto.
Pregunta API respondida por informe arriba. Reanudar desde unidad sin perder
scope ni instalar código parcial en Jetson. Cliente c47fcca+SDK ya comprobados
allí, no repetir creación de venv. No commits de esta unidad aún.

## Resumen real sin acceso configurado — 2026-11-09

Operador ejecutó summary por SSH: config_exists=false,api=absent,local=absent,
user_launcher_exists=false,graphical_terminal=false. /usr/bin/python3 FUNCIONA;
el error al escribir en terminal gráfica no acredita intérprete faltante, usar
comandos en una línea al comprobar allí. No repetir summary completo por SSH:
false de graphical_terminal es esperado y no prueba fallo deQt/cámara.

Corregir defecto acotado de producción: default sin API/local aún elige legacy.
Diseño DESKTOP_UNCONFIGURED_STARTUP.md: misma APIAuthenticationWindow admite
estado sin configurar (ningún login/worker/API/Core), production lo selecciona;
development explícito sin settings conserva compatibilidad. API/local válidos e
inválidos no cambian. Sin URLs/sockets ficticios ni credenciales/migraciones.
Pregunta async pendiente: si ya hay una API accesible desde Jetson y su URL sin
secretos, o servidor continúa sin servicios. No asumir despliegue reciente.
No bloquea implementar/probar ventana de configuración pendiente.

Jetson cliente+13 wheels/decoder sintético ya PASS real; no recrear venv/reinstalar
c47fcca mientras se desarrolla. Main remoto fue actualizado por usuario a c47fcca;
aquí seguir feature/db-v2 y preservar contexto local. Kit inalterado, no publicar
nueva versión del mismo zip ni sobrescribir artefacto de rollback. CI/paquete de
nuevo SHA debe verificarse antes de proponer reinstalación (metadata CI usa mismo
0.1.0+ci, distinguir porSHA/checksum). A19–A21 después Desktop, Nano/HIL pendientes.
Cuota inicial88% restante5h/36% semana; continuar dentro de autorización normal.

## Receiver opcional confirmado en Jetson REAL — 2026-11-09

Operador creó venv privado de fkppl ~/.local/share/hydrobox/camera-runtime-py310,
instaló13 wheels del kit SIN red/compilación usando lock --require-hashes, y corrió
verificador INSTALADO con /usr/bin/python3. JSON recibido status ok,
installed-recvonly-synthetic,aarch64,Python3.10.12,glibc2.35,Qt5.15.3,13 pins,
synthetic_frame1280x720. Ya está probado en SU Jetson; no repetir instalación,
venv creador/pip/consulta de versiones. No equivale a vídeo físico ni permisos.
Cliente0.1.0+ci arm64 ya instalado y simulación/checksums previamente confirmados.

Usuario preguntó si conectar cámara: todavía no hace falta para SDK/UI. Pregunta
async sobre monitor respondida: SOLO SSH ahora, puede conectar monitor. Indicado
conectar monitor/iniciar escritorio fkppl para la ventana, sin cámara/Nano aún.
No forzar DISPLAY=:0, sudo GUI ni Xauthority por inferencia.

Auditoría main/launcher: sin APIConfig y sin LocalReadConfig se selecciona aún
AuthenticationWindow legacy (ruta transicional). Template instalado no configura
API/local; no abrir automáticamente con configuración desconocida ni inventar
API inválida/sockets/credenciales solo para mostrar UI. Siguiente consulta SOLO
resumen de presencia/validez de configuración instalada y presencia de override
menú, sin valores/secretos ni DB/red. Helper local .artifacts/jetson-ui-config-
summary.py importa solo config/parse dotenv y reporta JSON bool/estados, no Main.
Debe correrse en terminal del escritorio fkppl al conectar monitor; evitar pedir
contenido .env/contraseñas. Helper validado con3 casos locales: ausente, API válida
y API incompleta; JSON solo presencia/validez, sin URL ni canario de secreto.
Log .artifacts/jetson-ui-config-summary-check-20261109.log. Propuesto copiar helper
por scp a ~/Projects (igual que kit anterior) y ejecutar con PYTHONPATH vendor/app
INSTALADOS. Lectura solamente; no crea .env ni cambia sesión/menu. Aún no recibido resultado ni creado override del menú.
Después seleccionar perfil API/local REAL y preparar override solo si no existe;
preservar configuración actual. Core/cámara roles/provisión/servicios/CLI físicos
siguen gates, Nano/sensores/firmware pendientes, A19–A21 después Desktop/#27 OPEN.

Nada ejecutado remotamente por agente, ninguna captura/GUI/DB aquí. Solo
CURRENT_STATE local modificado; kit y CI c47fcca inalterados SUCCESS; sin nuevo
commit/push ni suites repetidas. Cuota93% restante5h/37% semana, sin pausa de cuota.

## Cliente instalado en Jetson por operador — 2026-11-09

Operador ejecutó apt-get install del .deb c47fcca ya verificado. Salida:
Unpacking/Setting up hydrobox-desktop0.1.0+ci,0 upgraded/1 new/0 removed.
Consulta posterior confirma hydrobox-desktop0.1.0+ci arm64 install ok installed.
YA instalado; no volver a pedir instalación, simulación o dpkg-query inicial.
Aviso N de _apt sin acceso al archivo local en home: apt hizo adquisición como
root; no fue fallo de instalación según dpkg. No cambiar permisos del home ni
hacer autoremove para eliminar ese aviso. Postinst solo índices de escritorio.

Siguiente paso de operador preparado, AÚN SIN resultado: venv de fkppl nuevo y
privado ~/.local/share/hydrobox/camera-runtime-py310, system-site-packages para
PyQt del sistema; pip --isolated --no-index desde13 wheels del kit ya extraído,
con hashes/only-binary y --ignore-installed DENTRO del venv (guard sys.prefix).
Comparar lock extraído/instalado antes. No descarga nueva ni sudo pip. Script local
.artifacts/jetson-install-receiver-extra-c47fcca.sh, a entregar como bloque SSH;
no ejecutado aquí ni en Jetson por el agente. No sobrescribir directorio existente.
Después ejecutar verificador instalado con /usr/bin/python3 y PYTHONPATH del extra.
Esperar JSON status ok/13 pins/RGB1280x720/aarch64/3.10.12/glibc2.35. Solo prueba
sintética; no GUI/red/IPC/captura/serial/DB. Si falla, conservar salida/venv y revisar,
no repetir bloque creador ni borrar carpetas automáticamente.

Aún pendientes entorno opcional real/override del menú/configuración API/local,
roles/provisión Core/cámara, Nano/inventario/firmware/HIL. No afirmar vídeo físico
por instalar cliente. A19–A21 después Desktop, #27 OPEN. Kit/CI c47fcca intactos,
no cambios producto/commits/push ni suites repetidas. CURRENT_STATE queda local.
Cuota94% restante5h/37% semana, sin pausa por cuota; siguiente depende de salida
real del operador. VM100/Web/infra/Mobile no tocados.

## Preinstalación Jetson comprobada por operador — 2026-11-09

Usuario copió ZIP y script a /home/fkppl/Projects y ejecutó preinstall. Reportó
SHA del ZIP y18 archivos internos OK. Extracción completa en
/home/fkppl/Projects/hydrobox-jetson-check-c47fcca; NO volver a ejecutar script
original que exige carpeta nueva. apt-get -s resolvió paquete ARM64 local:
0 upgraded,1 newly installed(hydrobox-desktop0.1.0+ci),0 to remove,0 not upgraded.
No dependencias adicionales necesarias según esa salida. Texto autoremove es
informativo de paquetes existentes; no ejecutar limpieza como parte de esta tarea.

Siguiente paso propuesto al operador: instalar SOLO cliente con apt-get install
del .deb ya verificado, manteniendo confirmación interactiva apt, y después
consultar dpkg-query status/version/arch. No se ejecutó aquí instalación en Jetson
ni se recibió aún resultado real; no marcar paquete instalado por simulación.
Postinst revisado: refresca catálogos desktop/iconos, sin iniciar app/servicios.
Después de instalación confirmada preparar venv de usuario con wheels del kit
SIN nueva descarga, y comprobar receptor sintético; no abrir GUI/API/hardware
por instalar. Sin migraciones/secretos/Core/firmware ni cambios VM100.

No cambios de producto/Git/push ni suites repetidas. CURRENT_STATE local actualizado;
kit c47fcca inalterado, CI propias SUCCESS anteriores conservadas. Main publicado
por usuario ya confirmado en mismo SHA; trabajo aquí sigue feature/db-v2. Nano y
sensores aún sin inventario; A19–A21 después Desktop y #27 abierta.
Cuota consultada96% restante5h/37% semana; no pausa por cuota. Esperar salida del
operador de instalación para el siguiente paso, sin volver a pedir preinstall.

## Datos de instalación recibidos — 2026-11-09

Usuario ejecutó en Jetson ~/Projects/HydroponicSystem: fetch, checkout feature/db-v2,
y después cambió a main e hizo merge fast-forward d4bcc0b→c47fcca y PUSH a main.
Confirmación read-only git ls-remote desde esta estación: origin/main y
origin/feature/db-v2 ambos c47fcca00a33419729512aed6d94d2e8673d5cd9. No conflictos
reportados ni commit de merge distinto. Es acción del usuario; no revertir,
replicar merge ni modificar main aquí. Esta estación sigue en feature/db-v2;
autorización ordinaria de trabajo/push sigue solo esa rama, no main.

Respuesta correcta dpkg-query (tras intento con nombre de repo) confirma:
-hydrobox-desktop NO instalado; tener checkout no equivale a paquete instalado.
-python3-venv3.10.6-1~22.04.1 arm64 instalado, no pedir instalarlo de nuevo.
-HOME en /dev/nvme0n1p1 de233G,25G usados,196G disponibles12%; espacio suficiente
 para paquete/extra. Python3.10.12/glibc2.35/UID1000/grupos recibidos se conservan.
Ya no pedir dpkg-query/df ni versiones anteriores. Nano/sensores aún pendientes.

Preparación concreta de instalación NUEVA: kit ya entregado e INALTERADO,
checksum e4d49d80b4da3dc9aba990d73e6daaaa0520b1d67fa3c44d623cf43a19017b49
recalculado y coincide. Instrucciones locales .artifacts/JETSON_PREINSTALL_c47fcca.txt
y script jetson-preinstall-c47fcca.sh: copiar zip a ~/Projects, guardas UID/arch y
carpeta nueva, SHA del zip, extracción separada del checkout,18 SHA internos y
apt-get -s install del .deb. SOLO preparación/lectura de propuesta apt; no sudo,
instalación, GUI, DB, secretos, Core/cámara/hardware. Falta salida apt simulada
para revisar dependencias concretas antes de intervenir en Jetson. No crear
instalador automático ni volver a empaquetar kit ya entregado con el mismo nombre.

Kit/CI de c47fcca siguen vigentes SUCCESS; no repetir suites/CI porque no cambió
producto. No commits/push nuevos en este paso documental. CURRENT_STATE queda
local para continuidad; Web/infra preexistente y Mobile intactos. A19–A21 después
Desktop, #27 OPEN. Cuota inicial99% restante5h/38% semana; no pausa de cuota.

## Checkpoint final: receptor Jetson preparado — 2026-11-09

Cuota final 44% restante5h/38% semana; no umbral de pausa alcanzado.

HEAD/origin c47fcca00a33419729512aed6d94d2e8673d5cd9; commits nuevos0f20947
(receptor/guía/lock/verificador) y c47fcca (fixture worker/barrier) PUBLICADOS con
contexto previo a cada push. CI PROPIAS FINALES de c47fcca ambas SUCCESS:
-Ecosystem42590744715:1127Edge34.142s,2452Root179.280s, Mobile BUILD SUCCESSFUL
 6m22s,9 pasos passed en evidencia estructurada. Web8e1dc41252a969bfa11b96915d79e1c2c59e67a4
 y Mobile196229be074f44ecd33f9e4022531ff7f96438a6 fijados por workflow (no cambiar
 HEAD local Mobile3fc51e2). JSON/log jetson-receiver-final-ecosystem-ci-20261109,
 evidencia en subdirectorio final-ecosystem-evidence.
-Package42590744663: AMD64/ARM64 SUCCESS, verificador INSTALADO /usr/bin/python3
 3.10.12/glibc2.35,13 pins+RGB1280x720.8 E2E por perfil12.713s/12.671s; Qt AMD
 5.15.2/ARM5.15.3. JSON/log jetson-receiver-final-package-ci-20261109 guardados.
URLs https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42590744715
 y https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42590744663
Padre0f20947 general42589001866 SUCCESS pero package42589002004 FAILURE ARM READY
(antes de worker fixture), conservado. Históricos3bda6af CI general descarga504
siguen documentados, no fueron reescritos/ocultados. No se elevaron deadlines de
permiso/seguridad ni timeout global CI.

KIT FINAL LOCAL CREADO y verificado, no instalado ni publicado como release:
.artifacts/hydrobox-jetson-receiver-c47fcca-py310-arm64.zip
76,667,570bytes, SHA256
e4d49d80b4da3dc9aba990d73e6daaaa0520b1d67fa3c44d623cf43a19017b49.
Contiene paquete ARM64 de ESTE run,13 wheels exactos47,121,800bytes, lock hashes,
guía, README/METADATA ySHA256SUMS. ZIP CRC y18 hashes de archivos PASS; extracción
Linux temporal+sha256sum -c SHA256SUMS PASS (kit-linux-verify-20261109.log).
Manifest .artifacts/jetson-receiver-kit-manifest-20261109.json.
Paquete29,527,262bytes artifact13661263643, checksum y6 hashes fuente/paquete en
candidate-c47fcca-arm64-manifest.json e inspection.json. Sin credenciales/.env/
SQLite/Edge/firmware; no SDK auto-instalado en .deb. No instalar una compilación
por nombre0.1.0+ci solamente; usar SHA/run/checksum del manifest.

Usuario ya confirmó Jetson Python3.10.12/glibc2.35, fkppl UID/GID1000 y grupos;
no volver a pedirlos. Cumple perfil declarado y CI nativa coincide, pero no hubo
carga/GUI/hardware real en SU Jetson. Guía DESKTOP_JETSON_RECEIVER_PREPARATION.md
prepara venv aislado+PYTHONPATH al launcher existente, override por usuario y
rollback sin borrados. Activar venv no cambia /usr/bin/python3 del launcher.
Prueba manual instalada es sintética/read-only, no provisiona login ni abre
cámara/red/IPC/serial/DB. Nada instalado/configurado en Jetson o VM100.

SIGUIENTE necesita respuesta pendiente async: dpkg-query de hydrobox-desktop y
python3-venv, y df -h HOME para concretar instalación/upgrade/rollback sin asumir
estado. El kit queda disponible; contrastar los datos y comandos de la guía
antes de intervenir, con la autorización de instalación correspondiente. Inventario
Nano/chip/sketch/sensores/conexiones/calibración aún pendiente del operador.
No elegir firmware/pines/serial ni activar cargas. Core/cámara requieren roles
separados; no asignar UID1000 de fkppl a servicios. CLI físico/HIL/relay/servicios
siguen gates; .deb no instala Core ni firmware. A19–A21 después Desktop; #27 OPEN.

Solo CURRENT_STATE modificado LOCALMENTE tras push para guardar este resultado;
no push documental adicional. Todos los tests/containers propios drenados,
monitores91873 y27213 terminados (último exit0), no jobs locales/CI pendientes
de esta unidad. DB dev preexistente no tocada. Web/infra untracked preexistente
intacto, Mobile limpio. No pausa manual/de cuota; siguiente tramo depende de
los datos de instalación y hardware. Leer cuota/este corte antes de reanudar,
preservar contexto y no repetir suites ya pasadas ni CI históricas automáticamente.

## Paquete final aprobado y descargado — 2026-11-09

c47fcca00a33419729512aed6d94d2e8673d5cd9 remoto exacto; package42590744663
SUCCESS AMD64/ARM64. Verificador INSTALADO PASS ambas, /usr/bin/python3.10.12 y
glibc2.35;13 pins/RGB1280x720. ARM Qt5.15.3, AMD Qt5.15.2.8 E2E finales por perfil
ARM12.671s/AMD12.713s, incluye loader retenido mientras Core lee cero y cierre
independiente. Log jetson-receiver-final-package-ci-20261109.log y JSON guardados.
Ecosystem42590744715 aún en curso: no atribuirle verde de0f20947.
Padre0f20947 Ecosystem42589001866 SUCCESS:1127Edge44.939s,2452Root279.344s,
Mobile BUILD SUCCESSFUL9m6s. Package padre FAILURE ARM READY sigue documentado.

Candidato cliente ARM64 descargado/inspeccionado sin instalar:
.artifacts/candidate-c47fcca-arm64/hydrobox-desktop_0.1.0+ci_arm64.deb,
artifact13661263643,29,527,262bytes, SHA256
834f5df76a173acd346ee45865aacddd25e18aaff56398de98ff3db8ff302dcf.
Seis hashes fuente/paquete cotejados: codec/decoder/playback, verificador, lock y
fixture; metadata arm64, sin Edge/firmware/.env ni runtime PyAV/aiortc auto-instalado.
Manifest/inspection/artifacts JSON candidate-c47fcca-arm64 guardados en .artifacts.

Kit c47fcca todavía NO creado: helper build_receiver_kit.py retarget c47fcca y
runs42590744663/42590744715, exige package SUCCESS y general COMPLETED antes de
crear zip exclusivo con13 wheels, paquete, guía, metadata ySHA256SUMS. No sobrescribe
kit anterior. Resta esperar general, construir/comprobar zip y guardar resultado.
Monitor final27213 vivo; padre91873 drenado exit1 por fallo package conocido.
Pregunta dpkg-query/espacio Jetson sigue pendiente; nada instalado allí ni en
servidor; Nano/inventario aún pendientes y A19–A21 detrás Desktop.

## Publicado ajuste de fixture — 2026-11-09

c47fcca00a33419729512aed6d94d2e8673d5cd9 PUBLICADO, push exit0/ls-remote exacto.
CI propias EN CURSO: Ecosystem42590744715 y Linux package42590744663.
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42590744715
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42590744663
Monitor27213, log jetson-receiver-final-ci-watch-20261109 y JSON final-{perfil}.
No usar resultados del padre. Ver unidad siguiente
para19 casos/alcance/cambio solo tests. 0f20947 general42589001866 SUCCESS final; log parent-ecosystem-ci-final guardado.
Monitor91873 terminado exit1 por package42589002004 FAILURE registrado, no está
vivo. c47fcca package ARM64 SUCCESS, AMD64 sigue en curso; general por terminar.
No atribuir al SHA nuevo la integración verde del padre. Kit nuevo debe usar SHA c47fcca
solo cuando su package SUCCESS e inspección propia, no el artefacto del padre.
No cambios Jetson ni servidor. dpkg-query/espacio aún pendientes del usuario.

## Fixture de carga GStreamer corregido — checkpoint2026-11-09

CI propia0f20947: package42589002004 FAILURE global: AMD64 SUCCESS; ARM64
verificador INSTALADO PASS bajo Python3.10.12/glibc2.35/Qt5.15.3,13 pins yRGB720p,
pero test E2E Gst agotó3s esperando READY. Log jetson-receiver-package-ci-failure-
20261109. No llamar verde al run. Ecosystem42589001866 aún en curso/monitor91873.

Auditoría del fixture: cargaba GI/Gst síncronamente ANTES de asyncio/CameraAssembly,
a diferencia del adapter productivo que carga en worker. No se midió qué import
consumió cada milisegundo del fallo ARM; no atribuir causa a la librería/Jetson.
Corrección SOLO tests: SyntheticBackend hereda backend real y sustituye source
bajo parse temporal dentro del MISMO worker; READY señala listener/runtime, no
plugins. Barrera threading.Event en fixture deja Core/UI recibir telemetría cero
mientras carga retenida; release permite1280x720 real. Cierre libera barrera.
No cambio producto, captura, contrato ni permisos. Timeout READY3s intacto,
primera imagen Gst tiene presupuesto frío10s (get_state nativo permite5s);
lease<=1s/renovación500ms/expiración deRGB y límite global CI intactos.

19 finales Linux/Gst1.20/PyAV/Qt PASS14.637s. Snapshot camera-loader-worker-final-
20261109 (855 hashes), log camera-loader-worker-linux-final-20261109.log en
.artifacts. No repetir Root completo local: no cambió producto. Nuevo commit/
CI propia requeridos antes del kit final. Helpers de kit0f20947 todavía NO ejecutados,
NO zip/kit entregado de run fallido. Retarget a SHA/CI que pase package antes de
construir kit y conservar informe general exacto, sin ocultar fallos anteriores.
Pregunta dpkg-query/espacio Jetson pendiente; no pedir otra vez Python/glibc/id.
Nada instalado/configurado en Jetson/VM100. Nano sigue sin inventario y A19–A21
permanecen detrás Desktop. #27 abierta.

## Publicado candidato de receptor — 2026-11-09

0f20947d459782bcaf064e50ce348f16b66d901b PUBLICADO; push exit0/ls-remote exacto.
Incluye verificador instalado, lock ARM64, guía y contexto. CI propias EN CURSO:
-Ecosystem42589001866
 https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42589001866
-Linux package42589002004
 https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42589002004
Monitor local91873, log jetson-receiver-ci-watch-20261109 y JSON por perfil en
.artifacts. No atribuir verde del padre. Pruebas/alcance en corte siguiente.
Se prepara kit local para traslado con .deb de ESTE run una vez package SUCCESS,
13 wheels y lock verificados, guía y checksums; no incluir credenciales/SQLite/
Edge/firmware. Helper build_receiver_kit.py aún NO ejecutado (falta .deb final).
Inspeccionar contenido y resultado propio de CI antes de crear/entregar el zip.
Sigue pendiente respuesta dpkg-query hydrobox-desktop/python3-venv y espacio HOME
para procedimiento concreto de instalación/upgrade. Nano aún sin inventario.
No se instaló Jetson ni modificó usuario/grupos/Core/cámara/servicios/hardware.

## Receptor instalado y preparación Jetson — checkpoint2026-11-09

Nuevos datos recibidos: Python3.10.12/glibc2.35 y fkppl UID/GID1000. No volver a
pedirlos. Roles de Core/cámara aún no definidos; no usar UID1000 para servicios.
Candidato añade SOLO verificador manual empaquetado, fixture H264 ya existente y
lock ARM64 de13 wheels/hashes; no modifica launcher, runtime de aplicación, Core,
IPC/SQL ni instala opcionales silenciosamente. Launcher existente conserva
PYTHONPATH pero ejecuta /usr/bin/python3: un venv activado solo NO basta.

Guía DESKTOP_JETSON_RECEIVER_PREPARATION concreta venv de usuario aislado,
descarga binaria hash-locked, instalación offline desde wheelhouse, prueba con
interpréte real, override por usuario del mismo .desktop y rollback sin borrados.
Comandos preparados para revisión; NADA ejecutado en Jetson. Verificador instalado
lee pins/versiones, importa receiver y decoder instalados, decodifica1280x720 y
comprueba cleanup/sin Edge; no abre capture/red/IPC/serial/SQLite/UI. ctypes puede
consultar /sbin/ldconfig -p al cargar ifaddr; no es daemon ni rebuild de caché.

Verificación final local PASS:
-13 wheels aarch64/CPython3.10,47,121,800bytes: tags glibc/ABI y grafo METADATA
 completos cotejados con pins; relectura binary-only SIN red con --require-hashes
 PASS. Lock versionado; wheels/manifest en .artifacts/jetson-receiver-*.
-Paquete temporal extraído en Ubuntu22.04 Python3.10.12/glibc2.35 AMD64, módulo
 INSTALADO:13 pins+RGB1280x720 PASS; sin extra y pin cryptography alterado rechazan
 exit2. Hook niega sockets/SQLite/devices/subprocess excepto ldconfig -p;3 casos
 finales PASS. Log jetson-receiver-installed-final2-20261109.log, snapshot final2
 (855 hashes). Sintaxis de4 bloques sh de guía y build-deb PASS.
-39 guards package PASS0.187s. No repetir Root/Edge completos por este chequeo
 manual: CI propia los ejecutará si corresponde. CI package usa /usr/bin/python3
 en ambas arquitecturas y lock con hashes SOLO ARM64; resultados pendientes tras
 publicación del nuevo SHA. No atribuir verde de3bda6af al candidato nuevo.

Pregunta async NUEVA pendiente: dpkg-query hydrobox-desktop/python3-venv y df -h
HOME en Jetson, para elegir instalación/upgrade y rollback concretos. No bloquea
CI. Inventario Nano/chip/sketch/sensores/conexiones aún pendiente; A19–A21 después
Desktop, #27 abierta. No retocar servicios de VM100, Web/infra ni Mobile. Preservar
fallos CI general padre3bda6af (Gradle/Python HTTP504, dos intentos), sin rerun
histórico automático. Al publicar guardar SHA remoto y CI propia inmediatamente.

## Reanudación con entorno Jetson — 2026-11-09

Usuario recibió/entregó Python3.10.12, glibc2.35, fkppl UID/GID1000 y grupos
adm/dialout/cdrom/sudo/audio/dip/video/plugdev/render/i2c/lpadmin/gdm/sambashare/
docker/weston-launch/gpio. Ya no pedir esas salidas ni cambiar grupos. Cumple
perfil declarado Python3.10/glibc>=2.34, no demuestra instalación/cámara física.
Core/cámara necesitan UIDs distintos no asignados; fkppl es visor, no servicio.

Cuota inicial74% restante5h/43% semana; continuar autorizado. Preservar dos docs
locales del checkpoint previo. CI histórica3bda6af no repetir automáticamente.
Nueva unidad: preparar venv opcional aislado/override de escritorio usando
PYTHONPATH que el launcher YA conserva (activar venv solo no cambia /usr/bin/python3).
Añadir comprobación sintética del decoder INSTALADO y pins bajo intérprete real,
sin I/O físico, y verificarla en paquete AMD64/ARM64. Diseño en
DESKTOP_JETSON_RECEIVER_PREPARATION.md; no instalar/configurar roles en Jetson.
Nano/sensores/pinmap/firmware siguen pendientes; A19–A21 no se adelantan.

## Checkpoint seguro final — 2026-11-09

Cuota final: 74% restante5h/43% restante semana. No umbral de pausa alcanzado.

Desktop HEAD/origin 3bda6af0812c20c7660f9bac729be8b965f8f795; commits de esta
unidad dd85937 y3bda6af publicados, cada uno con contexto previo al push.
Pruebas nuevas de aceptación: arranque Main sin API, reinicio Core sobre mismo
SQLite sin revivir sesión/imagen/password, Gst1.20 sintético vivo1280×720 hasta
Qt. Sin código de producto ni contrato modificado.

CI final package42579491128 SUCCESS AMD64/ARM64,8 E2E14.649s/11.067s.
CI general42579491140 sigue FAILURE, NO verde global:
-intento1:1127Edge58.548s y2452Root210.472s PASS;8 pasos de integración pasan,
 Mobile falla al descargar Gradle8.13 (HTTP504 de GitHub releases).
-intento2 ÚNICO rerun: falla setup-python al descargar3.10.22 (HTTP504), antes
 de correr las pruebas. No seguir reruns/cambiar límites o versiones por ello.
JSON y failure logs por intento en .artifacts/camera-gst-preview-ecosystem-*;
evidencia estructurada intento1 descargada en subdirectorio attempt1.
Repos fijados por CI: Desktop3bda6af, Web8e1dc41252a969bfa11b96915d79e1c2c59e67a4,
Mobile196229be074f44ecd33f9e4022531ff7f96438a6 (pinned workflow, NO es el HEAD
local Mobile3fc51e2 y NO se ha cambiado/pulleado ese repo).
Padre dd85937 package SUCCESS; Ecosystem42578696917 FAILURE descarga Gradle
(timeout10s), sin rerun. D48 anterior verde no sustituye estas CI propias.

Artefacto ARM64 guardado/inspeccionado, no instalado; ver manifest y SHA256 abajo.
Todos los tests/containers propios terminaron; solo DB dev preexistente sigue
activa y no se tocó. Monitores23549 y último gh watch cerrados exit1 por fallos
registrados; NO jobs/verificadores locales vivos. No tareas remotas en vuelo.
Solo CURRENT_STATE y DESKTOP_NATIVE_HIL_PREPARATION quedan modificados localmente
para continuidad, sin nuevo push documental. Web/infra untracked preexistente
intacto, Mobile limpio. Guía martes actualizada y ficha de seis sensores pendiente
con claves/unidades reales, sin pines/modelos/calibraciones inventados.

Siguiente depende de información: Python/glibc/id Jetson (pregunta async ya enviada,
SIN respuesta al corte) para preparar comandos concretos de dependencias/roles;
inventario Nano/chip/sketch/sensores/conexiones cuando llegue para board adapter,
serial/HIL/calibración martes10. No volver a pedir placa ausente ni versiones
JetPack/Gst/caps ya recibidas. Hardware no listo por descargar .deb; CLI Core
simulado, cámara check/self-test, servicios/provisión/perfil reales aún gated.
A19–A21 después Desktop; #27 abierta. CI externa pendiente de reevaluar en otra
ocasión, no declarar aceptación física ni introducir otra arquitectura para esperar.
No pausa manual ni de cuota: trabajo dependiente de datos solicitados y CI externa
con dos intentos documentados. Al reanudar leer cuota y este corte primero;
no repetir suites ya pasadas ni reintentar automáticamente la CI histórica.

## CI propia y candidato — 2026-11-09

3bda6af0812c20c7660f9bac729be8b965f8f795 remoto exacto. Package42579491128
SUCCESS AMD64/ARM64 con8 E2E por perfil14.649s/11.067s, incluye Gst vivo.
Ecosystem42579491140 intento1 FAILURE SOLO descarga Gradle8.13 HTTP504 externo;
antes pasaron1127Edge58.548s y2452Root210.472s. Log failure en .artifacts.
ÚNICO rerun del job fallido solicitado, mismo SHA/run, intento2 por verificar.
No subir límites/cambiar dependencias ni ocultar intento1. Padre dd85937
Ecosystem42578696917 también falló descarga Gradle, package SUCCESS; sin rerun.

Candidato ARM64 descargado/inspeccionado SIN instalar: artifact13657131537,
.artifacts/candidate-3bda6af-arm64/hydrobox-desktop_0.1.0+ci_arm64.deb,
29,523,624bytes, SHA256
53afaddb629dd0d86c542fcbedc72108bce326b1942c8acccf0e59d06761a278.
Metadata arm64 y tres hashes codec/decoder/playback coinciden con fuente;
sin Edge/firmware/.env. Manifest/inspection/artifacts JSON candidate-3bda6af-arm64.
No ejecutar ARM ni instalar opcionales/Jetson por esta descarga. Dependencias
necesitan Python/glibc/id pendientes de respuesta async; Nano/sensores aún no.

Guía DESKTOP_NATIVE_HIL_PREPARATION local actualizada para martes2026-11-10:
cliente .deb no contiene Core/firmware; CLI Core aún simulado, cámara check/self-
test solamente; self-test Core crea estado, no tratarlo como read-only real.
Inventario/roles/perfiles/HIL siguen gates y A19–A21 después Desktop. Solo dos
docs locales tras push, sin cambios de producto pendientes. Monitor23549 terminó
exit1 por los fallos registrados; no está vivo. Guardar nuevo monitor intento2.

## Fuente GStreamer sintética viva — checkpoint2026-11-09

Fixture existente admite modo gst explícito: solo sustituye V4L2 por
videotestsrc/jpegenc; conserva pipeline/adapter productivos y un proceso con UID
distinto. Main sin config API recibe1280×720 y cuadros nuevos por auth/MEDIA Unix
reales→PyAV→Qt. No doble captura/publicación remota offline; cerrar viewer limpia
imagen y deja Core listo. Solo tests/CI, sin cambiar producto/config real.

19 casos finales PASS11.865s en Ubuntu22.04/Python3.10/Gst1.20/PyAV16.1.0,
contenedor read-only/sin red/devices; snapshot camera-gst-preview-final-20261109
(852 hashes), log camera-gst-preview-linux-final-20261109.log en .artifacts.
39 guards package PASS0.206s. CI package habilita8 casos E2E/arquitectura con
GStreamer opt-in; instala dependencias SOLO runner, no paquete. Verificar CI del
nuevo SHA:3bda6af0812c20c7660f9bac729be8b965f8f795 PUBLICADO, push exit0 y
ls-remote exacto. CI propia EN CURSO: Ecosystem42579491140 y Linux package42579491128.
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42579491140
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42579491128
Padre dd85937: Linux package42578697009 SUCCESS,7 E2E/arquitectura
(AMD64 10.490s/ARM64 9.704s). Ecosystem42578696917 FAILURE: descarga externa
https://services.gradle.org/distributions/gradle-8.13-bin.zip agotó timeout10s.
Antes pasaron1126Edge45.431s y2452Root276.259s. No cambiar límites ni llamar
verde a todo el run. Log failure y JSON package-final en .artifacts. No rerun del
padre sustituido mientras el SHA nuevo ya ejecuta integración completa.
No atribuir al nuevo SHA el verde del padre; guardar resultados finales.
Monitor local23549 sigue los runs y guardará JSON camera-native-*-ci-20261109;
exit1 final puede reflejar el fallo conocido del padre: inspeccionar cada SHA.

Siguiente útil: consolidar resultados CI y procedimiento Jetson condicionado a
Python/glibc/id pendientes del usuario. No elegir roles/firmware/pines/serial ni
perfil físico sin inventario. No añadir otra arquitectura ni saltar a A19–A21.

## Aceptación offline y reinicio Core — 2026-11-09

Dos casos nuevos Linux nativo PASS: Main entra a recuperación SIN configuración
API ni construir sesión remota; recibe vídeo y telemetría nueva con valor cero,
guarda pendientes offline y cerrar UI deja Core/cámara activos. Reinicio Core
sobre el MISMO SQLite conserva credencial/telemetría pero elimina sesión y grants;
limpia RGB/password, no reenvía contraseña, exige login explícito y no presenta
lecturas anteriores como vivas. El publicador remoto SIMULADO sigue creciendo
sin reabrir captura ni emitir órdenes físicas. No cambios de producto/contrato.

7 casos finales PASS13.507s en contenedor Linux aislado, Qt/PyAV, procesos con
UIDs distintos y sockets reales. Log camera-offline-restart-linux-focused-
20261109.log y snapshot/manifest camera-offline-restart-focused-20261109 en
.artifacts. No se repitió suite completa ya verde por cambios solo en tests.
Publicado dd85937c060f9bb239ac61caa967cccdbebaa1ff; ls-remote exacto.
CI propias en curso: Ecosystem42578696917 y Linux package42578697009.
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42578696917
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42578697009
No atribuir verde previo; consultar resultados finales y guardar evidencia.

Siguiente: aceptación con fuente GStreamer sintética viva reutilizando ports y
pipeline existentes, sin cámara/Nano. Python/glibc/id Jetson consultados async,
aún sin respuesta; no bloquean prueba sintética. A19–A21 siguen después Desktop;
#27 abierta, ninguna aceptación física ni activación productiva por estos casos.

## Reanudación — 2026-11-09

Usuario pidió continuar sin inventario Nano/sensores todavía. Cuota leída1% usado
5h/53% semana (99%/47% restante): pausa anterior por cuota levantada por esta
instrucción y presupuesto nuevo. HEAD/origin d48a9df y CI propias SUCCESS, no
repetir suites por reanudación. Preservar docs locales CURRENT_STATE/readiness.

Siguiente unidad útil sin hardware: aceptación sintética de arranque Desktop
local SIN config/API/server y reinicio del Core conservandoSQLite. Acreditar que
credencial local persiste pero sesión/grants/RGB antiguos no reviven ni se repite
password; otro login explícito debe recuperar cámara/lecturas. Mantener proceso
cámara independiente y registrar evidencia, no introducir otra arquitectura.
Pregunta async pendiente solo Python/glibc/id deJetson para preparar dependencias/
roles; no necesitaNano ni abredevices. No volver a pedir plugins/caps recibidos.
A19–A21 detrás Desktop. No deployment/realDB/secretos/serial/GPIO/captura física.

## PAUSA por cuota — checkpoint seguro

Cuota real final: 10% restante5h (90% usado), 47% restante semanal (53% usado).
Pausa obligatoria por umbral de cuota; no iniciar más trabajo hasta reanudación con presupuesto.
Candidato d48a9df publicado y ambas CI propias SUCCESS. Todo owner/test/watch
local drenado. Al retomar: leer este corte primero, preservar dos docs locales,
verificar datos nuevos del usuario y preparar procedimiento concreto del martes.

## Checkpoint final de cámara y CI — 2026-11-08

HEAD y origin/feature/db-v2: d48a9df3a56cdda21b85064166e0ca23e411c0dd, publicado
(push exit0/ls-remote exacto). CI PROPIAS FINALES verificadas contra ese SHA:
-Ecosystem42559652034 SUCCESS:1124Edge43.076s,2452Root200.056s, Mobile BUILD
 SUCCESSFUL6m47s;9 pasos de integración. JSON/log camera-process-composition-
 ecosystem-ci-final-20261108 guardados en .artifacts.
-Linux package42559652035 SUCCESS AMD64/ARM64:5 E2E nativos por perfil,
 4.005s/3.803s respectivamente. JSON/log package-ci-final análogos.
 URLs https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42559652034
 y https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42559652035
Watch73118 finalizado exit0, sin verificaciones locales/CI pendientes de ESTA
unidad. Padres d8a7b98/42556504940 y7908f19/42558039130 SUCCESS. Fallo histórico
9f80459/42555173848 timeout sigue registrado sin causa demostrada; no ocultarlo
ni llamarlo corregido por estos verdes. Diagnóstico120s permanece sin ampliar
límite/filtrar/reintentar. Anotación Node20 de actions heredadas no cambia éxito;
no actualizar dependencias incidentalmente.

Candidato ARM64 descargado SOLO workspace: artifact13649370715,
.artifacts/candidate-d48a9df-arm64/hydrobox-desktop_0.1.0+ci_arm64.deb,
29,523,624bytes; SHA256
48ea458b9cbfb6ccdfbd912bd49f21a3bd2e56fc511df450dd7a00e3d2b7c29e.
Inspección sin instalar/ejecutar ARM: arquitecturaarm64, sin Edge/firmware/.env
reales; codec canónico/decoder/playback hashes idénticos a fuente d48a9df.
Manifest .artifacts/candidate-d48a9df-arm64-manifest.json y inspection.json.
Es cliente; Edge y firmware NO están incluidos. Extra PyAV/aiortc opcional no
instalado silenciosamente; guía Jetson necesita Python/glibc/roles concretos.
No promover este nombre0.1.0+ci a release físico por sí solo.

Próximo trabajo requiere inventario/entorno real antes de elegir perfiles:
Nano variante/chip/sketch, sensores/módulos/pinmap/alimentación/relés/calibración;
no asumir328P ni puerto. Usuario enviará esa información para priorizar Jetson
martes2026-11-10. Software de cámara/retención/calendarios está preparado, pero
board adapter/CLI serial físico, perfil/servicio captura, roles/provisión y HIL
siguen gated. No actuar sobre Jetson/VM100 ni pedir de nuevo plugins/caps ya
recibidos. A19–A21 siguen después Desktop, #27/A13–A18 sin aceptación física.

Después de push solo docs CURRENT_STATE/DEPLOYMENT_READINESS locales actualizados
para continuidad; NO cambios funcionales sin commit. Web conserva infra/ C02
untracked preexistente, Mobile limpio. Sin DBproductiva/secretos/hardware ni
despliegue. Todos los tests deMariaDB fueron temporales, último contenedor de
suite Root eliminado. No jobs locales vivos. Guardar lectura de cuota actual
antes de concluir y respetar pausa<=10% de cualquiera de ventanas.

## Candidato cámara publicado y auditoría de gates — 2026-11-08

d48a9df3a56cdda21b85064166e0ca23e411c0dd PUBLICADO, push exit0/ls-remote exacto.
CI propia Linux package42559652035 SUCCESS ambos AMD64/ARM64, incluidos5
nativos por perfil. Ecosystem42559652034 IN_PROGRESS último control. No atribuir
verde de padres. Watch local gh en sesión del exec (guardar resultado al terminar).
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42559652034
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42559652035
7908f19 diagnóstico42558039130 SUCCESS,1111Edge/2452Root282.790s y Mobile BUILD
SUCCESSFUL8m53s/9pasos. Hubo dumps120s durante prueba/gráficas, suite siguió y pasó;
no prueba de causa de la anterior congelación, no declarar arreglada ni ocultar
9f80459/42555173848 FAILURE. d8a7b98/42556504940 SUCCESS también. Logs/JSON exactos
ci-final-20261108 guardados. Sin nuevos reruns ni límites elevados.

Auditoría issue27/readiness: matriz A13–A18 actualizada sin checkmarks físicos.
DEPLOYMENT_READINESS estaba fechado octubre19 y decía SmartRules opcional/VMsinIP
reservada/diferíaHIL; corregido LOCALMENTE a requisitos aceptados y datos recibidos.
No activa servicios ni cierra#27. .deb cliente NO instala Edge/firmware. SerialCLI
real sigue gated y Nano/board entrypoint sin perfil; no elegir328P/pines/coeficientes.
Se retomará Jetson para martes2026-11-10 al llegar inventario, antes de A19–A21.
Software cámara preparado y probado, pero CLI físico, servicio/roles Jetson,
serial/board/sensores/calibración, medios remotos/topología y HIL siguen gates.
ServidorC02 coordinado conGPT; no tocar Web/infra preexistente ni VM100. La
actualización readiness/contexto queda local para siguiente checkpoint normal;
no crear push solo para disparar otra CI. Última cuota25% restante5h/49% semana.

## Composición cámara verificada, checkpoint de publicación — 2026-11-08

CameraAssembly recibe puertos existentes explícitos y compone Unix MEDIA/auth
con CameraRuntime, sin capturar ni elegir hardware/WHIP en constructor. Config
local_preview4campos requiere MEDIA/viewerUIDs/auth/CoreUID y cámara habilitada/
scope canónico/directorios separados. CLI sigue check/self-test, no --run físico.
Defaults vacíos no I/O. Error esperado startup local se limpia antes de dejar
remoto continuar; cleanup error/bugs no se ocultan. Stop previo/durante start no
abre captura tardía; cancel repetido retiene owners hasta drenar runtime+MEDIA.
Template sin secretos/settings reales. No más proceso/DB/captura/login/cola.

12 casos nuevos config/composición y1 E2E compuesto. Native Linux final5 PASS
8.896s: Core real conSQLite temporal/serial simulada, proceso cámara UID10001,
H264 sintético/PyAV/Qt. Cerrar Desktop deja capture opens/closes y publisher
opens/closes sin variar, contador de publicación remota SIMULADA sigue creciendo,
otro humano lee y serial continúa; sin pendientes físicos. Clase de fixture
conserva único QApplication al probar dos módulos juntos. No se atribuye esta
mejora de fixture al timeout de CI anterior. Native log camera-process-composition-
linux-native-final2-20261108.log.39 guards package PASS0.194s y Linux misma fuente;
hooks prueban5 casos en AMD64/ARM64 y disparan al cambiar composición/fixtures.
Suite1124/plataforma: Windows1011PASS/113skips149.792s;Linux1109PASS/15skips66.113s.
Archivos camera-process-composition-{windows,linux}-final-20261108.log. No source
funcional cambia tras snapshot final excepto lifetime QApplication de fixtures,
verificado de nuevo en5Native. Manifiesto final2:852hashes16.51MB; comparar antes
commit. Diseño DESKTOP_LOCAL_CAMERA_PROCESS_COMPOSITION.md. Matriz/alcance offline
actualizados: A15/17/18 ya tienen software preparado, sin marcar aceptación HIL.

Intermedio Native: publisher.close tenía1 llamada inicial por runtime antes de
abrir grant, así que comparación a cero era inválida; comparar counters completos
antes/después (opens/closes) y publicaciones crecientes. Ningún producto cambiado
para relajar requisito. FullRoot actual local Windows conMariaDB TEMPORAL pasó
2452 enumeradas (2444PASS/8skips)413.037s, script diagnóstico dentro del mismo
verificador; contenedor exclusivo eliminado/envrestaurado. Log
camera-preview-full-db-windows-diagnostic-20261108.log. No suite local en vuelo.

CI antecedentes exactos:
-56f1fb4 paquete42553482390 y Ecosystem42553482493 SUCCESS.
-9f80459 paquete42555173838 SUCCESS ambos perfiles; Ecosystem42555173848 FAILURE
 timeout1200s, no causa confirmada ni afirmar corregido; log guardado.
-d8a7b98 Ecosystem42556504940 SUCCESS;27 roles/1111Edge/2452Root y9 pasos,
 Mobile BUILD SUCCESSFUL8m41s; fullRoot275.350s. JSON/log ci-final guardados.
-7908f19f073389c4f1bb7c62c44b69d0b86e57a9 diagnóstico PUBLICADO (push0/lsremote),
 Ecosystem42558039130 IN_PROGRESS último control, mismo timeout/discovery.
Repro exacto9f sinDB/red terminó cap300s/137 mientras avanzaba por temas, con
fallos esperados deDB: NO equivalente a CI ni PASS ni reproduce mismo bloqueo.
No logs live deGitHub hasta completion (un GET dio404). Sesiones26497/96246 y
45005/61617/57054/57697 ya finalizadas. No relanzar SHAs por capricho.

Issue27 leída deGitHub:OPEN, A13–A18 requierenaceptación física y A19–A21 deben
esperar Desktop. Sin deploy/realDB/Jetson/GPIO/Nano/captura física ni Web/infra
C02/Mobile alterados. Próximo tras publicar/CI: comprobar diagnóstico y candidato,
auditar gates concretos restantes antes de piloto y preparar Jetson al recibir
modelos/variante/sketch/pinmap/calibración; no inferir Nano328P ni flashear.
Cuota último control25% restante5h/49% semana; parar a<=10% con checkpoint.

## CI-Timeout en investigación, diagnósticos sin cambiar límites — 2026-11-08

9f80459 Ecosystem42555173848 FAILURE: etapa Desktop/Edge/Firmware/Core temporal
excedió1200s. Edge1096 PASS, roles previos PASS, Root discovery llegó hasta API
ActuatorView revocado y dejó de emitir antes de otra cabecera. Paquete del MISMO
SHA42555173838 SUCCESS ambos AMD64/ARM64, incluido Qt/PyAV. No atribuir causa al
código nuevo, Qt, runner ni DB todavía. Log exacto guardado
camera-local-ui-ecosystem-ci-failure-20261108.log. Core d8a7b98/42556504940 sigue
IN_PROGRESS, sin conclusión.56f1fb4/42553482493 SUCCESS histórico confirmado.

Reproducción desde git archive del SHA9f80459 en contenedor aislado sin red/DB
sigue avanzando por Root discovery (sesión26497, timeout propio300s), no reproduce
ese bloqueo puntual. Emite trazas60s y hubo errores esperados por falta de MariaDB;
NO equivalencia ni suite PASS. Local log camera-preview-full-discovery-repro-
20261108.log. No elevar1200s ni omitir/reordenar/reintentar tests para llamarlo verde.

Checkpoint diagnóstico: MISMO unittest discover -v -s tests -p test_*.py del
verificador MariaDB temporal usa faulthandler fatal y dump de stacks SIN locals
cada120s, cancelado al salir. No cambia timeout exterior ni filtro/orden/DB/run.
AST PowerShell y Python embebido PASS; argv y1200 exterior comprobados. Falta CI
con stacks para distinguir bloqueo real de proceso/costo de suite. No se generó
credencial real ni accedió DB existente. Publicación ordinaria autorizada.

Trabajo cámara posterior conserva cambios LOCALES sin publicar: CameraConfig
local_preview+CameraAssembly sin I/O en constructor, ports explícitos;12 nuevos
casos de composición+1 E2E Core compuesto→cámara UID10001→Qt/PyAV preparados.
23 focales Linux PASS2.414s (incluyeCore),23 Windows PASS0.410s (incluye previos).
Cerrar Desktop mantiene captura y publicador remoto SIMULADO incrementando sin
más opens/closes y Core serial+otro lector siguen. Fixture contador inicial
publisher.close ya era1 por inicialización: comparar antes/después, no cero;
no producto alterado por corregir esa expectativa. Faltan hooks CI/suites finales/
docs/publicación de ESA unidad. No mezclar estos archivos con commit diagnóstico.
Sin deploy/hardware/Jetson. #27 abierta y A19–A21 detrás Desktop.

## Core publicado y composición cámara en preparación — 2026-11-08

d8a7b98cd00ee7158cbc794ea82451a063d0139e PUBLICADO, push exit0/ls-remote exacto.
CI propia Ecosystem42556504940 IN_PROGRESS a ese SHA.
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42556504940
Última cuota60% usada5h/48% semana,40%/52% restante. No pausa manual vigente.
Siguiente diseño: CameraConfig local_preview opt-in (MEDIA socket/viewer UIDs+
auth socket/Core UID), validación pura sin descubrimiento; CameraAssembly en
proceso cámara existente recibe ports explícitos, enlaza LocalMediaServer/auth
con CameraRuntime y drena ambos al salir/cancelar. Constructor sin I/O, CLI
check/self-test sin nueva opción física. Fallo listener local aislado del remoto
solo después de limpieza confirmada. Pruebas fake y posterior fixture dos UIDs
con Core compuesto+captura sintética+Qt. No runtime/servicio real/Jetson activado.

## Composición Core verificada inicialmente — 2026-11-08

LocalCameraAuthConfig opcional en EdgeConfig, par socket/UID explícito requiere
reader+allowlist con UID de servicio distinto, directorios separados de
reader/admin/privateDB. Solo sintaxis, no I/O/config real. LocalReadWorker crea
LocalCameraAuthority sobre MISMO access/reloj/store/scope al iniciar lectura
provisionada, pasando autoridad a IPC3 y auth1 a UID cámara. Admin callback
activa ambos después de provisionar. Sin otra tarea/proceso/DB/contrato/credencial.
Fallos auth no detienen reads/cultivo; health estático; startup read fallido deja
camera READ_UNAVAILABLE. Close intenta drenar admin/auth/read/access aunque uno
falle, autoridad cierra antes de access; cancel/start y stop no abren endpoint
tardío. Template vacía. Diseño DESKTOP_LOCAL_CAMERA_CORE_COMPOSITION.md.

15 casos nuevos:5 config puros+7 composición+3 Linux root/UID10001. Focal previo
40Linux PASS1.767s antes de2 casos finales cancel/stop;15Windows12PASS/3skip0.681s.
Suite final1111 Linux PASS49.949s con1097PASS/14skips, incluye3CoreUID reales;
Windows1111 enumeradas PASS123.536s (999PASS/112skips), sin suites locales en
vuelo. Log camera-core-composition-windows-final-20261108.log; Linux análogo.
Snapshot camera-core-composition-final-20261108.tar:845 hashes16.45MB, fuentes
funcionales congeladas; no cambiaron tras lanzar suites. Auth roles CI agrega
módulo test_local_camera_runtime para no omitir3 escenarios por runner sin root.

Intermedios: prueba inicial esperaba solo2 componentes y omitió los2 workers
existentes smart-rules/command-recovery; se corrigió a los4 previos, sin añadir
worker. Otra prueba esperaba EOF espontáneo del helper, pero éste espera stdin
entre RPC: ahora verifica clientes vacíos/endpoints retirados, cierra stdin y
confirma proceso retirado. Ninguna protección productiva relajada. Todo temporal,
serial simulada, sin cámara/USB/red/DB real/Jetson. Fuente Web infra/ y Mobile
preexistentes sin tocar. #27/A17 OPEN y A19–A21 después Desktop.

Checkpoint previo9f80459 Linux package42555173838 SUCCESS ambos perfiles con4
nativos Qt/PyAV; su Ecosystem42555173848 seguía IN_PROGRESS en última consulta.
56f1fb4/42553482493 Ecosystem SUCCESS, paquete42553482390 SUCCESS también. No
confundirlos con CI aún no publicada de Core actual. Siguiente después de su
commit/push/CI: composición del proceso cámara existente, localMEDIA/auth opt-in,
arranque/cierre conjunto y continuidad remoto simulada. Gates físicos intactos.

## Publicación de preview y composición siguiente — 2026-11-08

9f80459c82fc95404c0a092d355a87a8f718ccdb PUBLICADO, push exit0/ls-remote exacto.
CI propias Linux package42555173838 y Ecosystem42555173848 IN_PROGRESS a SHA9f80459.
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42555173838
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42555173848
Ecosystem anterior56f1fb4/42553482493 seguía en Verify ecosystem integration spine,
sin conclusión; paquete56f1fb4/42553482390 SUCCESS ambos perfiles. No rerun/cancel.
Siguiente en trabajo local: añadir config opt-in del canal auth en Core y componer
LocalCameraAuthority/server en LocalReadWorker existente, misma sesión/SQLite.
Default sin cámara intacto; sin nuevo proceso/contrato/credencial ni activación.
Probar lifecycle/fallo aislado y solo después componer el proceso cámara existente.

## Vista local verificada, checkpoint de publicación — 2026-11-08

LocalReadConfig tiene par cámara opt-in, rutas/UIDs separados de Core; sin par
sigue2, con par selecciona3 sin fallback. Mismo cliente/human token/slot para
ticket; busy reintenta sin cerrar login y respuestas fuera de generación no
admiten playback. LocalCameraPlayback pertenece al controller y solo arranca
visible/activo/scope;50ms Qt, RGB100ms temprano para reservar dos polls, gate tras
escalado/copia evita imagen tardía. No cola nueva por cuadro ni otra captura/DB.
Join nativo en BackgroundCall y pending de Main, sensores/control no esperan
cleanup de cámara. Sin nueva contraseña/botón Actualizar. Nueva plantilla SOLO
comentada, sin settings reales/CLI/Core/cámara/Jetson activados.

210 focales Windows25.082s (209 PASS/1 skip Linux) y Linux210 PASS17.851s. Tras
gate final de pintura22 casos vista/margen PASS Windows1.724s y Linux1.846s.
Cuatro E2E nativos finales Linux PASS5.035s: Core/root→cámara UID10001→Unix→
PyAV→Qt, outage borra imagen<1s, reinicio de SOLO auth recupera misma sesión
sin otro login, cierre deja proceso cámara/otra sesión y sin commands/outbox.
Prueba Main con codec/worker retenido no retira objetos hasta drenado y deja
sensores responder. Foto offscreen125% inspeccionada, tabla/vídeo no solapan en
1040x740 lógicos. Fuente Segoe UI cargada SOLO script de render: entorno offscreen
no pintó fuentes al principio, sin cambio de app. Artifacts recovery-local-camera-
preview-20261108.png/log. Logs camera-local-ui-{windows-final2,linux-final3,
paint-deadline,linux-paint-final}-20261108.log.39 package guards PASS0.174s después
de añadir trigger test UI (ambos push/PR) y ejecución normal en AMD64/ARM64.

Fallo intermedio reparado: helper Python leyó UTF8 con locale cp1252 al editar
config/test packaging y alteró acentos, detectado por prueba de mensaje launcher.
Revertida SOLO esa recodificación; todas las lecturas de edición con UTF8 explícito.
Una preparación de tar se detuvo por blank EOF y el comando Docker posterior
falló por snapshot inexistente; no source productivo/DB tocado. Snapshot final3
comprobado creó fixture correcto y final4 incluye gate pintura. Cambios después
son hooks CI y guard package,39 guard PASS; congelar nuevo manifest/hash antes
commit sin repetir suites idénticas. Edge producción sin cambio:1095 suite previa
es evidencia histórica, módulo opcional nuevo sí corrió4 casos; no llamarlo
suite1096 completa. Sin suites locales en vuelo.

Productor1401b5a/42550524024 SUCCESS; consumidor56f1fb4 Linux package42553482390
SUCCESS AMD64/ARM64 con3 E2E nativos en cada; Ecosystem42553482493 todavía
IN_PROGRESS en consulta previa (no inventar conclusión). Guardados JSON exactos
camera-local-receiver-{package,ecosystem}-ci-final-20261108.json.
Siguiente después de publicar/verificar vista: configuración/composición opt-in
en Core/cámara existentes y prueba de arranque/cierre conjunto, sin activar
hardware/servicios reales. Usuario avisará sensores/wiring para martes2026-11-10.
No más comandos Nano hasta que lo tenga; #27/A17 OPEN, A19–A21 después Desktop.

## Publicación consumidor y siguiente unidad — 2026-11-08

56f1fb4f95794fd7da8e7a4820ae62b7a312edcf PUBLICADO, push exit0/ls-remote exacto.
CI propia Linux package42553482390 SUCCESS ambos AMD64/ARM64;
Ecosystem42553482493 IN_PROGRESS a ese SHA en última consulta.
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42553482493
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42553482390
No atribuir verde del productor al consumidor. Siguiente unidad local: seleccionar
IPC3 solo con par explícito de socket/UID cámara, vista automática sobre sesión
original y limpieza de worker fuera de Qt, sin cambiar config real/activar hardware.
Cuota última consulta:61% restante5h/55% semana. No pausa manual vigente.

## Consumidor local verificado, checkpoint de publicación — 2026-11-08

Productor1401b5a/CI42550524024 SUCCESS, SHA exacto. Consumidor siguiente terminado
localmente, todavía SIN UI/config/composición: cliente3 explícito comparte canal
humano, receptor Unix valida peer antes de ticket y boot/scope/deadline absolutos,
un worker/PyAV, RGB caduca incluso si decoder/socket no avanzan. Stop limpia y
retira owner sin cerrar login ni actuar sobre cultivo/captura/otros viewers.
Test Qt confirma limpieza de etiquetas normal/ampliada sin otro frame.

Verificación real:151 focales Windows PASS3.111s, luego51 de receptor/package
PASS0.497s tras arreglo import puro;152 focales Linux PASS2.855s;3 E2E nativos
Core/root→cámara UID10001→Desktop/PyAV PASS2.747s (H264 sintético1280x720,
expiración sin frames, peer erróneo no consume ticket, stop conserva login).
Edge1095 enumeradas/plataforma: Windows987 PASS/108 skips147.077s;
Linux1082 PASS/13 skips60.324s (3 opcionales nativos corren aparte). Fuente Edge
sin cambios después del snapshot final inicial; no repetir suite por doc/hash.
.deb AMD64 --test-package construido y extraído en contenedor sin red/dispositivos;
codec idéntico al canónico y import del receiver desde paquete sin Edge PASS.
NO instalado/publicado como artefacto de usuario, ARM64 real pendiente CI propia.
39 guards package PASS0.204s en python3.10-slim SIN dependencias como CI inicial.

Fallo inicial Linux registrado: snapshot omitía launcher sin extensión y wrapper
importaba camera.__init__/HTTP requiriendo PYTHONPATH Edge. Snapshot corregido;
wrapper usa SOLO archivo puro fijo canónico, no adapter HTTP. Test de import
inicial fue demasiado amplio (calendario existente sí usa Edge puro), ahora
excluye camera; corre aislado por run_path sin depender de services.__init__ ni
vendor en etapa CI anterior al build. No se cambió límite/permiso de producción.
Logs camera-local-receiver-{windows-final,linux-final3,import-windows-final,
package-minimal-final,edge-windows-final,edge-linux-final}-20261108.log en .artifacts.
Manifiesto final4:838 hashes/16.36MB. Linux nativo/package usó final3; solo último
test de import cambió después y se verificó independientemente en imagen mínima.
Comparar fuentes funcionales final4 antes del commit. Diseño
DESKTOP_LOCAL_CAMERA_RECEIVER.md. CI package ahora comprueba decoder/roles nativos
en AMD64/ARM64 con fixture sudo temporal sin bytecode root ni cámara física.

Siguiente: publicar consumidor/verificar propias CI y continuar vista/controlador
local con ticket fresco automático sobre MISMA sesión, limpieza Qt y cierre en
segundo plano; después configuración/composición opt-in en procesos existentes.
No credenciales/config real, deploy, Jetson, USB, Nano o DB productiva tocados.
#27/A17 OPEN. A19–A21 esperan Desktop; pruebas martes2026-11-10 esperan inventario.

## Consumidor Desktop local implementado, verificación inicial — 2026-11-08

LatestFrame/LocalH264Decoder reciben vencimiento de CADA RGB, independiente de
progreso nativo, sin cambiar WHEP sin deadline. Entrada validada y gate antes/
después de codec; take/state expiran copia mostrada sin nuevos frames; renovar
permiso sin RGB no extiende imagen vieja. Cliente humano3 EXPLÍCITO hereda lectura/
control2, mismo token/conexión, ticket scope propio, sin downgrade/login adicional;
busy conserva sesión. Default cliente2/config/UI sin activar.

LocalCameraReceiver: un worker, boot/endpoint/inode/peer verificados antes del
ticket, prefix/header/body acotados, deadline tras I/O y native, stop limpia RGB
y despierta socket, cleanup nativo en owner; sin captura/control/password.
Codec canónico instalado en paquete como calendario, sin Edge import en paquete.
93 focales Windows PASS1.620s antes de un caso adicional cleanup. Tres casos
NATIVOS Linux Core→cámara UID10001→Desktop/PyAV PASS2.952s: H264 sintético real
produce1280x720, caduca RGB sin más frames, peer incorrecto no consume ticket y
stop no cierra sesión humana. Imagen contenedor existente, sin red/dispositivos,
no Jetson ni DB real. Último snapshot de ensayo16.35MB, fuentes nuevas posteriores
solo hooks CI/guards package; faltan suites finales/hash/fix si sale fallo.

Actualización root fixture para reusar setup sin repetir casos. CI Linux package
incluye nuevas pruebas y tres Native/roles usando sudo SOLO fixture temporal,
-B/PYTHONDONTWRITEBYTECODE para no crear cachés root en checkout; prueba fuente
copiada a temp, no chmod del runner. CLI/runtime productivos no componen estos
adapters; UI/auto-reconexión y aceptación E2E visual/HIL siguen pendientes.

## Consumidor Desktop local en preparación — 2026-11-08

Productor1401b5a publicado/CI42550524024 SUCCESS. Próxima unidad reutiliza
LatestFrame y LocalH264Decoder: deadline de CADA RGB independiente del decode
nativo y de posteriores headers/renovaciones, expiración visible por take/state.
No sumar TTL al recibir, ni extender imagen vieja por renovar permiso sin frame.
Receiver worker único sin captura usa mismo codec canónico copiado en paquete
como el calendario, endpoint/UID/boot/scope verificados antes de ticket, prefijo
antes de leer payload y deadline después de I/O/native. Cliente humano IPC3
EXPLÍCITO compartirá sesión/control2 existente; clientes1/2 siguen intactos.
No otra contraseña, servicio/DB ni activación; UI/composición/E2E final aún faltan.
Se retomará preparación Jetson2026-11-10 cuando usuario envíe sensores/wiring.

## Productor MEDIA en implementación local — 2026-11-08

UnixLocalMediaServer reutiliza endpoint Unix en proceso cámara, no captura ni DB.
Watch solo ticket, UID real del kernel,4 viewers y un AU pendiente por cada uno;
offer/active_sessions son operaciones locales sin esperar auth/socket. Renovación
500ms fuera de captura, RPC compartido serializado y espera TOTAL250ms; drenar
cada viewer<=250ms, deadline original en header y antes/después de envío.
EOF/revocación/expiración/cierre limpian solo propio stream, sin controlar remoto.
Client auth pertenece al adapter y cierre drena sus streams. No composición en
CLI/runtime/config ni hardware. Focal Linux31 PASS4.407s, incluye DOS procesos/UIDs reales Core→cámara y
transporte exacto de H264 sintético GStreamer1.20; replay/logout selectivo y
outage/reinicio auth sin otro login. Dos casos con runtime/publicador simulados
prueban continuidad remota al salir viewer y API lenta. Lector real atascado2MiB
no bloquea otro viewer; cierre cancelado drena. Sin pruebas físicas. Windows
focal anterior23 enum13 PASS/10 skips0.389s, antes de las últimas ampliaciones.
Tar final3.58MB/283 hashes antes de suites completas; no fuente funcional cambia.
Diseño DESKTOP_LOCAL_CAMERA_MEDIA_PRODUCER.md. Suite final1092 enumeradas/plataforma: Windows987 PASS/105 skips127.990s;
Linux1082 PASS/10 skips58.712s.23 casos nuevos de esta unidad,8 framing previos.
Todos los escenarios socket/UID Linux sí corrieron; sin source cambios tras
snapshot final. Logs camera-local-media-producer-{windows,linux}-final-20261108.log.
Sin suites locales en vuelo. Commit1401b5a5dc5c18b149827f2c09094ade21bc0e62
PUBLICADO, push exit0 y ls-remote exacto. CI propia42550524024 SUCCESS a SHA1401b5a (consulta remota exacta); no
atribuir verde de bfe0261. URL
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42550524024 Cuota previa86% restante5h/59% semana.
No confundir pruebas fake de autoridad con E2E Core/cámara/UIDs real.

## Reanudación y framing listo para publicación — 2026-11-08

Usuario autorizó continuar donde quedó; al recibir inventario de sensores/wiring
se prioriza preparar Jetson para pruebas martes2026-11-10. No autorización nueva
de flash/actuación/despliegue inferida, Nano aún no disponible. Cuota real al
reanudar:99% restante5h/61% semanal; pausa anterior histórica levantada.

CI416b3f2/42533931576 SUCCESS y96ff28e/42534954614 SUCCESS, SHA exactos verificados.
Última CI incluye13 casos roles kernel/root PASS,1061 Edge y2402 Desktop
enumeradas, Web87+414 PASS y Mobile BUILD SUCCESSFUL; evidencia
camera-auth-client-ci-final-20261108.log. No rerun ni ocultamiento de fallos
previos89dc511/4558236. Gitbase96ff28e; Web infra/ C02 preexistente y Mobile sin tocar.

Framing puro local-media mantiene los2 hashes del manifiesto final y las39
pruebas focales previas por plataforma, sin source cambios. No repetir suites
por compactación. Revisado formato/límites/boot/scope/deadline local; no listener,
vídeo activo ni credenciales. Framing publicado como bfe026128a35e8da97ca2e976fce8a6843edd49d, push exit0
y ls-remote exacto; CI propia42548754433 SUCCESS a SHAbfe0261 (consulta remota exacta).
URL https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42548754433
Seguir MEDIA server/receiver,
renovación500ms/gates por cuadro y UI/limpieza independiente del decode.
#27 sigue OPEN y A19–A21 después de Desktop; sin hardware ni C02 real afectados.

## PAUSA por cuota — 2026-11-08 17:25 America/Mexico_City

Última lectura real:90% usado5h =>10% restante;38% usado semana =>62% restante.
No iniciar desarrollo, suites, commit/push nuevos hasta reanudación con cuota.
No pausa manual «para». Guardado seguro; no despliegue/hardware/migraciones.

Git Desktop HEAD y origin/feature/db-v2 exactos:
96ff28ed0f8f0743a586c17fb60d2e7237baab36 (push exit0/ls-remote comprobado).
CIs propias finales consultadas:
-810eb38/42530493233 SUCCESS (cadencia y cierre cámara).
-a122b13/42532505540 SUCCESS (modelo permiso original); logs locales guardados.
-89dc511/42533413000 FAILURE por bytecode root, NO relanzar mismo SHA.
-416b3f2/42533931576 IN_PROGRESS; paso roles Unix SUCCESS, integración pendiente.
-4558236/42534556367 FAILURE por import del cliente bajo UID reducido en home
 privado del runner; prueba/producción local pasó, fixture corregida en96ff28e.
-96ff28e/42534954614 IN_PROGRESS; preparando GStreamer, roles aún pending.
No atribuir a estos últimos el verde del modelo. Ver URLs/logs abajo.
Watcher local76884 de416b3f2 aún en vuelo (gh read-only, no suite local); log
camera-auth-unix-bytecode-ci-watch-20261108.log. Sin watcher de96ff28e; consultar
su run ID al reanudar. Suites locales y contenedores propios finalizados, sin
hardware/cámara/DB real abiertos por este bloque. No cancelé CIs remotas.

Cambios LOCALES conservados, sin commit/push:7 archivos de framing puro, sacados
del staging para evitar inclusión accidental. AGENTS/ARCHITECTURE/CURRENT_STATE/
ROADMAP, DESKTOP_LOCAL_CAMERA_MEDIA_DESIGN.md, camera/local_media_protocol.py y
test_camera_local_media_protocol.py.39 focales finales PASS Windows1.267s y
Linux0.481s (8 nuevas +31 auth/cliente); logs y manifiesto2 hashes
camera-local-media-protocol-final-20261108.json en .artifacts del workspace.
El framing no tiene listener/consumidor/composición todavía. No llamar a ello
preview offline ni suspensión de IMAGEN E2E1s. Fuentes limpias de whitespace.

Al retomar: leer estado/política/cuota/Git; consultar ambas CIs pendientes y
resolver solo fallos reales, sin rerun ciego. Revisar diff/hash del framing,
completar revisión/commit/push con contexto si sigue correcto. Después implementar
MEDIA server/receiver en procesos existentes, renovación500ms fuera de captura,
gate y vencimiento original por cuadro y borrado independiente del decode;
cliente Desktop3/composición/E2E/HIL aún faltan. Nano NO disponible, no pedir de
nuevo USB ni elegir puerto/perfil/flash. #27/A17 OPEN; A19–A21 después de Desktop.
Web solo infra/ C02 preexistente sin tocar; Mobile limpio. Autorización de push
ordinario persiste; sin force/merge/deploy/hardware ni credenciales reales.

## Framing local de cámara puro verificado — 2026-11-08

Sin listener/transporte/decoder/UI compuestos. local_media_protocol.py aplica
prefix4/header512/payload2MiB, JSON cerrado, scope/boot exactos y deadline ABSOLUTO
monotónico local con resto<=1s; revalidación tras payload. No arrival+TTL ni
credenciales en cuadros.39 focales PASS por plataforma (8 nuevas), sin suites
globales nuevas porque módulo puro todavía no importado por runtime. Pruebas
previas1061 completas del cliente no se atribuyen al framing. Modelo compartido
solo MISMO host/boot/namespace Linux; requiere validar esa topología al componer.
Diseño DESKTOP_LOCAL_CAMERA_MEDIA_DESIGN.md y logs
camera-local-media-protocol-{windows,linux}-20261108.log. No afirmar E2E1s.
Siguiente: comprobar CI de correcciones96ff28e y preparar media-server/receiver
con gate antes/después de cada cuadro, renew500ms y limpieza de imagen independiente
de decode nativo. Nano no disponible; sin HIL/credenciales/DB/Jetson reales.

## Corrección fixture cliente CI + framing local parcial — 2026-11-08

CI4558236/42534556367 FAILURE:13 tests de rol, solo cliente real falló al importar
hydrobox_edge tras bajar UID en home privado del runner. No fallo de autorización
ni de producto; no relanzar mismo SHA ni aflojar permisos. Fixture corregida para
copiar DOS archivos fuente REALES stdlib-only (cliente+codec) a su propio temp
traversable por grupo0; subprocess PYTHONPATH apunta solo allí. Nada de chmod del
checkout/home/host. Reproducción sin red: checkout fuentechmod700 (solo dentro
del contenedor),13 pruebas root PASS2.387s con cliente real/copias exactas.
Log camera-auth-client-private-checkout-20261108.log. Commit96ff28ed0f8f0743a586c17fb60d2e7237baab36
PUBLICADO, push exit0 y ls-remote exacto; CI propia42534954614 IN_PROGRESS, SHA96ff28e.
URL https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42534954614
Cuota previa12% restante5h/62% semana; no atribuir verde de otro SHA. Bytecode416b3f2/CI42533931576 aún en curso.

Framing local puro preparado; sin integración: camera/local_media_protocol.py puro y8 tests,
plan DESKTOP_LOCAL_CAMERA_MEDIA_DESIGN.md. Prefix4/header<=512/payload<=2MiB,
deadline absoluto monotónico del MISMO host/boot/namespace, scope y TTL<=1s;
revalidar tras lectura, nunca arrival+TTL. Focal final39 por plataforma PASS: Windows1.267s/Linux0.481s,8 nuevos y31
regresiones contratos/cliente. Linux sin red/devices. Fuente final revisada;
commit/push/CI propios pendientes. NO media server/receiver,
UI, renovación500ms o cota IMAGEN E2E. Cliente4558236 publicado, CI roja indicada.
Última cuota13% restante5h/62% semana; consultar por minuto y guardar al<=10%.

## Cliente de permisos de cámara: verificación final local — 2026-11-08

Sin activación/composición. UnixLocalCameraAuthClient usa socket auth y verifica
filesystem+SO_PEERCRED antes de enviar ticket, deadline conservador desde inicio
de RPC250ms y TTL<=1s; una conexión/canal y hasta4 leases, sin password ni replay
automático. Validación debe negar tras expiración/desconexión/reloj regresivo;
renovar no rejuvenece respuestas tardías.19 casos unitarios PASS0.902s,
cliente REAL con UID distinto y servidor incorrecto probado en Linux. Suite
final1061 enumeradas/plataforma: Windows974 PASS/87 skips143.181s;
Linux1051 PASS/10 skips61.621s.12 Unix de UIDs distintos ejecutadas en Linux.
Logs camera-auth-client-{windows-final,linux-final}-20261108.log. Sin suites en
vuelo. Commit4558236fbe39efb9d26e5858ed49e533db613abe PUBLICADO, push exit0
y ls-remote exacto. CI propia42534556367 FAILURE por fixture import tras bajar UID; ver corrección arriba.
URL https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42534556367
Cuota previa16% restante5h/63% semana.
Tar3.50MB/manifiesto3 hashes. Sin otra tarea persistente/dep ni retry/password.
Diseño DESKTOP_LOCAL_CAMERA_AUTH_CLIENT.md; no bloquear lectura de CameraRuntime. Modeloa122b13/CI42532505540 SUCCESS (watcher52511 cerrado exit0, logs
camera-authority-ci-final-20261108); adapter89dc511/CI42533413000 FAILURE por
bytecode root, corrección416b3f2/CI42533931576 IN_PROGRESS. Media/UI/E2E1s aún pendientes.

## Corrección del harness CI de roles Unix — 2026-11-08

CI42533413000 de89dc511 FAILURE: los12 casos del paso root pasaron, pero root
creó __pycache__ en checkout y compileall del runner no root falló por permisos.
No atribuir verde a ese commit. Corrección mínima workflow: -B y
PYTHONDONTWRITEBYTECODE=1 heredado por subprocesses del paso root. Reproducción
con fixture fuente89dc511 en contenedor sin red: checkout asignado a UID1000,
12 pruebas root PASS1.542s; ningún archivo nuevo de root en checkout y compileall
posterior como UID1000 PASS. Log camera-auth-unix-bytecode-check-20261108.log.
No relajar pruebas, chown de host ni otro intento del mismo SHA defectuoso.
Commit416b3f2c6951308393d1f2a51dc3a68ecec1b69a PUBLICADO, push exit0 y
ls-remote exacto. CI propia42533931576 IN_PROGRESS, SHA416b3f2. URL
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42533931576
Cuota previa22%5h/64% semana. Cliente local_auth_client.py y tests
nuevos eran PARCIALES/no incluidos en416b3f2; unidad posterior verificada abajo.
CI corregida: paso de UIDs distintos SUCCESS, integración restante en curso.
Sin composición/activación ni cambio de source de adapter89dc511 por esta corrección.

## Contrato y adapters de autorización de cámara: verificación local — 2026-11-08

Basea122b13 publicada, CI propia42532505540 SUCCESS. Cambios locales nuevos:
codec camera-auth1 cerrado4KiB y extensión IPC3 explícita para camera_ticket;
UnixLocalReadServer solo acepta3 si recibió autoridad; IPC1/2 conservan shape/
scopes y versión fija por conexión. Auth server reutiliza UnixLocalEndpoint,
permite únicamente UID de servicio distinto de viewers y ocupa una conexión
separada de las cuatro humanas; sin login/actuadores/media/admin por ese socket.
Adapters internos, NO compuestos por runtime/CLI/config ni aplicados a Jetson.
Linux focal57 PASS3.553s con11 casos de UIDs reales distintos en contenedor
root descartable; Windows57 enum46 PASS/11 skips2.235s. Primer intento de prueba
lenta falló porque el emisor fixture retenía byte hasta newline; corregido solo
fixture para enviar parciales, timeout de producto250ms intacto y caso pasó.
Añadido paso CI sudo exclusivo para fixtures Unix, sin usuarios persistentes ni
hardware, pues suite normal de runner no root omitiría separación de UIDs.
Suite final1041 enumeradas por plataforma: Windows955 PASS/86 skips143.279s,
Linux1031 PASS/10 skips56.607s;11 nuevas Unix de UIDs distintos efectivamente
PASS en Linux. Fuente final congelada tar3.48MB/manifiesto7 hashes iguales. Logs
camera-auth-unix-{windows-final,linux-final}-20261108.log. Sin suites en vuelo;
Commit89dc5111e379cd25b55258dcc54a30d25decf5b9 PUBLICADO, push exit0 y
ls-remote exacto; CI propia42533413000 FAILURE a SHA89dc511; causa y corrección arriba.
URL https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42533413000 Cuota previa26%5h/64% semanal.
Diseño DESKTOP_LOCAL_CAMERA_AUTH_IPC.md.
Todavía sin cliente auth/media/UI ni composición runtime/CLI/config.

## Autorización local de cámara publicada; contrato en preparación — 2026-11-08

DEC-102 aceptada por usuario: consulta500ms, suspensión local en máximo1s;
sin detener cultivo/captura ni espectadores Web/Mobile. Modelo interno sin
listeners/activación: referencia opaca al owner/sesión/canal ORIGINAL y su
restante absoluto8h; tickets de un uso5s y leases<=1s, cuatro slots hash en
memoria. UID viewer/sitio/dispositivo/canal de servicio ligados explícitamente.
Sin otra contraseña, DB, permisos físicos ni cambio de IPC1/2/Core12/SQLite16.
24 casos nuevos +20 recuperación existentes PASS3.640s. Suite completa1017
por plataforma: Windows942 PASS/75 skips137.697s; Linux1007 PASS/10 skips54.639s.
Clientes/UI Desktop46 enumeradas45 PASS/1 skip3.280s. Sin fallos, bases temporales,
Linux sin red/devices con lock y hashes. Tar camera-authority-final-20261108.tar
3.44MB y manifiesto de3 archivos funcionales; source coincide con suite final.
Logs camera-authority-{focused,windows-final,linux-final,desktop-compat}-20261108.log.
Sin suites en vuelo. Commita122b1319294ee164095d305ca71ee19e08ba5e4 PUBLICADO,
push exit0 y ls-remote exacto. CI propia42532505540 SUCCESS a SHA exactoa122b13; no atribuir
verde anterior810eb38. URL https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42532505540 Cuota previa:34% restante5h/65% semanal.
Diseño DESKTOP_LOCAL_CAMERA_AUTH_DESIGN.md.
Siguiente en implementación local: codec auth JSON cerrado4KiB, separado de media,
y extensión IPC3 opt-in solo camera_ticket; IPC1/2 exactos intactos. Después
adapters Unix/roles, media y composición aún pendientes. Nano no disponible.
CI cadencia42530493233 SUCCESS a SHA810eb38; watcher48370 cerrado exit0.
993 Edge/2402 Desktop enumeradas, Web87+414 y Mobile BUILD SUCCESSFUL, artefacto
subido. Log camera-cadence-ci-final-20261108.log, JSON con SHA exacto guardado.

## Cadencia y cierre de cámara: unidad local — 2026-11-08

Commit810eb38bc7971f696b3f49e81c1fddbea2d6750d PUBLICADO, push exit0 y
ls-remote exacto. CI propia42530493233 SUCCESS, SHA exacto810eb38.
URL https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42530493233
Log workspace camera-cadence-ci-watch-20261108.log; no atribuir CI de9f5d530. Base9f5d530/CI42528863295 SUCCESS amd64/arm64.
Nueva unidad:
CameraRuntime.run consume read sin sleep por cuadro y limita inicio HTTP con
monotónico/poll_seconds, una consulta en vuelo. Step manual conserva polling
explícito. Idle/retry interrumpibles, local demand idle<=100ms, sin otra captura
ni worker/endpoint. Stop/close y demanda revalidados tras open/read, sin entrega
tardía; recurso poseído retenido si close/partial open fallan hasta cleanup real.
993 enumeradas/plataforma: Windows918 PASS/75 skips129.319s y Linux983 PASS/10
skips52.186s.17 nuevas incluidas.11 GStreamer1.20 reales/sintéticos PASS1.930s,
runtime15 lecturas/14 ofertas y consulta fake limitada. Fuente idéntica a fixture
final, sin source cambios tras suites. Publicado y CI propia SUCCESS.
No nuevo Clock/contrato/config/esquema/deps/CLI de activación ni hardware.

Diseño DESKTOP_CAMERA_RUNTIME_CADENCE.md. Nano sigue no disponible, HIL y auth/
transporte local/WHIP/UI todavía pendientes; #27 OPEN, A19–A21 después de Desktop.
Web C02/Mobile intactos. Commit810eb38 publicado; no confundir con siguiente modelo local.

## Decoder local de cámara: software independiente de Nano — 2026-11-08

Base557a557 publicada/CI42521841419 SUCCESS. Nano sigue no disponible; sin
nuevo inventario/permiso físico. Commit9f5d5301970d1e1e0278ccc81766c813a304b1a6 PUBLICADO, push exit0
y ls-remote exacto. CI propia Linux Desktop package42528863295 SUCCESS,
SHA exacto9f5d530, ambos trabajos amd64/arm64. No atribuir CI anterior.
URL https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42528863295
Watcher20538 cerrado exit0; logs camera-local-decoder-ci-{watch,final}-20261108.log.
Ambos paquetes y sus20 casos nativos nuevos pasan, artefactos subidos. Baseline
decoder sin source cambios después de su publicación; no repetir CI de9f5d530. Unidad services/camera_local_decoder
reutiliza PyAV16.1.0 y RGBFrame/LatestFrame existentes; no captura/Qt/red/IPC/auth
ni UI activados, sin dependencias nuevas. Annex-B2MiB/NAL64/720p/max_pixels,
un hilo codec, espera SPS/PPS+IDR tras pérdida/error; detecta gaps de captura
antes de numeración por timestamps>50ms (candidato30fps), no solo secuencias.
Stop no bloqueante cierra mailbox, nativo drena en worker sin frame tardío.
Frescura2s también monotónica incluyendo creación del codec.

95/95 finales Windows2.069s/Linux2.387s, sin skips.20 nuevas incluidas; encoder/
decoder PyAV16.1.0/libavcodec62.11.100 y bitstream GStreamer1.20.3 reales,
solo videotestsrc-black/JPEG/H264. Fixture19KB pinnea hash PIPELINE; generador
solo sintético con output exclusivo, sin dispositivo. Prueba import ajustada:
services/__init__ YA importa QtCore; el nuevo módulo no añade Qt ni carga av
por import. No refactor lateral del paquete. No se corrigió producto para
ocultar error de fixture.

CI Linux package existente ampliada para ejecutar nuevo módulo en ambas
arquitecturas y dispararse por fixture/generador.6 archivos funcionales SHA256
idénticos a fixture final verificada; sin source cambios tras suites. Sin tests
en vuelo, pendiente revisión final/commit/push/CI propia. CameraRuntime poll1s/2s NO produce preview30fps; consumo continuo y
auth/transporte/WHIP/composición siguen pendientes, no declarar cámara offline
funcional ni elegir perfil físico por este helper. A19–A21 después de Desktop.
Ver DESKTOP_LOCAL_CAMERA_DECODER.md. Web infra/C02 y Mobile intactos.

## Retención publicada y CI propia aprobada — 2026-11-08

Commit557a55794cdffe289bee56888e6fdb94cb14275c PUBLICADO; push exit0
y ls-remote exacto, verificado de nuevo tras CI. CI propia42521841419 SUCCESS,
completed, SHA exacto557a557. URL:
https://github.com/Valenciaadev/HydroponicSystem/actions/runs/42521841419
Watcher78319 cerrado exit0. Logs workspace retention-runtime-ci-{watch,final}-20261108.log.
CI: Edge976 enumeradas PASS/12 skips42.448s; Desktop2382 enumeradas PASS/9 skips
273.419s; firmware C++/contratos, Web87+414 pruebas y Mobile BUILD SUCCESSFUL
(8m58s), artefactos subidos. No cambios de versiones/checks para eludir los504.
La CI conjunta de este SHA acredita también el código Native base; el run antiguo
4c1f76b queda históricamente FAILURE, no se relanzó por tercera vez.
Unidad: gate horario systemd de
solo lectura + limpieza en SyncWorker existente, bajo writer físico desocupado,
máximo4 lotes/10s y lease1s; UTC/monotónico contrastados, pins/latest/pendientes
intactos. Sin otra tarea/servicio/esquema, no GC metadata ni activación hardware.
976 enumeradas/plataforma: Windows901 PASS/75 skips131.673s; Linux966 PASS/10
skips57.291s.26 nuevas incluidas;37 packaging PASS0.037s. Fuente/locks/tests
idénticos a fixture Linux congelada. Benchmark página4 máx15.800ms/media6.717ms
Windows, solo sintético. No source cambios después de suites. Sin tests en vuelo.

Operador: NTP=yes, NTPSynchronized=yes, TimeUSec=Sun2026-11-08 14:29:42CST.
Nano variante/sketch desconocidos; by-id ausente y NO tiene la placa ahora.
Identificación/HIL esperan a tenerla. No más preguntas USB sobre placa ausente.
Reloj observado no reemplaza comprobación fresca antes de cada retiro.

CI base42464894416 sigue FAILURE attempt2 por descargas504, no tercer rerun.
Nueva publicación557a557 ya verificada; no repetir push ni suites sin otro cambio.
Web infra/C02 preexistente y Mobile intactos. Sin DB real/Jetson/VM/hardware.
Diseño y evidencia en DESKTOP_RETENTION_RUNTIME.md. #27/A17 OPEN; A19–A21 después.

Siguiente frontera física requiere Nano disponible, chip/variante, firmware y wiring
aceptados antes de perfil/board adapter/apertura/flash. Operador no dispone de la
placa ahora: no pedir USB repetidamente ni inventar la variante. Auditoría de
memoria solo de fuente (STL/dedupe64/frame512), NO medida AVR ni recomendación de
compra. Plan HIL anota esa revisión local; cámara/auth/transporte/decoder/WHIP,
dosing/calibración y aceptación conjunta siguen pendientes. No declarar piloto.

Solo docs locales post-push: CURRENT_STATE y nota de memoria en plan HIL, para
acompañar siguiente unidad funcional, sin push documental circular. Sin procesos
propios/test/CI pendientes, sin despliegue/hardware/DB real. DEC-099 normal vigente;
no parada por cuota. Integración física espera información/equipo del operador.

## Checkpoint seguro: Native publicado, CI504 e inventario pendiente — 2026-11-08

HEAD y remoto Desktop4c1f76b3905f5ee38ab4ee7608033ba1e155585e, source publicado.
Reconsulta de continuidad confirmó SHA remoto exacto y CI completed/failure,
attempt2; no se solicitó un tercer intento ni se modificaron verificaciones.
CI propia42464894416 terminada FAILURE en2 intentos, NO declarar SUCCESS:
- attempt1: Edge950 PASS/12 skips41.465s, Desktop2382 PASS283.436s y etapas previas
  completadas; Mobile falló descargando Kotlin compiler embeddable2.0.21.jar,
  destino GitHub devolvió504 Gateway Time-out.
- attempt2: ÚNICO rerun --failed solicitado sobre mismo SHA, falló en setup-python
  descargando3.10.22: tres504 del action antes de ejecutar proyecto. No culpa de
  warningNode20 ni evidencia de fallo de Native. No versiones/checks cambiados.
Watchers cerrados:16099 exit1 (attempt1), retry watch retornó exit1 inmediato.
Logs workspace native-serial-ci-{failed,retry-failed,retry-watch}-20261108.log.
No tests/procesos propios en vuelo. Revaluar disponibilidad externa antes de otro
rerun; no relanzar ciegamente ni sustituir fuentes/hashes para ocultar el fallo.

Local950 enumeradas: Windows875 PASS/75 skips132.615s y Linux940 PASS/10 skips
51.872s;22 PTY focales PASS0.344s y37 packaging PASS0.048s. Fuente/locks/tests SHA256
idénticos a fixture verificada; sin modificaciones tras suites/publicación.
Native Linux preparado no compuesto: CLI aún fake/disabled, sin hardware/perfil
DTR/RTS real elegido. pySerial3.5 coincide Desktop, otros deps/Core/SQLite intactos.
Retención/pins0275e15/CI42462452512 y previo874d100/42460710793 SUCCESS por SHA.
GC de volumen preparado/no compuesto hasta UTC fiable y writer/ciclo integrados.

Requiere aportes solicitados al operador (dos preguntas asíncronas pendientes):
1) Jetson: timedatectl show -p NTPSynchronized -p NTP -p TimeUSec, para concretar
   fuente UTC de GC; aware por sí solo no es prueba de fiabilidad.
2) Modelo/revisión Arduino, sketch/firmware actualmente cargado y salida de
   ls -l /dev/serial/by-id/, para elegir perfil/board adapter sin inferir hardware.
ARDUINO_IO_AUDIT/PROJECT_CONTEXT confirman esos datos NO aceptados todavía.
Firmware está BOARD ADAPTER GATED: core C++17host, sin placa/pins/drivers/entrypoint.
No abrir serial/flash ni reactivar legacy por un «continúa» genérico. Preparar
perfil/comando concreto después del inventario y revisar gate físico separado.
Plan LOCAL DESKTOP_NATIVE_HIL_PREPARATION.md; fuente/diseño Native en documento
versionado. HIL/cámara/dosing/retención restante/aceptación global siguen pendientes;
A19–A21 después de Desktop. A17/#27 OPEN, sin afirmar candidata piloto terminada.

Solo docs locales pendientes: CURRENT_STATE +HARDWARE_READINESS y nuevo plan HIL;
acompañarán siguiente unidad funcional, sin push documental para anotar un push.
Web conserva infra/C02 sin seguimiento preexistente; Mobile limpio. Sin DB real,
VM/Proxmox/Jetson/hardware/secretos ni despliegue tocados. DEC-099 normal vigente;
parada por información física/UTC necesaria y descarga CI externa, NO por cuota.

## Siguiente unidad independiente: transporte serial preparado — 2026-11-08

HEAD/remoto0275e15, CI42462452512 IN_PROGRESS verificada por SHA. Fuente GC/pins
928 enumeradas/plataforma PASS publicada; sin tests en vuelo. Reloj Jetson
pendiente de timedatectl; NO comenzar composición GC dependiente de esa respuesta.

Auditoría metadata: conservar comandos/autoridad/omisiones originales requeridos
por dedupe/recovery; no crear health GC (mapper/fixtures, sin productor periódico
compuesto). Siguiente A17 independiente: adaptador Linux bajo SerialTransport
existente, pruebas PTY efímeros. DISEÑO LOCAL DESKTOP_NATIVE_SERIAL_TRANSPORT.md;
aún SIN código ni apertura hardware. CLI sigue rechazando pyserial en composición.

PySerial3.5 ya Desktop/venv; wheel pública aislada90kB/hash verificado en
.artifacts/serial-deps. Preparar mismo lock Edge; no instalar en Jetson/host.
Native writes: un os.write O_NONBLOCK sin cola/await tras guarda, parcial/EAGAIN
ambiguo sin reenvío. No usar loop Serial.write3.5 que puede repetir EAGAIN. DTR/RTS
explícitos al construir; no seleccionar perfil físico ni activar default. Diseño
contiene fuente oficial, lifecycle/cancelación y tests antes de implementar.
Cuota66%5h/80% semanal; DEC-099 normal. Web C02 y Mobile intactos. #27 OPEN.

## Pins y retiro de telemetría publicados — 2026-11-08

Desktop0292d32 +0275e1575b311c8c7ecd1a85a1d0bc69418780f3 PUBLICADOS juntos a
origin/feature/db-v2, push exit0 y ls-remote HEAD exacto. Primera consulta sin
runID de0275e15 todavía: READ gh run list por SHA, no repush ni atribuir CI874d100.
CI874d100/42460710793 y d86ef8a/42460074558 SUCCESS por sus SHA verificados.
928 Edge enumeradas/plataforma Windows872/56 skips y Linux918/10 skips PASS;
fuente sin cambios tras suite, sin tests en vuelo. Contexto post-push LOCAL para
próxima unidad funcional (sin push documental).

Limpieza preparada/no compuesta al runtime: telemetría confirmada>30d sin pins,
conjunto outbox/journal/sample atómico, batchmarker/latest/prueba activa intactos.
UTC fiable es precondición externa, no basta aware; pregunta timedatectl Jetson
pendiente. No admitir trabajo dependiente de esa respuesta hasta que llegue;
continuar auditorías/pruebas internas independientes y CI. Retención de otra
metadata, HIL/cámara/dosing/aceptación offline global siguen pendientes. Web infra
C02 sin seguimiento intacto, Mobile limpio. No deployment ni DB persistente/
Jetson/hardware/secretos. Cuota72%5h/81% semanal; DEC-099 normal. #27/A17 OPEN.

## Limpieza transaccional de telemetría verificada, sin composición — 2026-11-08

Base local0292d32 (pins/SQLite16,916 enumeradas PASS); remoto874d100 y CI propia
42460710793 SUCCESS. Índice15d86ef8a/42460074558 SUCCESS. Nueva unidad LOCAL
retire_telemetry_retention_page recalcula política/pins dentro de transacción,
borra conjunto original sample/outbox/journal TELEMETRY, mantiene batch cerrado,
latest/evidencia/FK. No acepta plan externo. Atomicidad de página, rollback ante
fallo/cancelación, replay late tras restart sin new outbox/frescura y IDs monotónicos.

928 enumeradas/plataforma: Windows872 PASS/56 skips124.870s; Linux918 PASS/10 skips
54.139s.12 nuevas/41 focales PASS3.056s. Sin tests en vuelo. Benchmark temporal
240 lotes+10000 marcadores,1434 muestras y1673 outbox/journal retiradas, últimas
lecturas/10240 marcadores/integridad intactos, freelist0→600 reutilizables.
Windows max41.013ms/media18.527ms por página16, Linux22.319ms/17.024ms. No garantiza
latencia Jetson; ningún VACUUM/servicio/DB nueva. Detalle y riesgos en diseño.

Revisar/staging/commit y push ordinario autorizado junto a0292d32, guardar SHA/run
real y comprobar CI de HEAD. Después composición en ciclo/writer existente con
UTC fiable y lote menor; pregunta timedatectl Jetson pendiente (NTPSynchronized,
NTP,TimeUSec), no asumir respuesta. Metadata/comandos y aceptación global siguen
pendientes; esta unidad solo prepara limpieza de volumen de telemetría no activa.
Web C02 infra intacto, Mobile limpio; sin DB persistente/hardware/Jetson/VM/secretos.
#27/A17 OPEN; A19–A21 después de Desktop; DEC-099 normal.

## Pins/SQLite16 verificados para commit local — 2026-11-08

Diez nuevas/29 focales PASS1.892s;916 enumeradas/plataforma Windows860 PASS/56
skips128.562s y Linux906 PASS/10 skips52.028s. Sin tests en vuelo. Migration16
solo índice de referencia original (legacy fallback); lector15 rechazado,
rollback/JSON corrupto preservan versiones/filas y falla cerrado. Plan read-only
mantiene latest/runtime/intent/todo comando de regla sobreviviente, hash/fechas
individuales. No GC ni SQL Core/contratos/worker nuevos. Fuente sin cambio tras suites.

Índice15d86ef8a/CI42460074558 SUCCESS verificado por SHA. Inventario874d100/
CI42460710793 IN_PROGRESS por última consulta. Se creará commit LOCAL de este
bloque y continuará con limpieza de volumen transaccional en siguiente commit;
publicar ambos probados juntos, con checkpoint y comprobar CI de HEAD resultante.
No publicar unidad incompleta ni atribuir CI proveedor al código nuevo.

Siguiente: revalidar plan dentro de owner transaction; borrar solo conjunto
telemetry samples/journal whitelist/outbox confirmados, mantener batch cerrado,
latest y prueba activa, FK/rollback/replay sin COMMAND. Composición GC fiable aún
pendiente; no DB persistente/hardware/Jetson. Web C02 y Mobile intactos. #27 OPEN.

## Pins/SQLite16 locales en regresión — 2026-11-08

Base874d100 publicado/CI42460710793 IN_PROGRESS; índice15d86ef8a/42460074558
IN_PROGRESS por última consulta. No atribuir verde anterior. LOCAL migration16
solo expresión de actor original Smart Rule (fallback legacy), plan read-only
protege seis últimas/runtime/intent/todo comando de regla sobreviviente. Hash y
fecha individual verificados. Ningún GC, columna/API/worker/contrato/Core nuevo.

29 focales PASS1.892s,10 nuevas.916 enumeradas previstas por plataforma en vuelo:
Windows33935 y Linux34920; logs retention-pins-{windows,linux}-final-20261108.log.
Leer resultados antes de repetir. Doc DESKTOP_TELEMETRY_RETENTION_DESIGN.md describe
índice/medición/compat/rollback, protección conservadora y siguiente limpieza
atómica de payload/journal telemetry/outbox conservando batch cerrado y pins.

NO índice de pendientes implementado: benchmark auxiliar solo fixture, no ampliar
por inercia. Reloj aware no acredita NTP; no componer GC automático sin fuente
fiable. Cuota80%5h/83% semanal. Web C02 infra intacto/Mobile limpio; sin DB real,
Jetson/hardware/deploy. A17/#27 OPEN; DEC-099 normal. Contexto pre-push de unidad
actual y resultado de publicaciones anteriores se incluye en próximo funcional.

## Inventario publicado; pins y GC aún pendientes — 2026-11-08

Desktop874d1002cc1b6bd21450efa681e7125e8faff229 PUBLICADO origin/feature/db-v2;
push exit0 y ls-remote exacto. Primera consulta sin runID nuevo; consultar por SHA
antes de retry/atribuir verde. Índice d86ef8a/42460074558 sigue IN_PROGRESS.
906 pruebas enumeradas/plataforma, Windows850/56 skips y Linux896/10 skips PASS.
Código sin cambios posteriores a suites; sin tests en vuelo. Contexto post-push
local para siguiente unidad, no push documental. Web infra/C02 y Mobile intactos.

Siguiente: preservar últimas lecturas y evidencia activa, verificar hash/tiempos
individuales y conjuntos de limpieza transaccionales. Inventario READ-ONLY no
permite borrar. Reloj aware por sí solo no acredita sincronización; componer GC
automático requiere fuente fiable. No GC/DB real/Jetson/hardware/secretos tocados.
A17/#27 OPEN y A19–A21 después de Desktop. DEC-099 normal vigente.

## Inventario de confirmación verificado — 2026-11-08

LOCAL sin commit: evaluación READ-ONLY bounded PK32/max100, lookup UK de hasta7
recibos/lote y copia original, scope/tiempo30d; vencido requiere revisión pins,
NO autorización de purga. Ningún nuevo esquema/API/worker, SQL Core o GC activo.
906 enumeradas/plataforma: Windows850 PASS/56 skips122.732s y Linux896 PASS/10
skips50.289s.15 nuevas/31 focales PASS3.113s. Fixtures setup/callback corregidas,
protecciones intactas. Logs retention-inventory-*-final-20261108.log. Tests cerrados.

Base d86ef8a publicado y CI42460074558 aún IN_PROGRESS por última consulta.
Revisar diff/staging/commit/push ordinario autorizado y CI propia. Después pins y
conjuntos atómicos de borrado con revalidación, manteniendo prueba activa, último
valor y marcadores. Reloj aware NO acredita NTP: no componer GC automático hasta
resolver su fuente fiable. Diseño exacto DESKTOP_TELEMETRY_RETENTION_DESIGN.md.
Web infra/C02 intacto, Mobile limpio. #27/A17 OPEN. DEC-099 normal.

## Inventario de retención local, READ-ONLY en verificación — 2026-11-08

Desktopd86ef8a publicado; CI propia42460074558 IN_PROGRESS por SHA. No atribuir
SUCCESS7173670 a índice15. LOCAL siguiente: PK pages32/max100 y UK lookup original,
audit_telemetry_retention aware/scope/30d/recibos completos y copias coherentes.
Resultado vencido REQUIERE revisión pins, nunca autorización de purge. Sin GC,
nuevo esquema/worker/contrato/Core.15 nuevas/31 focales PASS3.113s.

Regresión Windows sesión97295 y Linux40421 en vuelo; logs workspace
.artifacts/retention-inventory-{windows,linux}-final-20261108.log. Leer resultados
antes de repetir. Diseño DESKTOP_TELEMETRY_RETENTION_DESIGN.md lista criterios,
fallos fixture corregidos, límites y protección aún requerida antes de borrar.
Ningún SQL real/Jetson/hardware. Solo documentos/source/tests de unidad actual;
Web C02 infra intacto, Mobile limpio. #27 OPEN; DEC-099 normal.

## Índice15 publicado; siguiente evaluación de retención — 2026-11-08

Desktopd86ef8a20e3eeb6f200905c55d48a0a833d9d9fb PUBLICADO origin/feature/db-v2,
push exit0 y ls-remote exacto. Primera consulta aún sin runID propio; consultar
gh run list por SHA, no repush/atribuir CI7173670.891 enumeradas Windows835/56
skips y Linux881/10 skips PASS, fuente actual sin cambios después de suite.

Post-push contexto local para próxima unidad funcional, sin push documental.
Siguiente evaluación read-only acotada de lotes/recibos30d; conservar marcadores,
últimas lecturas y evidencia activa. No GC implementado ni migración real/Jetson.
Web C02 infra intacto, Mobile limpio. A17/#27 OPEN; DEC-099 normal.

## Índice SQLite15 verificado; listo para publicación — 2026-11-08

Base7173670/CI42348941792 SUCCESS por SHA. Migration15 solo índice para lectura
más reciente, sin GC ni cambio de SELECT/filas/JSON/hash/contratos/Core12. Cuatro
nuevas: fresh/upgrade14/reinicio/plan real, rollback y lector14 rechazado. Versión
ACTUAL parametrizada en suites; versiones históricas de rollback intactas.

891 enumeradas/plataforma: Windows835 PASS/56 skips136.578s; Linux881 PASS/10 skips
55.435s;26 SQLite focales PASS1.278s y6 CLI PASS0.323s. Primeras pasadas fallaron
solo por aserción CLI14, corregida y suites repetidas completas. No tests en vuelo.
Logs .artifacts/latest-index-*-final-20261108.log; diff check PASS. Revisión fuente:
8 líneas de store, pruebas/versiones actuales y documentos pertinentes; sin locks,
contratos/SQL Core/cámara/serial modificados. Diseño/riesgo construcción de índice
DESKTOP_TELEMETRY_LATEST_INDEX.md; auditoría previa se incorpora a esta unidad.

Commit/push ordinario autorizado de esta unidad a origin/feature/db-v2 y verificar
CI por SHA propio. Después evaluación read-only/acotada de lotes confirmados30d,
conservando pendientes/últimas lecturas/pruebas activas/marcadores. Retención aún
NO implementada, sin deployment ni DB persistente/Jetson/hardware. Web infra/C02
sin seguimiento intacto, Mobile limpio. A17/#27 OPEN; A19–A21 después de Desktop.

## Recuperación e índice SQLite15 en verificación — 2026-11-08

Cuota real al reanudar100%5h/86% semanal. CI7173670/42348941792 SUCCESS por SHA.
Git base y remoto7173670; sin staging/operaciones inciertas. Auditoría local de
retención anterior conservada; Web infra/C02 sin seguimiento intacto, Mobile limpio.

LOCAL: migration15 solo índice compuesto idx_telemetry_sensor_latest, SELECT
original intacto. Cuatro pruebas nuevas fresh/upgrade14/rollback/lector14, mismos
payload/hash/filas y EXPLAIN real SEARCH sin sort.26 focales PASS1.278s. Regresión
completa Windows sesión95828 y Linux44139 en vuelo (consultar antes de repetir).
Logs .artifacts/latest-index-{windows,linux}-20261108.log. No GC ni DB real,
contrato/Core/hardware afectados. Detalles DESKTOP_TELEMETRY_LATEST_INDEX.md.

Siguiente: resultados, review explícito, checkpoint/commit/push autorizado y CI
propia; después selección read-only/dry-run retención30d sin perder pendientes/
pruebas activas. #27 OPEN; A19–A21 después de Desktop. DEC-099 normal.

## Parada segura por cuota real — 2026-11-07

DEC-099 normal restablecida: herramienta get_usage_limits confirmó 9% restante
5h y 86% semanal (used91/14); umbral <=10% alcanzado. No iniciar más desarrollo
hasta nueva ventana/instrucción con cuota disponible. Excepción C02 terminada.

Git Desktop HEAD7173670bcece1f022ee8cc7cd721011ffafdb5b4; CI42348941792
verificada por SHA sigue IN_PROGRESS, conclusion vacía. Próxima recuperación:
consultar ese run antes de retry o atribuir SUCCESS. No hay pruebas en vuelo.
Última regresión funcional:887 enumeradas/plataforma; Windows831 PASS/56 skips,
Linux877 PASS/10 skips. No código cambiado tras esa verificación/publicación.

Confirmado que DESKTOP_RETENTION_AUDIT.md y checkpoint anterior sí se guardaron;
solo esos dos archivos Desktop están locales sin commit. No crear push documental
por esta parada. Próxima unidad: índice medido para latest_telemetry (SQLite15
solo propuesto, NO implementado), después plan/dry-run acotado de retención30d,
conservar pendientes y pruebas activas. Detalles/riesgos/fixtures en auditoría.
Web conserva infra/ C02 sin seguimiento, Mobile limpio; no tocados. No GC,
migración persistente, credenciales, hardware, Jetson ni VM ejecutados. #27 OPEN.

## Retención auditada; siguiente índice/plan seguro — 2026-11-07

Documento LOCAL nuevo DESKTOP_RETENTION_AUDIT.md, sin fuente GC/migration nueva.
Dos fixtures temporales verificadas: borrar lote cerrado completo reacepta sample;
conservar marcador lo clasifica late. FK protege publicación de autoridad viva;
sent legacy no tiene confirmación y journal huérfano vuelve a recuperación.
Benchmark query real latest_telemetry en30000 muestras/24 reads: SCAN+sort344.382ms
vs índice candidato SEARCH0.492ms, mismas filas/valores/integridad. Índice SOLO
en fixture; SQLite14 real intacto. Artefactos .artifacts/retention-*20261107.*.

Siguiente recomendado: índice mínimo latest_telemetry (posible SQLite15 solo
índice, con fresh/upgrade/rollback/lector antiguo), después dry-run de lotes
confirmados y GC atómico conservando pins/tombstones existentes. No agregar
nueva arquitectura/tabla/servicio ni borrar por fecha aislada. Auditoría explica
terminal_at Core original y UK de seis muestras, evitando scans JSON globales.

Última CI Desktop7173670/42348941792 IN_PROGRESS por SHA; READ gh run view antes
de cualquier retry/atribución. Todo código funcional actual publicado/probado887
por plataforma. Solo contexto/auditoría locales modificados; Web C02 infra sin
seguimiento preexistente, Mobile limpio. Última cuota14%5h/87% semanal; DEC-099
normal, parar si llega10% en cualquier ventana. No tests en vuelo ni DB real/
hardware/VM/Jetson afectados. #27 OPEN; pendientes restantes en matriz.

## Frontera remota publicada; CI pendiente — 2026-11-07

Desktop7173670bcece1f022ee8cc7cd721011ffafdb5b4 PUBLICADO origin/feature/db-v2.
Push exit0 y ls-remote exacto; primera consulta CI sin runID conocido aún.
Siguiente READ gh run list por ese SHA, no repush ni atribuir verde b9b6868.
Contexto post-push local durable para próxima unidad, sin bucle documental.
Cuota21%5h/88% semanal. Siguiente retención: auditoría de confirmación/dependencias
aceptada, sin purgar ni ampliar arquitectura por inercia. #27 OPEN; C02 separado.

## Frontera remota verificada; lista para commit/push — 2026-11-07

Base Desktop b9b6868c6aa31f94888a13e69b1871bbc9a77934 publicado, CI42346705308
SUCCESS por SHA. Nueva unidad LOCAL verificada, pendiente commit/push: RemoteProtocolViolation cerrada/
reintentable solo para respuestas HTTPS/feeds; solicitud/cache local/corrupción/
conflicto/bugs mantienen rechazo crítico. Health y metadata preservan causa fija,
pendientes/UUID/bytes; recuperación automática, sin botón Actualizar ni COMMAND.

887 Edge por plataforma: Windows831 PASS/56 skips130.835s; Linux877 PASS/10 skips
50.697s. Diez nuevas;70 focales PASS5.808s y19 PASS6.367s. Se corrigió diagnóstico
oculto por otro endpoint desconectado en startup; Retry-After conserva prioridad.
Compile/diff PASS; contratos/pin/locks/Core12/SQLite14 intactos. Logs workspace
.artifacts/remote-protocol-*20261107.log. No tests en vuelo. Diseño exacto en
DESKTOP_REMOTE_PROTOCOL_BOUNDARY.md. Publicar tras review/staging/checkpoint y
comprobar CI propia; no reutilizar CI b9b6868 para esta fuente aún local.

Siguiente retención30d: auditoría de store real comenzó sin borrar datos. Outbox
sent legacy sin receipt NO es confirmado; terminal_at es received_at ORIGINAL de
recibo Core (incluido duplicado), no hora local de recepción. Telemetry samples
referencian batches; autoridad head→changes→prev/command/outbox tiene FK/causalidad
activa. No purgar pendientes ni prueba/dedupe/recuperación por fecha sola. Diseñar
selección acotada y ensayos temporales antes de GC; no nueva arquitectura por
inercia. HIL/cámara/dosificación/aceptación y A19–A21 conservan pendientes/orden.
C02 Web/infra separado intacto; Mobile limpio. #27 OPEN. DEC-099 normal.


## Protocolo remoto clasificado; regresión en vuelo — 2026-11-07

CI b9b6868c6aa31f94888a13e69b1871bbc9a77934/42346705308 SUCCESS por SHA.
Unidad LOCAL sin commit: RemoteProtocolViolation es rechazo cerrado reintentable
solo de HTTP/feeds; solicitud/scope/revisión cacheada/StoreError/conflicto/bug
siguen críticos. Helper estrecho para valores remotos, sin wrapper global de
excepciones. Metadata preserva UUID/bytes y last_error_code fijo sin datos sensibles.
Health degraded_remote se limpia automáticamente con respuesta válida; idle sin
recibo no lo limpia. Revisión/pin/wire/Core12/SQLite14 intactos.

70 focales PASS5.808s y19 runtime/políticas PASS6.367s. Se corrigió prioridad de
diagnóstico cuando startup devolvía desconectado en un endpoint e inválido en
el otro: inválido sobre genérico, conservando Retry-After. No relajar validadores.
Suites completas en vuelo: Windows85606, Linux44271, logs workspace
.artifacts/remote-protocol-{windows,linux}-final-20261107.log. Esperar exit/salida
antes de afirmar PASS. Última cuota24%5h/88% semanal; DEC-099 normal.

Después pruebas/diff/checkpoint/commit/publicación ordinaria y CI propia. Puede
continuar auditoría de retención30d aceptada, sin purgar nada ni inventar GC de
autoridad: preservar pendientes y prueba causal/recuperación/idempotencia activa.
Cámara/HIL/dosificación/aceptación siguen pendientes; A19–A21 después de Desktop.

## Frontera de protocolo remoto en preparación — 2026-11-07

CI de Desktop b9b6868 identificada42346705308 IN_PROGRESS por SHA, no confundir
con verde bca92c5. Diseño local DESKTOP_REMOTE_PROTOCOL_BOUNDARY.md: categoría
remota/reintentable SOLO en respuestas HTTPS/feeds, solicitudes/datos locales
siguen cerrados/críticos. Sin wire/esquemas/worker nuevos. Mantener cache/pending
y UUID de metadata; diagnóstico fijo, sin repetir actuación. #27 OPEN.

## Composición y aislamiento publicados; CI pendiente — 2026-11-07

Desktop4397c691c72736ff46de12c3a534eb36da55a000 +
b9b6868c6aa31f94888a13e69b1871bbc9a77934 PUBLICADOS origin/feature/db-v2.
Push exit0 y ls-remote exacto b9b6868. Primera consulta CI sin runID aún; siguiente
READ gh run list por ese SHA, no repush ni atribuir verde bca92c5 a este bloque.
Contexto post-push local durable para siguiente unidad funcional. Cuota33%5h/90%
semanal. Próximo clasificar protocolo remoto/local con validaciones cerradas;
no despliegue, hardware, DB persistente ni C02 afectados. #27 sigue OPEN.

## Composición + aislamiento verificados, listos para publicar — 2026-11-07

Desktop base publicada bca92c545cb5f66c2105660a2eb20c4ac6511b4e, CI42344923599
SUCCESS por SHA. Nuevo4397c691c72736ff46de12c3a534eb36da55a000 local compone
feed/tick sin nuevas tareas. Unidad posterior local de contención permanente
lista para commit: configura aislamiento solo API/MQTT, Sync/feeds esperan
intervención sin perder pendientes; núcleo local sigue live/ready con estado
DEGRADED_REMOTE. StoreError/Protocol/Conflict/bugs y fallo cleanup siguen visibles.

877 Edge enumeradas: Windows821 PASS/56 skips116.324s; Linux867 PASS/10 skips
45.692s. Ocho nuevas,15 focales PASS0.943s y2 flujos PASS7.290s. Mismos timeouts;
cancel/close simultáneos repro+fix con helper existente. Compile/diff PASS.
Logs .artifacts/remote-*20261107.log. Sin tests en vuelo. Cuota34%5h/90% semanal.

Tras revisión/staging/commit: publicar ambos commits propios juntos, contexto
incluido, a origin/feature/db-v2 y registrar SHA remoto/CI inmediatamente. No
atribuir la CI de bca92c5 a estos cambios. Después clasificar respuestas remotas
inválidas en frontera HTTPS/feed sin absorber corrupción local. Retención30d
confirmados/nunca pendientes, cámara/HIL/dosificación/aceptación siguen pendientes.
#27 OPEN; A19–A21 después de Desktop. Web solo C02 infra local separado, Mobile limpio.


## CI del productor confirmada — 2026-11-07

Desktop bca92c545cb5f66c2105660a2eb20c4ac6511b4e CI42344923599 SUCCESS,
comprobada por SHA. Composición4397c69 local y aislamiento remoto local se
publicarán juntos tras la regresión en vuelo y su revisión/checkpoint. Sin
push adelantado ni resultado de CI atribuido a esos cambios aún locales.

## Aislamiento remoto implementado; regresión en vuelo — 2026-11-07

Composición4397c691c72736ff46de12c3a534eb36da55a000 COMMIT LOCAL probado869
por plataforma, aún sin push mientras CI bca92c5 siga pendiente. Unidad posterior
LOCAL sin commit en lifecycle/runtime/health/composition: SOLO PermanentAdapterError
remoto queda contenido, observable, sin reconectar ni confirmar pendientes. Store/
serial/bugs/conflicto/protocolo mantienen falla explícita; no capturarlos en bloque.

15 focales PASS0.943s;2 runtime/flujo PASS7.290s (incluye subcasos setup y auth),
calendario cacheado admite una vez y núcleo sigue ready local/degraded_remote.
Se encontró cancelación simultánea al close completado que dejaba supervisor en
espera; cierre ahora usa _operation_or_stop existente y mismo timeout,15 PASS.
Primera prueba quiet detenida solo por PID comprobado; diagnóstico20s reprodujo
el caso, log .artifacts/remote-isolation-diagnostic-20261107.log. No ocultar incidentes.

Suites finales en vuelo Windows session53733 yLinux68599; logs workspace
.artifacts/remote-isolation-{windows,linux}-final-20261107.log. Esperar salida/exit
antes de afirmar PASS. Diseño DESKTOP_REMOTE_FAILURE_ISOLATION.md. Sin secretos/
hardware/DB real/VM/Web/Mobile/C02 afectados. Tras pruebas/diff/checkpoint y CI
anterior: publicar commits locales juntos para evitar CI duplicada innecesaria.
Cuota última38%5h/90% semanal; DEC-099 normal. #27 OPEN.

## Composición verificada; commit local siguiente — 2026-11-07

869 Edge enumeradas: Windows813 PASS/56 skips120.242s; Linux859 PASS/10 skips
47.997s. Trece casos nuevos y flujo real de lifecycle con API/serial simuladas:
descarga completa→caída API→COMMAND único→restart con cache/API disabled sin
COMMAND repetido. Simulador no produce ACK: permanece received explícitamente.
Las ocho tareas runtime siguen siendo las mismas. No proceso/scheduler/DB nuevos.

Fuentes+tests+diseño de composición listos para revisión/commit. CI bca92c5
42344923599 IN_PROGRESS (~12min comprobados), sin bloqueo confirmado. No publicar
encima hasta verificarla; usar este intervalo para auditar aislamiento de fallo
remoto permanente, sin cambiar fuente de esta unidad antes de commit. Diseño
DESKTOP_CALENDAR_RUNTIME_COMPOSITION.md. C02 separado; Web/Mobile intactos.
Última cuota45%5h/91% semanal. No ejecución de tests local en vuelo. #27 OPEN.


## Composición implementada; regresión en vuelo — 2026-11-07

Cambios LOCALES no confirmados: AutomationFeedCoordinator toma Clock al terminar
última página; ControlPolicyFeedCoordinator reúne ambos catálogos en MISMA tarea
smart-rule-feed, errores transitorios independientes/Retry-After mayor. Command
RecoveryWorker llama runner como máximo1Hz monotónico tras recovery y solo con
link listo. UTC incierta observable, no oculta StoreError. No tarea/proceso nuevos.

Pruebas focales37 PASS3.681s y11 runtime/flujo PASS4.545s. Flujo descarga→API caída
→COMMAND único→restart sin COMMAND repetido, todo fake/SQLite temporal. Peer de
arranque no genera ACK: estado recibido explícito; se corrigió expectativa del
test que había esperado completed, sin inventar evidencia.

Suites completas en vuelo: Windows session54691, Linux18627; logs workspace
.artifacts/calendar-composition-{windows,linux}-final-20261107.log. No declarar
PASS hasta ver salida/exit. Native tar incluye services/local_read_client.py.
Cuota48%5h/92% semanal; DEC-099 normal. No Web/Mobile/infra/DB real tocados.

Tras pruebas/diff/checkpoint: publicar composición y CI propia, después aislar
fallos remotos permanentes del núcleo local sin esconder corrupción del store.
Diseño en DESKTOP_CALENDAR_RUNTIME_COMPOSITION.md; #27/A17 OPEN.

## Composición en preparación — 2026-11-07

CI Desktop bca92c545cb5f66c2105660a2eb20c4ac6511b4e identificada42344923599
IN_PROGRESS, no usar CI ec22f3c como su resultado. Diseño local nuevo en
DESKTOP_CALENDAR_RUNTIME_COMPOSITION.md: dos ciclos/tareas existentes, recepción
final de feed y tick monotónico acotado. Hallazgo pendiente de auditoría: fallos
permanentes remotos aún pueden terminar runtime completo; distinguirlos de
corrupción local antes de aceptar continuidad final. No activar hardware.

## Productor de descartes publicado; CI pendiente — 2026-11-06

Desktop bca92c545cb5f66c2105660a2eb20c4ac6511b4e PUBLICADO origin/feature/db-v2.
Push exit0, ls-remote exacto. Primera consulta Actions sin runID aún; siguiente
READ gh run list por ese SHA, no repush ni atribuir CI anterior. Contexto post-push
local durable para próxima unidad funcional. Web8e1dc41 CI42344026226 SUCCESS.
Siguiente auditoría/composición feed/tick en worker existente, con pruebas antes
de publicar. Core12/SQLite14 intactos, C02 separado. Cuota57%5h/93% semanal.

## Productor de descartes listo para revisión/push — 2026-11-06

Proveedor Web8e1dc41252a969bfa11b96915d79e1c2c59e67a4 publicado con CI42344026226
SUCCESS; runner Desktop ec22f3c CI42342343223 SUCCESS. Nuevo consumidor/productor
LOCAL sin commit: mismos journal/planner/escritor/outbox/Sync, Core12/SQLite14
intactos. Decisión/envío pendiente atómicos; recuperación indexada acotada; espera
causal antes de LIMIT; no replay/ACK/actuación por publicar historia. Detalles en
DESKTOP_CALENDAR_POLICY_SYNC_DESIGN.md. Sin otro servicio/DB/worker/transporte.

Evidencia final:856 Edge enumeradas: Windows800 PASS/56 skips112.010s yLinux846
PASS/10 skips23.281s. Dieciséis root pin/drift PASS2.318s,21 comprobaciones comunes
PASS (20 mirrors + Mobile28 operaciones). PHP844/6863 yMariaDB17/244 por plataforma
PASS. Logs .artifacts/policy-*20261106.log. Corregidos fixtures de índice/UUID e
inventario Linux; no relajar guardas ni límites. Pruebas iniciales Windows sin
permisos detenidas por PID verificado, repetición autorizada PASS. Sin test en vuelo.

Última cuota59%5h/94% semanal, DEC-099 normal. C02 Web/infra/c02 permanece local
separado sin commit. Próximo tras review/commit/push: verificar CI propia y componer
feed/tick en worker existente con pruebas simuladas, sin nuevo scheduler. #27/A17
OPEN; retención30d confirmados/nunca pendientes, cámara/HIL/acciones restantes y
aceptación siguen pendientes. A19–A21 después de Desktop. No despliegue/DB real.


## Proveedor de descartes verificado — 2026-11-06

Web8e1dc41252a969bfa11b96915d79e1c2c59e67a4 CI42344026226 SUCCESS (backend y
frontend), comprobada por SHA. Ecosystem Desktop se fija localmente a ese SHA;
21 comprobaciones (20 mirrors + manifiesto) incluyendo schema/fixtures policy. Siguiente productor en journal/
outbox/Sync existentes, luego pruebas antes de push consumidor. C02 intacto aparte.

## Proveedor publicado; CI por identificar — 2026-11-06

Web8e1dc41252a969bfa11b96915d79e1c2c59e67a4 PUBLICADO origin/feature-valencia,
push exit0 y ls-remote exacto. CI propia42344026226 IN_PROGRESS identificada por SHA (primera consulta devolvió[]).
Siguiente READ gh run view42344026226, no repush.
C02 infra separado intacto. Este estado post-push se conserva local para el
siguiente checkpoint funcional Desktop; no bucle documental de publicaciones.

## Proveedor de descartes listo para push — 2026-11-06

Web8e1dc41252a969bfa11b96915d79e1c2c59e67a4 commit local revisado:16 archivos,
contratos/receptor/tests/AGENTS/README solamente. C02 infra preexistente sigue
sin seguimiento/excluido. Pruebas844Laravel/17MariaDBWin+17Linux PASS abajo.
Push ordinario autorizado a origin/feature-valencia; después registrar SHA remoto
Y CI propia. No afirmar CI hasta terminar. Consumidor Desktop permanece local;
no fijar proveedor antiguo para estos mirrors ni publicar productor antes de CI.

## Historial de descartes por política en verificación — 2026-11-06

Runner Desktop ec22f3ccafd1fa8bc8f607307f13b081b494425f publicado: CI propia
42342343223 SUCCESS, comprobada por SHA. Ya no pendiente; detalle histórico abajo.
Cuota normal DEC-099 restaurada, última lectura76%5h/96% semanal; no excepción C02.

Unidad LOCAL sin commit: diseño DESKTOP_CALENDAR_POLICY_SYNC_DESIGN.md; DTO/schema/
fixtures PHP+Python; receptor Web en misma Sync2/Core12, sin otra API/tabla/migration.
12 positivos/100 negativos;25 batches conservan13 anteriores. Python16 PASS0.056s;
Laravel844/6863 PASS32.82s; MariaDBWindows17/244 PASS9.65s con carreras/rollback.
Pint/syntax/diff PASS. LinuxMariaDB17/244 PASS72.09s con mismos límites;
warning cache Pest readonly sin afectar exit0. Fixtures limpiadas por ownership.
Log workspace .artifacts/policy-mariadb-linux-20261106.log.
Full Laravel en .artifacts/policy-laravel-full-20261106.log. Dos índices erróneos
en nuevas pruebas corregidos antes del PASS final, sin cambiar las protecciones.

Web código/contratos/tests/AGENTS listos para review; Web/infra C02 preexistente
se conserva local y EXCLUIDO. Desktop mirrors+DTO sin pin/publicación aún: publicar
proveedor Web y CI, luego pin consumidor y productor journal/outbox/Sync original.
Runner aún sin composición; sin cámara/hardware/DB persistente/VM tocados.
#27 OPEN; retención30d confirmados/nunca pendientes aún por implementar.

## Runner publicado; CI propia pendiente — 2026-11-06

Desktop a6f5bed + checkpoint ec22f3ccafd1fa8bc8f607307f13b081b494425f publicados
a origin/feature/db-v2; ls-remote coincide exactamente. Git push exit0. CI propia42342343223 IN_PROGRESS comprobada por ec22f3c.
No atribuir resultado hasta terminar. No usar verde17c0636 como si verificara el runner. Contexto
post-push queda local y acompañará la siguiente unidad funcional, sin bucle de
push documental. Diseño concreto en DESKTOP_CALENDAR_POLICY_SYNC_DESIGN.md, variantes cerradas
payload2/Core12 sin nueva migration. Preparación de contrato/receptor por delante
del productor. C02 separado y #27 OPEN.


## Reanudación normal de #27 — 2026-11-06

Usuario restauró tokens y revocó expresamente la excepción C02: DEC-099 normal.
Cuota comprobada100%5h/100% semanal al retomar. No pausa manual. C02 queda local
SIN COMMIT en Web/infra/c02 para revisión con el GPT del servidor; NO incluir en
commits de contratos ni desplegarlo. Mobile limpio. Contexto previo preservado.

CI Desktop17c06365ef1b27c6dc96097a5aa399439275cc9e/42162225455 SUCCESS,
comprobada por SHA y ls-remote. Runner a6f5bed9206e3c2e9b2b14f14aaea59bb646d6b8
local verificado840 enumeradas por plataforma, sin cambios de fuente desde esa
verificación; no repetir suites solo por reanudación. Revisado diff/contexto y
remoto sin divergencia. Publicar runner+este checkpoint a origin/feature/db-v2,
guardar SHA remoto y CI propia inmediatamente. No composición/activación física.

Después: diseño de policy_skipped con acciones/proof originales en MISMA Sync,
proveedor Web compatible antes del consumidor y sin suponer Core13. No fingir
ganador/orden/ACK para vencimiento, prioridad o cambio causal. Solo después
componer feed/tick al worker existente. Retención Edge30d de confirmados permanece
requisito pendiente de #27, nunca borrar pendientes ni pruebas activas. A19–A21
van después de Desktop; #27 sigue OPEN. No DB persistente/hardware/servidor.


## C02 entregado localmente — 2026-11-06

Usuario exceptuó expresamente el umbral de cuota SOLO para entregar C02. Unidad
terminada; vuelve a regir DEC-099 para continuar Desktop/#27. No pausa manual.
No reanudar desarrollo ordinario si cualquiera de las cuotas queda<=10%.

Nuevos archivos LOCALES SIN COMMIT en Web/infra/c02: Dockerfile multietapa,
Compose de3 servicios + herramientas manuales, Nginx, socket Unix DB privado,
plantillas sin secretos reales, pins sha256, build/verify/rehearse, plan RPO/RTO,
guía laboratorio y RESULTS/results. No se modificaron código de negocio/locks.
Web base94bb9d6; Desktop a6f5bed pendiente de publicación como antes; Mobile intacto.

Imágenes locales construidas: PHP8.3.36/Laravel12.69.2, Nginx1.30.6, MariaDB11.4.13,
Node22.23.4/npm10.9.9, Composer2.11.1, age1.1.1. Engine local29.6.2/Compose5.3.1;
NO son las versiones reportadas de VM100. En results hay IDs locales/digests de
bases/locks/resultados. Compilación de3 imágenes PASS. Core12:37 métricas fresh,
42 SQL integridad y upgrade11→12 PASS. Laravel11 comprobaciones reales prefijo/
idempotencia/membresía/hash/tokens PASS. Ensayo Compose18 checks PASS82s incluyó
rendering/readiness con DML, puertos cerrados DB/FPM, guardas, reinicio FPM, dump
age y restore en OTRA red/volumen con checksum de TODAS las tablas/sentinel.
Migración sin confirmación exit2 antes de red, PASS. Fixtures propias limpiadas.

Pendientes: Debian13/Engine29.9.2/Compose5.6.1 y permisos nativos; regresión total/
concurrencia/upgrades anteriores a11 en MariaDB11.4; auditoría imágenes/promoción;
provisión real/TLS/proxy/SMTP; copias externas/timers y RPO1h/RTO8h completos.
No declarar compatibilidad productiva total. No MQTT/calendarios/órdenes físicas,
relay/TURN/EdgeSQLite/VM/Proxmox/Jetson/DB existente afectados. Se inició Docker
Desktop LOCAL para pruebas (había estado apagado); no apagarlo por contener el
servicio DEV preexistente. No hubo push Git/registry/CI ni despliegue.

Entrega principal: Web/infra/c02/README.md, RESULTS.md, DEBIAN_REHEARSAL.md y
BACKUP_RESTORE.md; paquete entregables/C02_2026-11-06/HydroBox_C02_candidato.zip.
ZIP creado y verificado:161 archivos/186357 bytes, testzip y TODOS los hashes
del manifiesto PASS; checksum externo junto al ZIP. Sin procesos de prueba
en vuelo ni fixtures C02 restantes. Excepción de cuota C02 concluida. Es candidato de revisión: antes de cualquier despliegue VM100 el usuario
revisará con GPT archivos Y comandos. Próximo ordinario Desktop permanece
historial policy/composición tras verificar CI/push del runner; #27 OPEN.

## C02 solicitado; inicio detenido por cuota — 2026-11-06

Usuario solicita primer candidato de infraestructura Docker, NO despliegue.
Prioridad temporal explícita: preparar C02 para revisar con el GPT que lleva el
servidor; después conservar continuación de Desktop/#27. Ruta objetivo VM:
/srv/hydrobox/{deploy,data,secrets,backup-staging}. Debian/Docker29.9.2/Compose5.6.1
son inventario reportado, no inspección remota. RPO1h/RTO8h; piloto5 usuarios,
15–30 previstos; una cámara ampliable a4. Retención Edge30d confirmados/nunca
pendientes definida por usuario, NO implementada por este encargo.

Cuota real al comenzar:99%5h/9% semanal. DEC-099 exige parada; no se inició
implementación, suites, contenedores, commits ni pushes. Solo lectura y este
checkpoint. Sin pausa manual. No afirmar entregables C02 creados ni pruebas PASS.

Preflight local: Desktop HEAD a6f5bed, único cambio previo CURRENT_STATE.md;
Web HEAD94bb9d6 limpio. Docker cliente29.6.2/Compose5.3.1 en laptop, motor Linux
no disponible (pipe dockerDesktopLinuxEngine ausente). No se arrancó Docker ni
se contactó Debian/Proxmox/Jetson/DB. Al reanudar comprobar cuota>10 en ambas;
si sigue sin daemon, completar archivos y verificaciones estáticas autorizadas,
registrar pruebas de contenedores pendientes sin inventar resultados. Arranque
del motor local deberá resolverse sin cambiar configuración productiva.

Entregables solicitados: Dockerfile multietapa Laravel12/PHP8.3 actualizado,
assets Node22 con locks, Compose Nginx/PHP-FPM/MariaDB y solo procesos necesarios,
Nginx, plantillas sin secretos, redes/puertos/volúmenes/permisos, matriz de
versiones y resultados, respaldo consistente/restore aislado y guía ensayo Debian.
Evaluar MariaDB11.4 con Core12 + migraciones Laravel; no declarar compatible sin
pruebas. Una DB hydrobox, Core sin prefijo/Web web_, excepción idempotencia Core.
Privados DB/FPM; health/restart/logging10MBx3. No worker MQTT, calendarios/órdenes
físicas, publicación pública, relay/TURN ni SQLite Edge en Debian. No producción,
credenciales reales, migraciones reales ni cambios host/Proxmox. Preservar cambios.
Usuario indica revisión conjunta de archivos/comandos ANTES de desplegar VM100.

Auditoría anterior en chat fue SOLO lectura: faltan Dockerfile/Compose productivos;
compose.yaml actual es DEV MariaDB10.6.23, bootstrap otorga privilegios amplios.
Lock Web Laravel12.69.2, Sanctum4.3.3, php-mqtt2.3.2; PHP^8.2/app y>=8.3/tests;
CI8.3 sin patch. Node22 con Vite7.3.7/Tailwind4.3.3; CI npm11.17.0. Elegir imágenes
actualizadas verificadas/pin por digest sin inventar compatibilidad. Core12 DDL/
seeds actuales; migrations002–012 solo upgrades, no duplicar en instalación fresca.
Conexión hydrobox_web comparte configuración Core + prefijo; no asumir credenciales
separadas implementadas. Sin jobs propios/scheduler funcional encontrado: no
activar por inercia. Mantener cámara/MQTT/legacy deshabilitados. No copiar .env
real de laptop ni ejecutar seeders demo. Existe guía entregables/2026-10-22/
Preparacion_servidor_y_Jetson_HydroBox.txt y diseño/runbook Web históricos.


Desktop/Fase31 es prioridad tras revisión de presentación concluida por usuario.
DEC-099: trabajo continuo y push ordinario autorizado con contexto por publicación.
Parar a10% restante en cualquier cuota o ante «para»; no hay pausa manual activa.
Última lectura real:45%5h/10% semanal. PARADA POR CUOTA DEC-099; no pausa manual.

## Checkpoint seguro por cuota — 2026-11-06 04:45:51 UTC

Última cuota real:45%5h/10% semanal. Umbral alcanzado: no iniciar desarrollo,
suites ni push. No hay pausa manual. Esperar continuación del usuario y consultar
cuota real al reanudar; seguir solamente si ambas superan10%.

COMMIT LOCAL NO PUBLICADO: a6f5bed9206e3c2e9b2b14f14aaea59bb646d6b8,
feat(edge): prepare cached calendar runner on the existing physical owner.
Siete archivos revisados, diff --cached --check PASS; 19 pruebas nuevas,57 focales
PASS14.664s. Fuente final840 enumeradas por plataforma: Windows784 ejecutadas/
56 skips108.390s PASS; Linux830 ejecutadas/10 skips34.720s PASS. Sesiones
11836/74431/54470 recogidas exit0, sin pruebas/procesos locales en vuelo. No
repetir suites únicamente por reanudación. Runner preparado, NO compuesto ni
activado. No hardware, DB persistente, Jetson ni servidor afectados.

Remoto Desktop permanece17c06365ef1b27c6dc96097a5aa399439275cc9e; CI42162225455
IN_PROGRESS comprobada al guardar. Último detalle: instalación de paquetes
GStreamer; no fallo acreditado. No cancelar por lentitud ni atribuir verde de
otro SHA. Web94bb9d602b19a8281d04986b0e0300630c398d80 limpio, Mobile intacto.
Git Desktop estaba limpio tras commit; este checkpoint queda como modificación
local intencional de CURRENT_STATE.md. No push realizado en este tramo final.

Siguiente: leer este estado/Git/cuota/CI propia. Con cuota suficiente y CI previa
verde, guardar contexto pertinente y publicar el runner a origin/feature/db-v2
con autorización ordinaria vigente; persistir SHA remoto/runID inmediatamente y
comprobar su propia CI. No enviar un push exclusivamente para documentar otro.
Después diseñar el historial central de policy_skipped antes de componer runner
al worker existente. Auditoría preliminar (sin diseño/contrato implementado):
Sync2 actual solo valida omisión payload1/2; proyección temporizada interpreta
cada razón con ganador o testigo. Los nuevos motivos misfire/local_priority/
external_hold/authority_changed no deben fingir ninguno. Feed real admite
set_state/run_for/nutrient_dose; no inventar duración/estado ni calibración. Core
no archiva todas las definiciones históricas: separar hechos declarados Edge de
pruebas centrales verificables. No decidir nueva versión/migration sin diseño;
proveedor probado/publicado/pin antes de productor. A17/#27 OPEN; A19–A21 después
de Desktop. Cámara real/WHIP/composición/HIL/dosing/aceptación pendientes.

## Runner interno VERIFICADO LOCAL — 2026-11-05

Último publicado Desktop17c06365ef1b27c6dc96097a5aa399439275cc9e incluye d018c2f;
CI42162225455 IN_PROGRESS: aprovisionando paquetes GStreamer, no fallo acreditado. Anterior1239d49/42159809372 SUCCESS.
Web94bb9d6/42074266658 SUCCESS, Mobile intacto. Nueva unidad en commit local a6f5bed:
AutomationRunner.tick/bootstrap sobre mismo planner/coordinador/store, sin otro
loop/worker/API/transporte. Constructor de autoridad compartido conserva forma
anterior del control local; scope validado antes de tocar estado. No composición.

19 nuevas pruebas cubren fuente cached/OFF/empates/conflictos, primer recibo,
prioridad actual/histórica/renovada y retorno exacto, UTC incierto/scope ajeno,
bootstrap sin login, respuesta perdida, duraciones inválidas, idle sin escrituras,
refresco entre lotes y corrupción durable propagada.57 focales PASS14.664s.
Full FINAL840 enumeradas: Windows784 PASS/56 skips108.390s; Linux830 PASS/10 skips
34.720s. Logs automation-runner-focused-final-20261105.log y
.artifacts/automation-runner-edge-{windows,linux}-final-20261105.log. Sesiones11836/74431/54470
recogidas: exit0 en las tres; sin suites en vuelo.839 anterior no era fuente final: revisión estrechó catch de
StoreError y añadió prueba; finales840 cubren el cambio. Sin cambios posteriores.

Benchmark10000 idle:2.050s antes sin ceder; bajo suites paralelas después4.265s
con gap cooperativo máximo0.912s, journal_delta0 y0 envíos. No comparar throughput
por carga distinta ni acreditar Jetson/10000 actuaciones simultáneas. Archivo
.artifacts/automation-runner-benchmark-final-20261105.json. Lotes32 fuera de tx;
snapshot completo validado y escritor revalida versiones/cursores/capacidades.

Diff y staging de los siete archivos revisados; diff --cached --check PASS.
Unidad preparada para commit local con docs. Antes de push comprobar cuota>10 y
CI42162225455 propia, guardar SHA local/remoto/runID. Si umbral llega antes,
conservar commit local y contexto. Siguiente: diseñar publicación central de
policy con acciones/pruebas originales, proveedor antes de consumidor; después
componer feed/tick en worker existente. No usar omisión1/2 fingiendo ganador.
A17/#27 siguen OPEN; dosing/calibración/HIL/cámara real y A19–A21 después de
Desktop siguen pendientes. No hardware/Jetson/servidor/DB persistente afectados.

## Supresión publicada — 2026-11-05

D018c2f + checkpoint17c06365ef1b27c6dc96097a5aa399439275cc9e PUBLICADOS a
origin/feature/db-v2; ls-remote coincide. CI propia pendiente de identificar;
registrar runID/resultado y no atribuir verde anterior. Runner queda SIN COMMIT,
sin activar/componer runtime ni publicar nuevo contrato. No pruebas locales en
vuelo (83214 finalizó con2 fixtures inválidos; recoger exit y corregir).

## Publicación de supresión terminal — 2026-11-05

CI1239d490b6ab83943bb8222455145349c7441a5d/42159809372 SUCCESS comprobada por SHA.
D018c2fc7a8a437e816257ea0702d80b0af885c8 LOCAL,821 por plataforma PASS,
lista para push ordinario junto con este checkpoint. Cuota61%5h/13% semanal.
No incluir runner/bootstrap SIN COMMIT: command_coordinator modificado después
de d018, automation_runner.py y test_automation_runner.py nuevos.52 focales de
runner tuvieron50 PASS/2 errores de fixture por cambiar misma versión (no fallo
de las guardas). Corregir fixtures, probar y revisar esa unidad antes de publicar.
Log automation-runner-focused-20261105.log. Política/d018 verificada no cambió;
Web/Mobile sin cambios. Guardar SHA remoto/runID de este push inmediatamente.

## Runner interno, verificación final de fuente — 2026-11-05

D018c2f/17c0636 PUBLICADOS; CI42162225455 en seguimiento. Runner/bootstrap SIN
COMMIT, NO compuesto/activado. Snapshot completo validado antes de candidatos;
lotes32 ceden solo fuera de transacción, con revalidación de catálogo/cursores.
Bootstrap comparte cuerpo anterior con recuperación local y verifica scope.
Prioridad vigente o histórica cubre intervalo original, incluidas renovaciones;
frontera de retorno exacta admite nueva generación y UTC ambiguo falla cerrado.

56 focales PASS14.652s y full839 Win783/56 skips109.645s + Linux829/10 skips33.879s
pasaron. Revisión posterior encontró catch StoreError demasiado amplio: se
estrechó para PROPAGAR corrupción durable y se añadió caso de regresión.57 focales
finales en log automation-runner-focused-final-20261105.log. No atribuir839 a
fuente final; nuevos full automation-runner-edge-{windows,linux}-final-20261105.log
recién lanzados/tar preparado. Guardar IDs/resultados antes de commit/push.

Benchmark10000 idle: anterior2.050s sin cooperación; final bajo suites paralelas
4.265s total, gap cooperativo máximo0.912s, journal_delta0 y0 envíos. Archivo
.artifacts/automation-runner-benchmark-final-20261105.json. No comparar throughput
por carga distinta ni acreditar Jetson/10000 actuaciones simultáneas. No API,
contrato, worker, DB o transporte nuevos; historia central/composición y HIL
siguen pendientes. A17/#27 OPEN/A19 después de Desktop.

## Supresión terminal LOCAL VERIFICADA — 2026-11-05

1239d49/CI42159809372 publicado, en seguimiento. Nueva unidad SIN COMMIT:
policy_skipped local en mismo journal/planner/escritor. Misfire reutiliza status
skipped actual; prioridad conserva cambio/hold originales; cambio causal comprueba
ancestro solicitado con límite1000. Callback confirma skip antes de rechazar,
cursor/reserva/hecho atómicos sin comando/ganador/ACK ni replay tras retorno.
Getter coteja originales, no head/hold/reloj actuales. No SQL/API/Sync nuevos;
aún sin publicación central de estas razones ni runner global compuesto.

16 nuevas pruebas incluyen alcance/pruebas inválidas, retorno dentro de espera,
misfire válido y exacto, reinicio/catálogo retirado, terminalwrite rollback y
recuperación de misfire antiguo con recorded_at original.73 focales PASS21.673s;
negativo proof no-objeto posterior cubierto en full. Full821 Edge enumeradas:
Windows765 PASS/56 skips108.751s, Linux811 PASS/10 skips40.845s. Logs
calendar-policy-admission-final-20261105.log y calendar-policy-edge-{windows,linux}-20261105.log.
93680/66937/79884 recogidas exit0; no suites locales activas. Difusión interna
anterior con transacción anidada corregida sin permitir anidar; fixture usa gracia
mínima1s y heartbeat fresco. Fuente no cambió después de full. Diff revisado.

Preparar commit de esta unidad y docs; guardar SHA antes de push. Comprobar CI
42159809372 propia sin cancelar por lentitud de APT. Siguiente útil: bootstrap de
autoridad y runner local sobre planner/coordinador existentes, y representación
central explícita antes de activar composición. Sin otro scheduler/API/DB.
Web/Mobile limpios; sin DB persistente/hardware/servidor. #27/A17 OPEN/A19 después.

## Convivencia publicada; supresión local en desarrollo — 2026-11-05

Publicado bdb3106 + CI/checkpoint1239d490b6ab83943bb8222455145349c7441a5d a
origin/feature/db-v2; ls-remote coincide. CI propia42159809372 IN_PROGRESS para1239d49.
805 Edge por plataforma y15 guards sustentan convivencia; nuevo paso CI separa
preparación de prueba sin retirar verificaciones. Guardar runID/resultado propio.
Cambios de política siguen locales fuera del push; no contratos/Web/Mobile/DB
persistente/hardware nuevos. No atribuirles la CI de1239d49.

## CI diagnosticada; publicación de convivencia — 2026-11-05

CI42157115277/262f0f8 CANCELLED por nosotros para recuperar log. No era fallo de
GStreamer: APT58.2MB tardó21min22s a45.4kB/s.11 pruebas nativas PASS1.058s;18
guards de paquete PASS0.030s. Cancelación interrumpió spine después; NO SUCCESS.
Log .artifacts/timed-admission-ci-42157115277.log. Navegador no autenticado no
sirvió para logs privados; sin login/credenciales copiados. No repetir262 por
inercia: siguiente CI verifica conjunto805+convivencia con evidencia propia.

Bdb3106796fe18093c39213429b4ecc47a770535 LOCAL y completo,805 Edge por plataforma
PASS. Ajuste mínimo CI: separar preparación APT (30min) de prueba GStreamer
(3min), manteniendo paquetes, script y todas las pruebas; job60min intacto.
No cambiar mirrors/dependencias ni atribuir slowness a código. Guards15 PASS;
commit de workflow/contexto junto a bdb y push ordinario; guardar SHA/CI reales.

NO INCLUIR en ese push los cambios de supresión local SIN COMMIT: event_store,
automation_planner/command_coordinator/ports y tests de policy.49 focales PASS
15.412s, pero faltan casos de espera/reinicio/full suites. Los .md describen esa
unidad como local; no contrato/API/SQL/Sync nuevo ni runner activado.
No transacciones anidadas: helper *_in_transaction dentro del escritor.

## Convivencia calendario/umbrales VERIFICADA LOCAL — 2026-11-05

262f0f8/21a5c83 publicados; CI42157115277 IN_PROGRESS. Unidad LOCALbdb3106796fe18093c39213429b4ecc47a770535:
calendario instala hold externo existente atómicamente con grupo/reservas/intento,
misma política configurada de300s para umbrales; duplicados no renuevan. Un horario
posterior solo atraviesa hold de admisión automation original validada; autoridad/
incertidumbre siguen intactas. Se revisa primero hold global para no ocultarlo
tras otro calendario más largo. Sin otra tabla/contrato/API/worker/hardware.

6 nuevas pruebas reales de convivencia/supresión/retorno con evidencia fresca,
reinicio/duplicado, siguiente horario, global más corto, incertidumbre y rollback.
46 focales PASS11.879s; primera ejecución71 también PASS, luego se corrigió import
de clase fixture por import de módulo para evitar redescubrir25 tests redundantes.
Full Edge805: Windows749 PASS/56 skips145.641s; Linux795 PASS/10 skips43.898s.
Logs calendar-rule-hold-focused-final-20261105.log y calendar-hold-edge-{windows,linux}-20261105.log.
Sesiones30157/64890 recogidas exit0; no suites locales en vuelo. No código modificado tras
esas suites. Diff y documentación revisados; preparar commit local propio.
Antes de push: recogerCI42157115277 propia, contexto/cuota y SHA. Después cerrar
supresión terminal/misfire y componer feed/runner existente, sin otro scheduler.
#27/A17 OPEN/A19 después. Web/Mobile intactos; sin DB persistente/hardware.

## Reanudación y publicación de ingreso temporizado — 2026-11-05

Publicado21a5c83 + checkpoint262f0f882cb5d1f57c4a521ce26dd9a197637355 a
origin/feature/db-v2; ls-remote coincide con262f0f8. CI propia recién solicitada,
CI Ecosystem42157115277 IN_PROGRESS para262f0f8; comprobar su propio resultado. Guardar resultado aquí, sin push documental aislado.

Usuario instruyó continuar. Recuperados Git, logs y CI: Desktop feature/db-v2
HEAD21a5c8344d2567150962da7abcf6046e07fe6582 LOCAL; origin conocido a25630a.
Web94bb9d602b19a8281d04986b0e0300630c398d80/CI42074266658 SUCCESS.
Web/Mobile sin cambios; no pruebas locales ni transacciones activas.
799 Edge por plataforma ya PASS (Windows743/56 skips, Linux789/10 skips),
34 focales PASS7.101s. No cambios de código tras esas suites; no repetirlas por
la pausa. La CI propia a25630a/42074721341 terminó SUCCESS, no está pendiente.

Publicar21a5c83 junto con este checkpoint documental revisado a
origin/feature/db-v2 bajo DEC-099. Guardar SHA remoto/runID inmediatamente y
verificar CI propia; después cerrar convivencia de calendario/umbrales y
omisiones terminales antes de componer runner. Sin otro scheduler/API/DB.
#27/A17 OPEN; A19–A21 después de Desktop. Sin hardware/DB real/servidor tocados.

## Ingreso temporizado/omisiones con ganador VERIFICADO LOCAL — 2026-11-05

Desktopa25630a PUBLICADO, CI42074721341 SUCCESS; Web94bb9d6/42074266658
SUCCESS. Nueva unidad LOCAL21a5c8344d2567150962da7abcf6046e07fe6582: mismo submit_calendar admite run_for reversible,
registro3 original/duración exacta, selector general dentro del escritor y
revalidación de capacidades/deadline. Omisiones run_for con ganador guardadas en
journal existente y topic automation_omission_v2; enlace al comando ganador para
filtrado de recibos ANTES de LIMIT, recuperación acotada en Sync existente.
No runner compuesto, schema/API nuevos ni hardware. SQLite14/Core12 intactos.

34 focales PASS7.101s.
Full Edge799 enumeradas: Windows743 PASS/56 skips90.795s; Linux789 PASS/10 skips
35.254s. Logs timed-calendar-admission-focused-final-20261105.log,
timed-admission-edge-windows-final-20261105.log y timed-admission-edge-linux-final-20261105.log.
Sesiones94530/15032 terminaron exit0, no suites locales activas. Fixtures iniciales
corregidos (versión, import, columna/cwd y baseline outbox), guardas intactas.
Metadata sin admisión falla StoreError antes de I/O; cero llamadas serial/sesión.

Diff revisado; helpers originales v1 conservan forma cerrada y API pública.
17 pruebas nuevas incluyen duración/negociación/autoridad/deadline, OFF/empates/
conflictos mixtos, rollback último outbox, recibos antes LIMIT, reinicio/pérdida y
corrupción de journal. Web/Mobile sin cambios. CIa25630a verde. Siguiente: push ordinario
autorizado de21a5c83 con contexto y guardar SHA/CI propios.
Antes de componer runner en worker existente, auditar dos brechas concretas:
(1) admisión calendario aún no instala hold externo que el diseño prevé para
umbrales; distinguir su procedencia para no bloquear el siguiente calendario.
(2) supresión por prioridad manual/misfire requiere historia terminal original
sin ganador ficticio; contratos de omisión actuales solo representan empates/
conflictos con testigo, no inventar otra razón sin diseño/provider-first.
FeedAutomation todavía no compuesto con pulls actuales; no otro scheduler.
#27/A17 OPEN; dosing/calibración/HIL/A15 y A19 después de Desktop siguen pendientes.

## DEC-101: publicado; pruebas y contexto de la unidad anterior — 2026-11-05

Web94bb9d6 PUBLICADO/CI verde y Desktopa25630a PUBLICADO/CI pendiente: activation_conflict sin ganador para ON+run_for,
OFF/safety intactos. Dos variantes cerradas payload2 conservan estado1 o duración
original y testigo opuesto,9 válidos/123 negativos y13 batches espejo. Core12 y
SQLite14 sin cambios; sin comandos/ACK/duración ficticios. No pregunta pendiente.

Laravel704/6318 PASS48.43s;22 Python contrato/selector PASS0.299s;30 PHP focales/
758 PASS1.98s;29 Edge focales PASS1.388s. WindowsMariaDB: primer20 tuvo19 PASS y
un timeout30s del caso antiguo(true,2), bajo ejecución paralela con Laravel.
Repetición AISLADA20/229 PASS20.01s; no se ampliaron límites ni se prueba causa
concluyente del timeout. Log mixed-conflict-mariadb-windows-isolated-20261105.log.
Contraste LinuxMariaDB20/229 PASS254.50s, mismos límites; warning cache Pest
readonly sin afectar exit0. Log mixed-conflict-mariadb-linux-20261105.log.
Full Edge782: Windows726 PASS/56 skips105.860s, Linux772 PASS/10 skips34.305s.
Sesiones4715/3034/88561 terminadas exit0; no suites activas.

Desktop78fe968 CI42068753787 SUCCESS (SHA exacto comprobado). Pin Web actualizado a94bb9d6 con CI propia verde; dependencias verificadas.
Revisión/Pint/diff PASS; cuatro espejos editados byte-idénticos y fixtures
anteriores intactos. Web94bb9d602b19a8281d04986b0e0300630c398d80 PUBLICADO origin/feature-valencia;
ls-remote coincide. CI Web baseline42074266658 SUCCESS para ese SHA. Pin Desktop actualizado a94bb9d6;
guards15 y espejos19 PASS; Mobile28 operaciones sin cambio. Error inicial de
guards por cwd raíz corregido usando Desktop, sin cambiar código/protecciones.
Consumidor mixto a25630afeddd05e7edf24c2d9a4a9133353fbba2 PUBLICADO
origin/feature/db-v2; ls-remote coincide. CI Ecosystem42074721341 IN_PROGRESS para ese SHA. Esta nota postcommit es durable
local y acompañará el siguiente checkpoint funcional; no push documental extra.
Siguiente: publicar consumidor, guardar SHA/CI propia y continuar con
omisiones temporizadas con ganador/admisión RUN_FOR en el coordinador existente.
Ingreso RUN_FOR/omisiones temporizadas con ganador/runner siguen pendientes.
#27 OPEN/A19 después de Desktop. Sin hardware/DB persistente/servidor tocados.

## Siguiente tramo de ingreso temporizado — diseño de continuidad

Mientras CI78fe968/42068753787 corre, auditar/generalizar ingreso existente:
- Usar CalendarActionCandidate/selector en callback del MISMO escritor; ganador
  OFF puede omitir run_for, y run_for idénticas tienen un ganador estable.
- Conflicto sin ganador se resuelve por planner antes del ingreso, no crear un
  CommandDispatch ficticio. Ingreso rechaza candidatos no seleccionados y mezcla
  ON indefinido/temporizada definido por DEC-101, omitir ambos. No consumir cursor de perdedor al
  solo intentar submit; guardar cursor/omisión al admitir ganador, como v1.
- Omission temporal con ganador requiere método/journal v2 propio (no relajar
  cuerpo v1), comprobando reservas/definiciones/original intento del ganador.
  Helper conserva su registro/autoridad y causalidad de recibos antes de Sync.
  Reusar tópico metadata automation_omission_v2, enlazando comando GANADOR para
  filtro de dependencias antes LIMIT. Conflicto sigue sin enlace de comando.
- Para admitir run_for: comando PhysicalCommand RUN_FOR/duración exacta y contrato
  local v3; session.validate_command conserva límites negociados/safety/deadline.
  Generalizar validador de registro/query original sin convertirlo a set_state;
  recuperación exclusivamente QUERY tras incertidumbre, incluso nuevo boot.
- Cursor/reserva/registro/intento/omisiones/outbox/grupo atómicos antes primer byte.
  Sin otro worker/API/tabla/migración. Probar pérdidas, intervención en espera,
  capacidades/deadline, corrupción/rollback y compatibilidad v1 antes de publicar.
Web656c029/Core12b1554ed ya verdes; Web/Mobile limpios. Ningún código nuevo del
tramo ingresado aún, solo diseño. Guardar pruebas/SHA/CI y cuota próxima antes
cada push. #27 OPEN/A19 después. ON indefinido/temporizada ya definido por DEC-101.

## Consumidor/productor de conflictos publicado — 2026-11-05

Desktop78fe968f15eb47d1a0f8fc6392019f1bef7ef647 publicado origin/feature/db-v2;
ls-remote coincide. CI nueva Ecosystem42068753787 IN_PROGRESS para ese SHA; no heredar
verde de Core12b1554ed/42062889882 ni Web656c029/42066483787. Ambos proveedores
SUCCESS. PinEcosystem656c029, Mobile196229b sin cambio. Suite781/plataforma,
15 guards y19 espejos PASS; no pruebas locales en vuelo. SDK/payload2/productor
conflictos publicados; solo contexto post-push queda local para próxima unidad.

Cuota47%5h/28% semanal. Sin pausa manual; ON indefinido/temporizada sigue
pendiente de respuesta explícita. Siguiente: omisiones run_for con ganador y
admisión/recuperación temporizada dentro de MISMO coordinador/escritor/store,
con autoridad/definición/deadline/safety originales y QUERY tras incertidumbre.
No cerrar #27/A17 ni activar runner/hardware por este historial; A19 después.
No DB persistente/Jetson/servidor modificados. Guardar IDs/CI antes de continuar.

## Consumidor/productor de conflictos verificado; previo a publicación — 2026-11-05

Suite final781 por plataforma PASS: Windows725 ejecutadas/56 skips79.442s;
Linux771/10 skips22.351s.53286/30885 recogidas exit0; no pruebas en vuelo.
15 guards PASS3.236s,19 espejos PASS/Mobile28 intactas. Seis casos nuevos de
productor PASS0.513s; fuente SDK/HTTPS11 goldens queda cubierta por suite final.
Logs .artifacts/conflict-producer-edge-{windows,linux}-final-20261105.log.

Pin Web656c029f089fd275c968dda753e096b890e5bcde/42066483787 SUCCESS; Core12
b1554ed7a082c5a6f1bd139897a1566a0bce08fd/42062889882 SUCCESS. Consumidor
acepta evento omisión2 explícito en batch2, v1 cerrado; productor SOLO conflicto
sin ganador en outbox/Sync existentes con hecho original. Recupera journal
anterior con índice14 y lote acotado; respuesta perdida repite metadata, no I/O.
Rechazo terminal no reenfile y health posterior conserva batch1. Corrupción/scope
falla explícitamente; rollback cubre último enqueue y todas reservas/cursores.

Listo para commit/push Desktop normal con docs/contexto. Guardar SHA/runID y
verificar CI propia antes de declarar remoto verde. Web/Mobile limpios; no
hardware/DB persistente ni servicio nuevo. Omisiones run_for con ganador y su
ingreso/runner siguen pendientes; ON indefinido/temporizada sin respuesta aún.
Siguiente tras checkpoint: integrar esas acciones en MISMO escritor y validación
original sin replay, con pruebas simuladas; no adelantar A19–A21. #27 OPEN.
Cuota última50%5h/28% semanal; consultar antes de push y parar <=10%.

## Suites de productor en vuelo — 2026-11-05

Pin local Web656c029/42066483787 SUCCESS;15 guards PASS3.236s,19 espejos PASS y
Mobile28 operaciones intactas. Productor6 focales PASS0.513s,23 con regresiones
PASS2.645s. Inflight Windows53286 y Linux30885, logs
.artifacts/conflict-producer-edge-{windows,linux}-final-20261105.log. Recoger
salidas antes de commit; aún no hay suite completa final del productor.

Consumidor/SDK/productor no publicados: payload2 usa categoría metadata explícita
outbox automation_omission_v2. Solo conflictos sin ganador desde journal original;
omisiones run_for con ganador aún pendientes. Plano/historia sin actuación física,
Core12/SQLite14 sin otra migration. Web/Mobile limpios; Core12b1554ed verde.
Pregunta ON indefinido/temporizada aún pendiente; no definirla por preselección.
Siguiente: recoger2 suites, docs/diff, commit/push autorizado y CI propia; luego
admisión run_for y omisiones con ganador en mismo escritor. #27 OPEN/A19 después.

## Productor de conflictos listo para suites finales — 2026-11-05

Seis pruebas nuevas de productor PASS0.513s: outbox original atómico, rollback
último enqueue, respuesta perdida/reinicio/catálogo eliminado, recuperación por
lotes del journal anterior, corrupción/scope y rechazo terminal sin reenviar.
Health posterior usa batch1; conflictos usan batch2/evento2/correlationNULL. No
commands ni autoridad inventados.23 focales con clases anteriores PASS2.645s.
HTTPS de prueba ya recorre los11 golden batches y verifica mismo TLS/bearer/URL/
idempotencia; no otra API. No cambios SQL/SQLite adicionales al Core12 publicado.
Pin local proveedor656c029/42066483787 SUCCESS, Core12b1554ed/42062889882 SUCCESS.
Ahora lanzar Windows/Linux completos y15 guards, guardar IDs/logs al devolver.
No commit/push todavía; fuente/fixtures SDK/productor locales. #27 OPEN.
Cuota última50%5h/28% semanal; pregunta ON indefinido/temporizada pendiente.

## Proveedor Web verde; productor de conflictos local — 2026-11-05

Web656c029f089fd275c968dda753e096b890e5bcde/42066483787 COMPLETED SUCCESS
exacto; Core12b1554ed/42062889882 también SUCCESS. Pin local Ecosystem a656c029
actualizado; ejecutar15 guards y19 espejos antes de publicar consumidor.

Productor LOCAL SIN COMMIT: automation_conflicts.py reconstruye hecho individual
con testigo determinista desde grupo/miembros originales; categoría outbox interna
automation_omission_v2 explicita versión, sin otra cola/worker/API. Resolver planner
enqueuea en MISMA transacción; Sync recupera vínculos antiguos sin outbox con
índice SQLite14 y límite existente. Mapper mantiene nombre/clases v1 por compat,
selecciona batch2/evento2 solo para ese tópico y deja legacy en1. Solo conflictos
sin ganador; omisiones temporizadas con ganador todavía no producidas.

Focales23 PASS2.645s (primeras2 fallas: DTO outbox no expone command_uuid;
corregidas mirando la columna real, sin ampliar DTO). Nueva prueba de rechazo
terminal/health en ejecución/recoger resultado; no suite completa tras productor
aún. Todo esto falta commit; no publicar SDK parcial ni activar run_for/runner.
Pregunta ON indefinido/temporizada sigue sin respuesta; cerrar esa mezcla.
Siguiente: test terminal, suites Edge finales y15 guards, docs/contexto/diff,
commit/push ordinario del consumidor/productor de conflictos y CI propia.
Sin hardware/DB persistente/servidor; #27 OPEN. Cuota última57%5h/29% semanal.

## Proveedor Web publicado — 2026-11-05

Web656c029f089fd275c968dda753e096b890e5bcde publicado origin/feature-valencia;
ls-remote coincide. CI nueva pendiente aparición/runID por SHA. Core12b1554ed/
42062889882 COMPLETED SUCCESS exacto; no usar su verde para Web. Web limpio.
SDK/contratos/guardas Desktop aún locales sin commit y pin713e67e antiguo;
esperar CI Web para fijar656c029 y ejecutar15 guards. Cuota57%5h/29% semanal.
Contexto post-push local para siguiente commit funcional, no push documental.
Siguiente: productor de conflictos desde resolución original en journal/outbox/
Sync existentes, con pruebas de reinicio/respuesta perdida sin I/O físico.
Omisiones temporizadas con ganador/ingreso run_for/runner siguen después; no
inventar ganador ni degradar v1. ON indefinido+temporizada pendiente de usuario.
#27 OPEN, A19–A21 después de Desktop offline; no DB persistente/hardware tocados.

## Core12 verde; previo a push Web — 2026-11-05

Core12 b1554ed7a082c5a6f1bd139897a1566a0bce08fd/42062889882 COMPLETED SUCCESS
exacto. Ya puede publicarse Web656c029f089fd275c968dda753e096b890e5bcde,
con pruebas finales700 Laravel/64 MariaDBLinux/14 nuevosWindows y775 SDK PASS.
La documentación Web del commit contiene alcance, límites y evidencia. Guardar
SHA remoto/runID luego, esperar CI Web y fijar pin antes de push SDK Desktop.
Pregunta async nueva sobre ON indefinido vs temporizada está pendiente; no afecta
registro/sync de los conflictos de duración ya aceptados. Mantener esa mezcla
cerrada hasta respuesta. No hay otros bloqueos funcionales sobre DEC-100 finita.
Sin hardware/DB real/servidor. #27 OPEN. Última cuota66%5h/31% semanal.

## Proveedor Web guardado localmente — 2026-11-05

Web656c029f089fd275c968dda753e096b890e5bcde creado en feature-valencia; repo
limpio. AÚN NO PUSH: esperar Core12b1554ed/42062889882 SUCCESS antes de publicar
ese consumidor. Pruebas700 Laravel/64 MariaDBLinux/14 nuevosWindows y775 SDK
finales ya PASS; no repetir sin cambios/fallo. V1 intacto;19 espejos correctos.
Después de Web push guardar SHA remoto/runID/CI, esperar verde, fijar su SHA en
Ecosystem y ejecutar15 guards antes de publicar SDK Desktop (aún local sin commit).
No productor, ingreso run_for o runner nuevos por este checkpoint. #27 OPEN.

## Proveedor Web listo para commit local — 2026-11-05

Pruebas finales cerradas: Laravel700/6136 PASS39.78s; perfilLinux64/521
PASS410.94s;14 nuevos MariaDBWindows159 PASS13.07s; Edge775 cada plataforma
PASS con omisiones previstas;19 espejos PASS/Mobile28 intactas. Proyección de
historial existente probada con error_message y duración originals incluso tras
editar regla. V1 no cambió (diff de rutas/módulos v1 vacío). Pint PASS.

Preparar commit Web con receptor/contratos/fixtures/harness/README/AGENTS SOLO;
Core12 b1554ed/42062889882 sigue IN_PROGRESS; NO hacer push del consumidor
Web antes de verde de ese proveedor. Guardar commit SHA local al crearlo y
publicar después con autorización ordinaria. Desktop SDK/pin guardas siguen
locales y dependen del Web nuevo publicado/verde. No flujo físico activo por
metadata ni mezclas ON indefinido/temporizada sin política. #27 OPEN.

## Proveedor y SDK temporizados verificados localmente — 2026-11-05

Web LOCAL SIN COMMIT: receptor, SDK PHP, fixtures/schema omisiónv2 y Sync2,
harness64 y README/AGENTS. Laravel final700/6136 PASS39.78s; MariaDBWindows14/159
PASS13.07s y perfilLinux64/521 PASS410.94s exit0 (solo cachePestreadonly warning).
La prueba extra del historial falló solo por orden de claves de la aserción;
corregido manteniendo shape/tipos y nueva suite completa final verde. Pint PASS.
13469/27595/44101/85981/28647/49775 recogidas; no tests locales en vuelo.
Logs .artifacts/timed-omission-{laravel-final-projection,mariadb-linux-final,
mariadb-windows,edge-windows-final,edge-linux-final}-20261105.log.

Desktop SDK LOCAL SIN COMMIT:775 enumeradas; Windows719 ejecutadas/56 skips
PASS109.387s; Linux765/10 skips PASS43.897s.19 espejos PASS/Mobile28 intactas.
Root espejo3 focales PASS0.618s; nueva guarda de proveedor/pin15th preparada,
pero NO ejecutar/publicar consumidor antes de pin Web nuevo con CI verde.
Pin actual713e67e aún antiguo, deliberadamente sin cambiar hasta proveedor listo.

Core12 SQL b1554ed/42062889882 en seguimiento, e90ce9c/42058623416 SUCCESS.
Preparar commit Web con README y pruebas; publicar SOLO después de CI Core12
SUCCESS, comprobar su CI, actualizar pin/guardas Desktop y publicar SDK. Productor
de conflicto/omisiones temporizadas/ingreso físico run_for/runner siguen pendientes.
No otra API/tabla/cola ni ACK ficticio. Cuota última66%5h/31% semanal. #27 OPEN.

## Core12 proveedor publicado — 2026-11-05

Desktop b1554ed7a082c5a6f1bd139897a1566a0bce08fd publicado origin/feature/db-v2;
ls-remote coincide. CI nueva Ecosystem42062889882 IN_PROGRESS para ese SHA; no atribuirle
verde de e90ce9c/42058623416 SUCCESS. Solo SQL fuente/verificadores/documentación
en ese commit. Receptor/SDK payload2/espejos/tests siguen locales SIN COMMIT.
Cuota70%5h/32% semanal. Contexto post-push local al próximo checkpoint normal,
no push documental. No DB persistente/Jetson/servidor tocado; #27 OPEN.
Siguiente: Laravel/Edge completos, perfilAllLinux y contratos finales, proveedor
Web/CI y después pin/consumidor. Productor/ingreso run_for/runner pendientes.

## Core12 SQL listo para checkpoint separado — 2026-11-05

Solo SQL fuente/verificadores/documentación entran al próximo commit/push:
CHECK payload_version2 exclusivamente para omisión; seed/default/fresh12;
25 fresh/upgrade11,27 autoridad,35 rechazos,24 omisionesv1 y45 registro local
PASS en DB efímeras, originales preservados. Primer error de version_key largo
corregido a core-v12-timed-omissions; no columna ampliada. Sin DB real tocada.

Los SDK/espejos/receptor/tests Web payload2 siguen LOCALES SIN COMMIT y se
excluyen de ese checkpoint SQL. NO publicar consumidor con proveedor viejo.
Pin Ecosystem permanece Web713e67e compatible con Core12/omisión v1; CI del
checkpoint SQL comprobará exactamente ese HEAD, sin archivos WIP de SDK.
35 receptor focal/557 PASS;18 SDK Python PASS;25 contrato/API PHP520 PASS.
14 MariaDBWindows nuevos/159 PASS13.07s. Receptor aún necesita perfilAllLinux,
Laravel/Edge completos, drift/fixtures y docs antes de proveedor Web/CI/pin.
CI e90ce9c/42058623416 SUCCESS exacto. Cuota72%5h/32% semanal última.
Siguiente: publicar SOLO Core12 probado, guardar SHA/CI, continuar proveedor
local y finalmente SDK/productor. No comando/ACK ficticio; #27 OPEN/A19 después.

## Proveedor temporizado local en verificación — 2026-11-05

CI e90ce9cc03751f2a6c4471653a4ed98470a3fceb/42058623416 COMPLETED SUCCESS
exacto. Nuevo trabajo SIN COMMIT en Web y Desktop (no pin publicado aún):
Core12 CHECK cerrado y receptor Web payload2 en Sync existente; proyección
run_for skipped sin comando propio/ACK, sin ganador para duration_conflict.
Con ganador valida registro v2/v3/autoridad/ocurrencia originales; sin ganador
valida versión conocida y coherencia del testigo declarado por Edge, no un
archivo central inexistente de definiciones históricas. Diseño aclara ese límite.

Core12 fresh/upgrade11:25 PASS. Cadena autoridad27/rechazos35/omisiones v1 24/
v2 25 PASS; local-registration45 PASS.7121/68271/23566 terminadas exit0; logs
.artifacts/timed-omission-core*. Primer fallo version_key largo corregido sin
ampliar columna; clave core-v12-timed-omissions. No DB persistente tocada.
Receptor focal35/557 PASS2.56s; primeras2 fallas fueron fixtures (LED ausente y
baseline outbox2), corregidas sin relajar código/validadores. Logs api-focused*.

Contrato Python/PHP y7 válidos/71 negativos espejados. Sync2 schema/11 batches
LOCAL ampliados explícitamente para evento payload2; v1 untouched. SDK Python
acepta2 explícito, mapper/outbox todavía no PRODUCEN payload2. Falta verificar
nuevos headers, suite Laravel/Edge finales, concurrencia MariaDB v2 y rollback,
Pint/contratos API y pin proveedor antes de publicar consumidor. Productor de
conflictos/omisiones temporizadas aún pendiente, igual que ingreso/runner run_for.
No SQL/SDK/newcontract parcial en push. #27 OPEN; A19–A21 siguen después de Desktop.

## Payload temporizado puro/Core12 en preparación — 2026-11-05

LOCAL SIN COMMIT: automation_omission_v2.py y PHP TimedAutomationOmission,
espejos automation-omission/v2 con7 válidos/71 negativos y schema cerrado.
12 Python PASS0.021s;12 PHP/354 aserciones PASS0.55s con compatibilidadv1.
NO activados en SyncBatch/receptor/mapper. Diseño concreto en
DESKTOP_TIMED_OMISSION_SYNC_DESIGN.md. Misma batch2, evento omisión payload2;
conflicto usa testigo de distinta duración y correlation NULL, no ganador/ACK.

Core12 LOCAL cambia SOLO CHECK de payload_version de evento (2 exclusivamente
omisión); seed/fresh/default12 y upgrade012, scripts históricos adaptados.
Primer verificador falló porque version_key excedía VARCHAR32; corregido a
core-v12-timed-omissions sin ampliar columna.82007 terminó exit1, contenedor
propio limpiado. Falta repetir y verificar toda cadena fresh/upgrades; logs
.artifacts/timed-omission-core12-20261105.log. NO DB persistente modificada.

Hallazgo auditado: Core no archiva todas las definiciones de calendario previas.
Para conflicto sin ganador, acción/hash/versiones originales son hechos del
Edge autenticado, no prueba central de versión vieja rehashada. No prometer
esa comprobación; validar identidades/techo de versión/scope/coherencia y conservar
originales. Con ganador comprobar registro/autoridad inmutables. No otra tabla
histórica para este corte. Receptor aún NO implementado, admisión run_for cerrada.
CI e90ce9c/42058623416 en seguimiento; no heredar verde del padre. Cuota85%5h/
34% semanal última. Siguiente: pruebas Core12, receptor payload2 transaccional,
PHP/MariaDB/Edge contratos y proveedor antes de consumidor. #27 OPEN.

## DEC-100 local publicada — 2026-11-05

Desktop e90ce9cc03751f2a6c4471653a4ed98470a3fceb publicado origin/feature/db-v2;
ls-remote coincide. CI propia Ecosystem42058623416 IN_PROGRESS para ese SHA; no
atribuir verde de0177a5f/42017417029. Suite768/plataforma y14 guards PASS; no tests
locales en vuelo. Contexto post-push queda local para siguiente checkpoint normal.
Cuota90%5h/35% semanal; sin pausa manual, decisiones funcionales ya registradas.
Siguiente: diseño/contrato de historia temporizada explícita en Sync existente,
Core temporal y proveedor Web antes del consumidor. No activar admisión run_for,
crear ganador ficticio o publicar payload desconocido con mapper v1. #27 OPEN.

## DEC-100 local verificada; previo a publicación — 2026-11-05

Selector y resolución durable sin ganador completos localmente;23 casos nuevos
(10 puros/12 transaccionales/1 guarda física simulada). Suite final768 por
plataforma PASS: Windows712 ejecutadas/56 skips83.743s; Linux758 ejecutadas/
10 skips29.535s. Logs .artifacts/calendar-duration-edge-{windows,linux}-20261105.log.
Sesiones38431/3296 recogidas exit0; no tests locales en vuelo. Compile importado
por toda suite y diff --check PASS. No ampliación de timeouts ni validadores.

Mismo journal/reservas/cursores y coordinador: rollback de cualquier frontera,
identidad/fecha originales tras editar/pausar/reiniciar, compromisos por miembro,
rechazo de catálogo tardío antes de primer byte. Sin comando/ACK/outbox para
conflicto. Selector histórico v1 intacto, versionesCore11/SQLite14 intactas.
Admisión run_for/runner aún cerrados; conflicto central y UI siguen pendientes.
Mezcla ON indefinido/temporizada sin OFF no tiene política y se rechaza en nuevo
selector. No interpretar esta preparación como offline físico terminado.

Contexto/matriz/diseño preliminar preview del checkpoint0177a5f incorporados a
esta unidad funcional, no push documental separado. Publicar Desktop normal con
contexto; guardar SHA/CI propia y verificarla sin usar verde de0177a5f. Luego
preparar historia temporizada explícita (sin ganador ficticio) en Sync existente,
proveedor/Core temporal primero y consumidor después. Cuota91%5h/35% semanal.
Sin hardware/DB persistente/servidor; #27 OPEN; A19–A21 después de Desktop offline.

## Arbitraje temporizado local en pruebas — 2026-11-05

DEC-100 registrada; selector puro nuevo cubre OFF sobre temporizada, duraciones
iguales coalescidas y distintas sin ganador. Selector histórico set_state/v1 no
cambió. Planner puede resolver grupo sin ganador en MISMA transacción: reservas,
cursores y grupo+compromisos de pertenencia por hash en journal; ninguna tabla,
migración, outbox, comando o ACK. Lectura verifica snapshots originales y los
links; reinicio/pausa/edición no reabre. Guarda de coordinador set_state impide
admitir un catálogo tardío del mismo grupo resuelto. No runtime compuesto ni
admisión run_for activada; conflicto central/visibilidad UI siguen pendientes.

Focales41 PASS5.761s y guarda física tardía1 PASS0.226s. Nuevos dos casos de
pertenencia corrupta/mezcla indefinida aún por ejecutar. Primeras focales fallaron
por acceso a hash no expuesto en DTO y fixtures incorrectos (tabla commands,
disabled feed, versión sin incrementar); corregidos sin relajar validadores.
Logs .artifacts/calendar-duration-focused*. Código nuevo SIN COMMIT; contexto/
matriz/diseño preview anteriores conservados. Siguiente: suite final Windows y
Linux, diff/contexto, commit/push ordinario; luego contrato de historia sin ganador
antes de activar runner/temporizadas. No omisión v1 con ganador ficticio ni
publicación de evento desconocido. Cuota última93%5h/35% semanal. #27 OPEN.

## DEC-100 recibida; trabajo reanudado — 2026-11-05

Usuario respondió explícitamente a AMBAS preguntas: omitir las activaciones de
duración distinta y registrar el conflicto; OFF prevalece sobre temporizada y
no ejecutar lo omitido después. DEC-100 registrada. Ya NO falta esa respuesta.
Cuota real100%5h/36% semanal al reanudar; sin pausa manual. HEAD0177a5f/CI
42017417029 SUCCESS. Contexto/matriz/diseño preview locales anteriores conservados.
Siguiente: selector puro de acciones reversibles, resolución durable sin ganador
en planner/journal existentes, pruebas de atomicidad/reinicio y luego historial
central/admisión temporizada original. No omisión v1 con ganador ficticio.
Mezcla ON indefinido/temporizada sin OFF aún no definida: mantenerla cerrada, no
introducir política implícita. Sin hardware/DB real ni A19–A21. #27 OPEN.

## Checkpoint confirmado; espera de elección funcional — 2026-11-05 05:34 MX

Desktop HEAD/origin0177a5fc672cd5c3da37c01ec0f0756d6764dcb4; Ecosystem
42017417029 COMPLETED SUCCESS exacto (17m55s), incluido fixture nativo GStreamer,
espina de integración y upload de evidencia. Watch33614 terminó exit0; log local
.artifacts/camera-ci-42017417029-watch-20261105.log. No tests/watch/containers
propios en vuelo. Padre6cf70e3/42013219551 también SUCCESS.
Suite Edge745 por plataforma PASS (Windows689/56 skips, Linux735/10 skips),
11 casos de cámara (10 fake/1 nativo) PASS y14 guards PASS. Solo captura opcional
preparada: nada real en Jetson, DB persistente, servidor, camera CLI o hardware.

Cambios locales restantes SOLO contexto/diseño: CURRENT_STATE.md,
DESKTOP_ACCEPTANCE_MATRIX.md y nuevo DESKTOP_LOCAL_PREVIEW_INTEGRATION_DESIGN.md.
Guardarlos para próximo commit funcional; no push documental en bucle. Web/Mobile
limpios, sin cambios en este tramo. Releer Git al reanudar y preservar esos archivos.

Falta respuesta funcional del usuario a pregunta async reenviada: dos calendarios
mismo actuador/mismo instante,30s y60s: omitir ambos (recomendado) / duración menor /
mayor; propuesta OFF sobre temporizado y omisiones sin replay. No hubo respuesta;
no inferirla de «continúa», del paso del tiempo o de la preselección. A17 físico
sigue cerrado para run_for; historia v3 ya publicada/verde no lo habilita.
Próximo tras respuesta: registrar decisión exacta, diseñar/probar arbitraje/admisión
run_for en owner existente con autoridad original y recuperación sin replay.
A15 preview auth/transporte/decoder/composición/WHIP/HIL sigue pendiente; auditoría
y diseño preliminar local listos para revisar antes de implementar contrato.
#27 OPEN y A19–A21 después del offline Desktop. No pausa manual activa: checkpoint
por información funcional necesaria, no por agotar cuota. Última lectura13%5h/
36% semanal; volver a consultar al continuar y parar si cualquiera <=10%.

## Revisión de enlace local de cámara — 2026-11-05

0177a5f/42017417029 IN_PROGRESS; paso nativo GStreamer SUCCESS en GitHub,
espina completa aún pendiente. No atribuir éxito final antes de consultarlo.
Auditoría: LocalRecoveryAccess.authorize_read liga token a channel generado por
servidor y generación de credencial; EOF/logout/reset revocan. Contrato IPC v1/v2
cerrado, respuesta32KiB, sin operaciones media. CameraRuntime/LocalPreview son
ports en proceso de cámara aislado; camera_main solo check-config/self-test.
No transportar media por snapshot ni reutilizar un token en otra conexión;
no aumentar límites v1/v2 ni componer captura dentro del owner físico.
La integración exige diseño acotado/versionado de auth/transporte/decoder con
ese límite de proceso, no solo conectar el adaptador al widget. No se añadió
un socket/credencial/worker ni se habilitó hardware durante esta auditoría.
Diseño preliminar LOCAL en DESKTOP_LOCAL_PREVIEW_INTEGRATION_DESIGN.md: reuse
auth/channel, aislamiento de cámara y RGBFrame/LatestFrame existentes; sin
contrato/puente/framing/decoder implementados ni activación. No es aprobación
de un contrato nuevo; fijar límites/versionado antes de implementar.
Matriz A15/A17 actualizada LOCAL para el próximo checkpoint funcional; no otro
push documental. Pregunta funcional reenviada con ejemplo30s/60s y tres opciones,
sin respuesta recibida ni decisión por defecto.
El siguiente desarrollo físico de A17 sigue bloqueado por la elección funcional
pendiente: dos run_for simultáneos con duraciones distintas (omitir ambas / menor /
mayor); no tratar «continúa» ni la opción preseleccionada como respuesta exacta.
A19–A21 siguen después del offline Desktop. #27 OPEN.

## Captura opcional publicada — 2026-11-05

Desktop0177a5fc672cd5c3da37c01ec0f0756d6764dcb4 publicado en origin/feature/db-v2;
ls-remote coincide. CI nueva Ecosystem42017417029 IN_PROGRESS para ese SHA; comprobar resultado.
Padre6cf70e3/42013219551 SUCCESS no acredita este commit. Suite745/plataforma,
11 casos (10 fake/1 nativo) y14 guards PASS; no operaciones locales en vuelo.
Contexto post-push local para siguiente commit funcional, no push documental.
Última cuota18%5h/37% semanal. Sin captura/DB persistente/Jetson/servidor; #27 OPEN.
Siguiente: revisar integración preview/auth local existente mientras corre CI.
Pregunta sobre conflictos temporizados aún pendiente, no implementar dependiente.

## Captura opcional verificada, previo a publicación — 2026-11-05

Adaptador GStreamer diferido en CaptureDevice existente, sin composición ni
hardware: MJPEG720p30→H264 software, appsink1,2MiB/2s, timestamps segmento/clock,
cancelación repetida drenada y cierre fallido conservado para limpieza.
Diez casos fake más uno nativo PASS11/1.465s con vídeo sintético GStreamer1.20
Ubuntu22.04 readonly/sin red/dispositivos. Script reproducible incorporado al
workflow Ecosystem existente (no otro servicio/workflow). Documentación:
DESKTOP_GSTREAMER_CAPTURE.md y DESKTOP_LOCAL_CAMERA_FANOUT.md.
Suite Edge745 enumeradas: Windows689 ejecutadas/56 skips PASS85.242s;
Linux735 ejecutadas/10 skips PASS21.582s. Logs .artifacts/camera-edge-* y
camera-gst120-native-final-20261105.log. No pruebas locales en vuelo:8864/79792 recogidas con exit0.
Web/Mobile intactos; Core11/SQLite14 intactos. Pregunta temporizada pendiente;
no admisión/arbitraje dependiente. Preview auth/transporte/decoder/WHIP y HIL
continúan pendientes. CI padre6cf70e3/42013219551 SUCCESS exacto, no del nuevo SHA.
Cuota22%5h/38% semanal. Próximo: commit/push normal y verificar CI propia; luego
revisar enlace preview con sesión local existente. #27 OPEN, A19 después.

## Cámara opcional en preparación — 2026-11-05

CI Desktop6cf70e302381b7a0602647323d2201be43297072 /42013219551 SUCCESS
exacto. Adaptador nuevo camera/gstreamer_capture.py y test_camera_gstreamer.py
SIN COMMIT: captura diferida, camino explícito, MJPEG720p30→H264 por software,
cola appsink1, tamaño/edad acotados y cancelación drenada. No compuesto a CLI,
auth/preview/WHIP; no abrir cámara real. Nueve pruebas fake PASS/una nativa skip.
Imagen efímera hydrobox-camera-gst120-20261105:local construida y etiqueta propia
confirmada; falta ejecutar fixture GStreamer1.20 con videotestsrc (sin dispositivos).
Logs .artifacts/camera-gst120-*. El build terminó, ya no está en vuelo.
Pregunta de arbitraje temporizado pendiente; NO activar admisión dependiente.
Siguiente: verificar fixture nativo, revisar cierre/timestamps, suite Edge y docs.
Cuota24%5h/38% semanal; guardar antes de push, parar <=10%. #27 OPEN/A19 después.

## Publicación consumidor temporizado v3 — 2026-11-05

Desktop6cf70e302381b7a0602647323d2201be43297072 publicado origin/feature/db-v2;
ls-remote coincide. CI nueva pendiente de aparición tras consulta inmediata;
obtenerrunID por SHA. No atribuirle verde de3be28d3/42007216320 SUCCESS.
Web713e67e/42012601410 SUCCESS y pininmutable actualizado. Cuota34%5h/40% semanal.
Todo código v3 publicado; únicamente este contexto post-push queda local para
próximo checkpoint normal. No otra migration Core11/SQLite14, ni hardware/DB real.

Pregunta de arbitraje temporizado sigue pendiente (omitir ambas / menor / mayor,
y OFF vence temporal). No activar admisión física dependiente antes de respuesta.
Mientras CI se verifica, se puede auditar criterio Desktop A15/cámara existente
sin ejecutar captura ni configurar Jetson; no adelantar A19–A21. #27 OPEN.

## CI proveedora v3 confirmada — 2026-11-05

Web713e67e91239fb189c09a3ae6d40fe0e0989417c / Web baseline42012601410
COMPLETED SUCCESS exacto. Consumidor Desktop fija ese proveedor y conserva v1/v2.
Listo para commit/push normal con contexto y pruebas arriba; guardar SHA/runID
luego. Pregunta funcional pendiente impide admisión/arbitraje físicos, no este
checkpoint de historia. Core11/SQLite14 sin otra migration. No hardware/DB real.

## Consumidor temporizado v3 listo para checkpoint — 2026-11-05

Pin local Web713e67e91239fb189c09a3ae6d40fe0e0989417c;14 root guards PASS2.375s,
17 comprobaciones espejo PASS. Suite Edge734 cada plataforma y Laravel679
finales PASS; MariaDBLinux50/362 yWindows11/109 PASS. Detalle/logs abajo y en
DESKTOP_TIMED_CALENDAR_FACT_SYNC.md. No tareas de prueba locales pendientes.

Nuevo consumidor usa misma cola/SDK, conservando historia tras reiniciar y al
fallar escritura de recibo;0 intentos físicos. La admisiónrun_for sigue cerrada,
con prueba explícita sender/sesión sin llamadas. Pregunta funcional pendiente.
Preparar commit normal/contexto; esperar CI propia de Web713e67e antes del push.
No usar verde de d8e6cbd. Sin migraciones reales/otra arquitectura/hardware.

## Publicación proveedor temporizado v3 — 2026-11-05

Web713e67e91239fb189c09a3ae6d40fe0e0989417c publicado origin/feature-valencia,
ls-remote coincide. CI nueva aún no aparece en consulta inmediata; obtener runID
por SHA exacto y no atribuirle verde de d8e6cbd. Web quedó limpio. Cuota37%5h/40%
semanal. Desktop consumidor v3 todavía local sin commit/push; guardar pin a713e67e
y guardas antes de publicarlo, tras comprobar CI proveedora. No pruebas locales
en vuelo. La elección de arbitraje físico sigue pendiente; transporte de historia
no decide ni admite órdenes. Nada de hardware/DB persistente/servidor tocado.

## Checkpoint previo a proveedor temporizado v3 — 2026-11-05

Unidad datos v3 terminada/verificada localmente (sin admisión/arbitraje físicos):
Laravel679/5621 PASS36.17s; MariaDB Windows11/109 PASS13.71s y LinuxAll50/362
PASS277.00s con mismos límites y concurrencia real. Linux solo warning de cache
Pest readonly, exit0. Edge734 enumeradas cada plataforma: Windows679 ejecutadas/
55 skips PASS103.753s; Linux725 ejecutadas/9 skips PASS38.845s. Python33 focales
PASS1.342s;17 verificaciones espejo, Mobile28 operaciones y13 guards previos PASS.
Pint/diff checks PASS. No pruebas en vuelo; logs .artifacts/timed-calendar-*.

Orden próximo: publicar Web con su README/contexto, guardar SHA/runID y comprobar
su CI; actualizar pin/guarda v3 Desktop a ese SHA, publicar consumidor con contexto
normal. No atribuir verde de d8e6cbd al nuevo proveedor. FuenteCore11/SQLite14 sin
otra migración. Pregunta de conflicto temporizado aún pendiente; NO implementar
selección ni admisión física hasta respuesta. No hardware/DB real/servidor tocados.
Cuota última38%5h/40% semanal. No pausa manual; autorización ordinaria DEC-099.

## Hechos temporizados completos localmente; pruebas en vuelo — 2026-11-05

Receptor Webv3 y consumidor Edge de METADATA implementados en mismo flujo:
Core11 sin otra migración, SQLite14 sin cambio; duración/definición originales,
registro/autoridad y recibos. submit_calendar aún rechaza run_for antes de tocar
sender/sesión; metadata no admite I/O. Prueba específica tras reiniciar:0 intentos
físicos y mocks sin llamadas. Python33 focales PASS1.342s; se corrigió solo una
aserción de fixture FakeCentralApi (la lista guarda registro directo, no wrapper).

Documento DESKTOP_TIMED_CALENDAR_FACT_SYNC.md creado; espejos v3 añadidos al
guard (17 comprobaciones), futura ruta CI y tests. Pregunta de arbitraje temporizado
sigue sin respuesta; no asumir opción predeterminada. Código nuevo SIN COMMIT.

En vuelo: Laravel session54548, MariaDB Linux perfilAll session61240, EdgeWindows
session67271 y Linux nativo session54945. Logs .artifacts/timed-calendar-*-20261105.log,
tar nativo incluye services/ tracked y archivos v3 nuevos explícitos. MariaDBWindows
11/109 PASS13.71s; API/OpenAPI48/1579 PASS1.98s. Leer resultados antes de publicar.
Cuota última41%5h/41% semanal. Provider set_state3be28d3 CI42007216320 SUCCESS.

## Productor set_state con CI confirmada; v3 en preparación — 2026-11-05

Desktop3be28d3ab30cd261a2e1b8d1d3e1061401c35579 / Ecosystem42007216320
COMPLETED SUCCESS exacto. Proveedores previos Core117ed3178/42002982303 y
Webd8e6cbd/42003117571 también SUCCESS. No CI en vuelo de esos commits.

Web LOCAL ya recibe hechos v3 temporizados explícitos en MISMA ruta/registro:
duration_ms en comando pendiente y segundos lógicos enteros en ejecución
histórica; sin MQTT/feed/estado/ACK físicos. V1/v2 cerrados. Sin migración Core
adicional, usa columnas Core11 existentes. API/OpenAPI/contratos48/1579 PASS1.98s;
MariaDB11/109 PASS13.71s Windows, incluidos dos writers iguales/conflictivos para
v2 yv3, rollback último write y duración/precisión. Pendientes suite Laravel
completa/Linux y revisión antes de publicar. Nuevo código Web/Desktop SIN COMMIT.

La pregunta funcional sigue PENDIENTE: dos temporizadas con duración distinta
mismo actuador/instante (omitir ambas / menor / mayor) y OFF vence temporizada.
No implementar decisiones físicas dependientes sin respuesta. Datos/calibración
provisionales nunca se copian. Se puede completar transporte/store de HECHOS con
misma autoridad/registro original; metadata sola continúa sin admisión física.
Cuota última45%5h/41% semanal; consultar antes del siguiente bloque costoso/push.

## Siguiente unidad local: hechos temporizados v3 — 2026-11-05

Publicación anterior3be28d3 / Ecosystem42007216320 aún pendiente; consultar SHA
exacto. Webd8e6cbd /42003117571 y Core117ed3178 /42002982303 SUCCESS.

Auditoría confirma run_for para fan/water_pump/led_lamp ya pertenece a Automation
v1 aceptada; dosificadoras EXIGEN nutrient_dose/calibración (no temporizadores
provisionales de services/dosing_service.py). La entrada actual Edge/Web v2
solo admite set_state. Preparado LOCAL purov3 con duration_ms entero múltiplo1000,
1000..86400000, mismo actor/autoridad/UUID originales; formato v1/v2 cerrado.
Métodos nuevos validate_timed_registration/validateTimed, hashes/recibos y fixtures
espejo tres positivos/36 mutaciones. Python17 focales PASS0.042s, PHP29/280 PASS
1.83s, incluido endpoint actual que TODAVÍA rechaza v3. No SQL/ruta/dispatch v3
activados por esta preparación. Cambios nuevos Web/Desktop SIN COMMIT.

Pregunta funcional PENDIENTE enviada por request_user_input_async: al coincidir
Apagar con temporizada se propuso que gane Apagar; si coinciden dos temporizadas
con duraciones diferentes, opciones omitir ambas y avisar / más corta / más larga.
Ninguna opción es respuesta o autorización por defecto. No implementar arbitraje
ni admisión física dependientes de esa elección hasta respuesta explícita.
Mientras tanto se puede completar receptor de hechos históricos v3 en MISMA API,
almacenando duration_ms/duration_seconds en columnas ya existentes, sin despachar.
Eso es independiente de elegir el ganador: historia no es control físico.
No ampliar Smart Rules ni dosificación ni inventar calibración/hardware.

## Publicación consumidor y productor — 2026-11-05

Desktop origin/feature/db-v2 confirmado por ls-remote:
3be28d3ab30cd261a2e1b8d1d3e1061401c35579 (productor original / SQLite14),
incluye b8ef3e2eecb667aa4e5a8de3a3f169915c808334 (sobres v2/pin Web).
Push autorizado DEC-099, sin force. No hubo cambios adicionales en Web/Mobile.
CI nueva Ecosystem42007216320 IN_PROGRESS sobre SHA3be28d3 exacto.
No atribuirle verde del proveedor Core117ed3178/42002982303 SUCCESS.
Webd8e6cbd/42003117571 SUCCESS. Cuota real57%5h/43% semanal.

Todo código de esta unidad publicado; solo este contexto post-push quedará local
para el próximo checkpoint normal. Suites724 por plataforma PASS (Windows55 skips,
Linux9),13 guards y15 comprobaciones espejo PASS; detalles/logs abajo. Sin tareas
locales de test en vuelo. Siguiente: verificar CI y auditar acciones de calendarios/
composición/retiro legacy antes de modificar runtime. #27 abierta, A19–A21 después.
Ninguna DB persistente/hardware/Jetson/servidor alterados; Core11/SQLite14 canónicos.

## Checkpoint final previo a push consumidor/productor — 2026-11-05

Proveedores confirmados SUCCESS sobre SHA exactos: Core117ed31785043ea7400a734e0939642606c636e714
/Ecosystem42002982303 y Webd8e6cbdea8f960e9362d32bc42b67810dabad374
/Web baseline42003117571. Pin Desktop ya fija ese Web en b8ef3e2 local.

Productor terminado/verificado localmente con mismo owner/outbox/Sync/HTTPS,
originales/recibos y selección v2 solo para lotes con omisiones. Índice SQLite14
sin cambios de datos/tablas/columnas. Suites finales724 enumeradas cada plataforma:
Windows669 ejecutadas/55 skips PASS88.691s; Linux715 ejecutadas/9 skips PASS34.562s.
Incluyen6 pruebas nuevas de publicación,1 HTTPS v2,3 índice/upgrade/rollback más
contratos;13 root guards PASS2.193s y15 espejos/Mobile28 operaciones PASS.
Logs finales .artifacts/omission-edge14-{windows,linux}-20261105.log. Las primeras
fixtures/paquete fallidos se conservaron aparte y se corrigieron sin cambiar las
protecciones. No suites en vuelo. Docstrings solo aclaran versión; compile/diff final.

Publicar b8ef3e2 (sobres/pin) junto al nuevo commit productor para una sola CI
sobre punta, sin atribuir CI individual a b8. Guardar SHA remoto/runID inmediatamente.
Siguiente: comprobar esa CI, auditar pendientes de calendarios/runner según diseño,
sin adelantar A19–A21. #27/Fase31 sigue OPEN. No hardware ni DB persistente tocados.

## Ajuste de fixtures y reejecución final — 2026-11-05

Primeras suites14:724 enumeradas Windows83.915s, Linux29.122s; fallo compartido
solo en fixture de versión futura que aún insertaba14. Corregida para usar
SCHEMA_VERSION+1 (sin relajar guarda). Linux además tenía9 errores de empaquetado:
tar omitió servicios/local_read_client.py y otros clientes IPC. Se rehízo usando
services/ tracked completo; ninguna protección/timeout cambiados. Logs iniciales
preservados como omission-edge14-{windows,linux}-initial-20261105.log.

Ahora en vuelo Windows session46528 y Linux nativo session4015; mismos logs
finales omission-edge14-{windows,linux}-20261105.log/tar. No afirmar PASS aún.
Documento de implementación DESKTOP_CALENDAR_OMISSION_PUBLICATION.md creado;
prueba de índice ahora inspecciona EXPLAIN de la consulta REAL trazada, no copiaSQL.
Productor y SQLite14 siguen SIN COMMIT, b8ef3e2 local sin push. Web limpio/CI verde;
Core11 CI42002982303 pendiente. Cuota real más reciente62%5h/44% semanal.

## Productor de omisiones en worktree — 2026-11-05 (aún sin commit)

Desktop HEAD localb8ef3e2eecb667aa4e5a8de3a3f169915c808334; origin7ed3178.
Webd8e6cbd publicado y CI42003117571 SUCCESS; Core CI42002982303 aún IN_PROGRESS.
B8 contiene contratos/pin, NO productor. Cambios posteriores locales: helper
original_omission, enqueue dentro de admisión owner, recuperación acotada desde
journal en mismo flush, enlace de outbox al ganador para filtro existente antes
de LIMIT, mapper/HTTPS seleccionan v2 SOLO si incluye omisión. V1 intacto.
No runner nuevo, tabla, cola o worker ni replay físico. Registro/autoridad deben
tener recibos originales antes de publicar; dependencias rechazadas permanecen
locales y salud independiente drena. Corrupción explícita falla antes de HTTP.

Pruebas antes de índice: suite Edge721 enumeradas PASS75.949s Windows
(666 ejecutadas/55 skips),29 focales HTTPS/omisión PASS2.280s. Primera prueba
Windows sin escalación quedó sin salida: identificados/cerrados solo procesos
propios; repetición autorizada7 arbitraje PASS1.894s. Error de invocación de
paquete tests desde raíz Desktop se corrigió usando cwd edge; no fallo funcional.

Auditoría detectó que recuperación por event_type podía recorrer telemetría vieja.
Se añade migración SQLite14 SOLO índice journal(event_type,id), sin tablas/columnas
ni cambio de datos. Esto revisa la hipótesis de que no haría falta versión SQLite;
es adición de rendimiento concreta, no otra arquitectura. Upgrade13→14 con
rollback/fresh/EXPLAIN y regresiones30 focales PASS3.252s. Expected schema actuales
actualizados a14; fixtures históricos preservan versiones originales con patch.

En vuelo: suite final Windows session22970, Linux nativo session64671; logs
.artifacts/omission-edge14-{windows,linux}-20261105.log, tar congelado
.artifacts/omission-edge-native14-20261105.tar. No dar PASS hasta leer resultados.
Sin cambios Web/Mobile; ninguna DB persistente/Jetson/servidor/hardware tocados.
Luego revisar diff/contexto y agrupar consumidor b8+productor en un push normal
si proveedores están verdes y todos los checks pasan; evitar CI repetida innecesaria.
Cuota última68%5h/45% semanal, consultar de nuevo antes del siguiente bloque/push.

## Consumidor de sobres v2 listo localmente — 2026-11-05

Pin local Webd8e6cbd,13 root guards PASS, contratos Python11 en ambas plataformas
PASS y15 comprobaciones espejo. No transporte/productor nuevo por este commit.
Auditoría concreta del productor guardada al final del diseño: mismo mapper,
helper dentro del owner, enlace outbox al ganador para reutilizar dependencia
antes de LIMIT, recuperación acotada del journal; sin nueva tabla/cola/worker.
Core CI sigue pendiente; Web42003117571 SUCCESS. Esperar resultado real Core11
para publicar este consumidor. Continuar después con implementación del productor.

## CI receptor confirmada — 2026-11-05

Webd8e6cbdea8f960e9362d32bc42b67810dabad374 / Web baseline42003117571
COMPLETED SUCCESS sobre SHA exacto. Core117ed3178 / Ecosystem42002982303 aún
IN_PROGRESS. Desktop pin local apunta a d8e6cbd;13 root guards PASS2.250s,
15 comprobaciones espejo y Mobile28 operaciones intactas. Falta publicar ese
consumidor tras comprobar Core11, luego productor ordenado de omisiones.

## Publicación receptor Web — 2026-11-05

Webd8e6cbdea8f960e9362d32bc42b67810dabad374 publicado origin/feature-valencia;
ls-remote coincide. CI Web nueva pendiente de aparición tras push inmediato.
Core117ed3178 tiene Ecosystem42002982303 IN_PROGRESS sobre SHA exacto. No
atribuirles CI verdes de sus padres. Web limpio tras commit. Próximo: preparar
pin Desktop a d8e6cbd y verificar guarda/espejos; comprobar CI proveedores antes
de publicar consumidor. Después productor de omisiones original en Sync existente.
Cuota76%5h/46% semanal; no pausa manual ni migración real/hardware.

## Publicación Core11 — 2026-11-05

Desktop7ed31785043ea7400a734e0939642606c636e714 publicado en origin/feature/db-v2;
ls-remote coincide. Solo SQL/guardas/contexto en ese commit; consumidor Python y
receptor Web continúan locales. CI nueva todavía no aparece en listado inmediato
tras push; NO atribuirle verde de3ac352a. Consultar SHA exacto/guardar runID luego.
Cuota76%5h/46% semanal. Siguiente: publicar receptor Web verificado, luego fijar
proveedor y contratos Desktop; no productor/runtime ni migración real.

## Checkpoint previo a publicación Core11 — 2026-11-05

Core11 terminado localmente: únicamente dos CHECK ampliados,34 tablas/columnas
intactas y versionado/migration011 explícitos. Fresh/upgrade Core10:24 checks PASS;
regresión registro fresh/upgradev7:45 PASS; autoridad fresh/upgradev8:27 PASS;
rechazos fresh/upgradev9:35 PASS. Logs .artifacts/omission-*-20261105.log.
Todo contra contenedores propios efímeros; ninguna DB persistente migrada.

Orden de publicación aprobado por DEC-099:1) Desktop SOLO Core11/SQL/contexto,
con CI usando Webe09eb87 anterior;2) receptor Web;3) contratos Python/mirrors y
pin proveedor Desktop. El código receptor y consumidor ya está en worktrees pero
queda FUERA del primer commit SQL. No confundirlo con fuente publicada o runtime.

Receptor local en misma API/ingesta, batchv2 namespace propio y v1 intacto:
suite Laravel670/5509 PASS50.03s; API focal45/338 PASS3.28s; OpenAPI/contratos
final36/1406 PASS1.26s; MariaDB Windows6 nuevas/59 PASS5.19s y Linux44/298 PASS
265.18s (perfil All con previas). Concurrencia real duplicado/conflicto, rollback
final, cuerpos originales, regla editada/baja y autoridad posterior verificados.
Linux Pest solo advierte cache readonly, exit0. Python11 contratos v1/v2 PASS
0.032s Windows/0.022s Linux nativo; root12 guards y15 verificaciones espejo PASS,
Mobile28 operaciones intactas. Pint/diff checks PASS. Productor/runner inactivos.

Faltan: commits/push/CI de cada SHA, pin proveedor y guarda explícita de receptor
v2 antes de publicar consumidor; después productor original ordenado, no replay.
#27/Fase31 OPEN; A19–A21 después de Desktop. No pausa manual, push ordinario
ya autorizado. Ningún hardware/Jetson/servidor/deploy ni base real alterados.

## Reanudación2026-11-05

Usuario confirma cuota restaurada y autoriza continuar. Lectura real98%5h/50%
semanal; sin pausa manual. Git coincide con checkpoint: Desktop3ac352a/Webe09eb87
publicados; únicamente dos .md de continuidad modificados, preservados. CI final
Ecosystem41940295601 SUCCESS sobre3ac352a exacto (verify-spine SUCCESS).
No repetir pruebas anteriores ni publicar solo el documento para generar otra CI.
Siguiente unidad: batch v2 explícito, Core11/receptor lógico de omisiones en la
misma API/ingesta, conservando v1 cerrado; pruebas solo SQLite memoria/MariaDB
canónico efímero, sin activar productor/runner/hardware ni migrar DB persistente.

## Parada segura por cuota — 2026-11-04 18:20:44 America/Mexico_City

Última lectura real:10% restante5h y50% semanal. DEC-099 obliga detener trabajo
nuevo; no es una pausa manual «para» ni un bloqueo de producto. No iniciar nuevas
ediciones funcionales/tests/push después de esta lectura. No prometer monitor
local tras cerrar/suspender la laptop. Al reanudar consultar cuota otra vez.

HEAD/ramas publicados y remotos comprobados:
- Desktop origin/feature/db-v2:3ac352a68322e2f753ac538dfbb32913b9538754.
- Web origin/feature-valencia:e09eb8707351bf8e1ea4248c8ab1126485f7d3da.
- Mobile sin cambios funcionales en esta sesión; política3fc51e2 ya publicada.

CI confirmadas SUCCESS sobre SHA propios: Web0bdeef9/41930843902 y
e09eb87/41940231869; Desktop5d42a43/41931116748, cf2499c/41934239660,
5ba80f3/41936118109 y68b8516/41938025973 (última consulta ya SUCCESS).
ÚNICA pendiente final: Desktop3ac352a/Ecosystem41940295601 IN_PROGRESS,
etapa Verify ecosystem integration spine iniciada2026-11-05T00:19:40Z.
No atribuirle los resultados de sus padres ni marcarla PASS sin consultar.

Todo código funcional/contratos está en commits publicados. Solo quedan dos
.md locales modificados DESPUÉS del push: este CURRENT_STATE y
DESKTOP_CALENDAR_OMISSION_SYNC_DESIGN.md (auditoría de puntos reales Core/Web).
Son checkpoint de contexto intencional; incorporarlos al próximo commit funcional
normal con resultados CI, sin un bucle de push documental. Web/Mobile limpios.
Pruebas del bloque final terminadas; logs/tars fuera de Git en
.artifacts/recovery-20261103/calendar-*.txt y *-linux-source.tar. No hardware,
Jetson/servidor, secretos o DB persistente modificados; Core10/SQLite13.

Siguiente EXACTO:1) comprobar41940295601 y corregir fallo si lo hubiera;
2) leer diseño de omisiones y su auditoría;3) implementar batch v2 explícito
con namespace propio en MISMA API, preservando v1, Core11/receptor sobre bases
temporales y fresh/upgrade;4) publicar proveedor/pin primero y después productor
ordenado de omisiones. No activar batch nuevo por el contrato puro. Luego otras
omisiones/run_for/dosis/composición/retiro legacy, cámara y aceptación A13–A18.
A19–A21 DESPUÉS de Desktop. #27/Fase31 OPEN. Push ordinario ya autorizado:
no volver a pedir autorización para ese push ni confundir continuar con cerrar issue.

**Contrato puro de omisiones PUBLICADO — 2026-11-04.**
Webe09eb8707351bf8e1ea4248c8ab1126485f7d3da y espejo Python/schema/fixtures:
13 campos cerrados,3 positivos/hash y49 mutaciones negativas. Solo razones
simultaneous_off/redundant_state originales; sin command/ACK inventados. Seis
pruebas nuevas por lenguaje; PHP36 focales/421 aserciones PASS0.90s Windows y
13.74s Linux, Python12 focales PASS0.037s Windows/0.036s Linux. Linux PHP solo
warning de cache readonly, exit0. Se corrigió ruta de escritura inicial antes
de verificar; los espejos reales son idénticos. Pint/compile/diff PASS.

Sync v1 sigue CERRADO y rechaza el tipo nuevo. No receptor/batch v2/SQL/Core11/
productor activados; Core10/SQLite13 intactos. Diseño finito en
DESKTOP_CALENDAR_OMISSION_SYNC_DESIGN.md. Mismo endpoint/outbox/coordinador;
próximo implementar formato explícito batch v2 (namespace separado) que conserva
validación v1, Core11/receiver transaccional sobre DB temporal y después productor.
Auditoría concreta al final del diseño: dos CHECK Core por ampliar, estado skipped
ya soportado y selección de versión en Controller + Repository; no SQL nuevo aún.
Nunca reusar command.failed/rejected ni generar generación/reloj nuevos.

Pre-push: Webe09eb8707351bf8e1ea4248c8ab1126485f7d3da primero (incluye0bdeef9);
Desktop3ac352a68322e2f753ac538dfbb32913b9538754 después, pin/mirrors preparados.
Doce guards root PASS1.597s y13 verificaciones canónicas PASS, Mobile28 operaciones
intactas. Webe09eb8707351bf8e1ea4248c8ab1126485f7d3da PUBLICADO y SHA remoto
verificado; Web baseline41940231869 SUCCESS (SHAe09eb87 exacto). Desktop3ac352a68322e2f753ac538dfbb32913b9538754
PUBLICADO, SHA remoto confirmado; Ecosystem41940295601 IN_PROGRESS. Ingreso5ba80f3 PUBLICADO, CI41936118109
SUCCESS; productorcf2499c/CI41934239660 SUCCESS. Arbitraje68b8516 PUBLICADO,
CI41938025973 SUCCESS en última consulta. #27/A17 OPEN. Run_for/dosis/otras
omisiones/composición/retiro legacy/cámara/HIL/aceptación pendientes; A19–A21
DESPUÉS de Desktop. Logs calendar-omission-*.txt fuera de Git.

**Arbitraje OFF y omisiones locales verificados2026-11-04.**
Selector determinista y revisión del conjunto dentro del escritor existente;
ganador/cursor/reservas/intento/omisiones atómicos. Journal original y vínculo de
grupo sitio/dispositivo/actuador/instante impiden replay, sin comando para quien
se omite ni otra tabla/cola/esquema.703 Edge enumeradas: Windows648 PASS/55 skips
104.558s; Linux694 PASS/9 skips33.577s,14 nuevas. Sin runner/HIL compuestos.
Próximo: historial central de omisiones en Sync existente, luego composición y
acciones restantes. SHA/CI en CURRENT_STATE; ver DESKTOP_CALENDAR_STATE_ARBITRATION.md.

Unidad68b85163d05bc801d13d7d34c59fa2aa03a8bb5b PUBLICADA, SHA remoto
confirmado; Ecosystem41938025973 SUCCESS. Ingreso5ba80f3 publicado,
Ecosystem41936118109 SUCCESS. cf2499c/CI41934239660 SUCCESS. Proyección
central de omisiones pendiente: auditar contrato/receptor/catálogo Core existentes,
sin falsear comando/ACK ni mezclar histórico con estado físico. Misfire/prioridad/
bajas, run_for/dosis, retiro legacy, cámara y aceptación A13–A18 pendientes.
A19–A21 DESPUÉS de Desktop; #27/Fase31 OPEN. Logs calendar-arbitration-*.txt.

**Ingreso calendario set_state PUBLICADO5ba80f3e64dcf111d3655af1b37ac4210f5ae39a — 2026-11-04.**
submit_calendar en MISMO CommandCoordinator/PhysicalLink une planner/cursor/
reserva/intent/outbox/intento después de esperar al escritor. Definición exacta,
autoridad original, prioridad y contradicciones revalidadas; plazo/margen físico
no se renuevan. Solo QUERY con prueba durable tras incertidumbre; metadata sola
no entra en recuperación. SQLite13/Core10 sin nueva migración por este ingreso.
Quince nuevas; suite689 enumeradas: Windows634 PASS/55 skips104.043s, Linux680
PASS/9 skips29.878s. Compile/diff PASS. Logs calendar-admission-*.txt; detalles en
DESKTOP_CALENDAR_PHYSICAL_ADMISSION.md. Sin runner/arbitraje OFF compuesto, nuevo
endpoint/IPC ni hardware/HIL. PUBLICADO con SHA remoto verificado; CI41936118109 IN_PROGRESS. Después continuar arbitraje/omisiones/composición; no cerrar A17/#27.

**Calendarios: hechos v2 conservados y Sync preparado localmente — 2026-11-04.**
Web0bdeef94491167349e07856d490331905f98b1fd PUBLICADO, CI41930843902 SUCCESS.
Desktop5d42a437b2f179229edffa8ddd384336b5a1eedd PUBLICADO y Ecosystem41931116748
SUCCESS. Transporte Desktop12a308acd1c327efda2fb2f6f3fdb3365643437d LOCAL;
SQLite13/store/Sync cf2499c98bf1f8c1a9064fe8c27c2cff0e2da68a PUBLICADO junto
con transporte12a308a, SHA remoto confirmado. Ecosystem41934239660 SUCCESS (SHA cf2499c exacto).

Misma API/store/inbox/outbox/Sync. Origen automation conserva snapshot/autoridad
históricos y queda excluido de recuperación física. SQLite13 amplía solo CHECK
con rebuild/FK/rollback atómicos; Core10 intacto. Autoridad original publicada→
hecho→recibo durable→resultados; v1 recuperación conserva hecho→autoridad.
Selección lista antes de LIMIT evita bloqueo circular. Sin nueva DB/cola/worker,
runner compuesto, despacho, ACK ficticio, DB persistente ni hardware afectados.
Ver DESKTOP_AUTOMATION_FACT_SYNC.md y DESKTOP_AUTOMATION_ADMISSION_DESIGN.md.

Verificación final de esta unidad:674 Edge enumeradas, Windows619 PASS/55 skips
92.734s; Linux nativo665 PASS/9 skips29.464s. Quince pruebas nuevas cubren historia,
reinicio/respuesta perdida, conflicto/recibos dañados, gate de resultados, más de
cien hechos esperando y fresh/upgrade12→13/rollback/FK/lector antiguo. Fallos
intermedios fueron tres fixtures corregidos (request malformado, schema futuro y
salida CLI), sin cambiar protecciones/límites. Once tests root/pin PASS2.461s,
compile/diff PASS. Logs .artifacts/recovery-20261103/calendar-storage-*.txt.
No atribuir CI de5d42a43 a este código aún no publicado.

Publicación cumplida; CI41934239660 en curso. Ingreso interno set_state ahora
en auditoría/diseño LOCAL, sin código físico compuesto aún. Continuar con
admisión set_state en coordinador/escritor existente y planner transaccional:
versión/hash/reloj/autoridad/prioridad comprobados después de esperar, intento
durable antes de I/O y QUERY tras incertidumbre sin COMMAND repetido. Política
OFF DEC-098 aceptada aún por aplicar, no volver a preguntar. Run_for/dosis/
omisiones, retiro legacy/composición y cámara real/A13–A18 siguen pendientes.
A19–A21 DESPUÉS de Desktop. #27/Fase31 OPEN.

## Checkpoint anterior: copia local, publicada

**Copia local de calendarios — 2026-11-03, LOCAL Desktop0f31c4a/Webddb5347.**
Publicación autorizada cumplida: Web07d34fa y Desktop hasta b6a7261 en sus ramas.
Web baseline41653406661 SUCCESS sobre07d34fa3e06b0a8362a457874ebfe3c5f4aa1c3b.
Ecosystem41653424695 FAILED sobreb6a726165a88f5e4f33b63e10df19faa8df0dd00:
una nueva prueba MariaDB exigía tabla de comandos vacía aunque otros escenarios
habían dejado28 filas. Corrección LOCAL Webddb5347 compara íntegros los registros
anteriores/después, con orden UUID real; no cambia receptor/runtime ni límites.
Pin Ecosystem LOCAL apunta a ddb534796f0fc8215185f7fd08eb6b6de0343c0e. Publicar
Web primero, Desktop después; todavía NO CI remota de estos nuevos commits.

LOCAL0f31c4a prepara AutomationFeedCoordinator y copia en SQLite EventStore
existente. Migración10 aditiva: última definición/versión/hash y presencia por
UUID; conjunto activo, revisión y journal atómicos. Error/página parcial/cancel
conservan copia completa anterior. Revision esperada evita sobrescritura en
vuelo; pausa/baja inactiva y conserva versión, no reaparece igual/menor versión.
Reinicio, corrupción y fallo del journal/migración probados. Core10 intacto.
No DB nueva/daemon/worker/outbox alternativo. Feed/copia aún NO compuestos en
runtime; no ledger/runner/admisión física ni calendario offline operativo aún.
No reutilizar actor smart_rule/external para eludir origen/autoridad original.

Verificado:16 nuevas Edge;609 enumeradas por plataforma. Windows554 PASS/55
skips76.783s, Linux600 PASS/9 skips59.248s (omisiones previas). Fresh/upgrade9→10,
rollback fallido y guarda futura11 PASS.33 MariaDB Core10 por plataforma PASS,
194 aserciones:Windows14.41s/Linux102.19s. Primer combinado local tuvo dos
worker-timeouts Windows con otras suites en paralelo; secuencial final pasó
sin ampliar límites.9 tests contratos/pins y9 verificaciones canónicas PASS;
compile/diff/Pint PASS. Logs workspace .artifacts/recovery-20261103/
automation-snapshot-*.txt. No DB persistente/secretos/hardware/Jetson/servidor.

Estado Git antes del commit documental: Web y Desktop limpios, Mobile196229b
sin cambios. Pendientes de publicación Webddb5347 y Desktop0f31c4a más esta
continuidad. Siguiente exacto: pedir push, publicar Web primero/Desktop después,
verificar CI propia y continuar ledger/admisión de ocurrencias en el coordinador
existente, con reinicios/misfire/reloj/DST y autoridad original antes de WRITE.
Cámara auth/transporte/decoder/adapters reales y aceptación A13–A18 pendientes;
no pedir más inventario USB salvo fallo nuevo. A19–A21 después de Desktop.
#27/Fase31 OPEN. DESKTOP_AUTOMATION_FEED.md delimita implementación/aceptación.

## Checkpoint anterior: feed y lector, publicados

**Lectura de calendarios — 2026-11-03, LOCAL Web07d34fa/Desktop e45a428.**
Publicación autorizada de061f6e0/21767bd cumplida; CI exacta Ecosystem41646814190
SUCCESS sobre21767bdbaafae2c39d4c92e77eb6f803cab9f1fd. No run nuevo de paquetes
por diff Edge; no atribuirle paquetes41639369277 del control anterior ni usar
esa CI para el nuevo feed local. Inventario Jetson posterior conservado en
3dbbc2c/73ba51e locales: MX Brio705, MJPG/YUYV/NV12, candidato720p30 sin captura.

Nuevo GET sync/automations en MISMA API Web: Edge sync:read y binding de sitio/
dispositivo Core, solo habilitadas/no eliminadas. Definición/versión/horario/días
completos en un SELECT, sin IDs Core ni next_run_at del ejecutor anterior.
ETag/hash completo, páginas1..100 y cursor ligado a scope/sitio/device/revisión;
409 al cambiar snapshot, 304 solo primera página. Core10/SQLite9 sin cambios.
Edge HTTPS valida campos/tipos/catálogo/UTC/IANA, orden/días/límites/ETag antes
de devolver; READ único sin retry ni POST, no amplía scopes humanos. Pytz2026.5
se fija en runtime/pyproject/locks Edge con hash: MISMA versión que Desktop,
no depender del inventario TZ ausente en Windows ni cambiar semántica DST.

ALCANCE: feed y lector preparados; no composición/descarga periódica activa,
persistencia de calendarios, ledger/ejecutor de ocurrencias ni I/O físico por
esta unidad. Run_for/dosis son definiciones existentes, no acciones habilitadas.
No disfrazar calendario como smart_rule/external. Contrato nuevo aditivo, no
cambio incompatible de local-command/Sync/MQTT/serial; ningún schema/table/worker/
servicio/flag nuevo, ni DB real, credencial real, Jetson o servidor tocados.

Verificado:625 Laravel/5074 aserciones PASS36.05s;20 AutomationAPI y21 OpenAPI
focales.3 MariaDB Core10 canónico por Windows1.73s/Linux18.74s PASS10 aserciones
cada uno (el Linux readonly solo avisa cache Pest no escribible al terminar).
593 Edge CPython3.10 enumeradas por plataforma:Windows538 PASS/55 skips66.853s,
Linux584 PASS/9 skips50.665s; omisiones previas.27 HTTPS/Automation focales y
9 espejos/pins tests PASS1.069s;9 verificaciones canónicas PASS, Mobile mantiene
28 operaciones. Locks instalados con hashes Linux sin red; compile/diff/Pint PASS.
Logs .artifacts/recovery-20261103/automation-feed-*.txt. DESKTOP_AUTOMATION_FEED.md
explica el límite de lectura y qué falta. La matriz no da A17 como terminado.

Siguiente: publicar Web07d34fa antes de Desktop porque el nuevo pin Ecosystem
lo referencia; luego comprobar CI propia de ambos. Después instalar copia
versionada de calendario en SQLite existente, transacción completa/páginas/
reinicio/pausa-baja y última copia buena ante fallo, sin disparar comandos.
Luego ledger/admisión/ejecución con política existente y mismo coordinador;
resolver origen original/activación/conflictos antes de WRITE. Cámara real,
A13–A18 y aceptación siguen pendientes; A19–A21 después de Desktop. #27 OPEN.

## Checkpoint anterior de cámara, publicado

**Cámara local: fan-out interno — 2026-11-03, LOCAL061f6e0.**
Push autorizado3371dc1/69f58a3 cumplido a origin/feature/db-v2. CI exacta de
69f58a317033fdc8e4d94f2eceac61a2dea911c4: paquetes41639369277 SUCCESS AMD64/
ARM64 y artefactos; Ecosystem41639369271 SUCCESS. No atribuir estas ejecuciones
al nuevo bloque de cámara local que aún no está publicado.

CameraRuntime conserva un owner de captura y separa demanda local del grant
WHIP remoto. Port local en memoria, sin listener/permisos/TTL/credenciales nuevos;
su futura composición debe aportar sesiones autenticadas. Una consulta remota
en vuelo y una tarea de publicación, último frame pendiente reemplazable: API/
relay lento o caído no bloquean preview. Rotación/vencimiento/grant rechazado
retiran solo remoto; salida local no cierra viewers remotos válidos. El grant
vence aun con HTTP pendiente y se revalida después de open, antes de publish.
No se prolonga ni fabrica permiso; una I/O ya iniciada no se puede retirar.
Sin consumidores, idle sin grabación. Cierre del owner espera captura iniciada,
descarta entrega tardía, cancela/drena tareas y libera recursos; HTTP iniciado
termina antes de liberar su owner y nunca entrega grant después de cancelar.

15 pruebas nuevas. Suite final CPython3.10:584 enumeradas por plataforma;
Windows529 PASS/55 skips68.996s y Linux575 PASS/9 skips53.725s, omisiones previas.
Compile/diff y ocho espejos PASS. Logs .artifacts/recovery-20261103/
local-camera-*-final.txt. Linux efímero sin red, fuentes readonly, peers sintéticos
SQLite temporal. Sin cámara física/Jetson/servidor ni DB persistente tocados.
No cambio de API/serial/MQTT, schema/config/flags, nuevo proceso/cola/daemon.
DESKTOP_LOCAL_CAMERA_FANOUT.md distingue el port interno de preview ya disponible.

Siguiente: verificar/publicar esta unidad. Perfil recibido del usuario2026-11-03:
L4T36.4.7/aarch64/oot y GStreamer1.20.3, documentado en
DESKTOP_LOCAL_CAMERA_FANOUT.md. Usuario confirma disponibles los nueve plugins
consultados (V4L2/appsrc/appsink/conversión/JPEG/H264/software/NVIDIA decode).
v4l-utils1.22.1 instalado por el usuario. La consulta inicial sin nodos se
explicó por cámara desconectada. Tras conectarla: MX Brio705 for Business,
/dev/video0 enumera YUYV/MJPG/NV12; /dev/video1 sin formatos enumerados. MJPG anuncia
4K30 y1080p60; no H.264 en esa lista. Capacidades anunciadas, no rendimiento
medido. Candidato inicial de prueba MJPG720p30; no configuración real aplicada.
Detalle/digest en DESKTOP_LOCAL_CAMERA_FANOUT.md. Inventario suficiente: no
seguir pidiendo diagnóstico USB salvo un fallo nuevo. Orin Nano sin NVENC.
Faltan canal/autorización de vídeo, decoder/preview Desktop, adapters reales y
aceptación. Se puede preparar calendario headless existente mientras se diseña
la integración, sin otro servicio/scheduler. Aportar formatos no autoriza HIL.
A13–A18 obligatorios; A19–A21 después del bloque Desktop. #27/Fase31 OPEN.

Auditoría siguiente de calendario: Web conserva AutomationRepository/CRUD y
ocurrencias históricas; Desktop ScheduleCalculator/AutomationEngine conservan
política once/daily/weekdays/misfire. Edge solo tiene feed/runner de smart_rules,
sin copia/ledger/ejecutor de calendarios; no disfrazar automation como actor
smart_rule o external para atravesar el coordinador. Falta diseñar extensión
aditiva de feed/origen original/ocurrencia y luego integrar MISMO coordinador,
con versión, TZ/DST, skips vencidos y dedupe durable, sin segundo scheduler UI.
Esta auditoría no activa otro runner ni cambia contrato/schema o misfire.

## Checkpoint anterior del control local, publicado

**Control local IPC/UI — 2026-11-03, LOCAL3371dc1; pendiente de push.**
Push autorizado14de0da/f873176 cumplido a origin/feature/db-v2. CI exacta
Ecosystem41616991076 SUCCESS sobre f873176323a2e4cc6ce64d984bb8506d5aa355a1;
no nueva ejecución de paquetes para aquel diff Edge. Esa CI no valida este bloque.

Mismo socket Unix/owner/acceso/escritor/store y BackgroundCall Desktop. V1
conserva login/snapshot/logout/grant read-only. V2 fija versión por canal y
anuncia control solo con el mismo coordinador compuesto. UI permite Encender/
Apagar ventilador/lámpara/bomba de agua; no peristálticas, run_for ni ALL_OFF
humano. Sesión/actor/generación revalidados en admisión existente; no actor
proporcionado por UI. Prioridad restante y resultado separado de reported_state.
Orden enviada una vez; timeout conserva UUID para consulta READ tras login
explícito, nunca replay. EOF antes de guarda revoca solo ese canal; orden ya
admitida se drena, sin OFF/cancelación física ni cierre prematuro del store.
Cierre Desktop no detiene cultivo/captura de otros clientes.

Nuevo Desktop usa v2 y requiere Edge actualizado: no downgrade ni reenvío de
contraseña a v1. LocalReadClient v1 y clientes anteriores siguen soportados.
LocalReadWorker enlaza el MISMO coordinador cuando existe; solo fake serial
implementado y producción sigue rechazando ese adapter. No credencial/directorio
ni servicio real provisionados. SQLite9/Core10 sin cambios; sin contrato
HTTP/MQTT, worker/cola/DB o flags nuevos. Detalle DESKTOP_LOCAL_CONTROL_IPC.md.

Verificado:569 Edge por plataforma, Windows514 PASS/55 skips64.504s y Linux560
PASS/9 skips54.157s. Nueve skips Windows nuevos son IPC exclusivo Linux; sin
ampliar omisiones previas. Las diez pruebas IPC finales PASS1.760s añaden
consulta de terminal y aislamiento tras rotar generación. Cliente/UI/Main:
Windows67 PASS21.152s y Linux68 PASS22.497s (incluye Qt→socket real lectura).
12 casos nuevos Desktop +10 Edge. Compile/diff y ocho espejos canónicos PASS.
Logs .artifacts/recovery-20261103/local-control-*-final.txt, Linux efímero sin
red/fuentes readonly; toda actuación simulada y DB temporal. No HIL ni aceptación
Jetson. CI de paquetes registra ambos nuevos módulos Desktop en AMD64/ARM64.

Siguiente: publicar/verificar esta unidad y auditar la previsualización local de
cámara sin API/relay, reutilizando su único owner y conservando viewers Web/
Mobile al cerrar Desktop. Después completar calendarios headless y matriz
restante/HIL/manuales; A19–A21 después del bloque Desktop. #27/Fase31 OPEN.

## Checkpoint anterior del temporizador, ya publicado

**Temporizador/devolución — 2026-11-03, LOCAL14de0da.** Push autorizado de
437b712/072dfa5 realizado a origin/feature/db-v2. Ecosystem41613330059 SUCCESS.
Esa ejecución valida la admisión anterior, no el temporizador local nuevo.

La primera admisión guarda ancla monotónica/época en el journal existente.
Mismo arranque conserva vencimiento tras reiniciar Edge o ajustar UTC; otro
arranque resta solo hasta la fecha original+cinco minutos y persiste el resto.
Hora UTC anterior a la admisión/regresión monotónica se diagnostica una vez por
intervención, sin devolver antes ni detener otros actuadores. No se inventa
tiempo apagado sin UTC válido. Al vencer, sucesor causal/hold propio/journal
atómicos; mismo Sync/worker y sin I/O físico para liberar. Se conserva ALL_OFF.
La regla ignora memo viejo de otra generación, usa definición/evidencia actuales
y nuevo UUID interno; respeta frescura/cooldown e incertidumbre local pendiente.
Una nueva intervención tras UTC atrás reemplaza el hold original por causalidad,
no por el máximo de fechas; los holds no locales conservan su política previa.

26 casos nuevos,74 focales PASS15.114s. CPython3.10:559 enumeradas por plataforma;
Windows513 PASS/46 skips71.388s y Linux550 PASS/9 skips54.702s. Skips existentes,
compile/diff y ocho espejos PASS. Linux efímero sin red/fuentes solo lectura,
sin DB persistente, hardware, servidor ni credencial real. Logs del workspace
.artifacts/recovery-20261103/local-timer-*-final.txt. Sin tabla, migración,
contrato de red, proceso/cola/worker/config de activación nuevos. La admisión
humana sigue interna y sin composición/IPC/UI WRITE; v1 IPC sigue read-only.

Siguiente tras publicar/verificar14de0da y continuidad: conectar control local
al IPC existente de forma compatible con v1 y a Desktop, con autenticación,
estado de prioridad/resultado pendiente y cancelación de sesión correctos.
No habilitar hardware ni abrir otro backend. Luego cámara/calendarios y matriz
restante; A19–A21 después del bloque Desktop. #27/Fase31 OPEN.

## Checkpoint anterior de admisión, ya publicado

**Admisión local interna — 2026-11-03, PUBLICADO437b712.** El usuario autorizó y
se publicaron Webe73df30 y Desktop41de50f/cb69547. CI Web41605333478 SUCCESS
backend/frontend/audit/MariaDB y Ecosystem41605332878 SUCCESS. No nuevo run de
paquetes para ese diff Edge; no atribuirle los paquetes verdes anteriores.

Nuevo método interno submit_local usa el MISMO LocalRecoveryAccess: token/
canal/sesión/generación comprobados otra vez dentro del escritor, actor obtenido
del servicio. Solo set_state reversible. Registro original, inicialización si
falta, intervención causal, hold300000ms e intento atómicos antes de I/O.
UUID duplicado no reenvía COMMAND ni renueva hold; recuperación de admisión
local solo QUERY, fuente/scope/hash/sesión físicos originales verificados.
Metadata histórica sola queda excluida. Incertidumbre contradictoria o ALL_OFF
pendiente impide otra intervención; otro actuador continúa. También se protege
el retorno futuro de reglas/remoto frente a una intervención local incierta.

Unidad NO compuesta ni expuesta por IPC/UI: grant read-only sin cambios.
Temporizador posterior en14de0da; control offline humano aún no disponible en UI.
SQLite9/Core10, contratos, servicios y cola existentes sin cambios; sin DB real,
credenciales reales, servidor/Jetson o hardware. Documento:
DESKTOP_LOCAL_AUTHENTICATED_ADMISSION.md.22 nuevas PASS5.354s; suites finales
CPython3.10:533 enumeradas, Windows487 PASS/46 skips58.481s y Linux524 PASS/
9 skips49.624s. Skips existentes; compile/diff y ocho espejos PASS. Logs en
.artifacts/recovery-20261103/local-admission-{windows,linux}-final.txt.

El siguiente temporizador quedó implementado localmente arriba; no seguir
tratando esa unidad como pendiente. Su integración IPC/UI sigue sin habilitar.

## Checkpoint de ingreso anterior, ya publicado

**CI y siguiente unidad — 2026-11-03.** Push autorizado cumplido:16 commits
Desktop hasta f34389d a origin/feature/db-v2 y10 Web hasta e17a867 a
origin/feature-valencia. Desktop41601023439 SUCCESS AMD64/ARM64 y artefactos;
Ecosystem41601023491 SUCCESS. Web41601066318 FAILURE en audit de dos avisos
nuevos, no cuota: symfony/mime7.4.19 y follow-redirects1.16.1. Parche PUBLICADO
Webe73df30 fija7.4.22/1.16.2, sin otros upgrades/rangos: Composer validate/
audit, npm ci/audit0, Vite,32 Node y615 Laravel/5002 aserciones PASS25.67s.
CI propia41605333478 SUCCESS, sin atribuirle la preparación local posterior.

Desktop PUBLICADO41de50f conecta MQTT/HTTPS al submit_fenced por UUID del inbox
original y excluye v1 remoto por OTRO UUID cuando el actuador reversible ya
tiene autoridad. La guarda se ejecuta dentro del mismo escritor tras cola;
la regla local conserva generación privada, solo opera en automático y una
supresión no impide otros actuadores. Primer hold/intento v1 scoped atómico
en escritor; incertidumbre conserva QUERY, no fake ACK/rechazo o replay entre
sesiones. Misma composición/store/Sync/lock, SQLite9/Core10, sin nuevos flags,
servicios/colas/tablas/contratos. La composición siempre fija sitio/dispositivo;
la ruta sin scope queda para soporte de pruebas/protocolo, no despliegue alterno.

Pruebas finales:80 focales PASS12.014s;511 Edge enumeradas por plataforma,
Windows465 PASS/46 skips33.098s y Linux502 PASS/9 skips43.400s. Omisiones
existentes, sin relajar límites; compile y ocho contratos/espejos PASS. Linux
en contenedor temporal sin red, código solo lectura/copias nativas y wheel
local; no DB persistente, servidor, Jetson o hardware. Logs del workspace en
.artifacts/recovery-20261103/. DESKTOP_FENCED_PHYSICAL_ADMISSION detalla límites.

La admisión interna siguiente quedó en437b712; su límite y próximo paso están
arriba. Luego siguen cámara/calendarios y aceptación restante según matriz.

Recuperación desde HEAD fd04d84: Web/Mobile limpios; Desktop conservaba el
ajuste de Inicio/Historial sin commit y dos pruebas antiguas sin resultado final.
No había staging. Se terminó su verificación sin descartar cambios ni repetir
la suite completa. Inicio ahora es una página acotada, sin QScrollArea; gráficos
reales y reemplazos API ceden altura y ajustan etiquetas. A 1920x1080/125% caben
ambos gráficos/cámara/seis indicadores, también con fuente de interfaz120%.
Historial reserva espacio para títulos/fechas/anotaciones y conserva su scroll;
tabla flexible, paginación debajo y texto «Registro de datos» retirado junto a
sus referencias. Guardado en8d58266; nuevo caso real de layout registrado en la CI existente.
Verificado ahora:148 UI/API PASS94.204s;37 layout/cooperación/PDF PASS32.421s;
compile/diff PASS. El caso PDF previamente fallido pasa aislado y en el bloque
actual, sin relajar límites/skips; no afirmar una causa del fallo antiguo.
Capturas1920x1080/DPR1.25 originales en .artifacts/desktop-layout-20261026/final-125/;
logs nuevos en .artifacts/recovery-20261103/. Solo fixtures/DB temporales;
sin cambiar Main, datos persistentes, credenciales ni hardware.

Checkpoint inicial de esta recuperación: b2a0907/328e96d preparaban admisión
física v2, con25 pruebas nuevamente PASS5.995s. Ese checkpoint ya se publicó
y la integración local posterior se describe arriba; no conservarlo como
pendiente actual ni interpretar los apartados históricos como una nueva pausa.

**SCADA WEB — alineación de conexiones, 2026-10-26.**
Web local e17a867; pendiente de publicación.
Depósitos/peristálticas 15–16px más abajo y puertos ajustados. Corregido filtro
SVG que ocultaba las entradas horizontales; agua40px a izquierda y conexiones
hidráulicas recalculadas a las boquillas. Retiradas2flechas azules ascendentes.
VitePASS, SCADA9/112 y frontend30PASS. UIambos temas/4anchos sin overflow,
5uniones dibujadas. Evidencia .artifacts/scada-alignment-20261026/.
Sin nuevas imágenes/DBwrites/hardware/push. #27/Desktopoffline siguen PAUSADOS.

**SCADA WEB — recortes y distribución corregidos, checkpoint local 2026-10-26.**
Implementado en Web local74bf944; pendiente de publicación, sin push en este tramo.
Usuario solicitó transparencia limpia, retirar columna derecha, cámara dentro
del panel central titulado SCADA y animaciones de actuadores. Once SVG regenerados
con imagegen:fan/lamp/nft-rack/reservoir, peristaltic-{fg,fb,fm},tank-{fg,fb,fm},
water-pump. Mismas rutas públicas, WebP embebido y alfa idéntico al PNG generado.
Sin fondos blancos fingidos por mezcla. Prompts/procedencia en
Web/docs/SCADA_ASSET_PROMPTS_20261026.md; integración en
Web/docs/SCADA_MODERNIZATION_20261026.md.
Dos columnas: variables y SCADA; cámara acoplada al área central y reubicada
bajo el lienzo en anchos menores. Controles y estados por componente en diálogo
nativo; consulta puede inspeccionar detalles pero no accionar equipos. Conserva
endpoints/CSRF/UUID/permisos y cámaraWHEP. Animación de ventilador/peristálticas,
flujo de agua y brillo de lámpara solo con reportedON y online/legacy;
OFF/desconocido/offline/stale detienen. Pending separado de confirmación física,
sin fakeACK, y reduced-motion respetado. No otro scheduler/escritor/cola.
Verificado:Laravel615/5002; tras último ajuste, focalSCADA9/112 y frontend32
(23 cámara/arranque/SCADA,7estilos,2gráficas); Vite/diff/Pint PHPmodificadoPASS.
Pint global señala formato ajeno al cambio; sin reformateo masivo. UI1920/1366/
768/390sin overflow ni cámara sobre depósito, imágenes completas y ambos temas.
EstadosON/OFF/pending simulados correctos; consulta conserva6acciones disabled.
Aceptación/rechazo de dosis simulados, error visible dentro del modal y foco
Tab/Shift+Tab/Escape comprobados. Evidencia .artifacts/scada-cleanup-20261026/.
Pruebas UI con Blade real/lecturas locales/usuarioQA no persistido y POSTs
simulados:sin DBwrites del usuario ni órdenes físicas. Cambios locales; sin
push/despliegue. #27 y Desktop/offline siguen PAUSADOS en el mismo checkpoint;
no adelantarA19–A21. El bloque siguiente registra la primera integración.

**SCADA WEB — maqueta del usuario integrada, 2026-10-26.**
Petición urgente de sustituir diseño con HydroBox-SCADA-Modernized-main.zip.
COMPLETADO en Web local8a89be8: nuevo layout Blade con variables a la izquierda,
diagrama NFT/depósito/nutrientes/equipo central y controles/cámara a la derecha;
14imágenes revisadas del ZIP, CSS encapsulado claro/oscuro y responsive. Navbar
auténtica conservada; sin dependencias, otra app o traducción. Datos reales de
snapshot/partial10s y estados5s, mismos endpoints/CSRF/UUIDs/permisos/intents.
Conserva deseado/reportado/disponibilidad; sin Arduino/serial/ACK inventados.
Controles del diagrama delegan a los existentes. Lámpara usa clave Coreled_lamp
si el catálogo la expone, light para rollback existente. Dosingdecimal Core
conservado/legacyentero/límite10ml; pestaña automática sin próximo lunes falso,
sin nuevo scheduler ni resolución deA20. Cámara conserva lifecycleWHEP seguro.
Laravel614/4995PASS, frontend24PASS, Vite/Pint/diffPASS. Navegador Blade real con
lecturas locales y usuarioQA no persistido; mutaciones interceptadas únicamente
en localhost:fan/led_lamp y dosis2.5ml correctas,11ml bloqueado, visor no fabrica
estado físico. Sololectura deshabilita6controles y acciones del diagrama.
1920/1366/768/390px sin overflow,10cables e imágenes completas, ambos temas sin
errores. Evidencia privada .artifacts/scada-redesign-20261026/{scada-light.png,
scada-dark.png,responsive.json}; QA cerrado/tema y viewport restaurados. Sin DB,
hardware ni push. Ver Web/docs/SCADA_MODERNIZATION_20261026.md.
Desktop/offline sigue PAUSADO en el checkpoint existente; no adelantarA19–A21.

**RESUMEN WEB — ORP corregido en ambas gráficas, 2026-10-26.**
Promedio y mediciones recientes buscaban ce aunque API Core/legacy entregan orp.
Corregidas dos referencias de vista, sin mutar datos/API/unidades. Regresión JS
con funciones reales:2fallos antes→2PASS después, claro/oscuro, carga inicial y
refresh/valor0; enlazada a npm/CI/verificador. Laravel ChartLibraryLoading PASS/
5aserciones. Navegador sobre Blade real y lecturas MariaDB con usuario QA no
persistido/soloGET:barra y línea ORP visibles/sin errores. Evidencia privada
.artifacts/presentation-demo-20261026/dashboard-orp-fixed.png. QA cerrado;
sin DB/hardware/push, Desktop principal permanece pausado.

**LANDING — guía anterior recuperada y degradados, última revisión 2026-10-26.**
Usuario pidió devolver la sección anterior bajo la hortaliza seleccionada:
restaurada «Guía de cultivo por especie» desde542e6c1, seis tarjetas/etiquetas,
rangos de configuración y referencias orientativas; nutrientes según plan.
Enlace de navegación recuperado. Fondos diagonales suaves esmeralda/cielo,
adaptados al oscuro y alternados, con divisores conservados. Build/7tests estilos/
render landing/Pint/diff PASS; Herd claro/oscuro y390px sin overflow/enlaces rotos
ni errores. Evidencia landing-guide-gradients-{dark,light}.png privada en carpeta
de presentación. Sin DB/hardware/videos/push; Desktop sigue pausado igual.

**AJUSTE LANDING — 2026-10-26, posterior al bloque de presentación.**
Usuario rechazó la sección «Hortalizas del catálogo»: retirada con sus enlaces
y preparación exclusiva en controller; rangos del cultivo seleccionado intactos.
Secciones delimitadas por líneas y fondos alternados en claro/oscuro, footer
incluido; videos originales conservados. Build/7tests estilos/render landing/
Pint/sintaxis/diff PASS; Herd ambos temas y390px sin overflow ni enlaces rotos,
videos16:9 sin errores. Evidencias landing-sections-{dark,light}.png privadas
en .artifacts/presentation-demo-20261026/. Sin DB/hardware/push. Desktop sigue
pausado en el mismo checkpoint; este ajuste no adelanta A19–A21.

**PRESENTACIÓN — últimos ajustes solicitados completados, 2026-10-26.**
Usuario considera presentables las tres apps y pospone refinamiento individual
amplio hasta terminar las issues. Petición actual: poblar MariaDB DEV existente
y actualizar landing con sus videos; COMPLETADA en Web local35edb98.
Respaldo completo privado antes de escribir; Core10/DB Dockerhydrobox conservada.
Añadidos2663batches/15978valores sintéticos de6sensores/6cultivos, unos31días;
4automatizaciones y3reglas inteligentes DEMO PAUSADAS,10historiales skipped
explícitamente ilustrativos. Sin commands/outbox/estado físico/dosing nuevo;
cuentas, membresías y ciclos intactos. Repetición al mismo instante idempotente.
Seeder explícito local-only/MariaDBlocalhost/Core10/MQTTdisabled; no simulador
continuo ni seeder general. Comando para refrescar datos antes de presentar en
Web/docs/PRESENTATION_DEMO_20261026.md. Clientes conectados al backend local
ven esos datos; una APK demo aislada no consume automáticamente esta MariaDB.
Landing: Invernadero.mp4 sustituye imagen de arquitectura; Servidor.mp4 en nueva
sección inmediatamente inferior, información real de infraestructura y despliegue
pendiente. Videos16:9/muted/loop/playsinline/controles, responsive320–1366px,
temas claro/oscuro y reproducción comprobados. Catálogo/rangos reales de
configuración, texto sin promesas de cosecha ni horarios/dosis fijos.
Laravel612/4977, Node22, build/Pint/diff PASS; gráficas Dashboard con20puntos e
Historial327capturas del mes, navegador sin errores. Evidencia privada en
.artifacts/presentation-demo-20261026/. Servidor QA/pestañas cerrados, tema y
viewport originales restaurados; Herd y MariaDB conservados. SIN PUSH.
Desktop funcional/Mobile sin cambios. No se reanudó offline por esta tarea:
al volver al desarrollo, continuar el checkpoint Desktop indicado abajo antes
de A19–A21; #27 sigue abierta. No iniciar otra arquitectura ni refinamiento global.

**ORDEN DE TRABAJO ACLARADO POR EL USUARIO — 2026-10-26.**
1. AHORA: terminar la revisión de interfaces Web/Mobile/Desktop y atender las
   correcciones que indique el usuario. Desktop principal sigue PAUSADO.
2. DESPUÉS: reanudar el bloque Desktop existente exactamente donde quedó:
   admisión física v2/recovery preparados b2a0907/328e96d, publicación/CI según
   autorización, conexión MQTT/HTTPS/recovery y cierre del offline pendiente.
   Los checkpoints técnicos inferiores conservan el detalle; no reiniciar trabajo.
3. AL TERMINAR ESE BLOQUE DESKTOP: abordar A19–A21 y los demás pendientes de
   homologación/aceptación conjunta para piloto. NO darles prioridad sobre el
   trabajo Desktop pausado ni iniciarlos por esta aclaración.
A19–A21 siguen siendo requisitos de cierre de ESTA #27; su registro no cambia
el orden anterior ni permite cerrar la issue antes de cumplirlos. Sin push,
hardware o despliegue autorizados por esta aclaración.

**ALCANCE DE CIERRE #27 — aceptado por usuario 2026-10-26.**
Se exige paridad funcional Web/Mobile/Desktop y preparación conjunta para piloto
antes de cerrar #27. A19 automatizaciones/reglas con mismos datos/API, acciones
por rol, estados/horarios/validaciones y actualización coherente; A20 revisar
modal y pestaña de automatización de dosificación SCADA para integrarla/sustituir
opciones legacy, sin otro scheduler; A21 evidencia de candidata de tres clientes
y aceptación conjunta, además de A01–A18/offline. Ver matriz de aceptación,
ROADMAP fase34 y DESKTOP_ISSUE27_PROGRESS. PENDIENTE de inventario, implementación
y aceptación: no afirmar igualdad actual ni cerrar por Desktop/API listos.
Cambios en repos propietarios; se coordina Web #10/Mobile #10 sin posponer el
requisito de #27. No se autorizan operaciones físicas/despliegue/push por esta
ampliación; #27 sigue PAUSADA para revisión de interfaces.
Issue GitHub #27 ACTUALIZADA y verificada OPEN: bloque obligatorio A19–A21
añadido sin alterar el cuerpo previo. URL:
https://github.com/Valenciaadev/HydroponicSystem/issues/27.
Documentación local alineada; no push de commits por esta petición.

**REVISIÓN WEB 2026-10-26 — arranque Vite corregido y carga de gráficas acotada.**
El usuario reportó persistencia de tema/perfil/logout intermitentes y lentitud
al cambiar de vista. Causa REAL reproducida en login de Herd: Object.freeze
sobre namespace ESM nativo de cámara lanza TypeError/mediaFetch antes de Alpine
y tema. La revisión anterior con build no cubría este modo. Se congela una copia
ordinaria, conservando funciones y protecciones; responsive anterior permanece.
Chart.js retirado del layout global: una copia defer solo en Resumen/Historial,
sin duplicado de Historial. Su init espera DOMContentLoaded. Navegación sigue
siendo Blade de página completa; parcial/SPA excede ajuste sencillo solicitado
por lifecycle de scripts/timers/cámara. No otra arquitectura ni latencia fingida.
VERIFICADO: Laravel609/4934, Node22, build/Pint/diff PASS. Herd real landing→login
→landing, tema/persistencia PASS sin introducir credenciales. Blade real con
usuario sintético no persistido:6vistas en Vite nativo y build, tema/menú por
vista y logout simulado→tema landing PASS;14 comprobaciones, sin errores JS.
QA usa solo lecturas Core e intercepta todas las mutaciones: sin actuaciones
físicas, cambios de cuentas ni migraciones. Evidencias privadas en
`.artifacts/web-ui-20261026/`; ver Web/docs/WEB_UI_INITIALIZATION_20261026.md.
Web guardado localmente en542e6c1. QA PHP/Vite y pestañas temporales cerrados;
Herd y MariaDB del usuario se conservan. Sin push. #27/offline sigue PAUSADA.
Los checkpoints inferiores son históricos; no reanudar offline automáticamente.

**ACTUALIZACIÓN LOCAL 2026-10-25 — Web unificada en MariaDB Docker.**
El usuario solicitó trasladar auth SQLite a la DB local de Docker, además de
mantener pausada #27 para revisión de interfaces. COMPLETADO: Laravel usa
`hydrobox_web` (prefijo `web_`) y Core `hydrobox_core` (sin prefijo), MISMA
base `hydrobox`, MISMO contenedor `hydrobox-mariadb-dev`/localhost3306.
Se conservaron2cuentas/1membresía, IDs/UUID/hashes/roles/fechas y31 filas/batches
de migraciones. Veinticinco tablas Laravel cotejadas íntegramente con SQLite;
idempotencia API vacía pertenece a Core y permanece sin prefijo. Conteos Core
previos sin cambios, Core10. MariaDB y SQLite respaldadas privadamente en
`.artifacts/web-presentation-20261025/`; SQLite original queda inactivo.
Se cambiaron solo DB_CONNECTION/DB_DATABASE locales; credenciales/APP_KEY
conservadas. Mantenimiento retirado; Perfil/SCADA reales renderizan con las
cuentas migradas abriendo SOLO dos conexiones MariaDB, ninguna SQLite.
Laravel608/4929 PASS; MariaDB13/121 PASS en harness efímero, incluidos login/
logout/perfil/tokens/prefijo, listado administrativo/permisos y coexistencia
Core. Pint/diff PASS. No fresh/reset/seed: estos
comandos borrarían Core aunque la conexión auth tenga prefijo. Pruebas SOLO
con bases efímeras guardadas. Ver Web/docs/LOCAL_SHARED_MARIADB.md.
Web guardado localmente en c3438b3; el ajuste de entorno local no se versiona.
No push, deployment, hardware ni continuación del offline autorizados por
esta petición. Esperar la revisión del usuario; checkpoints inferiores
describen su momento histórico y no sustituyen esta configuración actual.

**PAUSA SOLICITADA 2026-10-25 — revisión de aplicaciones para presentación.**
El usuario pausa explícitamente el offline/#27 y revisará Web, Mobile y Desktop
uno por uno. NO retomar su siguiente slice ni publicar b2a0907/328e96d por esta
petición. Trabajo autorizado ahora: actualizar DB local, retirar traducción Web
y reparar acceso a tema/perfil/logout. Ambos respaldos privados guardados en
.artifacts/web-presentation-20261025; MariaDB DEV existente iniciado, Core7→10
por migrations008/009/010 y auth SQLite27→31 por cuatro migrations Laravel.
Conteos previos conservados salvo filas de historial de migración/versionado.
No cambio de contraseñas/cuentas, servidor doméstico, Jetson o hardware.
Revisión Web terminada localmente: traducción externa retirada (selector,
observador del DOM, endpoint, controlador y doce dependencias exclusivas).
Navegación compacta hasta xl para evitar recorte de tema/perfil; tema robusto
ante carga tardía y logout con formulario POST nativo. Build y veinte pruebas
frontend PASS; Laravel608 PASS/4929assertions; Pint/diff PASS. Navegador sobre
Blade real con usuario sintético no persistido a390/1024/1366px: tema y su
persistencia, menú, enlace Perfil y POST logout verificados. Auth/Profile
backend cubierto por suite Laravel aislada, sin cerrar sesiones reales.
Web guardado en commit local de72076; assets compilados actualizados para Herd.
Sin push de esta revisión ni de los
commits offline. Esperar correcciones del usuario en las tres aplicaciones;
NO continuar offline por defecto. Ver Web/docs/WEB_PRESENTATION_REVIEW_20261025.md.
El checkpoint offline inferior es histórico y conserva sus commits pendientes.

**Checkpoint2026-10-25 — productor publicado; admisión física v2 preparada localmente.**
Autorización CUMPLIDA, Web primero:8ef3c13 y Desktopa7c6886/b10076b PUBLICADOS.
Web CI40260138713 SUCCESS backend/frontend. Desktop CI40260167294 TERMINADA:
spine SUCCESS/nueve etapas; job/global FAILURE SOLO uploader/cuota02:56:59Z del26
(fecha local25). Protocol18, Edge470/11.492s, peer2, Desktop2359/270.854s;
MariaDB API30/184, perfil Laravel349/3426 y Android BUILD SUCCESSFUL8m49s.
Logs propios guardados; sin rerun, borrar artefactos, pago ni verde integral.

LOCALb2a0907 prepara submit_fenced y recovery en MISMO coordinador/store/escritor.
Carga bytes/hash/scope y precondición originales desde inbox; conserva referencia,
request/envelope/TTL originales en command_inbox, sin schema/migración/tabla nueva.
Guarda después de espera de lock Y dentro de tarea de envío: una transacción
registra admisión/hold externo/handoff MQTT/intento antes de ofrecer bytes.
Duplicados no renuevan prioridad/deadline/presupuesto. Comprueba vigencia tras
commit lento también. Física/protocolo v1 siguen intactos; SQLite9/Core10.

Antes del primer intento: rechazo atómico original en mismo journal/outbox/Sync,
sin comando físico ni ACK. Tras intento incierto/accepted: cambio de autoridad,
vencimiento o presupuesto agotado solo permiten QUERY acotado, no COMMAND ni
rechazo/expiración inventados. Reinicio conserva envelope/presupuesto y otra
sesión física no hace replay. Payload-only rechaza el mismo UUID v2; hash de
payload físico alterado no autoriza cambiar acción. No otro owner/cola/worker.

Verificación final nueva CPython3.10:495 Edge enumerados por plataforma,
Windows449 PASS/46 skips38.025s; Linux486 PASS/9 skips40.773s, copia nativa
efímera sin red.25 métodos nuevos, cero skips añadidos. Ocho contratos0.814s y
ocho espejos/manifiesto Mobile28 PASS; compile/diff PASS. Los primeros comandos
discover sin -t . dieron dos errores de importación: corregido el comando,
no tests/deadlines/skips. Se corrigieron transacción anidada inicial, fixture del
mapper y lectura de uptime ACK conforme al protocolo existente. Invocaciones
Windows en sandbox interrumpidas sin resultado; suites efectivas con loopback
asyncio permitido. Logs: .artifacts/history-api-tests/fenced-physical-*-verified.log.
Detalle: DESKTOP_FENCED_PHYSICAL_ADMISSION.md. Web/Mobile runtime sin cambios.

#27/Fase31 OPEN. MqttIntentIngress sigue dejando matching v2 received: todavía
NO conecta al método nuevo ni al físico v1. Sin servidor, Jetson, credenciales,
DB persistente, hardware/firmware, adapter serial real, writer humano v2, timer,
IPC/UI WRITE o cámara activados. No aceptación física ni offline completo.

Siguiente: solicitar push Desktopb2a0907+continuidad a origin/feature/db-v2 y
verificar CI propia. Después conectar MQTT/HTTPS/recovery a submit_fenced,
probando handoff/ACK/cancelación/reinicio y cerrando vías v1/legacy del mismo
actuador antes de activar el recorrido. La guarda por UUID aún no excluye una
orden legacy distinta. Mantener MISMO transporte/protocolo, sin otro servicio ni
hardware real. Luego productor local autenticado/timer/devolución causal/WRITE.
Cámara/calendarios/HIL/manuales/aceptación siguen pendientes; no cierre de #27.

**Corte anterior — receptor/Core10 antes de publicar y conectar productor:**

**Checkpoint2026-10-25 — receptor de rechazos/Core10 local; productor Edge pendiente.**
Push autorizado9f8cb86+0179c9c CUMPLIDO a origin/feature/db-v2. CI propia40240775435
TERMINADA: spine SUCCESS/nueve etapas; job/global FAILURE SOLO uploader/cuota.
Simulación siete bloques PASS: Protocol18, Edge457/11 skips16.060s, peer2,
Desktop2359/9 skips198.201s/Core9 temporal. MariaDB27/162 PASS, perfil Laravel
323/3273 PASS y Android BUILD SUCCESSFUL7m7s. No timeout nuevo ni rerun/borrado/pago.
No afirmar causa única del timeout anterior ni verde integral.

Web LOCALe3a73e9 prepara command.rejected en MISMO batch/endpoint Sync: cinco
campos, dos motivos, UUID/scope/snapshot ORIGINAL, tiempos y contradicción con
aceptación física; failed/expired sin ACK ni estado físico inventados. Evidencia
serializada sobre la fila de orden antes del event log. Proyección/recibo atómicos,
terminales/causas/tiempos conservados, sin cambios desired/reported/MQTT ni API nueva.
Contrato Python, schema/OpenAPI y goldens espejados amplían catálogo sin alterar
los nueve casos antiguos. Productor/mapper/recovery Edge todavía NO modificados.

Desktop LOCAL9e6e55a prepara Core10: mismo CHECK ampliado en fresh y migration010 explícita,
34 tablas/una vista, semillas/métricas/versiones ajustadas, instalador dinámico
existente y verificadores reales auditados. Nuevo verifier se integra al de
autoridad existente; perfil CI incluye pruebas del receptor y pin exacto Webe3a73e9.
No packaging paralelo ni auto-migración. SQLite Edge sigue9. DEC-096 parcial:
receptor/SQL primero; publicación durable y recuperación histórica aún pendientes.

Verificación nueva: Laravel607/4927 PASS Windows46.64s y Linux443.54s; después,
34 contratos/OpenAPI PASS Windows1347 assertions; final Linux34/1349 PASS13.40s
incluye nuevo ejemplo cerrado y últimos dos negativos.
Los dos negativos JSON estructurados añadidos al final pasan PHP4/31 y Python6
Windows/Linux3.10; no TypeError. Edge458 enumerados Windows49.644s/46 skips PASS;
harness Laravel existente6 PASS8.769s (regresión, aún no productor de rechazo).
Core10 fresh/verdadero CHECK9→10 temporales35 checks PASS; autoridad27+rechazos35
PASS al encadenarlos y procedencia fresh/v7→10 existente45 checks PASS. MariaDB
API30/184 PASS Windows16.15s, Linux nativo4.79s.
Contrastes anteriores: Windows tres corridas29/30 con un timeout cada una en casos
antiguos diferentes; Linux sobre bind Windows28/30, dos timeouts222.93s. Mismos
tests/deadlines, sin skips ni cambios al worker: contraste nativo mejora startup/I/O,
pero no confirma una causa única de todos los timeouts Windows. No contar intentos
fallidos como PASS. Suites generales incluyeron un fallo inicial de conteo OpenAPI
9→10 corregido; fixtures HTTP inicialmente sin header/ruta de receipt corregidos.
Build Vite/Pint/diff PASS. Diez contratos/pin/frontera y ocho espejos/manifiesto
PASS; Mobile conserva28 operaciones. Evidencia temporal en .artifacts/history-api-tests.

Ninguna DB persistente, servidor, Jetson, secreto, firmware, serial ni hardware
modificados. Contenedores propios de pruebas eliminados al terminar. No activar
writer humano v2, broker/ACL, timer ni IPC/UI WRITE por tener este receptor.
#27/Fase31 OPEN. Web ahead1 limpio; Mobile196229b intacto. Commits Desktop y
continuidad se identifican con Git; este checkpoint no autoriza nuevos push.

Recuperación tras interrupción: código ya commiteado y pruebas confirmadas en logs;
solo faltaba este commit de continuidad. Sin contenedores temporales propios
remanentes. No se repitieron suites ni se publicó trabajo nuevo.

Siguiente: solicitar push de Webe3a73e9 PRIMERO y Desktop9e6e55a+este checkpoint
después; verificar CI propia. Luego implementar productor de rechazos
en MISMO inbox/outbox/Sync: decisión/journal/outbox atómicos, hora y precondición
originales, recuperación acotada ANTES de LIMIT de terminales6b sin publicación,
duplicados/respuesta perdida y recibos durables, sin recaptura ni envío físico.
Después admisión/recovery físico con precondición hasta envío y exclusión de bypass
v1, productor/timer/WRITE seguro. Cámara/calendarios/HIL/aceptación siguen pendientes.

**Corte anterior, diagnóstico antes de publicar y preparar receptor:**

**Checkpoint2026-10-25 — recepción publicada; diseño de rechazo aprobado; timeout CI en investigación.**
Push autorizado cumplido: Weba76fa34 y Desktop6b78065 PUBLICADOS, Web primero.
Web CI40233815483 SUCCESS. Desktop CI40233823371 FAILURE: timeout1200s del bloque
de simulación21:27:19Z Y uploader/cuota. Espejos/harness Laravel6 PASS2.018s y
MQTT TLS1 PASS1.803s; simulación/etapas posteriores NO acreditadas en esta CI.
No afirmar fallo solo por cuota. No rerun ni deadlines ampliados. Nuevo LOCAL
9f8cb86 corrige observabilidad de CI: salida redirigida en vivo compartida por
ambos orquestadores, sin callbacks PowerShell/hilos nuevos ni espera EOF sin límite.
La causa del timeout ORIGINAL aún no está confirmada. Diseño/continuidad en este
checkpoint local. Weba76fa34 y Mobile196229b limpios; runtime/contratos API intactos.
#27/Fase31 OPEN. Sin DB persistente, servidor, Jetson, credenciales, firmware,
serial o hardware modificados. Ningún workflow/cola/servicio/config nuevo.

MqttIntentIngress usa MISMO inbox/owner/transacción para MQTT y HTTPS v2.
Decodifica JSON estricto sin cambiar contratos/lectores v1; guarda bytes originales,
UUID, recibo de transporte y decisión atómicos. Comprueba sitio/dispositivo/
actuador/generación/cabeza automática y TTL. Sin cabeza, modo local o generación
antigua: rejected terminal; vencimiento: expired. Duplicados tras reinicio o cambio
de transporte no reviven la orden, renuevan autoridad ni añaden otro recibo.
Recuperación reevalúa deferred contra cabeza/reloj actuales. Errores de SQLite
revocan la transacción y no permiten ACK/cursor. Rechazos válidos sí permiten
avanzar catch-up: no quedan esperando a que termine el periodo local.

Un match todavía queda received y NO se pasa al ingreso físico v1, que perdería
la precondición. command.received solo acredita transporte; rechazo durable en
inbox/journal local, aún NO publicado como resultado al servidor. command.failed
presupone evidencia física: no inventar uptime/ACK para representar un rechazo
previo al envío. HTTP/SCADA normales siguen v1; broker/ACL v2 sin activar.

Verificación:457 Edge enumerados Windows31.114s/46 skips y Linux36.410s/9 skips,
PASS ambos;14 casos nuevos,42 focales/1.655s PASS. Harness Laravel real6 PASS
8.297s incluye feed mixto/rechazo tras devolución/reapertura/dedupe. No TLS real,
serial ni HIL. Diez contratos/pin/frontera PASS0.845s, ocho espejos/manifiesto y
compile/diff PASS. El fixture inicial intentó vaciar metadata del cursor: corregido
aislando las dos pruebas de orden de transporte, sin relajar producción/deadlines.

Verificación de CI local nueva:2 métodos/10 escenarios de procesos sintéticos
PASS Windows15.973s y Linux15.622s (CPython3.10/PowerShell real). Prueban entrega
antes de liberar un hijo, éxito/exit7/timeout/salida continua y evidencia de fallo.
Negativos reprodujeron pérdida de salida en timeout y ausencia de entrega en vivo.
Redirección heredada no funciona en Windows: solución final usa StreamReader
explícito, presupuesto64 líneas/turno y mismo deadline, limpieza5s si EOF no cierra.
Diez contratos/pin PASS1.180s y ocho espejos/manifiesto/ContractsOnly PASS con helper
real. Linux Edge sin root457/11 skips PASS63.590s; Windows457/46 PASS37.217s.
Reproducciones anteriores interrumpidas para diagnóstico NO son PASS. Reproducción
FINAL portable PASS/siete bloques: Protocol18/0.041s, Edge457/46 skips31.270s,
firmware host+oráculo39 frames, peer2/3.654s y Desktop2359/8 skips450.299s sobre
Core9 temporal recién instalado. Contenedores propios eliminados. Log:
.artifacts/history-api-tests/ci40233823371-portable-simulation.log. Sin deadline
ampliado/skips añadidos a pruebas existentes. No acredita aún la CI remota nueva.

La revisión automática rechazó el primer parche por exigir autorización del diseño
exacto compartido; NO se aplicó parcialmente ni se intentó otra vía. El usuario
respondió después «Sí, apruebo ese diseño y su implementación local». Diseño
DESKTOP_COMMAND_REJECTION_DESIGN.md ACCEPTED / NO IMPLEMENTADO: evento de cinco
campos, dos motivos, proyección failed/expired sin ACK y Core10 para ampliar CHECK.
SQLite Edge sigue9. No deployment/migración persistente/hardware/push nuevo autorizado.

Siguiente: solicitar push del diagnóstico9f8cb86 y continuidad a origin/feature/db-v2;
comprobar CI propia, resolviendo causa concreta si reaparece el timeout. Diseño
de rechazo YA APROBADO conserva autorización local; después implementar contrato/receptor/SQL fresh10 y
upgrade9→10 temporales PRIMERO; después productor Edge en MISMO Sync/inbox/outbox,
con recuperación de rechazos anteriores basada en evidencia original. Probar
receipts/respuestas perdidas y no actuación; solo después admisión/recovery físico
que conserve y compruebe la precondición original hasta el envío. Después productor/
timer/restart y exclusión de bypass v1/legacy antes de IPC/UI WRITE. Cámara/
calendarios/HIL/manuales/aceptación siguen pendientes; ninguna acción Jetson ahora.

**Corte anterior2026-10-25 — persistencia/publicación causal Edge preparadas, sin WRITE.**
Rama feature/db-v2, implementación LOCAL512b7ab y continuidad en este commit.
Web feature-valencia LOCAL4dd112d (bridge test-only/docs); Mobile196229b sin cambios.
Push autorizado Web6663fd3 y Desktop30a8ef3 cumplido, Web primero. Nuevos commits
NO publicados. #27/Fase31 OPEN. Sin DB persistente, servidor, Jetson, credenciales,
firmware, serial o hardware modificados. Contenedores propios efímeros eliminados.

CI Web40182634361 sobre6663fd3 SUCCESS backend/frontend. Propia Desktop40182648686
sobre30a8ef3 TERMINADA: spine SUCCESS, job/global FAILURE SOLO uploader/cuota
2026-10-25T10:11:53Z. Protocol18, Edge416/9.310s, peer2, Desktop2357/245.149s
enumerados; MariaDB19/109 PASS2.84s y autoridad fresh/upgrade27 checks PASS.
Web perfil267/3063 PASS4.70s, harness real4/1.831s; Android BUILD SUCCESSFUL8m50s,
spine9 pasos PASS. Sin rerun/borrado/pago ni verde integral. No cubre512b7ab local.

SQLite Edge v9 (independiente de Core v9) conserva hechos/cabeza causal y usa
MISMO inbox/outbox/Sync/HTTPS. Origen local_recovery explícito, validado contra
actor/hash originales; excluido del recorrido físico ANTES del límite. Migración
reconstruye inbox solo para ampliar CHECK, copiando todas sus columnas/estados;
dos tablas de autoridad, sin backfill de hechos o autores. Fresh/v8→v9 y rollback
probados SOLO temporales. Reutiliza owner/BEGIN IMMEDIATE, no backend/worker nuevo.

Publicación acotada: registro original→recibo durable→cambio causal→recibo durable
antes de resultados recovery. Predecesores filtrados ANTES de LIMIT; conflictos
retienen descendientes/resultados, sin rebase ni replay; otros actuadores y
telemetría continúan. UUID/cuerpo originales tras reinicio/respuesta perdida,
401/403 sin fallback,429/backoff existentes. Recibos no son ACK ni vencen holds.
NO productor de intervenciones, timer, v2 writer/feed/ingress o IPC/UI WRITE activos.

Verificación NUEVA:442 Edge enumerados completos Windows397 PASS/45 skips25.910s,
Linux434 PASS/8 skips33.796s (copia nativa efímera, red deshabilitada, wheel paho
fijado/hash).26 casos nuevos:21 storage/sync/migración,4 HTTPS,1 harness.69 focales
PASS Windows4.001s/Linux5.088s antes de guarda física final; suites completas
finales incluyen esa guarda. Harness Laravel real5 PASS4.157s sobre estado final.
Diez contratos/pins/frontera
PASS0.690s y ocho espejos/manifiesto PASS. Compile/Pint/sintaxis/diff PASS.
Primeros fixtures Windows dejaron conexiones SQLite abiertas: corregidos con
closing, sin relajar tests. Guardas de versión CLI/futuro actualizadas a9/10.

Siguiente: solicitar push Web4dd112d PRIMERO y Desktop512b7ab+continuidad después,
comprobar CI propia. Luego auditar escritores centrales y conectar la precondición
original a creación v2 (misma transacción aun con MQTT apagado), antes de feed/
ingress/rechazos. Sin actualizar órdenes v1 ni rebasar al publicar. Después timer/
restart/admisión IPC/UI segura. Cámara/calendarios/HIL/manuales/aceptación siguen
pendientes. #27 no cerrada; ninguna acción Jetson requerida ahora.

**Corte anterior2026-10-24 — contrato causal de autoridad preparado, inactivo.**
Rama feature/db-v2; push autorizado4a7a68c/e5eba23 cumplido. Nuevos LOCALES
Web5e203a7 (feature-valencia) y Desktop05165e3, más continuidad en este commit.
Mobile196229b sin cambios. Sin SQL, DB del usuario, servidor, credenciales,
Jetson ni hardware modificados; sin endpoint/MQTT v2/WRITE humano activados.

CI propia40151191083 sobree5eba23 TERMINADA: Verify ecosystem integration spine
SUCCESS; job/global FAILURE SOLO uploader/cuota. Protocol18, Edge400/9 skips
8.888s, peer2, Desktop2356/9 skips244.731s, MariaDB registro5/34 PASS; harness real4
PASS1.287s, Android BUILD SUCCESSFUL8m53s y spine8 pasos PASS. Sin rerun/borrado/
pago ni verde integral. Esta CI NO cubre los nuevos contratos locales.

DEC-095 sigue aceptada: prioridad local cinco minutos por actuador y devolución
automática. Web5e203a7/Desktop05165e3 preparan schema, fixtures idénticos y
validadores puros: cambios UUID enlazados por predecesor (no orden UTC), receipt
ligado al hash original y command-request v2 con precondición por actuador.
Renovar generación también al terminar intervención impide aceptar mensajes
creados durante ella. MQTT v1/registro DEC-094 y serial quedan intactos.
No autorización humana ni timer/persistencia/ejecución implementados por validar
este DTO. Canon: Web/docs/sync/control-authority/v1/README.md; auditoría/evidencia
en DESKTOP_LOCAL_COMMAND_SYNC_AUDIT.md. No API nueva fuera del backend existente.

16 casos nuevos por runtime;478 Laravel/4336 PASS Windows19.62s,31 focales PHP
Linux/308 PASS20.96s. Edge416 enumerados: Windows372 PASS/44 skips25.975s;
Linux nativo/copia temporal409 PASS/7 skips20.456s. Montaje Windows inicial:
dos timeouts de arranque95.848s; contraste nativo primero falló por copia
incompleta sin services, corregida SIN editar tests. No causa única confirmada,
no timeouts ampliados ni skips nuevos; no declarar resuelta la incidencia.
Contratos/frontera10 PASS0.663s; ocho checks espejos/manifiesto PASS. Compile/Pint/
diff PASS. Pin de CI ahora Web5e203a7 y perfil incluye sus16 pruebas; no job nuevo.

Siguiente: solicitar push Web5e203a7 PRIMERO y Desktop05165e3+continuidad después,
verificar sus CI. Luego preparar almacenamiento transaccional de autoridad/recibos
y precondición original, con fresh+upgrade/rollback en DB temporales antes del
endpoint/productores. Releer instaladores reales antes de SQL. Posteriormente
admisión/rechazos v2, timer/restart e IPC/UI manual simulados, sin bypass v1 ni
re-etiquetar órdenes antiguas. #27/Fase31 OPEN; cámara/calendarios/HIL/manuales/
aceptación siguen pendientes. Ninguna acción Jetson requerida ahora.

**Corte anterior (registro ecc259d, ya publicado con00ec5a2):**

Push autorizado b9a11f0/8d72c7b cumplido. Ecosystem40145357070 sobre8d72c7b
TERMINADA: verificaciones SUCCESS; job/global FAILURE solo uploader/cuota
2026-10-25T00:21:20Z. Protocol18, Edge377/8 skips9.490s, peer2,
Desktop2356/9 skips209.642s, MariaDB registro5/34, Web200/2674 PASS;
Android BUILD SUCCESSFUL8m30s, harness Python/PHP3 PASS0.932s y spine8 pasos PASS.
Sin rerun/borrado/pago ni verde integral. CI no cubre ecc259d local.

ecc259d reutiliza SyncCoordinator y adapter HTTPS/TLS/auth Edge existentes:
un registro local por tick, UUID/cuerpo/autor originales, sin COMMAND/submit.
Guarda recibo contractual validado en outbox ANTES de exportar sus resultados.
Pérdida de respuesta/reinicio repite registro de hechos, no ejecución. Backoff/
Retry-After son durables; conflicto/protocolo/rechazo permanente cierran solo
ese registro con diagnóstico, sin recibo inventado ni liberar resultados.
401/403 conservan fallo de autoridad, sin fallback humano. Telemetría/órdenes
centrales y otras intenciones locales no quedan detrás del registro bloqueado.

SQLite Edge ahora v8 ADITIVO: columna nullable command_uuid e índices en outbox,
sin tabla/DB/owner/worker nuevos. Permite filtrar dependencias ANTES de LIMIT.
Upgrade v7 preserva payload/hash/IDs/credencial/guard y encola SOLO hechos ya
guardados; no inventa actores. Filas antiguas sin proveniencia quedan retenidas
con advertencia de journal. No cambiar Core MariaDB v8 ni confundir sus versiones.
El schema/fixtures compartidos no cambian. Órdenes externas conservan orden/retry.

Edge397 enumerados FINAL: Windows353 PASS/44 skips25.162s; Linux390 PASS/7 skips
67.101s.20 casos nuevos (uno en harness opt-in existente). Harness real Laravel
Windows4 PASS3.511s, incluido registro→respuesta perdida→reinicio→recibo→resultado
aceptado, un registro central y cero MQTT/desired/dispatch. Contratos/frontera9
PASS0.916s; compileall/diff/ContractsOnly PASS. Tests de upgrade/rollback y
credencial sintética PASS. Primera suite Linux tuvo dos timeouts runtime; focal16
PASS4.973s y repetición completa PASS sin ampliar límites. Detalle/fixtures
corregidos en DESKTOP_LOCAL_COMMAND_STORAGE.md. No aceptación Jetson/HIL/TLS real.

Siguiente de ese corte: push y auditoría, ya realizados; resultado de su CI y
gate funcional actuales arriba. No activar WRITE antes de concretar política y
contrato. Cámara/calendarios/HIL/manuales/aceptación siguen pendientes.

**Corte anterior (histórico) — almacenamiento entonces local, ya publicado:**
Ramas Desktop feature/db-v2/Web feature-valencia. Nuevos LOCALES Desktopd92f07c
y Webc3a538a; continuidad en este commit. Árboles limpios al cerrar, Mobile196229b
sin cambios. No DB persistente, Jetson, credencial ni hardware modificados.

Push autorizado Web591f9f9 y Desktop5527208/c7de763 cumplido. CI Web40127213085
SUCCESS backend/frontend:423 Laravel/3992,12 MariaDB/100,20 frontend,build/audit0.
Desktop40127219173 sobrec7de763 TERMINADA: ecosystem SUCCESS; job/global FAILURE
SOLO uploader/cuota20:02:40Z. Protocol18, Edge359/7 skips5.905s, peer2,
Desktop2354/9 skips152.251s, Web138/2267, Android BUILD SUCCESSFUL6m4s,
harness Sync2 PASS0.491s y mirrors/Sync/MQTT mTLS/contrato7/ecosistema6 PASS.
Sin rerun/borrado/pago ni verde integral. Esta CI no cubre los commits nuevos.

Nuevo bloque: origin central/edge_local, una tabla de cuerpo/actor/hash/recibo
inmutable, fresh31 tablas/Core v8 y migration008 aditiva. Guardas feed/MQTT y
selector Core impiden reejecutar historia pending/sent; lectura/historial intactos.
No endpoint/productor aún. SQL valida integridad, no autoridad/dominio completos.
Core completo PASS:42 integridad/upgrades anteriores/fresh y45 comprobaciones
fresh+upgrade v7→v8. Verificador v7 final y45 finales revalidados. Laravel completo
428 PASS/4029 Windows36.44s, focal Linux42/371 en54.24s; Python5 ambos/12 con pins,
harness real2 PASS1.777s. Pint/compile/diff/ContractsOnly PASS. Fallos SQL/fixture
reproducidos y corregidos; DESKTOP_LOCAL_COMMAND_STORAGE.md contiene detalle.

Siguiente: solicitar publicación Webc3a538a y Desktopd92f07c + continuidad,
Web primero por pin; comprobar CI propia. Después implementar registro
transaccional/idempotente en la MISMA API, con principal Edge y autoridad actual,
UUID original/conflictos/recibo estable; pruebas temporales, sin desired/MQTT.
No migración real: estas guardas Web requieren Core v8 antes de desplegar.
Arbitraje WRITE/productor/cámara/calendarios/HIL/manuales/aceptación pendientes.
#27/Fase31 OPEN; no necesitas actuar en Jetson ahora.

**Corte anterior (histórico) — contrato entonces local, ya publicado:**
Ramas Desktop feature/db-v2 y Web feature-valencia; base local5527208/Web591f9f9.
Push autorizado Web754c685 y Desktop084e147/dd944b7 cumplido. Web40122680835
SUCCESS backend/frontend:416 Laravel/3877 aserciones,12 MariaDB/100,20 frontend,
build/audit0. Desktop40122687575 sobredd944b7 TERMINADA: ecosystem PASS, job/global
FAILURE solo uploader/cuota19:08:10Z. Protocol18, Edge354/7 skips7.099s, peer2,
Desktop2353/9 skips234.643s, Web131/2152, Android BUILD SUCCESSFUL9m28s,
harness Sync real2 PASS0.825s y mirrors/Sync/MQTT mTLS/contrato7/ecosistema6 PASS.
No verde integral, rerun/borrado/pago ni otra CI nativa por esta unidad Edge.

Nuevos LOCAL Web591f9f9 y Desktop5527208: contrato local-command-registration.v1,
schema/46 negativos/digests espejo, validadores puros/receipt ligado a contenido,
OpenAPI CONTRACT_ONLY sin ruta y guarda de no activación. DEC-094 registra alcance
aceptado; no endpoint, migración, productor, control físico ni permisos reales.
No cambia Sync/MQTT previos, Mobile ni dependencias. CI pin nuevo requiere Web primero.
Laravel completo423 PASS/3992 aserciones Windows24.38s; focal43/1485 Linux41.23s.
Edge contrato+fronteras38 PASS Windows1.437s/Linux2.355s; contratos/pin7 PASS0.368s,
PS ContractsOnly/mirrors/Pint/compileall/diff PASS. Una corrida quiet sin salida
cerrada solo en sus PID; mismos38 PASS y probe acotado no reprodujo causa. Detalle
DESKTOP_LOCAL_COMMAND_CONTRACT.md; no atribuirlo a TEMP ni retocar producto/skips.

Siguiente: solicitar push de estos nuevos commits a las mismas ramas, Web primero;
comprobar CI propia y después revisar install/upgrade Core v7 para evolución
aditiva de proveniencia/recibo y exclusión de TODO despacho en MariaDB temporal
fresh+upgrade, antes del endpoint/consumidor y de exponer WRITE local. Arbitraje,
cámara/calendarios/HIL/manuales/aceptación siguen pendientes. #27/Fase31 OPEN.
No acción Jetson ni DB persistente/hardware real en este corte.

**Corte anterior (histórico) — auditoría/fix entonces locales, ya publicados:**
Push autorizado097d9a2/1ff9034 cumplido a Desktop origin/feature/db-v2.
CI propia40088922331 sobre1ff9034 TERMINADA: verificaciones ecosystem PASS;
job/global FAILURE solo uploader/cuota11:27:07Z. Protocol18, Edge353/6 skips
6.951s, peer2, Desktop2353/9 skips229.928s, Web131/2152 aserciones, Android
BUILD SUCCESSFUL8m51s; mirrors/Sync/MQTT mTLS/contrato7/ecosistema6 pasos PASS.
Sin rerun/borrado/pago ni verde integral. Cubre sudo publicado, NO el fix nuevo.
Web754c685 LOCAL preserva rejected al repetir un batch previamente rechazado:
antes devolvía duplicate+error, inválido para Edge. FAIL reproducido antes del
fix; Laravel completo416 PASS/3877 aserciones en Windows20.76s y Linux185.43s;
focal18/149 Windows2.90s
y Linux23.91s. Sin cambio de schema/fixtures, nueva orden, ACK ni ejecución.
Primera suite Linux18 fallos/398 PASS por cache Blade ausente en tmpfs; causa
reproducida, carpetas temporales preparadas y416 PASS sin cambiar producto/skips.
Harness Edge/Laravel real en memoria2 PASS1.710s: respuesta perdida/reapertura,
rechazo terminal guardado, cero items pendientes y órdenes centrales sin cambiar.
Bridge stdin, no red/TLS/serial/HIL. Sync/reglas/ingress28 PASS Windows1.188s/
Linux1.467s; contratos/pin6 PASS0.243s, py_compile/diff PASS. Desktop084e147
LOCAL contiene test/pin Web754c685, aún sin publicar ambos; Mobile sin cambios.

DESKTOP_LOCAL_COMMAND_SYNC_AUDIT.md documenta hallazgos y propuesta NO aceptada:
proveniencia inmutable antes de I/O; registro de hechos con UUID original y actor
local, sin MQTT/desired/replay; exclusión explícita de feed; recibo antes de
resultados. No otro backend/DB. No exponer WRITE ni reconstruir actores viejos.
La fila smart_rule_intents mutable por actuador y escrita tras submit no sirve
como proveniencia histórica garantizada. El arbitraje remoto/local sigue gate.
Siguiente: solicitar publicación Web754c685 y Desktop test/pin/docs; publicar Web
primero, pues el pin Desktop requiere ese SHA. Después formalizar contrato aditivo
de registro/proveniencia y migraciones fresh+upgrade en DB temporal, antes de
implementar control local. Ninguna Jetson/configuración/credencial real modificada.
#27/Fase31 OPEN; cámara/calendarios/autonomía física/manuales/aceptación pendientes.

**Corte anterior (histórico) — canal/CLI sudo097d9a2 entonces LOCAL, ya publicado:**
Push autorizado93f959b/cc7eda1 cumplido a Desktop origin/feature/db-v2.
CI propia40079357703 sobrecc7eda1 TERMINADA: verificaciones ecosystem PASS;
job/global FAILURE exclusivamente uploader/cuota09:02:29Z. Protocol18,
Edge330/6 skips7.429s, peer2, Desktop2353/9 skips252.858s, Web131/2152 aserciones,
Android BUILD SUCCESSFUL9m2s, mirrors/Sync/MQTT mTLS/contrato7/ecosistema6 pasos
PASS. Sin otra corrida nativa por paths Edge, rerun/borrado/pago ni verde integral.
Esta CI cubre base publicada, NO097d9a2 local.

097d9a2 implementa canal Unix administrativo separado y herramienta sudo para
RECUPERACIÓN LOCAL, no cuentas API/Linux. Opt-in LOCAL_ADMIN_SOCKET, parent0700
preexistente/socket0600 creado por owner, UID0 kernel, un cliente,4 KiB/deadline5s y300s de entrada
TTY tras status. CLI status/init/rotate comprueba peer/path/inode del servidor
antes del secreto; frase oculta/confirmada, sin argv/env/stdin ni eco de errores.
Un solo owner/store/hashworker con lectores; alta inicia lectura SOLO si ya
configurada explícitamente. Bind fallido no convierte commit en fallo; sin
retries/reparación de permisos, stop evita bind tardío y drena. Ningún ajuste,
cuenta, directorio/grupo o servicio real modificado; producción/pyserial gated.

23 nuevas pruebas. Edge353 enumerados: Windows312 PASS/41 skips19.262s, Linux
root349 PASS/4 skips64.644s. Windows omite37 Linux-only+4 opt-in; Linux no-root
conserva2 skips UID históricos. Focal no-root36 PASS16.173s: positivos simulan
solo autoridad OS; rechazo real no-root no simulado. ChildUID65534 real se rechaza
aun con permisos relajados SOLO en fixture; container root positivos sin parches.
CLI real→IPC→scrypt real→SQLite privado temporal PASS Linux: init/read/rotate,
identidad conservada/sesión antigua inválida, serial simulado sigue y cero commands.
Entrada TTY sintética, no aceptación terminal/RSS/hardware Jetson. Fronteras/UI34:
Windows33 PASS/1 skip2.591s, Linux34 PASS4.185s. Compileall/pip check/diff PASS.
Se corrigieron fixture Windows AF_UNIX y sincronización del inicio de drenaje;
sin relajar producto/timeouts ni ocultar fallos con skips.
Detalle DESKTOP_LOCAL_PROVISIONING.md. #27/Fase31 sigue OPEN.

**Corte anterior de base93f959b — publicado concc7eda1:**
Push autorizadoe8fa1e5/a94b40c cumplido a Desktop origin/feature/db-v2.
CI propia40077075313 sobrea94b40c TERMINADA: verificaciones ecosystem PASS;
job/global FAILURE exclusivamente uploader/cuota (08:27:58Z). Protocol18,
Edge313 enumerados/6 skips8.130s, peer2, Desktop2353/9 skips255.362s,
Web131/2152 aserciones y Android BUILD SUCCESSFUL9m12s; mirrors/Sync v1/MQTT
mTLS PASS, contrato7/ecosistema6 pasos PASS. Solo ecosystem corresponde a paths
Edge; paquete Desktop no contiene Edge ni cambió, sin otra corrida nativa.
No verde integral, rerun/borrado/pago/deployment/HIL. Cubre arranque publicado,
NO93f959b local; Linux CI no-root omite2 fixtures UID además de4 opt-in.

93f959b PUBLICADO prepara provisión/rotación en MISMO LocalRecoveryAccess/worker/store,
sin RPC/CLI/credenciales reales. Alta exige versión nula; rotar generación exacta
y conserva principal. Valida frase antes de admitir; journal sin secretos antes
del hash, deriva fuera del loop sin tx abierta, revalida generación y confirma
credencial/auditoría juntas. Recibo solo UUID/principal/generación. Sin cola,
otro threadpool/DB/migración/contrato Sync. Login comparte slot; lecturas vigentes
continúan durante derivación. Rotación confirmada revoca solo recuperación.
Cancelar solicitante no libera slot ni aborta admisión: puede confirmar sin
recibo, no replay automático. Stop del owner drena y no instala después de cerrar.
Puerto interno confiable NO equivale a comprobación de autoridad OS.

17 casos nuevos;48 focales PASS Windows2.754s/Linux4.657s. Edge330 enumerados:
Windows298 PASS/32 skips16.076s; Linux root326 PASS/4 skips49.812s, sin nuevas
omisiones. Cliente/UI/fronteras34:33 PASS/1 skip Windows2.699s,34 PASS Linux3.829s.
Scrypt REAL con alta/login/rotación y rechazo de contraseña/sesión vieja PASS
Windows/Linux, solo frases sintéticas y SQLite privado temporal; sin commands/
outbox. Compileall/pip check/diff PASS. Primer focal usó namespace/cwd incorrecto
y no cargó tests; corregido, sin fallo de producto/timeout ampliado.
Usuario acepta sudo en Jetson para instalar/cambiar contraseña (DEC-093),
separado de Web/lectura y sin detener Edge. Contrato/TTY/IPC administrativos aún
sin exponer/implementar. DESKTOP_LOCAL_PROVISIONING.md. #27 sigue OPEN.

**Evidencia anterior de UI publicada9f7c28e, no CI del nuevo owner/provisión:**
CI propia40075522802 sobre9f7c28e: verificaciones ecosistema PASS; job/global
FAILURE SOLO uploader/cuota. Mirrors/Sync v1/MQTT mTLS/Protocol18 PASS;
Edge295 enumerados/6 skips5.667s, Desktop2353/9 skips173.830s, peer2 PASS,
Web131/2152 aserciones y Android BUILD SUCCESSFUL6m42s; contrato7/ecosistema6
pasos PASS. Linux CI no-root omite dos fixtures UID además de cuatro opt-in.
CI nativa propia40075522703 mismo SHA: ambos jobs FAILURE solo cuota uploader;
AMD64 lifecycle/build/runtime/instance lock PASS,40 focales y2168 enumerados/
12 skips273.168s; ARM64 build/runtime PASS,2115/12 skips210.155s y36 focales.
Media opcional AMD64 SKIPPED después del uploader. No rerun/borrado/pago ni
verde integral. Estas CI cubren74f0d0b publicado, NO el nuevo arranque e8fa1e5.

e8fa1e5 PUBLICADO conecta opcionalmente IPC al MISMO owner Edge: par explícito de ruta/
allowlist de UID, sin defaults ni nueva DB/proceso/lector. Bootstrap conserva
SQLite privado; directorio IPC separado debe existir y credencial propia debe
estar provisionada. Sin ella: health UNPROVISIONED y ningún listener/cuenta.
Fallo de endpoint: código estático, sin bind retry ni detener serial/cultivo.
Solo --run compone; check/self-test/diagnostics no abren IPC. Config/servicios/
permisos reales sin cambiar; producción/pyserial sigue fail-closed.
Al cerrar Edge, listener/canales se cierran y hash iniciado se drena antes de
liberar SQLite/lock, incluso cancelado; plazo previo puede informar fallo de
cierre, no garantiza recuperación ante kill/corte eléctrico. Cerrar Desktop
continúa sin OFF ni detener Edge/fuente cámara/otros visores (DEC-090).

18 nuevas pruebas. Edge313 enumerados: Windows281 PASS/32 skips17.217s;
Linux root sin red309 PASS/4 skips50.773s. Windows omite28 Linux-only; Linux
no-root omite además2 fixtures UID históricos. Focales config/runtime25 PASS
Linux15.926s; UI/cliente/fronteras Desktop34: Windows33 PASS/1 skip2.563s,
Linux34 PASS4.845s. Compileall/pip check/diff PASS. Simulación usa una sola
sesión/link/store, TELEMETRY cero comprobada como live en cliente real y otro
visor sobrevive a logout; sin commands. Credencial/KDF sintéticos en fixtures,
no nuevo benchmark ni provisión persistente. Se corrigió aserción de orden de
retirada del inode y cleanup del fixture, no timeouts de producto ni skips.
Diseño/evidencia completa: DESKTOP_LOCAL_READ_IPC.md. #27/Fase31 OPEN.

Main API8cc27c2 PUBLICADO selecciona APIAuthenticationWindow con ajustes compartidos
HYDROBOX_API_BASE_URL + HYDROBOX_API_SITE_KEY. CA/cliente/sesión inicializados
en BackgroundCall, luego login existente y HomeAPIPorts sobre UNA identidad
humana API. Rol/sitio/scopes servidor; development NO omite auth. Sin otro
runtime/DB/scheduler/tick/gateway, ni segundo login de cámara. Sin ajustes
comunes sigue entrada legacy anterior, NO fallback ante fallo TLS/login/red;
legacy aún no retirado ni equivalente a offline. Configuración real sin cambiar.
Relay opcional HYDROBOX_CAMERA_RELAY_ORIGIN usa base/sitio/transporte común.

Root conserva coordinador PDF existente y token opaco por login; observa estado
local100ms sin HTTP adicional. Logout/exit corta admisiones/contexto, detacha
vistas/timers/formularios; BackgroundCall.cancel_pending descarta entrega y
libera callable si runnable aún no reclamó la operación, sin liberar running
hasta entrega Qt. Trabajo ya reclamado termina, incluido lock/HTTP/readback;
no abort/replay/rollback ficticio. Retiene owners/READ/PDF/media/modales y
frames hasta drenaje, limpia SU playback antes de logout humano y solo entonces
retira widgets/controllers y ofrece login/exit. PDF admitido se guarda una vez;
el no admitido se cancela. Error de logout remoto visible, sin reintento; salida
con error espera cierre explícito del aviso. finally conserva Qt/instance lock.
DEC-090 sin6OFF ni detener fuente cámara Edge; no acredita servicio físico.

cc29cd4 PUBLICADO añade recuperación Web desde el mismo login: URL HTTPS del backend
y prefijo de instalación, sin email/password/tokens; limpia contraseña, no abre
desde formulario terminado/oculto ni durante login pendiente. Reutiliza broker
Web existente, sin nuevo reset/API/almacén de identidad ni cambiar Web/Mobile.
5 pruebas nuevas;85 finales Windows9.709s/Linux13.852s PASS sin omisiones.
182 regresiones Linux previas PASS;38 Laravel/190 aserciones de recuperación/
perfil PASS con SQLite memoria/mail array. Primer focal Windows usó TEMP
restringido y falló PDF; misma suite con TEMP workspace PASS, sin parche producto.

Aceptación7/7 Windows64.615s PASS: Root/APIClient/HTTPS reales→Laravel PHP8.3→
Core v7 MariaDB10.6 canónico en tmpfs; auth SQLite memoria/migraciones explícitas,
marcas de propiedad, CA de test solo del proceso y localhost IPv4. Ambos roles,
8 páginas admin, perfil/alta+GET automático, orden pendiente y cierre sin6OFF,
respuesta perdida sin replay/ACK ficticio, otro visor misma cuenta sobrevive,
password exige login nuevo y broker Web GET200. Receptor simulado; no WHEP real.
Verificador scripts/verify-desktop-api.ps1 opt-in; soporte solo tests, no se
empaqueta en .deb ni agrega otro servidor/runtime al producto. Diagnóstico de
montaje corrigió UTF8 SQL/rutas caché Laravel Windows/localhost IPv6; no se amplió
timeout producto. Un contenedor propio quedó tras fallo inicial de cleanup y
se retiró comprobando label exacto; cleanup corregido, no quedan fixtures activos.
5 py_compile/PHP lint/parser PS/pip check/diff PASS. No DB persistente del usuario,
SMTP real ni Jetson.

Auditoría offline sobre0e48062: DESKTOP_LOCAL_OFFLINE_DESIGN.md publicado7e9337f;
usuario acepta canal IPC Unix (DEC-091), todavía no activo. Reusar store/coordinador
interno a Jetson, sin otra API HTTP/DB/runtime. Recuperación explícita y limitada,
lecturas automáticas; nunca fallback de WRITE online ambiguo. No decisiones
aceptadas de endpoint/hash/TTL/permisos por esa auditoría inicial; DEC-092 fija
después el perfil de recuperación limitado. Hallazgo estático:
SyncIngestRepository exige command_uuid previo en Core; órdenes locales/reglas
Edge necesitan registro aditivo de intención como hecho, NO reenviar ejecución.
Antes de WRITE: contrato/arbitraje/identidad local y receipt antes de resultados.
CameraRuntime consulta demanda central antes de captura; falta separar preview
local/remoto en único owner. Runner actual umbrales, calendario aún pendiente.
Auditoría previa7e9337f:184 enumerados/180 PASS/4 opt-in skips Windows/Linux.
Su evidencia y límites están en DESKTOP_LOCAL_OFFLINE_DESIGN.md, sección7.

774f3e0 PUBLICADO: domain/local_snapshot.py, DTOs inmutables de seis sensores/seis
actuadores, sin I/O/SQL/Qt/WRITE/composition ni listener. Sensor live solo con
boot/sesión actual+enlace físico+UTC no futuro+edad monotónica coincidente del
TelemetryCoordinator existente; sin confiar en timestamp persistido tras restart,
refrescar duplicados ni convertir ausencia/error en cero.208 enumerados/204 PASS/
4 skips Windows/Linux en ese corte publicado; no pantalla offline conectada.

c4ce197 PUBLICADO conserva boot_id/edge_session/uptime_ms/frame_seq en SQLite v6
aditivo. Fresh/upgrade v1/v5/reopen/rollback de DDL fallido probados; filas
anteriores conservadas, sin identidad inventada. Router expone edad monotónica
desde recepción, solo después del commit con outbox. Duplicados/reordenados no
renuevan edad; contradicciones se rechazan, wrap uint32 soportado. Restart/
disconnect/cambio de sesión no resucitan datos actuales. Proyección exige
correlación exacta y enlace físico; reported actual no equivale a ACK. Payload
Sync v1 intacto. Sin migrar DB persistente ni activar listener/UI/WRITE.

479f2a1 PUBLICADO corrige carrera preexistente detectada en Linux y reproducida
determinísticamente en cuatro fases de handshake: exigir ACTIVE antes de validar
capabilities evita error permanente por negociación incompleta. Ingress usa su
error transitorio existente, sin enviar/persistir comando antes de activación
ni ampliar timeouts/retries. Se conservan guardas posteriores de seguridad.

Final227 enumerados/223 PASS/4 opt-in skips Windows13.362s/Linux sin red33.053s;
34 focales coordinator/ingress/runtime y15 fronteras Desktop↔Edge PASS. Sync v1
real contra Laravel/SQLite temporal1/1 PASS2.970s. Compileall/6 py_compile/pip
check/diff PASS. El primer fallo de aserción CLI schema5 fue corregido a6;
la carrera se corrigió, no se añadieron skips. Evidencia/límites en diseño sección9.
Upgrade real exige respaldo SQLite consistente; binarios anteriores rechazan
schema posterior. Rollback requiere respaldo compatible preservando evidencia
posterior, no borrar tablas/columnas. El nuevo corte local usa v7, descrito abajo.

72d6ee2 PUBLICADO añade solo probe opt-in de scrypt128/64 MiB, sin Edge/DB/red ni
credenciales reales, configuración/dependencias o selección/fallback automáticos.
Cinco muestras por candidato +warmup/negativo: Windows medianas350.755/325.479ms;
Linux414.098/352.105ms. Memoria estimada, NO RSS ni aceptación Jetson. Seis tests
del probe usan KDF simulado; final233 enumerados/229 PASS/4 opt-in skips ambos:
Windows14.007s/Linux24.538s. Compileall/2 py_compile/pip check/diff PASS.

DESKTOP_LOCAL_RECOVERY_PROFILE.md / DEC-092 Accepted por respuesta explícita:
scrypt64 MiB fijo (stdlib),
password15–128 caracteres, sesión8h/idle30min con polling válido como uso, cinco
fallos/5min => espera30s sin bloqueo permanente; un hash off-loop sin cola.
No altera login API ni detiene cultivo/cámara por logout/expiración.

8b83755 PUBLICADO implementa formato validado, hasher por puerto, sesiones opacas
solo memoria ligadas a canal/generación, tiempos monotónicos y hasta4 sesiones.
SQLite v7 añade una tabla vacía, sin crear usuario por defecto; cuenta propia y
guard durable reutilizan único store/journal, sin nuevos eventos Sync/outbox.
Admisión de intento se persiste antes del hash, sin mantener tx durante worker;
cancelar no libera el slot ni borra el intento. Éxito confirma auditoría antes
de grant. Giro de credencial/cierre durante verificación no crea permiso tardío.
Cancelación al entregar elimina solo grant nuevo, conserva otro visor.
Instalar credencial es puerto confiable de owner: NO CLI/admin OS ni reset
expuesto. La validación peer añadida después NO autoriza provisión administrativa.
Sin composition runtime/UI/provisión real/hardware nuevos.

30 casos nuevos:263 enumerados/259 PASS/4 skips Windows13.466s y Linux sin
red27.108s. Sin nuevas omisiones; fakes para carga del KDF en suite. Scrypt real+
servicio+SQLite privado temporal1/1 PASS ambos, solo frase sintética. Fresh/v1/
v5/v6 upgrade y rollback DDL fallido PASS.15 fronteras Desktop↔Edge PASS0.163s,
Sync v1 real contra Laravel temporal1/1 PASS1.157s; compileall/5 py_compile/pip
check/diff PASS. Inicial importación de adapter desde application detectada por
guarda de capas y corregida; cancelación al entregar reprodujo grant huérfano
y se corrigió. No fallos ocultados ni timeout ampliado. Ninguna DB persistente.

95aeecf PUBLICADO conecta LocalRecoveryAccess con fuente owner existente y socket
Unix Linux de filesystem: JSON v1 login/snapshot/logout,4 KiB/32 KiB,4 clientes,
deadlines, SO_PEERCRED/allowlist y directorio/inode controlados. No HTTP/TCP,
segundo store/reader/runtime, SQL/WRITE o reset remoto. Solo tests abren endpoint;
no Main/CLI/env/servicio/provisión real o cliente Desktop activos todavía.
Snapshot6+6, sin refrescar evidencia al leer/desired→reported/ACK ficticios.
EOF/cancelación/timeout/pipelining durante login retira solo SU canal, espera
slot del hash ya iniciado; cerrar listener no cierra Edge/fuente física.

27 casos nuevos;290 finales: Windows268 PASS/22 skips14.879s (4 opt-in previos+
18 Linux-only). Linux aislado UID0:286 PASS/4 skips54.438s, incluido hijo de otro
UID/GID compartido rechazado. Linux no-root omite explícitamente ese único caso
privilegiado adicional. Compilación/4 py_compile/pip check/diff PASS. Primer focal
17 detectó cleanup de path NUL y confusión freshness/watchdog del test; corregidos
sin ampliar timeout producto, focal17 PASS y suite final PASS. Detalle/límites:
DESKTOP_LOCAL_READ_IPC.md. Sin nueva aceptación Jetson/HIL/cámara.

e116de8 PUBLICADO añade services/local_read_client.py, sin importar Edge/Qt/DB/API.
Cliente síncrono para worker existente, un slot sin cola y una conexión/sesión.
Valida path/permisos/owner/inode y SO_PEERCRED contra UID esperado explícito
ANTES de enviar password. DTOs inmutables6+6, correlación/esquema/tipos/JSON y
deadline total por intercambio; no retiene password ni exporta token. EOF/error/
cierre invalida SU sesión, sin reconectar/relogin/replay automático ni OFF.
Sin integración Main/config/formulario/timer, nueva dependencia o DB real.

17 pruebas nuevas Desktop +2 fronteras previas:19/19 Windows0.086s/Linux0.165s.
Cinco casos nuevos IPC:295 Edge enumerados; Windows268 PASS/27 skips15.796s
(4 opt-in+23 Linux-only); Linux root aislado291 PASS/4 skips36.946s. No-root
omite dos fixtures de UID distinto adicionales. Focal IPC final23/23 Linux7.747s.
Servidor falso UID65534 con path de owner confiable recibe CERO bytes; logout
preserva otro visor, cancelación durante hash no entrega grant tardío, pérdida
de servidor no reconecta. Compileall/3 py_compile/pip check/diff PASS. Primeros
focales detectaron fixtures Windows Path/AF_UNIX y nombre privado del servicio
incorrectos, corregidos; sin ampliar tiempos ni añadir skips para ocultar fallos.
Dos procesos asyncio bloqueados por sandbox Windows se identificaron/detuvieron
por PID exacto; repetición fuera de esa restricción PASS, sin modificar producto.

74f0d0b PUBLICADO conecta formulario local read-only, LocalReadController y Main/root
existente. Config opcional explícita HYDROBOX_LOCAL_READ_SOCKET +
HYDROBOX_LOCAL_READ_SERVER_UID, sin defaults/autodetección ni cambios reales de
configuración. Sin ajustes locales no cambia el login/API/legacy anterior. Con
API, botón separado en login/preparación fallida; sin API y con par local explícito
abre el mismo owner de cierre sin Core. Error API NO invoca recuperación.
Factory/login/lecturas en BackgroundCall existente, un slot y polling1s visible;
sin nuevo threadpool/cola/relogin/replay automático. Password single-use y campo
limpio; seis sensores/seis estados con evidencia/hora al recibir, no ACK/desired.
Fallo retira datos/sesión; hide/Volver/logout/exit cierra SU canal y drena worker
antes de destruir widgets/liberar instance lock, sin OFF ni cámara/otros visores.

15 pruebas nuevas (14 de configuración/UI +1 Linux/Edge). Regresiones finales143
enumeradas: Windows142 PASS/1 skip44.479s (socket Linux), Linux aislado143 PASS
sin omisiones67.075s; incluye login/cierre API, temas, packaging, lifecycle,
auth y fronteras Edge. Qt→cliente real→socket→Edge→SQLite temporal PASS; otro
visor sobrevive, cero comandos/outbox. Focal real final1/1 PASS1.196s. Guardas
CI nativas añaden las tres suites y ecosystem se dispara por sus paths; native
sin dependencia Edge omitirá explícitamente solo ese caso separado. Compileall/
8 py_compile/pip check/diff PASS. Primer test de tema instalaba filtro después
de widgets, distinto de Main: fixture corregido, no parche global/skip oculto.
Seis PNG Linux de login/lecturas en3 paletas inspeccionados; captura Windows sin
glifos del entorno headless no se usa para acreditar revisión visual. No HIL.

Git: origincc7eda1;097d9a2 y este registro locales, sin publicar.
Webde771ea/Mobile196229b limpios/sin cambios nuevos. Gate: autorización de push
nuevo y verificar SU CI ecosystem. Después auditar registro aditivo de intenciones
nacidas localmente y sincronización de resultados SIN reenviar ejecución, antes
de exponer control local. Canal/CLI administrativos ya implementados localmente;
no repetirlos ni inferir provisión Jetson por esta evidencia de laboratorio.
No provisionar cuentas/grupos/directorios reales, desplegar listener
o activar hardware sin su gate. UI lista por composición explícita NO equivale
a servicio Jetson ya disponible. WRITE/cámara/calendario siguen pendientes;
no login fallido API convertido en permiso local ni dependencia de Actualizar.
El spine ya ejecuta verificador completo Edge; no otro workflow requerido.
Offline obligatorio, apagado explícito seguro, captura/WHIP/relay/servicio Jetson,
auditoría/manuales y aceptación física siguen pendientes. B/#27/Fase31 OPEN.

**Histórico del checkpoint anterior2026-10-23 — publicado en2e91119/d45ebbc.**
Push autorizado e530cb5/e1504da/3b8036e cumplido a Desktop origin/feature/db-v2.
CI propia39930051765 sobre3b8036e FAILURE: AMD64 pruebas/build/runtime PASS,
uploader bloqueado por cuota; ARM64 build PASS pero runtime/tests termina139
en application.setStyleSheet durante test_theme_compatibility. NO es solo cuota
ni verde integral; no rerun/borrado/pago. La corrección nativa ARM aún por validar.

Usuario aclara DEC-090: salir de UI/sesión tampoco detiene fuente de cámara
Edge ni viewers Web/Mobile, incluso misma cuenta. Solo cierra SU playback/grant;
sin grabación permanente obligatoria ni anular TTL/revocación global. Descubierto
logout backend que cerraba TODOS los grants de la cuenta; Web d45ebbc LOCAL lo
limita a familia auth emitida por servidor. Refresh conserva ownership; reuse/
logout revocan esa familia; password/suspensión/baja conservan cierre global.
Migration nullable/indexada aditiva, sin inferir familia de grants antiguos.
Antes de activar: aplicar migration autorizada y drenar/expirar grants antiguos.
No aplicada a DB real; detalle Web docs/CAMERA_CLIENT_LIFECYCLE.md.

Desktop3132ded LOCAL rechaza composición API inválida antes de crear QWidget
parcial, y tests de Historial destruyen sus owners antes de cambiar temas.
Se identificó ese riesgo de lifetime; no se atribuye aún causa definitiva del
segfault ARM. Test Sensores espera3 heartbeats aún con catálogo bloqueado en
vez de exigir80ms fijos.56 focales finales PASS Windows22.874s/Linux30.626s;
suite principal1981 PASS Linux450.665s. Windows1981 previo:1 fallo de ese test
de timing, corregido/verificado focalmente, no se afirma nuevo PASS completo.
Entorno local: asyncio Windows necesita sockets loopback permitidos; imagen
Linux antigua pytz2022.1 sustituida SOLO en verificador por pin2026.5 existente.
No rebajar dependencias/guards ni combinar suite media separada con orden CI.

Web411 Laravel/3830 aserciones y12 MariaDB/100 por Windows/Linux PASS;20 JS PASS.
Un ensayo MariaDB Windows bajo carga agotó arranque de subprocess15s; repetición
aislada9.58s PASS sin ampliar timeout. Edge14 cámara PASS ambos (fakes), incluido
2→1 viewers sin cerrar fuente. Ninguno acredita cámara/relay/HIL desplegados.

Main sigue Core y su conducta anterior; no se activó B. Entrada cámara Edge
solo check-config/self-test, sin pipeline real compuesto ni servicio instalado.
Siguiente unidad: alinear feed/schema Web con mapa vacío y consumidor Mobile
(hoy lo rechaza), manteniendo ingestión válida; después owner cámara con sesión
humana común y Main/espera sin runtimes duplicados. Autonomía/offline DEC-088,
captura/relay y aceptación física pendientes; B/#27/Fase31 OPEN, no nueva issue.
Web origin4786844 + d45ebbc LOCAL; Desktop origin3b8036e +3132ded y este registro
LOCAL; Mobile468dd11 sin cambios/limpio. Push nuevo requiere autorización propia.

**Histórico del checkpoint anterior2026-10-23 — ya publicado en3b8036e.**
Usuario responde explícitamente «Sí: cerrar la interfaz no debe apagar el
cultivo». DEC-090 aceptada: logout/exit B desconecta identidad/vídeo, corta
admisión, descarta no iniciado y espera lo iniciado sin replay; no seis OFF
por mero cierre. Apagado seguro explícito autorizado y autonomía Edge siguen
pendientes. Sustituye solo el OFF automático B de DEC-082/083, no sus barreras.
**Main Core actual conserva su conducta anterior; no se activó B ni se
demostró continuidad física por este cambio documental.**

IMPLEMENT local e1504da: APIMonitoringSource.history sobre misma sesión/sitio,
GET existentes por páginas100 hasta fin explícito, corte temporal fijo UTC y
periodos civiles locales existentes. Validación de orden/duplicados/cursor y
cancelación entre páginas; fallos no son historial parcial/vacío exitoso.
HistoryView existente acepta puerto API opcional, fuerza worker y exige el
HistoryPDFController del proceso; sin SQL fallback ni nuevo executor/caché.
Refresh visible60s al terminar, sin solapamiento ni obligación de Actualizar;
conserva tabla/página y snapshot del PDF al refrescar. Contexto API propio
además de token opaco antes de selector/admisión/presentación. Ausencias son
rayas/huecos, no ceros; PDF soporta faltantes. Intervalos vacíos y encabezados
al120% corregidos y render Linux grafito/océano inspeccionado.

TEST:31 casos nuevos Historial+1 mapa vacío+1 guarda CI. Regresión amplia1203
Windows134.146s/Linux165.170s PASS sin skips;179 focales finales28.844s/38.726s
PASS por plataforma;12 py_compile, pip check y diff checks PASS. Contenedores
sin red, repos solo lectura y respuestas sintéticas; no DB/servidor/hardware.
Primer ensayo Windows usó TEMP restringido y no pudo reemplazar archivos;
TEMP de pruebas dentro del workspace resolvió esos fallos sin tocar el guardado.
Prueba previa que exigía rechazo del mapa vacío se alineó a la salida real
del repository; arrays no vacíos/valores inválidos siguen rechazados.

Límites: lectura completa O(N), no snapshot transaccional entre páginas ni
capacidad acreditada para años a15s; backfills concurrentes pueden verse al
siguiente refresh. OpenAPI Web aún exige minProperties=1 en Readings del feed,
aunque su repository puede producir mapas vacíos. Alinear salida/schema/tests
en API existente antes de activar Main, sin relajar ingestión ni romper Mobile.
Detalle: DESKTOP_API_HISTORY.md. Después adaptar cámara a identidad humana
compartida (cerrar/expirar vídeo NO logout), luego composición Main y espera
de owners según DEC-090. No duplicar Core/API runtimes ni ocultar rutas.

Git Desktop feature/db-v2: e530cb5 auditoría y e1504da implementación locales
sobre origin4265613; esta continuidad agrega decisión/docs, push pendiente de
aprobación específica. No se publicó ni ejecutó CI de este código. Última CI
39923970396 sigue FAILURE solo uploader/cuota; no rerun/borrado/pago nuevos.
Web4786844/Mobile468dd11 sin cambios. B/#27/Fase31/DEC-088 OPEN; no nueva issue.

**Histórico del checkpoint previo2026-10-23 — pregunta de cierre ya resuelta por DEC-090.**
Usuario autoriza push/CI y continuar integración Main mediante anotación del
checkpoint previo. Push e020d77/8a9543b/4265613 cumplido a origin/feature/db-v2;
repo limpio tras publicación. Web4786844 y Mobile468dd11 sin cambios/limpios.
CI propia39923970396 sobre4265613 FAILURE ambos intento1 SOLO cuota uploader:
2034 UI/1989 API enumeradas,11 omitidas/job (2023/1978 ejecutadas PASS),
scripts39 amd64/media27 ARM64 PASS. Builds/runtime/lifecycle ejecutados PASS;
media amd64/upload posterior SKIPPED. Sin verde integral ni nuevo rerun/borrado/
pago. Esta CI sí incluye las17 pruebas de UI password propio publicadas.

AUDIT de Main/Home/Historial/cámara confirma que el anuncio anterior «después
conectar Main» omitía dependencias aún no portadas: HistoryView no tiene fuente
API, _history_read_ports usa models.database; PDF usa esa observación. Preview
API de Summary está deshabilitado hasta owner compartido; CameraController
legacy crea otra CameraSession/login y stop/expire invalida esa identidad.
AuthenticationWindow crea ejecutor/tick Core, exige ID numérico y Home construye
páginas sin puertos API. No inyectar UUID como ID, duplicar runtimes, ocultar
Historial para aparentar integración ni activar fallback Core.

Gate funcional explícito DEC-082/083/086/CTRL-01: el cierre anterior solicita
seis OFF, pero token humano no da autoridad sistémica tras logout; B no resolvió
esa política ni permite inventar un principal de servicio. Pregunta presentada
al usuario: en B, cerrar sesión/ventana solo desconecta identidad/vídeo, espera
lo iniciado sin replay y deja continuar Edge, reservando apagado seguro a acción
explícita autorizada, ¿o conservar seis OFF automáticos? Propuesta NO aceptada
todavía. DEC-082/083 vigentes hasta respuesta; no afirmar que ya cambió el código
ni que el comportamiento Core pausa reglas permanentemente (pueden continuar
tras la barrera). Alcance/evidencia en DESKTOP_CONTROL_TRANSPORT_PROPOSAL.md §7.

Unidad actual SOLO auditoría/documentación, sin código ejecutable nuevo, DB,
credenciales, servidor, hardware ni contratos modificados. Verificación de docs:
diff/staging explícito. Siguiente: resolver elección de cierre; después migrar
Historial/PDF y cámara compartida, y componer Main sin rutas Core alcanzables.
Conservar barrera de workers y root-owned PDF existente; diseñar contratos
faltantes antes de implementarlos, sin otra arquitectura. Nuevos documentos
quedan en commit local sobre4265613; push posterior requiere aprobación propia.
B/#27/Fase31 y DEC-088 offline siguen OPEN. No se cerró ni inició otra issue.

**Mantenimiento2026-10-22 — Actions depurado; cuota sigue bloqueando subida.**
Usuario autoriza borrar Actions antiguo en los tres repos y reintentar la CI.
Inventario/plan/DELETE/read-back verificados: Desktop130→9 runs (-121),
Web19→3 (-16), Mobile26→4 (-22):159 ejecuciones antiguas retiradas.
Desktop94→10 artefactos (-84),1.108.865.262 bytes retirados (~1,03 GiB);
quedan321.616.686 bytes (306,72 MiB). Web/Mobile no tenían artefactos.
Conservados registros de3 últimas verdes/workflow, runs recientes/HEAD y dos
instaladores completos/arquitectura, matrices/evidencias seleccionadas. Todos
los IDs protegidos presentes, todos los seleccionados ausentes. Workflows
activos2/1/1 y cachés útiles2/2/0 intactos. Sin código/commits/ramas/releases
borrados. Artefactos y logs/runs retirados NO recuperables; inventarios solo
guardan metadatos, no copias de descargas. Evidencia local del workspace:
.artifacts/actions-cleanup-20261022/RESULTADO.md y JSON/logs adyacentes.

CI39867051872 sobre918a46d REINTENTADA por autorización, intento2 FAILURE
ambos SOLO cuota uploader.2017/1972 UI/API enumeradas,11 omitidas/job,
2006/1961 ejecutadas PASS; scripts39 amd64/media27 ARM64 PASS. Build/runtime/
lifecycle ejecutados PASS; media amd64/upload posterior SKIPPED. Sin verde
integral. API confirma todavía10 artefactos/306,72 MiB tras fallo; GitHub
repite recálculo6–12h, sin garantizar desbloqueo del consumo acumulado.
No pagos/configuración de facturación, otro rerun ni nuevo push. Web/Mobile
últimas CI verdes conservadas, no repetidas innecesariamente.

Código e020d77/checkpoint8a9543b siguen LOCALES sobre918a46d publicado; este
registro es otro commit documental local. No hay cambios de aplicación en
esta unidad. Gate push de los commits pendientes sigue requiriendo autorización.
Siguiente verificación: reintentar cuando cambie el bloqueo/cuota, no repetir
builds con idéntico fallo. Si persiste tras recálculo, revisar consumo de la
cuenta antes de borrar lo protegido o proponer pago. Después, CI de nuevos
commits autorizados y composición Main/login API/cierre/cámara según checkpoint
inferior. DEC-088 y B/#27/Fase31 siguen abiertos; no se desplegó nada.

**Checkpoint2026-10-22 — Usuarios publicado; password propio UI LOCAL.**
Push autorizado8d7b592/918a46d cumplido a Desktop origin/feature/db-v2.
CI propia39867051872 sobre918a46d FAILURE ambos intento1 SOLO cuota uploader:
2017 UI/1972 API enumeradas,11 omitidas/job (2006/1961 ejecutadas PASS),
scripts39 amd64/media27 ARM64 PASS. Builds/runtime/lifecycle ejecutados PASS;
media amd64/upload posterior SKIPPED. No verde integral, borrados ni reruns.
Web4786844 publicado/CI39727051115 SUCCESS ambos; Mobile468dd11 sin cambios.

e020d77 LOCAL completa password PROPIO en SettingsDialog opcional API, dentro
de Mi cuenta con dos páginas, sin otro modal/login/backend/executor. Misma
APIHumanSession/APIAccountController, actual+nueva/confirmación, PUT profile/
password con UUID/ETag; ambos roles, sin reset administrativo propio. Guardado
separado de datos personales: no PATCH implícito ni pérdida del borrador tras
rechazo422. Contraseñas literales sin trim/hash/persistencia/DTO; campos limpios
al admitir/volver/ocultar, incluso si se desocultaron. Cierre cancela lo aún no
iniciado; HTTP iniciado termina y owner mantiene busy. No replay ni GET como
prueba de password. Confirmado/incierto desprende su generación y entrega solo
authentication_required sin credenciales para el login normal del futuro root;
rechazado conserva sesión. Respuesta rápida antes de volver de admisión y
destrucción reentrante cubiertas; aviso viejo no afecta otro login/cliente/sitio.
Main NO inyecta aún estos puertos; Core/development conservado. No afirmar que
el arranque normal ya usa B ni que se implementó DEC-088 offline.

17 pruebas nuevas en módulo ya seleccionado por ambos jobs CI.902 regresiones
Windows37.544s/Linux53.363s PASS sin skips;195 finales tras último ajuste
Windows11.403s/Linux15.513s PASS sin skips. Compile2/pip check/diff PASS.
Render Linux sintético Grafito/Océano120% perfil/password/validación/conflicto
inspeccionado; todas las paletas probadas. Sin DB/cuentas/SMTP/servidor/hardware
reales, dependencias nuevas ni modificación del contrato compartido.

Git: Desktop feature/db-v2 e020d77 LOCAL sobre918a46d publicado, más este
checkpoint; Web/Mobile limpios. Gate: autorizar push de ambos commits nuevos
y comprobar CI propia. Después conectar arranque/composición Main al login y
controladores API preparados, conservando espera de operaciones y liberación
de cámara al cerrar/cambiar sesión. Requiere auditoría del lifecycle Core
existente antes de modificarlo, sin adoptar cuentas por ID/email ni otro login.
B parcial; #27/Fase31 OPEN. DEC-088 sigue obligatoria antes de cerrar #27.
Detalle: DESKTOP_API_ACCOUNTS_AUDIT.md. Autorización previa no cubre push nuevo.

Checkpoint histórico — Mi cuenta publicado; formularios Usuarios API locales
(push y password propio completados arriba).
Push autorizado16b78f6/dd476fa cumplido a Desktop origin/feature/db-v2.
Propia CI39857630592 sobredd476fa FAILURE ambos intento1 SOLO cuota uploader:
1982 UI/1937 API enumeradas,11 omitidas/job (1971/1926 ejecutadas PASS),
scripts38 amd64/media27 ARM64 PASS. Builds/runtime/lifecycle ejecutados PASS;
media amd64/upload posterior SKIPPED. Sin verde integral, borrados ni reruns.
Web4786844 publicado/CI39727051115 SUCCESS ambos; Mobile468dd11 sin cambios.
Git real: Desktop feature/db-v2 8d7b592 LOCAL sobredd476fa publicado, más este
checkpoint documental; Web/Mobile limpios. La demo Mobile de presentación quedó
fuera de los repositorios y no acredita B, offline real ni cierre de #27.

8d7b592 conecta por inyección opcional lista y formularios EXISTENTES Usuarios
al mismo APIAccountController/APIHumanSession, no otro backend/login/executor/
cache/DB/actor Core. APIUsersViewMixin presenta DTOs UUID/versiones, páginas50
de activos (como Core previo), búsqueda/rol server-side y Anterior/Siguiente,
sin falso total global. Reutiliza timer15s visible; debounce250ms de búsqueda.
WRITE único con ETag; READ-back del owner y consulta automática de la página
con los filtros/cursor actuales, también tras rechazo/incertidumbre. No replay,
adopción por email ni password confirmado por GET. Error no es lista vacía
exitosa. Modal abierto conserva borrador/versión; al cerrar refresca solo.
Alta usa formulario existente; edición parcial conserva apellidos nullable y
nombre legacy sin dividirlo. Desactivación reutiliza cadena de confirmaciones.
Reset de OTRA cuenta explícito/separado, sin combinar PATCH y PUT ni cambiar rol.
Password literal sin trim/hash/persistencia; campo limpiado al admitir también
si está visible. Cierre libera payload aún no iniciado; WRITE iniciado termina
sin liberar busy temprano. Guards generación/actor/cliente/sitio, filtros y
destrucción reentrante. Main Core intacto; root futuro conserva owner/espera busy.

35 nuevas+guarda CI ambos jobs. Regresión881 Windows65.795s/Linux98.652s PASS
sin skips;153 focales posteriores Windows7.277s/Linux10.618s y70 finales
Windows3.630s/Linux5.647s PASS sin skips. Compile6/pip check/diff PASS.
Render Linux sintético Grafito120% lista/alta/validación/editor inspeccionado;
prueba de todas las paletas y progreso visible de desactivación PASS.
Sin cuentas/DB reales/SMTP/servidor/hardware ni dependencias nuevas.
Gate actual: autorizar push8d7b592 y checkpoint a Desktop origin/feature/db-v2
para verificar CI propia. Después completar cambio de contraseña PROPIA en
Mi cuenta con actual+nueva/confirmación y regreso al login normal; no reset
administrativo propio. Wiring Main/cámara/cierre y su auditoría aún siguen
pendientes, además de DEC-088 offline obligatoria. B parcial; #27/Fase31 OPEN.
Detalle: DESKTOP_API_ACCOUNTS_AUDIT.md. No otro formulario/login ni Actualizar
obligatorio; la autorización anterior no incluye publicar estos nuevos commits.

Checkpoint histórico — Avisos publicado; auditoría Usuarios/Preferencias
(estado previo al schema/perfil preparado arriba).
Push autorizado d6f677c/4d81286 cumplido. Propia CI39697606288 sobre4d81286
FAILURE ambos intento1 SOLO cuota uploader:1888/1843 UI/API enumeradas,
10 omitidas/job (1878/1833 ejecutadas PASS), módulo panel32 cubierto,
scripts35 amd64/media27 ARM64 PASS. Builds/runtime/lifecycle ejecutados PASS;
media amd64/upload posterior SKIPPED. No verde integral, borrados o reruns.
Auditoría documental nueva: DESKTOP_API_ACCOUNTS_AUDIT.md. API actual no tiene
gestión de usuarios/perfil/password. Apariencia permanece local, sin endpoint.
Web no almacena apellidos separados/teléfono. Tres sondeos aislados confirmaron:
baja propia eliminaba físicamente al único admin; profile ignoraba campos ausentes;
aceptar solicitud Web no asignaba membresía API. Casos1/3 corregidos arriba;
schema personal aún pendiente. Propuesta entonces pendiente, aceptada DEC-089:
preservar datos con schema Web aditivo,
unificar bajas lógicas (también Web propia), impedir último admin, asignar
sitio explícito al aprobar/crear y reutilizar revocación/recuperación Laravel.
Mantener frontera de autogestión vs admin; no nuevos permisos al operador.
34 Laravel/485 aserciones3.66s y106 Desktop Windows15.460s PASS, existentes;
3 sondeos efímeros/13 aserciones0.99s, SQLite memoria/Mail fake. Sin código
runtime/migrations/tests nuevos versionados EN ESA AUDITORÍA, Web/Mobile intactos
entonces. Main Core; DEC-088 pendiente y #27/Fase31 OPEN. Aceptación/push
documental cumplidos arriba; schema/perfil propio API siguen pendientes.

Checkpoint anterior — panel Avisos API opcional preparado.
Push autorizado203c141/59a8ff6 cumplido. Propia CI39696266972 sobre59a8ff6
FAILURE ambos intento1 SOLO cuota uploader:1856/1811 UI/API enumeradas,
10 omitidas/job (1846/1801 ejecutadas PASS), consumidor26 enumeradas/job
(25 PASS+1 OpenAPI omitida), scripts34 amd64/media27 ARM64 PASS. Build/runtime/
lifecycle ejecutados PASS; media amd64/upload posterior SKIPPED. No verde
integral, nuevos borrados ni reruns.
d6f677c publicado con4d81286 conecta APIAlerts al AlertView existente por inyección
opcional y APIAlertController de aplicación: READ/POST fuera de Qt, misma
sesión, sin Core/lease/fallback. Reutiliza timer15s/worker de lectura; página100
con filtros/cursor/Anterior/Siguiente y conteos explícitos de página, no globales.
Acuse humano una vez, READ automático posterior sin reclasificar incertidumbre;
hide no aborta POST, sesión distinta descarta tarjetas/cursor/avisos antiguos.
32 nuevas+guarda CI;710 finales Windows16.740s/Linux17.553s PASS sin skips,
compile5/pip/diff PASS. Render Linux sintético Grafito normal/error inspeccionado;
corregida fecha local desde UTC original, no hora de polling. Sin Web/Mobile/
DB/hardware; Main sigue Core y DEC-088 sigue pendiente. #27/Fase31 OPEN.
Su push/CI y auditoría Usuarios/Preferencias se cumplieron arriba. Detalle:
DESKTOP_API_ALERTS_AUDIT.md; no confundir estos ports opcionales con Main migrado.

Checkpoint anterior — Avisos API auditados y consumidor preparado.
Push autorizado e7c90a5/4ad81db cumplido. Propia CI39691397787 sobre4ad81db
FAILURE ambos intento1 SOLO cuota uploader:1830/1785 UI/API enumeradas,
9 omitidas/job (1821/1776 ejecutadas PASS),17 casos nuevos de vista/job,
scripts33 amd64/media27 ARM64 PASS. Build/runtime/lifecycle ejecutados PASS;
media amd64/upload posterior SKIPPED. Sin verde integral, borrados o reruns.
203c141 publicado con59a8ff6: APIAlerts GET paginado y POST acuse humano una vez,
misma sesión API y permiso fijo alert:acknowledge para operador/admin, sin
relajar WRITE administrativo. Sin actor Core/otra API, retry ni falso ACK
físico/resolución. No GET UUID de alertas existente: una lista posterior no
confirma autoría tras timeout. DTO frozen/guardas de sesión/config; sin UI/Main.
26 nuevas+guarda CI;677 finales Windows15.274s/Linux16.984s PASS sin skips,
7 Laravel/contrato Mobile256 aserciones1.24s memoria PASS, compile4/pip/diff PASS.
Web/Mobile limpios/sin cambios. Main sigue Core; DEC-088 pendiente, #27 OPEN.
Su push/CI y panel opcional ya están cubiertos por el checkpoint superior.
No repetirlos ni interpretar preparación opcional como Main migrado.

Checkpoint anterior — lista/editor Smart Rules API opcionales preparados.
Push6e685ea/3e9efe6 autorizado y cumplido. Propia CI39689732207 sobre3e9efe6
FAILURE ambos intento1 SOLO cuota uploader:1813/1768 UI/API enumeradas,
9 omitidas/job (1804/1759 ejecutadas PASS),32 casos controller/source por job,
scripts32 amd64/media27 ARM64 PASS; media amd64/upload posterior SKIPPED.
Sin verde integral, nuevos borrados o reruns.
e7c90a5 publicado con4ad81db conecta fuente/controller opcionales a SmartRuleView/editor
existentes, misma sesión y lifecycle/timer15s reutilizados. Create pausada,
PATCH parcial versionado/DELETE confirmado, activas solo lectura y sin toggle.
Texto decimal exacto4 en editor/API, sin float/redondeo ni cambios de campos
no editados; sin Core/actor/fallback en ruta API. Refresco/recuperación READ
automáticos y guardas de hide/editor/logout; WRITE nunca se reintenta.
17 nuevas+guarda CI;477 finales Windows6.137s/Linux5.889s PASS sin skips,
186 regresiones UI/Core Windows10.373s PASS; compile5/pip/diff PASS. Render
Linux sintético Grafito/editor con espacio1080p inspeccionado; no HIL/aceptación
nativa. Main sigue Core: todavía NO inyecta estos ports. DEC-088 pendiente.
Su push/CI y auditoría Avisos ya se cumplieron, como registra el checkpoint
superior; no repetirlos ni interpretar preparación opcional como Main migrado.

Checkpoint previo, ya publicado: Push
autorizado cumplido: Web0fda12f y Desktopb6d3083/99eb7e7 en sus ramas remotas.
Propia CI Web39658334073 SUCCESS backend/frontend intento1 sobre0fda12f:
297 Laravel/2965 aserciones5.09s,20 Node, Composer/npm audit y build PASS.
Desktopb8ffcbf/7f58485 publicados por autorización posterior. Propia CI39664964900
sobre7f58485 FAILURE ambos intento1 SOLO por cuota uploader: UI/API1781/1736
enumeradas,9 OpenAPI omitidas/job (1772/1727 ejecutadas PASS),31 scripts amd64
y27 media ARM64 PASS. Consumidor32 enumeradas=31 ejecutadas+1 omitida/job.
Build/runtime/lifecycle/renders ejecutados PASS; media amd64 y su upload
posterior SKIPPED. No CI verde integral ni nuevos borrados/reruns.
b8ffcbf: APISmartRules usa la misma APIHumanSession para
GET/lista y create pausada/PATCH/DELETE versionados. UUID propios, Decimal
exacto, sin retry WRITE ni pérdida de incertidumbre, sin DB/Core/feed Edge.
32 nuevas +guarda CI;387 focalizadas Windows3.153s/Linux2.403s PASS sin skips,
compile3/pip check/diff PASS. Linux efímero sin red/DB/hardware y código readonly.
6e685ea publicado con3e9efe6 adapta lifecycle del controller existente mediante hooks
de dominio y subclase Smart Rules, sin duplicar worker/guardas/entrega Qt.
APISmartRuleSource lee páginas completas y catálogos activos para editor;
lista conserva reglas activas/destinos inactivos, sin cache/cap ni snapshot
global prometido.32 nuevas+guarda CI;455 focalizadas Windows6.370s/Linux7.099s
PASS sin skips, incluidas vistas/controller previos; compile6/pip/diff PASS.
Wiring opcional de vista posterior e7c90a5 publicado arriba; sin Main/enable/pause,
contratos/DB/Edge/hardware nuevos. No repetir pushes ya cumplidos.
#27/Fase31 OPEN; DEC-088/A13–A18 siguen obligatorios y pendientes.

**Requisito de cierre #27 añadido/aceptado2026-10-21: operación local offline
en la Jetson (DEC-088).** Sensores en vivo, estado/control manual seguro de
actuadores y cámara local sin servidor; usuario maestro de recuperación propio
de cada Jetson, limitado y con contraseña hasheada, incluido reinicio sin sesión
API válida. Autonomía de reglas/horarios y persistencia/reconexión sin replay.
Todo sigue pendiente de integración/aceptación; SQLite/runner existentes no lo
completan. Ver DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md y matriz A13–A18.
No cerrar #27 ni activar Main solo con migración online. Esta petición actualiza
contexto/issue, no autorizaba pushes pendientes ni deployment/hardware. El push
documental99eb7e7 fue autorizado y cumplido después, como registra el checkpoint.
Issue #27 en GitHub actualizada y verificada OPEN con checklist A13–A18;
contenido anterior y título conservados. Este registro solo cambia documentación.

Actualizado: **2026-10-21**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad. **HD-021 COMPLETADO y #26 CLOSED en el alcance operativo aceptado.
HD-022 / Desktop #27: push autorizado c1c1cf2/4af999f cumplido. Guía de operación
y matriz A01–A12 publicadas; docs-only sin CI nueva por paths. CI previa de
runtime39297712097 sobre798fe1c SUCCESS ambos intento1,1323/1278 UI/API.
CTRL-01 auditado: no basta gateway de red; timeout ambiguo y dosis temporal
Desktop incompatibles con habilitar físico sin diseño. Usuario eligió B:
un mismo flujo API para Desktop/Web/Mobile (DEC-086), no A ni otro login.
c87f829/3ae8d96/ceb16f6 publicados por autorización; CI39333789520 SUCCESS
ambos intento1 sobreceb16f6,1355/1310 UI/API y32 nuevas confirmadas por job.
cf45fc1/53473c5 publicados por autorización; CI39335746128 SUCCESS ambos intento1
sobre53473c5,1379/1334 UI/API y24 casos nuevos confirmados por job.
a5c0c2f/3e6a080 publicados por autorización; CI39339937955 SUCCESS ambos intento1,
1411/1366 UI/API (2 skips OpenAPI por job), catálogos31 ejecutadas+1 omitida.
c30c98f/cbcc761 publicados por autorización; CI39341538846 SUCCESS ambos intento1,
1440/1395 UI/API (3 skips OpenAPI por job), monitoreo28 ejecutadas+1 omitida.
Web4cbe5a8 y Desktopc6aa2cb publicados por autorización. CI Web39343204713
SUCCESS backend/frontend intento1:245 Laravel/2563 aserciones,20 Node,
audits/build PASS.8370c18/8720cff publicados por autorización; propia
CI39388894150 SUCCESS ambos intento1 sobre8720cff,1470/1425 UI/API (3 skips
OpenAPI por job),30 casos de selección confirmados por job y27 media ambos.
Web874339c y Desktopd6b973c/2a9b55c publicados por autorización. Propia CI Web
39390425777 verde backend/frontend intento1,257 Laravel/2676 aserciones,20 Node,
audits/build PASS. Propia CI Desktop39390426376 verde ambos intento1,1490/1445
UI/API (4 OpenAPI skips/job),19 casos source ejecutados+1 omitido/job,27 media
ambos.91e871c/3db1c52 publicados con d567256 conectan fuentes a tres vistas/modal mediante
inyección explícita y timers existentes, incluido recovery del render de gráfica
con datos idénticos;438 Windows/Linux PASS en su corte. Propia CI39393262684
SUCCESS ambos intento1 sobre d567256:1524/1479 UI/API (4 skips OpenAPI/job),
34 casos Qt nuevos y27 media por job; scripts22 amd64/runtime/renders/artifacts PASS.
c13674d publicado con6fb5f99 añade lecturas API opcionales a Actuadores/características,
solo lectura y refresco automático con timers existentes;521 Windows/Linux PASS.
Propia CI39394992650 SUCCESS ambos intento1 sobre6fb5f99:1547/1502 UI/API
(4 skips OpenAPI/job),21 Qt Actuadores por job/27 media ambos/scripts22 amd64.
c7d5941 publicado conff38b18 prepara consumidor de comandos/dosis de la misma API/sesión,
un POST202+GET por UUID y resultado incierto sin retry.411 focalizadas por
plataforma Windows/Linux PASS;8 Laravel/51 aserciones SQLite memoria PASS.
Propia CI39396289732 SUCCESS ambos intento1 sobreff38b18:1571/1526 UI/API
(5 OpenAPI skips/job), consumidor23 ejecutadas+1 omitida/job,27 media ambos/
scripts23 amd64/runtime/renders/artifacts PASS. a811ab3 publicado conabdca0f prepara controller
API de proceso para comandos/dosis con un worker, guardas y busy hasta entrega;
434 focalizadas por plataforma Windows/Linux PASS en su corte. Propia CI39397734807
SUCCESS ambos intento1 sobreabdca0f:1593/1548 UI/API (5 OpenAPI skips/job),22
controller por job,27 media ambos/scripts24 amd64/runtime/renders/artifacts PASS.
73a23fc publicado cona58ef69 conecta writer opcional en Actuadores/modal dosis a misma sesión,
sin fallback Core, retry de WRITE ni activación de Main/hardware.26 nuevas Qt,
2 helper/1 guarda CI;480 focalizadas por plataforma Windows/Linux PASS sin skips.
Push autorizado cumplido. Propia CI39490648627 FAILURE ambos intento1 por cuota
de almacenamiento de artifacts: UI/API1621/1576 PASS (5 skips OpenAPI/job),26
vistas nuevas por job; media27 ARM64 PASS, media amd64 SKIPPED tras uploader.
No declarar CI verde. Limpieza autorizada cumplida: exactamente95 paquetes .deb
antiguos/6724048363 bytes eliminados;94 artifacts restantes intactos por igualdad
de IDs, incluidos6 paquetes de los3 últimos runs verdes y capturas/evidencias.
7e309aa publicado conf300aeb prepara lecturas Automation/ejecuciones misma
sesión/UUID/versión. Propia CI39493320734 FAILURE ambos intento1 por cuota aún
rechazada tras limpieza:1646/1601 UI/API PASS (6 skips OpenAPI/job), scripts26 amd64,
media27 ARM64 PASS/media amd64 SKIPPED tras uploader. No rerun ciego.
d36da49 publicado conc558d5d prepara create/update de definiciones Automation: POST201 pausado,
UUID/idempotencia y PATCH200 con If-Match/version;412 explícito, GET automático
por UUID sin retry WRITE.24 nuevas+guarda CI;410 focalizadas Windows6.670s y
Linux8.752s PASS sin skips;6 Laravel/33 aserciones memoria PASS2.25s.
Propia CI39495437655 sobrec558d5d FAILURE ambos intento1 por cuota uploader:
1670/1625 UI/API PASS (7 skips OpenAPI/job), scripts27 amd64 PASS; media27 ARM64
PASS/media amd64 SKIPPED tras uploader. Sin nuevos borrados/reruns ni CI verde.
76539fb publicado con053f828 prepara controller de proceso create/update con un BackgroundCall,
sesión compartida, input desligado antes de encolar y busy hasta entrega Qt.
19 nuevas+guarda CI;430 focalizadas Windows7.395s/Linux8.267s PASS sin skips,
compile3/pip check/diff PASS. Propia CI39500819490 FAILURE ambos intento1 por
cuota uploader:1689/1644 UI/API PASS (7 skips OpenAPI/job), scripts28 amd64,
media27 ARM64 PASS/media amd64 SKIPPED. No CI verde ni nuevos borrados/reruns.
f6fa780 publicado con26529ea conecta API opcional en AutomationView/editor existente: lecturas
completas por cursor en worker, conteos consultados no atómicos y timer15s
existente; create pausada/PATCH de campos cambiados con versión, ml3 decimales.
19 nuevas+guarda CI;654 focalizadas Windows22.172s/Linux30.220s PASS sin skips,
96 finales Windows/Linux y19 posteriores PASS; compile5/pip check/diff PASS.
Push autorizado cumplido, remoto26529ead5f004392b443adcda3e396ba1bcb9216.
Propia CI39509710857 FAILURE ambos intento1 por cuota uploader:1708/1663 UI/API
PASS (7 OpenAPI skips/job), scripts29 amd64/media27 ARM64 PASS; media amd64
SKIPPED tras uploader. Sin CI verde ni nuevos borrados/reruns.
Web2256351 publicado amplía GET automation-executions con rule_uuid y projection=history
opt-in: acción almacenada en la ejecución, no definición actual. Default lean
y manifest Mobile intactos, sin migración DB. Cursores filtrados/history ligados
a consulta/sitio; known-empty200/unknown404 y soft-deleted conservado. No nombre/
versión histórica disponible. Desktop5135638 publicado conbf3ab65 prepara consumidor history
misma sesión/DTO frozen, una página explícita y filtro validado.13 nuevas+guarda CI,
406 focalizadas Windows7.850s/Linux9.209s PASS sin
skips;262 Laravel/2736 aserciones memoria PASS10.73s,11 Automation/87 aserciones;
compile3/PHP-l/JSON/pip check/diff PASS. Push autorizado cumplido. Propia CI
Desktop39512267271 FAILURE ambos intento1 por cuota uploader:1721/1676 UI/API
PASS (8 skips OpenAPI/job), scripts30 amd64/media27 ARM64 PASS; media amd64
SKIPPED tras uploader. Web39512254928 backend SUCCESS262/2736 aserciones y
Composer audit limpio; frontend FAILURE npm audit por Vite/follow-redirects high.
Webbc289da publicado parchea solo lock Vite7.3.7/follow-redirects1.16.1 y baseline
de test, sin versión mayor/rangos/otros paquetes ni assets nuevos. npm ci,
audit0, build y20 Node PASS locales Node26.5. Propia CI39569533585 SUCCESS ambos
intento1:262 Laravel/2736 aserciones, Composer/npm audit limpios,20 Node/build PASS.
Desktop88a370c publicado con4d38cd9 conecta modal historial global/por UUID a API compartida:
worker existente, ventana explícita últimas200 (no total), timer15s existente
refresca y recupera errores sin Actualizar obligatorio; datos iguales conservan
tabla. Acción guardada y UUID, no nombre/versión históricos inventados; lectura
también operador sin writer.12 nuevas,480 focalizadas Windows14.619s/Linux18.815s
PASS sin skips,62 finales/Python compile6/pip check/diff PASS. Render Linux
sintético inspeccionado, no acceptance nativa/servidor/hardware. Push autorizado
cumplido. Propia CI39569554043 FAILURE ambos intento1 por cuota uploader:
1733/1688 UI/API PASS (8 skips/job), scripts30 amd64/media27 ARM64 PASS; media
amd64 SKIPPED tras uploader. No CI verde integral ni nuevos borrados/reruns.
Desktop3f86568 publicado cona2c05eb conecta duplicación pausada (POST existente de definición
seleccionada/nuevo UUID, no muta original) y eliminación lógica versionada
(DELETE204/If-Match, confirmación existente/historial conservado). Reutiliza
sesión/worker/resultado/UI, sin backend nuevo.412 no sobrescribe, timeout/lista
vacía/GET403-404 no confirman borrado ni disparan retry. Refresco READ automático.
16 nuevas,496 focalizadas Windows13.919s/Linux27.955s PASS sin skips, compile7/
pip check/diff PASS. Push autorizado cumplido, remotoa2c05eb23f45f2b1cc2d1eff661dd4b6e1775413;
propia CI39631658185 FAILURE ambos intento1 por cuota uploader: suites UI/API
1749/1704 enumeradas,8 OpenAPI omitidas/job (1741/1696 ejecutadas PASS), scripts30
amd64/media27 ARM64 PASS; media amd64 SKIPPED tras uploader. Runtime/build/
lifecycle/renders ejecutados PASS, sin CI verde integral ni rerun/nuevo borrado.
Auditoría/diseño humano aceptados por el usuario2026-10-21 y checkpointeca5d69
publicado por autorización (docs-only, sin run nuevo por paths). Web0fda12f publicado
implementa5 endpoints humanos Smart Rules sobre misma API/scopes/tabla Core v7:
lectura activas/pausadas, create pausado/version1, PATCH/DELETE solo pausadas con
If-Match. Activas409/versión obsoleta412 sin mutar, sin enable/pause ni modificar
feed Edge. Decimales exactos strings4, sin IDs Core ni actor API fingido.
297 Laravel/2965 aserciones memoria PASS15.02s,48 focalizadas/1232 PASS2.36s;
3 MariaDB10.6.23/Core v7 reales PASS25 aserciones1.80s, incluida espera observada
en INNODB_LOCK_WAITS y rechazo del writer obsoleto. Helper efímero RAM/guard,
sin DB persistente. PHP-l8/Pint/diff PASS; todas las rutas/schemas OpenAPI previas
y manifest Mobile intactos. Propia CI39658334073 SUCCESS ambos intento1,
297 Laravel/2965 aserciones y20 Node/audits/build PASS. Consumidor Desktop
preparado después enb8ffcbf/publicado con7f58485, CI39664964900 cuota uploader.
Controller/fuente6e685ea publicado con3e9efe6, propia CI39689732207 cuota uploader.
UI opcional LOCALe7c90a5 probada; Main pendiente, no hardware.
Sync/runner de calendarios siguen faltantes; la gestión humana API ya no es
contrato ausente; consumidor/vista opcional preparados, falta integración Main.
DESKTOP_API_AUTOMATION_AUDIT.md detalla deuda y limpieza cumplida.
Main aún Core: migración NO terminada. DESKTOP_API_IDENTITY_MIGRATION.md
delimita el orden. Sin transporte físico, cambios de esquema DB ni cambios
Mobile nuevos. Checkpointsb6d3083/99eb7e7 publicados; nuevo bloque local arriba.
DEC-085 RETIRADA, nunca implementada: NO spool/cache/pager ni congelación manual.
#27 sigue abierta; cierre de
documentación/aceptación pendientes. Servidor doméstico inventariado; acceso
Web/Mobile sin VPN confirmado, sin deployment ni cambios en servidor.**

## Repositorios y Git

| Repo / rama | Publicado | Último bloque local |
|---|---|---|
| Desktop `feature/db-v2` | `3e9efe6` autorizado; propia CI39689732207 FAILURE cuota uploader,1804/1759 UI/API ejecutadas PASS+9 omitidas/job | `e7c90a5` lista/editor API opcionales;477 Windows/Linux PASS, nuevo push/CI pendientes |
| Web `feature-valencia` | `0fda12f` autorizado; propia CI39658334073 SUCCESS backend/frontend intento1,297 Laravel/2965 aserciones,20 Node/audits/build PASS | limpio/sin nuevos commits |
| Mobile `feature-valencia` | `468dd11`; código `7edf927` CI `38107521544` SUCCESS Node/JVM/lint/APK | sin cambios nuevos |

El checkpoint `64ee095` + `1fd6f79` ya estaba publicado: se corrigió la
mención documental obsoleta de «publicación pendiente». Las correcciones y
Preferencias del 10 de octubre ya se publicaron con autorización del usuario.
No hubo cambios locales previos del usuario al iniciar este bloque.
El usuario autorizó y se publicaron exactamente `a01b578`, `25f02d0`, `f80b1ee`
y `d697c7d`; después autorizó y se publicaron `2fc94b8` y `dda4fd1`. Ambos jobs
Linux ya pasaron. La CI transversal `38104538873` falló por el pin Web anterior
a cámara, no por vídeo/hardware: OpenAPI no contenía `/camera-sessions`.
Fix `a87724a` mantiene SHA inmutables pero usa los publicados Web `be7e19b` y Mobile
`698dda9`, con prueba que lee el contrato del propio pin Web. No se debilita ni
omite la comprobación fallida. El usuario autorizó y se publicaron `a87724a` y
`b1242db`; la repetición transversal `38105257873` terminó SUCCESS.
El usuario autorizó y se publicaron Web `4f24b43` y Desktop `dee0148`. CI Web
`38106924831` pasa backend pero falla frontend en npm audit antes de build/Node.
No avanzar pins transversales ni declarar el hardening completo por la CI verde
histórica. El usuario autorizó y se publicaron `20f6f97` Web, `7edf927` Mobile
y `76ea870` Desktop. CI Mobile `38107521544` terminó SUCCESS. Web `38107523680`
confirma backend verde/frontend audit failure con 5 high/2 moderate restantes.
El usuario aceptó DEC-081 y autorizó publicar `b690726` Web, `468dd11` Mobile
y `2d7e7bc` Desktop: push cumplido. Run Web `38113463970` conserva el bloqueo
del compiler v3 anterior. El usuario autorizó y se publicaron Web `c5c7b8d` y
Desktop `b9fbeca`. Web `38115890458` SUCCESS confirma audits, 223 Laravel,
build y 20 Node. Solo después de esa evidencia se actualizan localmente los
pins Web/Mobile a `c5c7b8d`/`7edf927`, ambos publicados/verificados. Nueva
regresión lee los dos manifests desde los propios SHA y exige igualdad de bytes.
El usuario autorizó y se publicaron exactamente Desktop `1fa25e6` y Web
`248985d`. Spine `38116391101` SUCCESS sobre los SHA nuevos; artifact descargado
confirma refs/outcome y seis fronteras verdes. Web `38116395335` confirma
backend/frontend SUCCESS en el checkpoint documental. No se omitió audit.
El usuario autorizó y se publicaron Desktop `6def269`, `626cdbb`, `8640143` y
Web `04ea933`. Linux `38118120722` SUCCESS en ambos jobs y Web `38118123216`
SUCCESS backend/frontend. Son evidencia del primer slice, no del seguimiento
local de gráficas `e56dae9`. Mobile se conserva limpio, sin cambios por costumbre.
El usuario autorizó y se publicaron `e56dae9` y `88874c7`. Linux `38119646178`
SUCCESS en ambos jobs, incluidas 22 regresiones de presentación. Nuevo slice
`614b6a6` no estaba cubierto por esa CI anterior. El usuario autorizó y se
publicaron `614b6a6`/`88a2533`: Linux `38121107833` SUCCESS en ambos jobs,
incluidas las 35 regresiones de presentación. Los tres repos estaban limpios al
iniciar ese bloque. El usuario autorizó y se publicaron `411918b`/`12c45ea`;
Linux `38170104376` SUCCESS ambos jobs. El usuario autorizó y se publicaron
`f261f39`/`769080b`: Linux `38172760558` intento 1 falla solo en render nativo
amd64 tras 176 tests verdes; ARM64 SUCCESS. Rerun solo amd64, intento 2 SUCCESS,
incluidos renders/codecs/artifacts, sin cambiar SHA. Causa no demostrada (CI-02).
El usuario autorizó y se publicaron `fd2bc51`/`a8b24cb`: Linux `38174275713`
SUCCESS ambos jobs en primer intento. No reaparición CI-02 en ese corte ni
causa/fix demostrado del incidente anterior. El usuario autorizó y se publicaron
`aa0c326`/`835d59a`: `38176226791` SUCCESS ambos jobs primer intento.
El usuario autorizó y se publicaron `087d16d`/`0a8d90c`. `38178177732` falla
amd64 en renderer al salir tras 235 UI/API OK (1 skip); ARM64 SUCCESS.
Sin rerun: stack nativo y defecto de previews todavía vivos documentados en
DESKTOP_RENDERER_LIFECYCLE.md. El usuario autorizó y se publicaron exactamente
`219a8a9`, `a2dd80c` y `03d6d1b`: CI `38179656840` SUCCESS amd64/ARM64 en
primer intento, sin rerun. Ambos verifican lifecycle/Cultivos y codecs;
amd64 también renders y upgrade/remove. El usuario autorizó y se publicaron
`5d4319b`/`14b8dbb`: CI `38195887145` SUCCESS ambos jobs, primer intento,
incluidas 13 regresiones Inicio/renders/codecs/runtime/artifacts. Sin rerun ni
reaparición SIGSEGV en ese corte; conservar su historial y límites de diagnóstico.
El usuario autorizó y se publicaron `e49a67c`/`cd13bbc`: `38200350594` SUCCESS
amd64/ARM64, primer intento, incluidas 16 regresiones Avisos y 2 legacy/renders/
codecs/runtime/artifacts. Sin rerun ni SIGSEGV nuevo en ese corte.
El usuario autorizó y se publicaron `bb67569`/`a7537d3`: `38202311514` SUCCESS
amd64/ARM64 en primer intento; 16 Sensores y 4 OperationalStatusView/renders/
runtime/codecs/artifacts. Sin rerun ni SIGSEGV nuevo. El usuario autorizó y se
publicaron `394f17b`/`dc15548`: `38207086514` SUCCESS amd64/ARM64 en primer
intento; 12 Características/renders/runtime/codecs/artifacts. Ese run no cubre
lectores de Reglas `be21198`. El usuario autorizó y se publicaron
`be21198`/`b69ee14`: `38211588255` SUCCESS ambos jobs primer intento;
19 lectores/renders/runtime/codecs/artifacts. No cubre el nuevo slice local
`912b7c0`. El usuario autorizó y se publicaron `912b7c0`/`262a3af`:
`38217592720` SUCCESS ambos jobs primer intento, 19 modales/WRITE incluidas,
renders/runtime/codecs/artifacts. El usuario autorizó y se publicaron
`d686ebb`/`aab4834`: `38222219355` SUCCESS ambos jobs primer intento,
17 catálogos/renders/runtime/codecs/artifacts. Después, el usuario autorizó y
se publicaron `ce582e6`/`81ce1ba`: `38225873712` SUCCESS ambos jobs primer
intento, 389/329 UI/API (1 skip por runner), 18 historial, ambos 27 media,
runtime/renders/upgrade/remove/artifacts. Después el usuario autorizó y se
publicaron `8a6e596`/`34e3bf9`: `38284259117` SUCCESS ambos jobs primer intento,
416/356 UI/API (1 skip por runner), 21 horarios/6 calendario/import vendor,
ambos 27 media/controller, runtime/renders/upgrade/remove/artifacts. No cubre
TZ-02 de ese corte. Recuperación posterior: HEAD `3cfc6a6`, Git limpio, dos
commits completos/validados (A), sin procesos ni contenedores temporales
pendientes. No se reimplementó ni repitió TZ-02. Push autorizado
`1e526d8`/`3cfc6a6` cumplido; `38292151664` SUCCESS ambos jobs intento 1,
443/383 UI/API (1 skip por runner), 27 periodos y ambos 27 media/controller,
runtime/renders/upgrade/remove/artifacts. Después, push autorizado
`66bc6b0`/`3eb2b02` cumplido: `38297903083` SUCCESS ambos jobs intento 1,
465/405 UI/API (1 skip cada uno), 22 READ Historial y ambos 27 media/controller,
runtime/renders/upgrade/remove/artifacts. No cubre PDF local `b692c06`.
Después, push autorizado `b692c06`/`761c33d` cumplido: `38303472107` SUCCESS
amd64/ARM64 intento 1, SHA exacto `761c33d`; 480/420 UI/API (1 skip OpenAPI
cada uno), las 15 PDF anteriores y ambos 27 media/controller, runtime/renders/
upgrade/remove/artifacts. Sin rerun ni SIGSEGV nuevo en ese corte. No cubre
el nuevo slice local `54aaea8`; no ampliar su evidencia a hardware/piloto.
Después, push autorizado `54aaea8`/`be71f56` cumplido: `38320960352` SUCCESS
amd64/ARM64 intento 1, SHA exacto `be71f56`; 496/436 UI/API (1 skip OpenAPI
cada uno), 15 gráficas a demanda/16 PDF y ambos 27 media/controller,
runtime/renders/upgrade/remove/artifacts. Sin rerun ni SIGSEGV nuevo en ese
corte. Esa CI no cubre el sucesor local `7aa6a55` ni certifica JetPack/HIL.
Después, push autorizado `7aa6a55`/`a889c3f` cumplido: `38323036901` SUCCESS
amd64/ARM64 intento 1, SHA exacto `a889c3f`; 510/450 UI/API (1 skip OpenAPI
cada uno), 14 copias/JSON y ambos 27 media/controller, runtime/renders/
upgrade/remove/artifacts. Sin rerun ni SIGSEGV nuevo en ese corte. No cubre
el seguimiento local `6b16b41`, ni acredita hardware/JetPack.
Después, push autorizado `6b16b41`/`5031915` cumplido: `38325214996` SUCCESS
ambos jobs intento 1, SHA exacto `5031915`, 528/434 UI/API (1 skip cada uno),
ambos 27 media/controller, runtime/renders/upgrade/remove/artifacts. El conteo
ARM menor reveló CI-03: 6b16b41 omitió cuatro módulos/34 tests de ese comando,
no de la suite oficial local. No cobertura conservada pese al run verde.
Fix local `1dc30d2` restaura baseline/lista legible y añade guarda ejecutada;
`60f3086` la amplía a Avisos y añade lectura compacta. Su CI propia pendiente.
Después, push autorizado `1dc30d2`/`60f3086`/`87d78f5` cumplido: `38327422582`
SUCCESS ambos jobs intento 1, SHA exacto `87d78f5`; 549/489 UI/API (1 skip
cada uno), 15 scripts/entorno y ambos 27 media/controller, runtime/renders/
upgrade/remove/artifacts. Logs confirman los cuatro módulos/34 tests ARM
restaurados y guard CI. CI-03 corregida/publicada con propia evidencia, no
reinterpretar el run anterior. Sin rerun/SIGSEGV nuevo; no cubre `dc5c4a2`.
Después, push autorizado `dc5c4a2`/`535464a` cumplido: `38330053483` SUCCESS
ambos jobs intento 1, SHA exacto `535464a`; 559/499 UI/API (1 skip cada uno),
15 scripts/entorno y ambos 27 media/controller, renders/runtime/upgrade/remove/
artifacts. Logs confirman las diez stream en ambas arquitecturas; sin rerun/
SIGSEGV nuevo, no cubre el sucesor local `0dc3b51`.
Después, push autorizado `0dc3b51`/`7407771` cumplido: `38333106002` SUCCESS
ambos jobs intento 1, SHA exacto `7407771`; 564/504 UI/API (1 skip cada uno),
cinco page-volume confirmadas en ambos, 15 scripts/entorno y ambos 27 media/
renders/runtime/upgrade/remove/artifacts. Sin rerun/SIGSEGV nuevo, no cubre
retención/gutter locales siguientes.
Después, push autorizado `dd605e3`/`38cfeb8`/`86100f5` cumplido: `38372793520`
SUCCESS ambos jobs intento 1, SHA exacto `86100f5`; 572/527 UI/API (1 skip
cada uno), siete retención/nueva gutter confirmadas ambos, 15 scripts/entorno
y ambos 27 media/renders/runtime/upgrade/remove/artifacts. Sin rerun/SIGSEGV
nuevo; no cubre ERR-04 local `2e5aab1`.
Respuesta a consulta de avance/pendientes #27 persistida en
DESKTOP_ISSUE27_PROGRESS.md; fase 31 activa, fases 32–34 no completadas.
Web/Mobile sin cambios.
Los tres repos estaban
limpios al iniciar; ninguna acción Jetson/hardware/DB persistente.
No modificar `../Firmware/`, `../Legacy-Reference/`, DB persistente ni secretos.

## Fase y subfase exactas

- Última fase completa: **Fase 30 / HD-021 — Responsive / HiDPI**, #26 CLOSED.
- Actual: **Fase 31 / HD-022 — Pulido técnico**, Desktop #27 OPEN.
- Subfase: **B aceptada (DEC-086); base3ae8d96 y login preparado cf45fc1 publicados;
  catálogos API a5c0c2f preparados/probados localmente. Main todavía Core; no migración completa ni transporte
  productivo nuevo. Producción Disabled.
  Guía operativa y matriz de aceptación A01–A12 en c1c1cf2 publicada,
  enlazadas desde README. Preparación parcial de Fase32/33, no cierre de fases.
  PDF30abda9 publicado con798fe1c, CI39297712097 SUCCESS ambos intento1.
  Listas visibles4cacfe6 publicadas condc17b95, CI39285507387 SUCCESS ambos.
  Sensores/Inicio sobre5402f95 ya con propia CI39281813778 SUCCESS ambos.
  Causa de cancelación PDF por medición reproducida con señal/debounce reales;
  Enmienda DEC-084 aceptada2026-10-19 y publicada: datos/periodo/año
  al Exportar, Historial vivo y nuevas mediciones no cancelan. Se conserva
  cancelación por acciones explícitas/sesión y guardado admitido. Auditoría de
  alcance conservada, DEC-085 retirada. CTRL-01 productivo Disabled sigue real;
  documentación/aceptación restantes, #27 abierta**.
  DEC-080 sustituida como destino por DEC-086; wiring histórico Core/cámara
  aún activo mientras se migran ports. Adapter/lifecycle hasta `d697c7d` publicado. `2fc94b8` añade diálogo API,
  owner/generación antes de encolar, timer, preview/fullscreen y receptor WHEP
  recvonly aiortc/PyAV opcional. **No cámara ni relay reales.** Runtime Qt5/Core
  preservado; Linux extra exige glibc >=2.34 y no se instala por defecto en `.deb`.
  Ver `DESKTOP_CAMERA_RECEIVER.md`, `DESKTOP_CAMERA_SESSION.md` e
  inventario `RELEASE_DEBT_INVENTORY.md`; #27 permanece OPEN. No crear tokens
  ficticios ni mapear ID/email Core a principal API implícitamente.
  Preferencias completas y verificadas, más aceptación visual del
  usuario en sus perfiles de uso. DEC-079 excluye 1366×768 y 4K de aceptación
  física; Linux fue aceptado por reporte del usuario. CI final SUCCESS y cierre confirmado; no fabricar evidencia física/JetPack/HIL.
- Fuentes recibidas: `Correcciones e Imágenes de la interfaz.docx` completo y
  43 capturas de `Evidencia Windows y Linux.zip`. El usuario reporta similitud
  Linux/Windows; las imágenes entregadas son Windows.
- Perfiles de esta revisión: 1080p 100/125 % y 2K 125/150 %.

## Último bloque confirmado

2026-10-20: autorización de Web874339c y Desktopd6b973c/2a9b55c cumplida;
remotos exactos874339ca947cd7712f0e90bde90934392065396b/
2a9b55cb21800e33b866486318bd483b131b4b1c. Propia CI Web39390425777 SUCCESS
backend/frontend intento1:257 Laravel/2676 aserciones,13 Node cámara+7 estilos,
audits PHP/npm sin vulnerabilidades y build PASS. Propia CI Desktop39390426376
SUCCESS ambos intento1:1490/1445 UI/API (4 OpenAPI skips/job), source20
enumeradas=19 ejecutadas+1 contrato cross-repo omitido por job;27 media ambos,
runtime/lifecycle/renders/artifacts verdes. No atribuirlas al nuevo91e871c.

91e871c publicado con d567256 añade api_source opcional a Inicio/Sensores/Hortalizas y al modal
de sensor. Core permanece como ruta predeterminada explícita mientras Main no
inyecta API; no es fallback ante error API. Workers capturan source/contexto
(generación/UUID/cliente/config) antes de encolar, no QWidget/getter actor Core.
Reutiliza timers5s Inicio/Sensores y15s Cultivos; catálogos vacíos/fallos READ se
recuperan automáticamente en vistas visibles. Modal de sensor reusa el timer
de Sensores tras fallo; no nuevo polling owner ni retry de WRITE.

Inicio presenta valores/gauges con fecha por sensor y refresca gráficas con
datos API suministrados al renderer existente, sin SQL en esa ruta. Promedios
ausentes no se dibujan como cero; chart Core conserva compatibilidad. No repinta
gráficas idénticas, pero sí reconsulta API; esto es estado de widget, no caché de
lectura. Error de consulta distinto de vacío; al ocultar/cambiar cuenta/sitio
limpia valores/rangos/gráficas. Nombres API plain text/tooltip escapado.

Cultivos usa crop_key en tarjetas/selector y controller de selección compartido
de proceso; sin controller queda solo lectura. Revalida admin/scope en servidor,
un POST y reconciliación GET, no doble Core+API ni retry; cerrar/destruir página
no cancela lo aceptado. Emite api_crop_changed(str), no el signal Core(int);
Inicio reconsulta autoridad al recibirlo. Rangos ausentes dicen «Sin rango
configurado». Cámara solo en ruta API opcional temporalmente deshabilitada para
no abrir el login sidecar antiguo; cámara Core actual sin cambios. Conectar
owner de cámara compartido al integrar Main, no dar B por terminada.

3db1c52 publicado con d567256 añade recovery del render por timer aun con payload idéntico:
un presentationFailed no queda marcado como gráfica ya dibujada, ni pide abrir
la aplicación para reintentar. No cambia la ruta Core ni repite escrituras.
34 tests nuevos+guarda ambos jobs.438 finales PASS Windows16.648s/Linux34.634s
sin skips locales; compile8/pip check/diff PASS. Pruebas Qt offscreen con respuestas
API sintéticas, no servidor ni aceptación visual manual. Linux sin red/mount
readonly; no DB persistente. Fallos iniciales detectaron compatibilidad del
renderer Core, límites antiguos tras cambio de sitio y fixtures parent/rol;
corregidos, suites finales verdes. Deprecaciones sip/matplotlib y avisos plugin
offscreen conocidos, no fallos. No Web/Mobile/SQL/deps/hardware/servidor nuevos.
Push autorizado91e871c/3db1c52/d567256 cumplido; remoto exacto
d567256df6b83c6d5b52bca0f0e3c50d4fd533a6. Propia CI39393262684 SUCCESS
amd64/ARM64 intento1,1524/1479 UI/API (4 skips OpenAPI por job),34 casos de
vistas enumerados/ejecutados por job,27 media ambos; scripts22 amd64/runtime/
lifecycle/renders/artifacts verdes. No atribuir esa CI al sucesor c13674d.

### Actuadores API opcionales — c13674d publicado con6fb5f99

APIMonitoringSource reutiliza catálogo GET de actuadores, la misma APIHumanSession
y guardas gen/UUID/cliente/config; filtra activos para la página y conserva
metadata de elementos inactivos por clave. Sin ID Core ni nueva API/DB/cache.
ActuatorView/ActuatorInfoDialog admiten api_source explícito: consultas fuera
de Qt, contexto antes de encolar y comprobación antes de presentar. Default Core
actual sin cambio de arranque. No construyen repositorio/servicio/controller
Core ni consultan actor/gateway Core al recibir una fuente API.

Reutiliza timer5s de página para catálogo/estado y modal abierto, más timer1s
existente para invalidar presentación tras cambio de contexto. Sin polling de
página oculta ni solapamiento; vacío/fallo READ/render se recuperan solos. Un
fallo transitorio no obliga a cerrar/reabrir el modal; ocultar/cambiar sesión
descarta respuesta tardía y limpia datos. Deseado/reportado/null/disponibilidad
y fechas se conservan. GET exitoso no equivale a conexión Edge ni ACK. No se
inventa historial de órdenes desde un catálogo que no lo contiene. Nombres
API en texto plano. Catálogo idéntico evita recrear botones, no evita GET.

Rama API explícitamente solo lectura aunque padre tenga ControlController o
argumentos de permisos Core: toggles deshabilitados y entrada directa de dosis
rechazada. No POST/control Core, ml→tiempo ni doble intención. Comandos y dosis
API aún pendientes; Main no cambia para no exponer una migración incompleta.
21 tests Qt+2 source nuevos en módulos ya incluidos por ambos jobs CI.
521 finales PASS Windows16.371s/Linux31.743s, sin skips locales; compile5/pip
check/diff PASS. Linux efímero sin red/mount readonly, Qt offscreen/HTTPS
sintético; no prueba manual ni API desplegada. Sin nuevas dependencias/schema,
Web/Mobile/hardware/servidor. Push autorizado c13674d/6fb5f99 cumplido; remoto
exacto6fb5f99c60215bc46ecd5f596b96f32b005648b8. Propia CI39394992650 SUCCESS
amd64/ARM64 intento1:1547/1502 UI/API (4 skips OpenAPI/job),21 casos Qt Actuadores
enumerados/ejecutados en cada job,27 media ambos/scripts22 amd64/runtime/
lifecycle/renders/artifacts PASS. No cubre consumidor posterior c7d5941.

Auditoría preliminar siguiente: Web/routes/api.php y Api/V1/ControlController
ya exponen POST commands/dosing-requests y GET por UUID, Idempotency-Key,
scope/rol/sitio y202; ControlRepository persiste pending/outbox, no ejecución
confirmada. Próximo consumidor debe preservar esa autoridad y estado incierto,
no reutilizar ActuatorCommandService/DosingService Core ni convertir ml a tiempo.

### Consumidor manual API preparado — c7d5941 publicado conff38b18

services/api_control.py consume POST commands/dosing-requests y GET por UUID de
la API Web existente con APIHumanSession, scope/administrador/sitio revalidados.
Claves/UUID/DTO frozen sin IDs Core; captura generación exigida al caller antes
de encolar, binding cliente/config permanente y expiración UTC explícita del
caller, revalidada después de auth/espera. No introduce TTL nuevo implícito.
Un UUID de intención y otro Idempotency-Key v4 por acción explícita; un POST con
expected202 y un GET automático por la MISMA intención. `confirmed` significa
registro API validado, no ejecución física. GET coincidente tras timeout no
reclasifica POST incierto ni lo repite;404 enmascarado/422/malformed se conservan
sin falsa cancelación/rollback. Sin READ autorizado no se niega un registro válido.

Parser verifica UUID/clave/parámetros/expiración correspondientes; preserva
pending/sent/ACK y evidencia/reportado separadas, null/cero originales. Dosis en
ml, positivas/finitas hasta decimal(10,3), sin redondear precisión extra ni convertir
a duración. Lee run_for existente pero NO ofrece otro WRITE run_for. Descarta
diagnóstico libre del backend del DTO; no credenciales/payload viejo tras cambio
de contexto. No Qt, cache/spool, temporizador, DB/fallback, segundo login ni
principal sistémico. No wiring de vistas/Main: Actuadores API sigue solo lectura.

24 nuevas+guarda CI (ambos jobs/paths),411 focalizadas PASS Windows5.872s/
Linux10.681s sin skips locales; compile3/pip check/diff PASS.8 Laravel/51
aserciones ControlApiTest PASS2.53s con SQLite memoria, sin cambios Web. HTTPS
controlado con transporte/sesión reales prueba202/200 y POST único; no API
desplegada/aceptación física. Linux efímero sin red/mount readonly. Sin schema/
dependencias/Mobile/hardware/servidor; #27/Fase31 OPEN. Push autorizado
c7d5941/ff38b18 cumplido; remoto exactoff38b18d277aa151545a840d5fc8b63da7f9249d.
Propia CI39396289732 SUCCESS amd64/ARM64 intento1:1571/1526 UI/API (5 skips
OpenAPI por checkout standalone), consumidor24 enumeradas=23 ejecutadas+1
contrato OpenAPI omitido/job,27 media ambos/scripts23 amd64/runtime/lifecycle/
renders/artifacts PASS. Esa CI no cubre controller posterior a811ab3.

### Controller manual API de proceso — a811ab3 publicado conabdca0f

APIControlController usa APIControl/APIHumanSession y UN BackgroundCall para
comandos Y dosis. Owner QApplication/QCoreApplication obligatorio, no formulario;
ni otra sesión/client initialization en Qt ni otra cola/timer/executor. Intent
frozen con clave/valor/expiración; generación capturada antes de principal y
encolado; trabajo parcial solo recibe escalares/servicio, no QWidget/getter Core.
Busy cubre POST, reconciliación GET y entrega Qt, incluidas señales reentrantes:
doble clic u otra dosis durante ese turno no reemplazan la intención actual.

Cerrar/destruir vista puede desprender presentación sin abortar/repetir WRITE,
cerrar login ni liberar el slot. Respuestas de otra sesión/config/vista no se
publican; revalidación tras changed/completed y textos públicos constantes.
Registro API confirmado no se presenta como ACK/ejecución física. No nueva
política TTL: caller debe aportar expires_at UTC. close_admission es idempotente
y solo cierra admisión/desprende UI; NO logout/SAFE_OFF ni cancelación de trabajo
encolado. Root futuro conserva invalidación de sesión, espera busy y barrera de
salida; esa integración y autoridad OFF/scheduler aún pendientes. No atribuir
al controller una salida global ya integrada ni recuperación ante kill/crash.

22 nuevas+guarda ambos jobs/paths;434 focalizadas finales PASS Windows6.580s/
Linux10.354s sin skips locales, compile3/pip check/diff PASS. Qt offscreen/API
sintética/Linux efímero sin red/mount readonly. Sin cambios Main/views/Web/
Mobile/schema/deps/hardware/servidor en ese corte. Push autorizado cumplido;
remoto exactoabdca0f9b84dfc5189dae80bf27ef9a34dfb3b9a. Propia CI39397734807
SUCCESS amd64/ARM64 intento1,1593/1548 UI/API (5 OpenAPI skips/job por checkout
standalone),22 controller confirmadas/job,27 media ambos/scripts24 amd64/
runtime/lifecycle/renders/artifacts PASS. No cubre sucesor73a23fc.

### Writer API opcional en Actuadores/dosis — 73a23fc publicado cona58ef69

ActuatorView y ActuatorManagementDialog aceptan APIControlController explícito
de la MISMA sesión/source; sin controller conservan lectura. Rama API no crea
repositorio/servicios de órdenes o dosis Core ni consulta su actor/gateway.
Roles/scopes/sitio se guardan en UI y revalidan en worker/servidor. Un slot
de proceso para comandos Y dosis, sin segundo POST por doble clic/timers.
No presentar el click como estado persistido/ejecución: catálogo vuelve a
consultarse automáticamente al acabar. READ previo no pisa reconciliación.
Resultados solo del formulario/contexto propios, también ante señales
reentrantes de navegación/logout. Destruir modal no cancela WRITE/GET ni login.

Nutriente resuelto por catálogo servidor y dosing_actuator_key, con bomba y
nutriente activos; asociación ausente/ambigua bloquea, no se adivina. Ml se
validan antes de float, positivos/decimal(10,3) sin redondear ni convertir a ms.
Vigencia manual5min coincide con CoreScadaControlGateway Web auditado; no es
duración física ni retry. Textos distinguen registro/ambigüedad de ACK; fallos
READ y asociación vacía se recuperan con timers existentes, sin Actualizar/reabrir.
Modal API reserva altura para no recortar la advertencia de estado físico.

26 nuevas Qt +2 helper/1 guarda ambos jobs/paths;480 focalizadas finales PASS
Windows7.959s/Linux12.172s, sin skips locales; compile7/pip check/diff PASS.
Qt offscreen/API sintética/Linux efímero sin red/workspace readonly; no
aceptación manual ni servidor/hardware. Sin Main/Web/Mobile/schema/deps nuevos.
Main todavía Core y control productivo Disabled; root/barrera API global y
autoridad OFF/scheduler pendientes. Push autorizado cumplido; remoto exacto
a58ef694d8417701e55cebd07563ddf799218f32. Propia CI39490648627 FAILURE ambos
intento1 por `Artifact storage quota has been hit`:1621/1576 UI/API PASS (5
skips OpenAPI/job),26 nuevas vistas confirmadas/job/scripts25 amd64 PASS.
Build/runtime/lifecycle/renders ejecutados PASS; media27 ARM64 PASS, media
amd64/subida de paquete posteriores SKIPPED por uploader. No CI verde ni
rerun ciego. Detalle y limpieza acotada cumplida en auditoría siguiente.

### Auditoría y lecturas Automation — 7e309aa publicado conf300aeb

DESKTOP_API_AUTOMATION_AUDIT.md compara contratos con vistas/servicios reales.
API Automation ya existe y usa UUID, POST pausado/idempotencia, If-Match/version
y412. No usar AutomationService Core para mutar desde la sesión API. Ejecuciones
globales no filtran regla ni traen snapshot histórico/nombre de acción; Smart
Rules solo expone feed Edge activo, no CRUD humano. API mantiene next_run_at=null
al crear/actualizar; calendario autónomo en Edge sigue con feed/runner pendientes
según DEC-035, no otro scheduler Desktop ni una cuenta humana perpetua.

APIAutomations prepara3 GET existentes con misma sesión/cliente/config/sitio,
generación capturada y DTO frozen anidados/versionados. Acciones/horarios
discriminados, UTC/IANA/ISO, ml/segundos/cero/null separados, no IDs Core ni
diagnóstico libre en resultados. Página explícita con has_more, no toda la
lista; sin UI pager/cache/spool, mutaciones, retry, DB/fallback o wiring Main.
25 nuevas+guarda CI;345 focalizadas finales PASS Windows8.520s/Linux8.305s
sin skips locales, compile3/pip check/diff PASS.6 Laravel AutomationApiTest/
33 aserciones memoria PASS1.86s. No servidor/hardware/aceptación manual ni
cambio Web/Mobile/esquema/deps. Publicado conf300aeb por autorización; propia
CI39493320734 FAILURE ambos intento1 por cuota uploader,1646/1601 UI/API PASS
(6 skips OpenAPI/job), scripts26 amd64, media27 ARM64 PASS/media amd64 SKIPPED.

Limpieza95 .deb antiguos de feature/db-v2 autorizada y cumplida. Inventario
revalidado antes y después:95 eliminados/6724048363 bytes,94 restantes intactos
por IDs/1430481948 bytes. Conservados6 paquetes de3 últimos runs verdes,
84 matrices/capturas,4 evidencias ecosistema y código/runs/logs. Sin otros
borrados/cambios de uploader/plan de pago. Binarios borrados ya no descargables.
GitHub sigue informando cuota tras limpieza y recálculo cada6–12h; no se ha
comprobado saldo disponible después del recálculo ni se garantiza que baste.
No repetir borrado ni CI a ciegas. Una candidata posterior debe pasar también
media amd64/artifacts omitidos antes de declarar verde el mantenimiento.

### Definiciones Automation versionadas — d36da49 publicado conc558d5d

APIAutomations create/update sobre CRUD existente/misma sesión: POST201
pausado/version1 con UUID e idempotencia separados, PATCH200 con If-Match fuerte
y version+1,412 version_conflict explícito. Solo nombre/acción/horario, sin
enable/delete/scheduler. JSON desligado antes de auth/I/O, guardas de generación/
config/rol/scope/sitio. Un WRITE y GET automático por UUID, sin retry; registered
y current separados por posible edición concurrente. GET no confirma un timeout;
logout descarta payload de cuenta sin fingir rollback. No Qt/DB/Core ni wiring
controller/vistas/Main.24 nuevas+guarda CI,410 focalizadas Windows6.670s y
Linux8.752s PASS sin skips locales;6 Laravel/33 aserciones SQLite memoria
PASS2.25s, compile4/pip check/diff PASS. Linux sin red/readonly/HTTPS sintético,
no servidor/hardware real. Push autorizado cumplido, remoto exacto
c558d5d6e5c3459827a62b748137f839bd134860. Propia CI39495437655 FAILURE ambos
intento1 por cuota uploader: UI/API1670 amd64/1625 ARM64 PASS (7 OpenAPI skips/job),
scripts27 amd64 PASS, media27 ARM64 PASS; media amd64 y paquete posterior
SKIPPED tras uploader. Build/runtime/lifecycle/renders ejecutados PASS.
No CI verde ni nuevos borrados/reintentos; log sigue indicando recálculo6–12h,
sin comprobación de saldo posterior ni garantía de que la limpieza baste.

### Controller de definiciones Automation — 76539fb publicado con053f828

APIAutomationController sigue el patrón APIControlController/BackgroundCall
existente. Owner QApplication, un slot para create Y update, busy incluye
consulta posterior y entrega de señales. Sin otra arquitectura/runtime/cola.
Captura generación/UUID/config antes de encolar y desliga JSON anidado del
formulario; red solo en worker, no getters Qt ni actor Core. UI es guardia de
presentación; sesión/servidor revalidan autoridad. Resultado confirma definición,
no ejecución;412 muestra conflicto sin overwrite/retry, timeout no se promueve.
Desprender/destruir formulario no cancela WRITE/GET ni login compartido.
close_admission idempotente cierra admisión, no logout/OFF; root todavía debe
invalidar sesión/esperar busy. Cambio de cuenta/sitio o señales reentrantes
descarta presentación antigua y bloquea doble admisión durante entrega.
19 nuevas+guarda CI ambos jobs/paths;430 focalizadas Windows7.395s/Linux8.267s
PASS sin skips, compile3/pip check/diff PASS. Qt offscreen/HTTPS sintético,
Linux efímero sin red/readonly; no backend desplegado ni DB/hardware reales.
No wiring de formularios/vistas/Main, enable/delete/scheduler o cambios Web/
Mobile. Push autorizado cumplido, remoto exacto053f828e4540d1a635b7c4d09af0dc82d5bb6ba8.
Propia CI39500819490 FAILURE ambos intento1 por cuota uploader:1689/1644 UI/API
PASS (7 skips OpenAPI/job), scripts28 amd64/media27 ARM64 PASS; media amd64 y
subida posterior de paquete SKIPPED tras uploader. No CI verde ni nuevos borrados/reruns.

### Vista/editor Automation API opcionales — f6fa780 publicado con26529ea

AutomationView recibe APIAutomationSource/APIAutomationController de la misma
sesión. No construye AutomationService/repositorios ni consulta actor numérico
Core en esa ruta. Reutiliza RuleReadLifecycle/RuleCatalogDialog/editor/timer15s
existentes; conserva ruta Core sin inyección, Main NO cambia. Source recorre
todas las páginas cursor en worker antes de presentar: errores tardíos, IDs o
cursores repetidos no dan lista parcial/vacía exitosa. Memoria/lectura O(N),
sin benchmark/SLA ni snapshot global atómico; captions Consultadas/Activas
consultadas, sin caché/spool/paginador UI ni otro timer. No retiene copia DTO
completa después del render. Catálogos/acciones/horarios se adaptan por keys,
no pasan al servicio Core. Relación nutriente/bomba activa/única, ml3 decimales,
segundos/IANA/UTC conservados; PATCH solo campos cambiados conserva timestamps
subsegundo cuando solo cambia nombre. Sin cambios/cancelar no escriben.
POST crea pausada, PATCH usa versión;412/timeout conservan estado y aviso sin
retry WRITE. READ automático después de resultado y recuperación de errores/
render por timer, no dependencia de Actualizar. Guardas de sesión antes/después
de modal, señales y hide; cerrar vista no cancela WRITE/GET/login del owner.
Acciones API no portadas (activar, eliminar, duplicar, historial) deshabilitadas
y métodos bloqueados, sin fallback Core. Root global/scheduler siguen pendientes.
19 nuevas+guarda CI,654 focalizadas Windows22.172s/Linux30.220s PASS sin skips;
96 finales Windows4.532s/Linux7.388s y19 posteriores Windows0.910s/Linux0.898s
PASS tras ajustes de presentación; compile5/pip check/diff PASS. Fallos iniciales
de wiring/herencia/recursión de READ al invalidar sesión corregidos; regresiones
los cubren. Qt offscreen/HTTPS sintético/Linux sin red/readonly, no aceptación
manual/servidor/DB/hardware real. No cambios Web/Mobile/deps/esquema en ese corte.
Push cumplido; propia CI39509710857 FAILURE ambos intento1 por cuota uploader,
1708/1663 UI/API PASS (7 skips OpenAPI/job), scripts29 amd64/media27 ARM64 PASS;
media amd64 SKIPPED tras uploader. No CI verde ni nuevo borrado/rerun. El lector
histórico posterior5135638/Web2256351 ya está publicado y su CI está descrita
arriba, junto al modal88a370c local. #27/Fase31 OPEN.

### Fuentes de monitoreo anteriores (publicadas con2a9b55c, CI arriba)

2026-10-20: autorización8370c18/8720cff cumplida; remoto exacto
8720cff9efb1c7b7f0627ecb34f2e84c2aa95bfe. Propia CI39388894150 SUCCESS ambos
intento1:1470/1425 UI/API (3 OpenAPI skips cada uno por checkout standalone),
30 pruebas nuevas de selección enumeradas/ejecutadas por job,27 media ambos;
runtime, lifecycle, renders y artifacts verdes. No es CI de los sucesores locales.

Auditoría de vistas: Sensores requiere último valor NO ausente por sensor, no
el último evento global. Inicio usa AVG de todo el historial y10 snapshots
recientes globales, no el Dashboard Web filtrado por cultivo. La primera página
no basta para últimos valores ni AVG; tampoco descargar todo el historial al
cliente. Core/SyncIngestRepository permite batches sin valores (todos no-ok),
por lo que readings=[] no es solo un fixture artificial. La ruta antigua del
feed tiene deuda de contrato para ese caso; no se cambió silenciosamente.

Web874339c LOCAL añade GET telemetry/summary a la misma API/sitio/scope humano
telemetry:read/throttle. Respuesta máxima6 latest+6 averages+10 recent; AVG/COUNT
en SQL, fechas captured_at individuales, empate UUID como feed. Recent nuevo
admite readings={} y nunca inventa cero; ingesta/feed/Mobile sin cambios. No
promete snapshot atómico de consultas concurrentes ni SQL de tiempo constante.
Sin migrations/schema/deps ni otra API/cuenta/autoridad.

Desktopd6b973c LOCAL prepara APIMonitoring.summary y APIMonitoringSource con
snapshots frozen para las tres vistas; sensores activos/ordenados, selección
por crop_key/cycle_uuid y rangos ausentes None (no0). Una sesión/configuración,
generación exigida ANTES de encolar y guardas entre sublecturas; sin Qt/DB,
fallback, retry, cache, nuevo polling owner ni mutaciones. Cualquier sublectura
fallida falla el snapshot completo, no lo presenta como lista vacía/caché.
Main/widgets NO conectados aún; mantener timers existentes al integrar y probar
recuperación automática, modal de sensor y selección API sin rutas Core ocultas.

20 tests nuevos+guarda CI;268 finales PASS Windows2.844s/Linux4.937s sin skips
locales, compile4/pip check/diff PASS. Linux efímero sin red/mount readonly;
HTTPS controlado sintético, no servidor desplegado. Laravel completo257/2676
aserciones11.85s,47 focales/1155 aserciones3.00s,PHP syntax5/Pint PASS, SQLite
memoria. Primer comando PHP sandbox no abrió bootstrap; repetido elevado con
misma DB :memory: PASS, sin instalar paquetes ni tocar DB DEV. No nuevo test
de volumen MariaDB ni aceptación visual/UI API. Publicación/CI propias de
Web874339c/Desktopd6b973c y este checkpoint pendientes. #27/Fase31 sigue OPEN.

### Selección API Desktop anterior (publicada con8720cff y verificada arriba)

2026-10-19: autorización Web4cbe5a8/Desktopc6aa2cb cumplida, remotos exactos
4cbe5a879f73c5e40743c0298c77a76a9ac5847d/c6aa2cbeff95951375f7a84c292a6a9c4b35a9b7.
CI Web39343204713 SUCCESS backend/frontend intento1:245 Laravel/2563 aserciones,
13 Node cámara+7 estilos, audits PHP/npm y build PASS. Desktop documental sin
CI nueva por paths; runtimecbcc761 conserva CI39341538846 verde, no heredarla
a8370c18 posterior (ya publicado/verificado después con8720cff arriba). Ese código prepara APICropSelection/controller con
UNA sesión API: POST una vez y GET activo automático, sin retry/DB/Core ni
otro login. Conserva resultado confirmado/rechazado/no enviado/incierto; GET
no prueba que un POST sin respuesta se ejecutó, fallo READ no niega confirmación.
APIHumanSession.write comparte lock/refresh/me con read, exige scope WRITE y
admin actual. Contextos viejos descartan payload/presentación, no cancelan ni
afirman rollback de POST aceptado. Busy hasta concluir POST+GET, worker captura
servicio/input/generación, no QWidget; incluir owner en cierre al integrar Main.
30 nuevas+guarda CI;247 finales PASS Windows4.325s/Linux8.237s, compile5/pip
check/diff PASS. HTTPS controlado/sintético, no servidor desplegado. No nuevos
Web/Mobile/schema/SQL/hardware/servidor ni wiring de vistas. Siguiente tras
publicar/verificar CI propia: adaptar lecturas de Inicio/Sensores/Hortalizas
a DTO API/claves lógicas, conservando actualización automática y revisando el
alcance de páginas/últimos datos/readings vacías. No activar Main hasta cubrir
las rutas restantes de B ni conectar principal UUID al setter Core. #27 OPEN.

### Selección atómica Web preparada anterior (publicada en4cbe5a8)

2026-10-19: autorización c30c98f/cbcc761 cumplida; remoto exacto verificado
encbcc76187614f2cad0d6f489dc91e44bfbb22bc2. CI39341538846 SUCCESS amd64/ARM64
intento1:1440/1395 UI/API (3 skips OpenAPI por checkout standalone cada job),
monitoreo29 enumeradas/28 ejecutadas+1 skip por job, scripts19/media27 ambos/
runtime/lifecycle/renders/artifacts PASS; sin rerun. No cubre Web4cbe5a8 posterior.
Auditoría: Desktop selecciona cultivo en una transacción; Web ya implementaba
selectCrop con bloqueo de catálogo/ciclo, pero API solo create/patch separados.
Web4cbe5a8 local añade POST sites/{site_key}/crop-selection sobre esa transacción
y ApiV1Idempotency existentes, misma conexión Core. Recibe solo crop_key, exige
admin activo/membresía/cycle:write/key UUID, source/UUID/instante/defaults del
servidor. Mismo cultivo no-op; key repetida devuelve respuesta original y NO
revierte una selección posterior: reconciliar por GET, sin retry automático.
No modificar los POST/PATCH previos ni manifest Mobile ni duplicar lógica DB.
21 ruta+1 contrato nuevas;245 Laravel/2563 aserciones PASS11.48s en SQLite memoria,
63 focales/1410 aserciones PASS3.15s, PHP syntax5/Pint/diff PASS. Fallos inyectados
al INSERT ciclo/idempotencia prueban rollback integral, no concurrencia MariaDB.
148 regresiones Desktop API/cámara/packaging PASS0.143s contra OpenAPI ampliado.
Sin schema/SQL/dependencias/frontend/servidor/hardware/cuenta DB local nuevos.
Publicación/CI Web propia pendiente. Desktop aún NO consume selección API ni
tiene Main API: siguiente adapter sobre la misma sesión, una WRITE fuera de Qt
y relectura automática sin reenviar la mutación. #27 permanece OPEN. Detalle y
límites de B en DESKTOP_API_IDENTITY_MIGRATION.md. No usar CI Desktop anterior
para afirmar verificado/desplegado el endpoint Web posterior.

### Ciclos/telemetría preparados anteriores (publicados con cbcc761)

2026-10-19: autorización a5c0c2f/3e6a080 cumplida; remoto exacto verificado
en3e6a080710dba9ef350969dae1280ae47163f11f. CI39339937955 SUCCESS amd64/ARM64
intento1:1411/1366 UI/API con2 skips OpenAPI por checkout standalone cada job;
catálogos32 enumeradas,31 ejecutadas y1 skip por job, sin fallos. Scripts18 y
media27 ambos/runtime/lifecycle/renders/artifacts PASS. No usarla como evidencia
de c30c98f, posterior: APIMonitoring prepara GET de ciclos/ciclo activo/show y
telemetría con filtros UTC/páginas v1 explícitas sobre APIHumanSession.read.
Un GET por llamada, sin leer todo el historial ni sustituir ausencia por cero;
no Qt/DB/cache/spool/pager UI/WRITE. Query codificada separada conserva validación
HTTPS del origen. Misma generación/configuración/scopes, respuestas tardías
descartadas, no retry de GET/refresh incierto.29 nuevas+guarda CI;216 finales
PASS Windows2.492s/Linux4.205s y27 Laravel/109 aserciones PASS2.37s, SQLite memoria.
Compile4/pip check/diff PASS. Primer ensayo end-to-end detectó que https_origin
rechaza queries: resuelto con query explícita codificada en transporte, no
debilitando URL base/configuración ni omitiendo el caso. Detalle/límites en
DESKTOP_API_IDENTITY_MIGRATION.md. Main/vistas aún Core, B parcial, #27 OPEN.
Siguiente tras publicar/verificar CI propia: auditar selección/cambio de cultivo
contra API antes de integrar fuentes de Inicio/Sensores/Hortalizas; no sustituir
una selección atómica Core por dos escrituras HTTP independientes. Preservar
actualización automática, sin segundo login ni actor Core fingido. Web/Mobile
limpios, sin servidor/Jetson/SQL/hardware nuevos.

### Catálogos preparados anteriores (publicados con3e6a080; CI indicada arriba)

2026-10-19: autorización cf45fc1/53473c5 cumplida; remoto exacto verificado
en53473c52e260017528a99ab68ef53e63ff3b55d0. CI39335746128 SUCCESS ambos intento1,
1379/1334 UI/API;24 test_api_login ejecutadas por job, sin fallos (mensajes Qt
separan nombre y ok en distintas líneas). Scripts17/media27 ambos/runtime/
lifecycle/renders/artifacts PASS, sin rerun. No cubre código posterior a5c0c2f:
APIHumanSession.read serializa me/GET/validación; APICatalogs usa los cinco
endpoints existentes y devuelve DTO inmutables sin IDs Core. Arrays opt-in,
64KiB/TLS conservados; sin resultados parciales/catálogos vacíos falsos/retry
automático/fallback DB. Contexto de generación/configuración protegido,401
desprende sesión y ningún dato convierte desired en reported/ACK físico.
32 tests nuevos+guarda CI;186 finales PASS Windows2.724s/Linux4.205s,
compile5/pip check/diff PASS.11 Laravel CatalogApiTest/74 aserciones PASS1.90s
en SQLite memoria con config testing sanitizada, sin modificar la cuenta local.
Ver detalle y límites en DESKTOP_API_IDENTITY_MIGRATION.md.
Main/vistas siguen Core; futuro caller captura expected_generation antes del
worker y guarda entrega Qt. No conectar DTO nuevos a setters/filas Core por
conveniencia. Siguiente tras publicar/verificar propia CI: lecturas API de
ciclos y telemetría, necesarias para Inicio/Sensores/Hortalizas; después wiring
de esas fuentes sin perder refresco automático ni habilitar control físico.
No Web/Mobile/SQL/servidor/Jetson nuevos. #27 permanece OPEN.

### Login preparado anterior (publicado con53473c5; CI indicada arriba)

2026-10-19: autorización de publicar c87f829/3ae8d96/ceb16f6 cumplida; remoto
verificado enceb16f6250b974a0e37e6b85e9a52abad725f73a. CI39333789520 SUCCESS
ambos intento1:1355/1310 UI/API,32 test_api_identity confirmadas por job,
scripts16/media27 ambos/runtime/lifecycle/renders/artifacts verdes, sin rerun.
Código posteriorcf45fc1 local: APILoginAttempt single-use con borrado
de credenciales en cola, APILoginController con BackgroundCall/cleanup y
APILoginDialog de acceso único, sin selector de rol/Core/DB. Entrega UUID/rol/
sitio de APIPrincipal, guarda generación y libera señales al terminar el form.
24 tests nuevos+guarda CI;153 finales PASS Windows2.602s/Linux4.181s, más40
tema→login/cámara PASS Windows18.070s/Linux35.443s, compile5/pip check/diff PASS.
Controller vive fuera de la vida del form; incluir busy e
inicialización API fuera de Qt al integrar Main, aún NO modificado. No usar
set_authenticated_user Core con ese principal. Ver detalle/límites en migraciónB.
Siguiente tras publicar/verificar propia CI: primer adapter de lectura de
catálogos por sitio con la misma sesión API, manteniendo refresco automático;
después resto de ports/contratos aditivos usuarios/perfil/reset e integración
Main/cámara. #27 sigue OPEN; no servidor/Jetson/DB/hardware por este bloque.
Web/Mobile Git sin cambios; la cuenta Web local creada a petición del usuario
en el paréntesis anterior no se copia al repositorio ni a esta documentación.

### Base API anterior (publicada con ceb16f6; CI indicada arriba)

2026-10-19: el usuario acepta explícitamente B, flujo integrado tipo SaaS.
DEC-086 y DESKTOP_API_IDENTITY_MIGRATION.md registran alcance/orden, sin A
intermedia ni mapping Core↔API implícito. Código local3ae8d96 extrae transporte/
auth a APIClient y sesión a APIHumanSession, reutilizados por CameraAPI/Session;
general profile:read no exige cámara. No passwords persistidos, refresh incierto
no se repite, renovación serializada/revalidación rol/sitio/scopes/UUID estable.
128 tests finales PASS Windows1.481s/Linux3.048s,32 nuevos y una guarda CI;
compilación nueve archivos/pip check/diff PASS. Linux efímero sin red y montaje
solo lectura, no DB persistente. Un nombre de módulo incorrecto en comando
inicial se corrigió; suites finales sin omisiones. Nueva suite incluida en
ambos jobs CI, ejecución remota propia pendiente de push autorizado.
Main/login/vistas siguen Core: compartir código de sesión no es todavía una
sola instancia de proceso ni B completa. Siguiente tras publicar/verificar CI:
formulario/controlador de login API en worker con APIPrincipal/rol/sitio,
sin ID Core ficticio ni activar arranque con mutaciones todavía incompatibles.
Después ports de dominio y extensiones API aditivas de usuarios/perfil/reset;
integrar Main/cámara con una instancia solo al cubrir sus rutas alcanzables.
Web/Mobile sin cambios, sin servidor/Jetson. #27 permanece OPEN.

### Auditoría anterior de CTRL-01 (elección A/B resuelta después por DEC-086)

2026-10-19: usuario autoriza c1c1cf2/4af999f y propuesta mínima de CTRL-01.
Push cumplido a origin/feature/db-v2 hasta4af999f1c2eddafda48d22f3e261bebee7ebc0be,
ls-remote coincide. Docs-only no dispara linux-package ni spine por paths;
run list conserva CI39297712097 exitosa sobre runtime798fe1c, no atribuir nueva.

Auditoría SOLO lectura de Desktop y Web actuales: API ya autoriza/crea commands
y dosing con idempotencia; su POST no transporta una fila Core previamente
creada. Feed Core expone pending/sent no expirados, incluidas filas Desktop
si comparten DB. Desktop dispatch False/excepción puede marcar failed/restore;
sonda con handoff fake seguido de timeout reproduce esa ambigüedad. Dosis
Desktop aún calcula ms por constantes temporales; Edge dosing v1 queda
pending_calibration. No activar bombas ni sustituir Disabled por red sin resolverlo.

Propuesta DESKTOP_CONTROL_TRANSPORT_PROPOSAL.md recomienda API online existente
y un inbox Edge, sin MQTT cliente Desktop ni DB pública. DEC-080 solo permite
API humana para cámara. Gate ANTES de código: A conservar Core + conexión API
explícita para control (menor alcance, doble identidad/login al conectar), o B
login API único (migración mayor de login/permisos/cuenta/CRUD/offline). A es
recomendación acotada, ninguna aceptada. OFF sistémicos/Automation sin usuario,
timeout incierto sin retry/rollback, dosis/calibración y telemetría sin doble
persistencia deben diseñarse antes de wiring productivo; no fingir que A/B
resuelve por sí sola CTRL-01. Objetivos offline/ownership aceptados conservados.

Ocho tests existentes command service/ingress/dosing PASS(0.112s), más una sonda
efímera PASS;12 enlaces de propuesta y diff check PASS. Repos/gateways sintéticos,
sin DB/red/hardware. QA ignorado
.hydrobox-review-20261019/control-transport-audit/. No nuevos tests/runtime/
SQL/manifests/dependencias, no cambios Web/Mobile ni servidor/Jetson. Nuevos
documentos solo locales; nueva publicación requiere otra autorización.

### Guía/matriz anterior (ya publicada por autorización posterior)

2026-10-19: usuario autoriza publicar ca6a355,30abda9,798fe1c y continuar revisión
manuales/aceptación. Push cumplido a origin/feature/db-v2 hasta
798fe1c44072c3c51d93ab6c438a6b5f297b909e. CI39297712097 SUCCESS ambos intento1:
1323 UI/API amd64(242.006s),1278 ARM64(175.999s);13 nuevas regresiones presentes
en ambos logs, scripts15, media27 por arquitectura, paquetes/runtime/instance
lock/lifecycle/artifacts verdes. Sin rerun ni cancel remoto. Node20 uploader
sigue aviso CI-01, no fallo ocultado. Observador local terminado exit0; JSON/logs
en QA ignorado .hydrobox-review-20261019/operating-acceptance/.

Auditoría contra issue27 real/código/README/runbooks: abundan guías técnicas,
faltaban recorrido operativo y trazabilidad consolidada de aceptación. Nuevo
c1c1cf2 SOLO documental, sin Python/SQL/dependencias/workflows: guía de usuario,
operación, mantenimiento y recuperación; matriz A01–A12 con requisitos/casos/
tests/evidencia/gates y ficha de sesión. Enlazadas README, instalación y backup
referenciados sin duplicar comandos peligrosos. DEV usa DB real configurada;
no identidad inventada para alta, no retry WRITE por READ fallida, PDF vivo,
shutdown no parada física, cámara API separada, sin CRUD offline prometido.

Corrige instrucciones obsoletas: README distinguía incorrectamente Sync/API
como no implementados; packaging aún pedía publicar TZ-02 ya verificado;
readiness separa VM Debian de estación gráfica/Qt. VM doméstica inventariada,
sin deployment ni mecanismo de publicación/enlace elegido.71 enlaces locales
de cinco documentos PASS,11 tests packaging PASS(0.014s), diff check PASS.
No suite DB/renderer/HIL nueva por cambios Markdown. Web/Mobile intactos.
Manual operativo escrito no acredita documentación final/aceptación completa:
faltan revisión de candidata/sesiones funcionales, medición representativa,
regresión final y gates CTRL-01/OPS-01/HIL. No reabrir spool/paging retirado.

### Implementación PDF anterior (ya publicada por autorización posterior)

2026-10-19: usuario acepta expresamente excepción PDF («Lo acepto, puedes
continuar»); no autoriza otro push. Ajuste local en HistoryReadLifecycle,
HistoryView y HistoryPDFRuntime; controller solo actualiza su documentación.
Debounce300ms existente pasa automatic=True y preserva esa intención al
coalescer READs. Acciones explícitas invalidan antes de leer; hide/stop/expired
también. La nueva READ puede estar cargando/fallar sin cancelar el PDF capturado.
Ready conserva contexto export/sesión emitida/filtro/página/lease; no exige la
generación/snapshot de la READ viva. Año capturado antes del selector; tuplas
originales compartidas sin copia/consulta extra. Liberación de referencia en
invalidación o idle tras entrega/join; no retener periodos sucesivos ni migrar
standalone. Job/rename/admisión/cierre/SQL/API/transporte intactos.
Doce guardas activas y una de celdas retenidas sin GC añadidas. Implementación
30abda9 revisada/commiteada localmente.291 finales PASS por perfil sin skips:
Windows nativo87.154s/Linux aislado97.707s,15 módulos incluyendo READ/PDF/job/
controller/gráficas/retención/standalone/control/avisos/cierre. Seis Python
compilados y diff check PASS; sin DB/hardware/servidor ni nuevos cambios Web/
Mobile. Evidencia .hydrobox-review-20261019/pdf-live-export/{windows-final,
linux-final}.log. Matriz previa288 también PASS ambos (79.010s/108.056s), no
sustituye la final. Logs conservan warnings Qt/deprecación y traceback sintético
inyectado por pruebas de dibujo; no fallos unittest ni secretos reales.
No garantía de RSS/latencia/recuperación durable ni transporte productivo nuevo.
Tres commits locales por publicar (diagnóstico, implementación, continuidad);
requieren nueva autorización de push y propia CI antes de declarar publicación.

CI anterior39285507387 ahora SUCCESS ambos intento1 sobre dc17b95:1310 UI/API
amd64,1265 ARM64, scripts15 y media27 ambos; logs confirman nuevas pruebas de
listas automáticas en ambas arquitecturas, runtime/artifacts conservados.
Contradicción de API anterior (amd64 queued/run success) resuelta al consultar
jobs y logs finales; sin rerun/cancel/workflow cambiado. Evidencia previous-ci.log
en QA pdf-live-export. Esto NO cubre el nuevo ajuste PDF aún no publicado.

### Diagnóstico anterior (histórico, enmienda aceptada después)

2026-10-19: usuario autoriza publicar4cacfe6/dc17b95 y auditar Historial/PDF.
Push cumplido a origin/feature/db-v2, SHA dc17b9583e093d1d9e91321b90648f306c4f870b.
Su CI39285507387 intento1: última consulta run completed/success, ARM64 success,
pero amd64 queued sin pasos. Endpoint jobs confirma la contradicción; no afirmar
éxito conjunto ni reejecutar/cancelar para ocultarlo. Anterior39281813778 sobre
5402f95 SUCCESS ambos intento1:1290/1245 UI/API,
cinco nuevas guardas Sensores/Inicio confirmadas en ambos logs, scripts15, media27
por arquitectura y pipeline/artifacts/lifecycle verdes. Sin rerun/cancel remoto.
Evidencia QA pdf-refresh-audit/{previous-ci.json,previous-ci.log,published-ci.json}.

Auditoría sin cambios runtime/SQL/UI ni tests de producto: nueva medición emite
edge_measurement_saved y dispara debounce300ms/READ forzada; _history_notice
limpia snapshot e invalida PDF, y su revalidación también exige el snapshot y
generación de READ originales. Durante selector no arranca job, durante render
cancela, después de permiso final mantiene único guardado. Tres sondas Main/
History/coordinador reales con ports fake, datos nuevos visibles y sesión/filtro
constantes: PASS Windows2.161s/Linux1.962s.89 regresiones existentes PASS
Windows nativo20.070s/Linux18.072s, sin DB/hardware. QA fuera de repo en
.hydrobox-review-20261019/pdf-refresh-audit/probe.py y logs probe-windows-native,
probe-linux,windows-native,linux. No es una implementación de la excepción.

Primer intento Windows sandbox:21 fallos por reemplazo temporal, no esconderlos
ni cambiar producto. Diagnóstico mínimo: os.replace en TEMP del usuario devuelve
PermissionError/errno13/WinError5; dentro de QA workspace funciona. Job conserva
PDF_SAVE_UNCONFIRMED/PermissionError. Repetición nativa con permisos adecuados:
89/89 y3/3 PASS; fuente sin modificar. Logs windows.log/probe-windows-diagnostic
conservan los fallos iniciales. Linux aislado no reproduce restricción Windows.

Propuesta funcional acotada en DESKTOP_HISTORY_PDF_COMMIT_POLICY.md/DEC-084:
el PDF conserva periodo/datos al pulsar Exportar y nuevos refrescos automáticos
(incluido su error READ) no lo revocan; Historial continúa actualizando. Mantener
cancelación pre-admisión por filtro/Actualizar manual/hide/logout/exit y único
guardado admitido. Usar tuplas congeladas existentes, liberar referencia al
terminar, sin copia/DB/spool/cache/worker extra. NO aceptada ni implementada;
HARD GATE I antes de cambiar este comportamiento acordado. #27 sigue abierta.

### Listas automáticas anteriores (publicadas, CI propia todavía pendiente)

2026-10-19: usuario autoriza publicar los cuatro commits hasta5402f95 y continuar.
Push cumplido a origin/feature/db-v2, SHA5402f95f9be56d65f2628ed32f6959809ec13717.
CI propia39281813778 intento1 sigue QUEUED ambos jobs, steps vacíos; no falló ni
pasó código todavía y no hay causa de la espera demostrada. Sin rerun/cancel
remoto; se detuvo únicamente el observador local al cerrar este checkpoint.
QA list-refresh/published-ci.json y published-ci-watch.log fuera del repo.

4cacfe6 implementa consultas periódicas15s de listas visibles Usuarios/Cultivos/
Automation/Smart Rules/Avisos usando BackgroundCall existente. Si hay consulta,
formulario/selector/historial o WRITE/revisión humana activos, el tick no encola
ni cancela trabajo; entrega tardía tampoco interrumpe una interacción iniciada
durante la consulta. Datos iguales no reconstruyen tarjetas. Mantiene filtros,
desplegable de cultivo, scroll y avisos previos de resultado; error no equivale
a vacío. Ocultar/cerrar detiene polling y sesión vieja descarta respuesta/caché.
No feed push, instantaneidad ni actualización de listas ocultas: intervalo más
duración de I/O, con pausa mientras hay interacción. Límites SQL existentes
(incluido panel de200 avisos) intactos. Sin WRITE/SQL/contrato/servidor nuevos.

Veinte tests nuevos en los cuatro módulos READ ya incluidos en CI. Regresión
ampliada492 PASS Windows113.070s/Linux134.720s; tras últimos ajustes de descarte
de sesión,80 finales PASS Windows14.425s/Linux16.479s. Qt windows/offscreen,
ports fake sin DB/hardware; Linux local sin red/FS efímero/fuente RO. Logs QA
.hydrobox-review-20261019/list-refresh/{windows,linux,windows-final,linux-final}.log.
Fallo inicial de instrumentación privada por kwargs en cuatro wrappers corregido
sin quitar aserciones; sonda scroll espera geometría Qt en vez de asumirla ya
procesada. Evidencia conservada en users-initial.log/read-tests.log. No suite
Core/ARM/CI nueva de4cacfe6. Web/Mobile sin cambios; no servidor/Jetson reales.

### Recuperación automática anterior (publicada, CI propia aún pendiente)

2026-10-19: el usuario autorizó continuar pendientes concretos de #27 y preparar
deployment, NO modificar el servidor. e3df6d3 reutiliza timers existentes5s para
reintentar solo READ fallidas de catálogo Sensores/rangos Inicio. Una consulta
en vuelo sin cola; hide/stop/sesión invalidada no admiten reintentos tardíos.
Error y vacío siguen distintos; no valores ficticios ni retry WRITE. Sin nuevos
workers/dependencias/SQL. Cinco tests nuevos y actualización del antiguo test
que exigía detener el polling tras fallo.134 pruebas por perfil PASS:
Windows Qt windows29.901s, Linux Qt offscreen39.938s en contenedor local sin red,
fuente RO/FS efímero; fake ports, sin DB/hardware. Incluyen siete módulos READ,
OperationalStatus, SensorInfo y una guarda PDF que conserva DEC-084. Logs QA
fuera del repo: .hydrobox-review-20261019/read-recovery/windows.log y linux.log.
No suite integral/ARM/CI nueva; CI publicada anterior no cubre este cambio.

DEPLOYMENT_READINESS actualizado con VM Debian13 exclusiva/4vCPU/6GB/120GB,
anfitrión i7 tercera/16GB y Jetson en universidad. Usuario confirma clientes
Web/Mobile solo login, sin VPN; HTTPS público para aplicación/API, administración
y enlace Jetson restringidos. Método de publicación, dominio, permisos de red,
backups y compatibilidad MariaDB mantenida pendientes. No comprar/instalar por
inercia ni asumir que el host doméstico elimina el firewall universitario.

### Auditoría de alcance anterior (completada, sin runtime en ese corte)

2026-10-19: el usuario pidió descartar código de dependencia de Actualizar si
existiera y revisar utilidad de TODAS las incorporaciones de #27. Inventario
DESKTOP_ISSUE27_FUNCTION_AUDIT.md:161 commits0dc2fd1..2df4702,245 archivos,
65 Python runtime (+10 085/-1293),84 tests/85 docs/11 tooling; índice AST612
símbolos añadidos o movidos y176 modificados, NO612 funciones nuevas de cliente.
Revisión estática/focal no certificación exhaustiva de cada línea ni benchmarking.
Web/Mobile auditados por historial sin cambios.35 grupos con valor/límites.

DEC-085 Superseded/RETIRADA, nunca aceptada/implementada.2df4702 solo contiene
docs; no hay spool/pager ni cambio de SQL/refresco manual que revertir. Se retira
su orden de implementación de continuidad, sin reset/revert de historia Git ni
borrar stage/JSON temporal de PDF ya existente por confundir funciones distintas.
Refresco Historial por señal conservado y probado; sensores/actuadores polling5s,
listas al entrar/tras WRITE propio. Se identifican límites reales: recuperación
manual tras algunos errores de catálogo, listas/avisos sin feed de cambios externos,
refresco antes de permiso PDF cancela exportación (DEC-084). No afirmar que todo
se actualiza/reintenta automáticamente ni quitar guardas/repetir escrituras.

112 regresiones existentes PASS29.331s, siete módulos READ Windows Qt windows;
sonda adicional3 PASS de refresco visible sin botón/coalescing10 señales/hide-show,
con vista real/ports fake. Sin DB/hardware ni Linux/suite integral nueva. QA fuera
de repos en .hydrobox-review-20261019/issue27-scope-audit/; inventory.json contiene
todos los símbolos por archivo. Fallo inicial de importación de sonda externa
preservado/corregido con PYTHONPATH, no defecto de producto. Ningún runtime,
SQL/UI/dependencia/test de producto nuevo. Diff/staging revisados antes de commit.
Push NUEVO no autorizado. Próxima acción en apartado exacto inferior.

### Publicación de guardas y propuesta anterior (retirada, no implementar)

2026-10-19: push autorizado130df9a/e8e7a5a cumplido a Desktop origin/feature/db-v2.
SHA remoto e8e7a5a00ba5f258da409051102712a726eb695d. Propia CI39224834906
SUCCESS amd64/ARM64 intento1,1285/1240 UI/API (1 skip OpenAPI cada job). Logs
confirman las ocho nuevas guardas de retención en AMBOS. Scripts15, ambos27
media, runtime/renders/lifecycle y tres artifacts PASS, cobertura previa conservada.
Sin rerun; warning CI-01 Node20 separado. Evidencia fuera del repo en workspace:
.hydrobox-review-20261019/history-volume/published-ci.json, published-ci.log y
ci-watch.log. No repetir push ni usar CI39176573535 como evidencia de estas guardas.

Histórico del diseño retirado: DESKTOP_HISTORY_VOLUME_DESIGN.md y DEC-085.
Periodo actual en RAM, tabla15 no SQL paging, agregados en conexiones distintas,
ventanas tabla/buckets no idénticas; cutoff ID/fecha no basta ante commit tardío/
UPDATE/DELETE. Propuesta por aceptar: corte completo en copia temporal privada
desde worker bajo misma versión DB/calendario; liberar conexión antes de navegar,
páginas15 y PDF completo del mismo corte, ventanas actuales preservadas.
Disco/preparación O(N), errores por espacio/permisos y posibles residuos eran
costes propuestos, no implementación. DEC-085 RETIRADA: NO implementar.

Modelo puro QA history-volume/reference_model.py:13 comprobaciones PASS con
Python3.10, páginas1/15/23/512, empates/NULL/0, OFFSET desplazado y fences
insuficientes. QA en .hydrobox-review-20261019/history-volume/ fuera de Desktop,
no versionado. No aislamiento MariaDB probado ni benchmark/suite oficial nueva.
Sin cambios runtime/SQL/schema/dependencias/UI/renderer/Web/Mobile, DB persistente
o hardware. Este bloque es histórico; la instrucción de construir un pager
quedó RETIRADA. HARD GATE A sigue vigente para publicar documentos posteriores.

### Evidencia anterior: auditoría activa y wiring ya publicados

2026-10-18: push autorizado39cb56c/da07c43 cumplido. Propia CI39176573535
SUCCESS amd64/ARM64 intento1, SHA da07c43cb8b6534147c4a0d3e1631e779ec48755,
1277/1232 UI/API (1 skip OpenAPI cada job).31 application_pdf/36 controller/31
job confirmadas ambos; cobertura anterior/scripts/runtime/renders/lifecycle/media/
artifacts conservados. Sin rerun. CI-01 Node20 sigue separado. Evidencia QA
history-retention/published-ci.json y published-ci.log; no repetir este push.

Auditoría activa130df9a0934fa8ddfbfa8174362548c5bf231dba sin runtime/SQL
nuevos. Commit test/auditoría probado/revisado/creado; HEAD de tests130df9a,
checkpoint documental posterior visible en Git. Periodo completo comparte rows
con tabla15/GraphRequest/cache/PDF mientras se necesita. Sonda Windows6 ciclos
de25 000 filas, tres canvases/ejes2/1/1 reutilizados y938 176 bytes RGBA en esa
geometría. Hide limpia atributos; primer ciclo con GC desactivado conserva
frames recogibles, liberados por GC de prueba. No fuga persistente demostrada;
no mecanismo interno exacto ni latencia/RSS/SLA global. Sonda propia inicialmente
retenía un QFrame; se retiró esa referencia antes de comprobar destrucción.
Vista/figuras/filas se liberan tras destruir/soltar wrappers y recoger ciclos.
Un rename admitido puede seguir busy sin retener raw rows. No GC forzado en
producto, nueva cache/policy ni recorte de filas. DESKTOP_HISTORY_ACTIVE_RETENTION.md.

Ocho nuevas guardas test-only en tests/test_history_active_retention.py, ambos
triggers/comandos CI y guarda de cobertura. Matriz final11 módulos/226 por perfil
Windows nativo67.833s/Linux vendor53.239s/venv50.301s PASS, sin skips/fallos.
Tres tests/workflow congelados/SHA256 iguales antes/después/al overlay; dos
Python compilados/pip check/diff PASS. No repetir SQL/Core ni benchmark PDF
global por este alcance. Runtime sigue39cb56c publicado, no atribuirle mejora
de RAM ni usar su CI como evidencia remota de las nuevas guardas.

Publicación130df9a/e8e7a5a ya autorizada/cumplida2026-10-19, propia CI arriba.
Diseño siguiente retirado, DEC-085 Superseded; no repetir publicación ni inferir
aceptación funcional. #27/Fase31 OPEN; sin pérdida de filas, fase nueva,
hardware/DB persistente/secretos/Web/Mobile ni deployment. QA no incluido.
Git manda hashes y estado de commits documentales.

### Wiring PDF anterior (histórico, ya publicado/verificado arriba)

2026-10-18: push autorizado92a0fb0/e256be6 cumplido. Propia CI39152302086
SUCCESS amd64/ARM64 intento1, SHA e256be6b3aec13d46589b03525ffacd2153c4ec9,
1246/1201 UI/API (1 skip OpenAPI cada job).36 controller/31 job confirmadas
en ambos, cobertura previa/scripts/runtime/renders/lifecycle/media/artifacts
conservados. Sin rerun; CI-01 Node20 separado. QA pdf-active/published-ci.json
y published-ci.log. No repetir este push ni atribuir su CI al wiring posterior.

Producto39cb56c521be949091a734057a5735eeabaf8fcd, probado/revisado/commit
creado. HEAD de producto39cb56c, checkpoint documental posterior visible en Git.
Integración activa en Main/ApplicationControlRuntime/Home/HistoryView:
un dueño PDF de proceso, token real emitido también en READ/same-actor relogin/
DEV sin ID; reserva previa al selector, guardas snapshot/sesión/generación/filtro,
admisión interna Qt y rename/cleanup/log worker. Standalone sin owner conserva
su ruta; la activa no vuelve al writer Qt. Antes de permiso cancela; después
intenta una vez aun si cambia sesión/página/exit antes del syscall. Resultado
viejo nunca se presenta en otra página. Saved con fallo de diagnóstico sigue
saved y usa advertencia propia. Barrera compuesta normal/fallback/finally espera
PDF/selector/join Y control/READ Y avisos sin compartir ejecutor ni retrasar
intencionadamente los seis OFF.31 nuevas pruebas sintéticas activas.
Revisión encontró que destruir Home durante una advertencia modal podía lanzar
RuntimeError del widget: contenido en frontera UI con contador acotado en proceso,
sin log filesystem Qt ni retry/falso fallo de guardado; dos de las31 prueban esto.
42 focales corregidas Windows PASS. Matriz final corregida25 módulos/391 por
perfil Windows nativo205.146s/Linux vendor189.895s/venv125.559s PASS, sin skips/
fallos.11 fuentes/tests/workflow congelados/SHA256 iguales antes/después/al
overlay;10 Python compilados/pip check/diff PASS. Matriz389 anterior preservada
histórica, no evidencia final corregida. No benchmark/SLA de producto ni nueva
suite Core/SQL por este alcance sin persistencia/dominio. DESKTOP_HISTORY_PDF_RUNTIME.md.

Push39cb56c/da07c43 ya autorizado/cumplido, propia CI y auditoría posterior arriba.
Este corte conserva la evidencia original del wiring, no instrucciones vigentes de publicación.
No truncar filas ni introducir paging/SQL sin diseño/evidencia aparte. #27/Fase31
OPEN, fases32–34 pendientes; no otro issue, hardware/DB persistente/secretos ni
Web/Mobile nuevos. Tres repos limpios tras checkpoint documental; QA ignorado
no incluido. Git/código son fuente de verdad para hashes locales.

### Preparación aislada anterior (histórica, ya publicada/verificada arriba)

2026-10-18: publicación0119da5/af9cb77/cac269b autorizada y cumplida.
Propia CI39150496148 SUCCESS amd64/ARM64 intento1, SHA exacto
cac269b90f2d16de2857958146bd2e295b3b57de,1208/1163 UI/API (1 skip OpenAPI cada job).
Logs confirman29 PDF job/18 dibujo/27 alert_review/20 application_alerts/
27 application_control ambas y cobertura previa conservada.15 scripts,
ambos27 media/controller, runtime/renders/lifecycle y tres artifacts PASS.
Sin rerun. CI-01 warning Node20 upload-artifact separado. QA ignorado
pdf-controller/published-ci.json y published-ci.log; no atribuir esta CI al
coordinador posterior. Este push ya cumplido NO debe pedirse otra vez.

Coordinador92a0fb0 AISLADO en su corte original, controllers/history_pdf_controller.py:
contexto opaco exacto/sesión emitida nueva por login/página débil/generación/filtro,
slot antes del selector y hasta retorno o resultado/cleanup/join; ready una vez,
admisión interna Qt tras guardas, resultado antiobsoleto y estado público sin
ruta/filas/actor. Invalidar/cancelar no libera job en curso ni revoca guardado
admitido. Fallo de diagnóstico no convierte éxito en fallo. Salida del componente
espera selector/job/entrega, sin timeout filesystem; NO es todavía barrera Main.
36 nuevas de coordinador +dos de logging worker sin DB/78 focales Windows PASS.
Revisión tras357 PASS por perfil encontró logging todavía Qt; se movió a job
worker, fuera de locks y antes de collect, con flag diagnóstico acotado que no
niega saved conocido. No log filesystem Qt de fallback si falla arranque.
Matriz final corregida de24 módulos/360 por perfil Windows nativo178.114s, Linux
vendor171.309s y venv97.614s PASS, sin skips/fallos.6 fuentes/tests/workflow
congelados/SHA256 idénticos al overlay;5 Python compilados/pip check/diff PASS.
Evidencia357 previa preservada, no sustituye final corregida. Sin benchmark/SLA
de producto, nuevo destino/retry/rol o suite Core/SQL innecesaria.
DESKTOP_HISTORY_PDF_CONTROLLER.md.92a0fb0/e256be6 ya publicados/verificados
arriba; esta sección conserva evidencia aislada, no describe el wiring sucesor.
No SQL/DB persistente/hardware/Web/Mobile nuevos. #27/Fase31 OPEN.

### Job PDF anterior (publicado y verificado arriba)

2026-10-18: push autorizado70ab7c3/2d8ce87 cumplido. Propia CI39147802369
SUCCESS amd64/ARM64 intento1, SHA2d8ce87bea6a02ead8b8494a90085cb60c43fd0b.
1179/1134 UI/API (1 skip OpenAPI por job),18 graph_cooperative/15 graph_demand/
22 history_read/16 history_pdf/27 alert_review/20 application_alerts/
27 application_control confirmadas en ambos y cobertura previa conservada.
15 scripts, ambos27 media/controller, runtime/renders/lifecycle y tres artifacts
PASS. Sin rerun. Warning Node20 upload-artifact sigue en CI-01 separado.
No rehacer dibujo ni atribuir esa CI al nuevo job PDF o a una integración aún pendiente.

Propuesta0119da5 y jobaf9cb77 ya publicados/verificados arriba. DEC-084 Accepted por el
usuario2026-10-18 («La autorizo, puedes continua»). Job puro af9cb77 implementado
en views/history_pdf_job.py,29 pruebas nuevas sin DB. Reutiliza writer existente
con callback opcional de cleanup; permiso single-use, cancel preadmisión, intento
único postadmisión, resultado frozen acotado y collect tras terminación real/join.
Suelta request/filas/bytes antes de esperar ready. Sin Qt/DB en módulo ni callbacks
UI en worker. Matriz final23 módulos/322 pruebas por perfil Windows nativo172.667s,
Linux vendor157.034s y venv106.324s PASS, sin skips/fallos. Fuente/tests/workflow
5 archivos congelados/SHA256 idénticos;4 Python compilados/pip check/diff PASS.
No DB/SQL/hardware nuevos; no repetir Core por este alcance. Propia CI cumplida arriba.
DESKTOP_HISTORY_PDF_JOB.md. Guardado ACTIVO sigue os.replace Qt tras claim/contexto;
salida activa espera control/READ Y avisos, no un owner PDF explícito. Política:
cancelar antes de admitir reemplazo; tras permiso interno Qt intentar una vez
en ruta elegida aun con hide/filtro/logout/close; un export por proceso sin cola;
salida espera resultado/cleanup reales con Qt vivo y sin SLA filesystem.
No botón/segunda confirmación humana nuevos, retry/rollback/fsync/spool o garantía
ante kill/apagado. Proteger resultado de sesión anterior y no bloquear OFF por
compartir ejecutor. Aceptación funcional no es wiring terminado. Job aislado ya
publicado; coordinador posterior local arriba. No repetir su push ni afirmar
que ya existe instancia activa de proceso/selector/barrera PDF. Publicaciones
nuevas requieren nueva aprobación. No incluir QA ignorado/configuración privada/DB.
QA ignorado pdf-job conserva fuente congelada/matriz; pdf-commit-design conserva
evidencia de CI publicada del dibujo. #27/Fase31 OPEN, no otra
issue, DB persistente, hardware, transporte, deployment ni cambios Web/Mobile.

### Corte de implementación del dibujo anterior (histórico, ya publicado)

2026-10-18: push autorizado7387481 cumplido. Solo documental, no activa Linux
package por sus filtros de paths; no forzar workflow ni atribuir otra CI a ese
checkpoint. Producto anterior77e785b mantiene propia CI39144022656 SUCCESS.

Nuevo LOCAL70ab7c3: HistoryGraphLifecycle parentado a HistoryView diferida Home,
cuatro pasos Qt (preparación +tres draws), un request con snapshot/actor/generación,
sin widgets/figuras en workers. Intervalo1ms no es plazo garantizado. Demanda,
cache completa, tabla y PDF independiente preservados; standalone sigue sync.
Colapso/tabla cancela pasos no READ/PDF; refresh/filtro/hide/close invalida;
guardas antes/después de pasos y presentación, sin reentrada/doble preparación.
Cache solo tras tres draws y presentación válida; error revoca export/datos
antes de cleanup, no invalida un READ reemplazante ni escapa del timeout Qt.
18 regresiones nuevas sin DB. Negativo baseline7387481 reproduce tres canvases
antes de devolver apertura. Cortes locales fallidos preservados:37 por aserciones
síncronas previas,16 por contar native draws como propios,64 por inspeccionar
parent tras deleteLater ya procesado. Adaptadas esperas/observación de ownership,
sin retirar aserciones de demanda/errores/cache/retry. Dos negativos adicionales
reproducen errores del primer diseño local de presentación final; fix revalida
antes/después y confirma cache al final.66 focales corregidas PASS39.012s.

Matrices FINALES293/293 por perfil PASS, sin skips: Windows Qt windows180.707s,
Linux offline vendor172.402s/venv system-site-packages139.847s.22 módulos
Historial/PDF/READ/volumen/retención/temas/presentación/Home/cierre/control/avisos.
Fuente8 archivos producto/tests/workflow congelada antes de matrices y verificada
contra overlay al terminar. Compile/pip check/diff/staging PASS. No suite Core
repetida por cambios solo Qt/tests/CI: models/repos/services/SQL/renderer PDF
intactos. CI añade módulo a ambos comandos/triggers y conserva guard de cobertura.
QA ignorado history-cooperative, archive7387481 +overlay explícito sin red/.env.

Sonda Windows sintética perf_counter, única pasada con carga concurrente Linux:
retorno apertura264.746/162.851/301.693ms baseline →1.629/1.016/1.513ms nuevos
(Todo/mes/año); cuatro pasos con eventos Qt intermedios. Finalización observada
nueva332.179/205.036/271.024ms NO mejora uniforme; preparación inicial159.181ms
todavía Qt. Primera sonda monotonic/resolución15.625ms dio0ms al retorno: no
costo cero; logs preservados y harness corregido, sin cambiar producción.
No SLA, Jetson, benchmark estadístico/RSS ni cancelación de draw iniciado.
DESKTOP_HISTORY_GRAPH_COOPERATIVE.md. Propio push/CI de70ab7c3 y checkpoint
requieren autorización NUEVA; después diseñar guardado final PDF fuera de Qt,
admisión/cancelación/sesión/destino/overwrite, con gate si cambia política.
Rename final Qt, volumen completo/paging y fases32–34 siguen abiertos. #27/Fase31
OPEN; no otra issue, DB persistente, hardware, transporte o cambios Web/Mobile.

### Corte de auditoría anterior (histórico, publicado con7387481)

2026-10-18: push autorizado e22e0f9/77e785b cumplido. Propia
CI39144022656 SUCCESS, SHA77e785b1650446740cf5eacb5598bd923669ee93,
amd64/ARM64 intento1 sin rerun:1161/1116 UI/API (1 skip OpenAPI por job).
Logs confirman27 alert_review/20 application_alerts/24 tick controller/8 runtime/
27 application_control/9 UserRead ambas arquitecturas y cobertura previa.
15 scripts, ambos27 media, runtime/renders/lifecycle y tres artifacts PASS.
Warning Node20 upload-artifact sigue separado en CI-01; no upgrade incidental.
La integración ACK ya está publicada/verificada: no repetir ese push ni owner.

Auditoría posterior SIN cambio de runtime:
DESKTOP_HISTORY_RESIDUAL_AUDIT.md. Contrasta defer_load Home vs standalone:
READ/JSON/staging/PDF aislado ya migrados, no rehacerlos. Tabla15 filas retiene
periodo completo (80 000 en sonda); gráfica usa1/4/12 agregados, no todas las
mediciones. Captura referencias compartidas, PDF bytes liberados antes de ACK
del temporal, rename final real sigue Qt. Probe sintético Windows/no DB:
tracemalloc vivos1 653 306/13 200 488 bytes para10k/80k filas, no RSS/driver/hijo;
draw directo235/140/234ms en única pasada, no SLA. Delay INYECTADO200ms en
os.replace activo impide callbacks Qt durante syscall; no latencia real medida
ni causa externa atribuida. Hide descarta filas pero buffers RGBA conservados
328 008 bytes en geometría de esa sonda; referencias retenidas explícitamente,
no fuga/crecimiento demostrado.117/117 regresiones existentes Historial/PDF
PASS43.581s Windows Qt windows, sin skips/DB. QA ignorado history-residual,
fuente77e785b sin cambios de producto/tests/workflow. No repetir suite Core o
matrices locales por este cambio solo documental; CI propia del producto arriba.
Prioridad siguiente: draws cooperativos en Qt con un solo trabajo/contexto
vigente y contención de errores; todavía NO implementado. Guardado final exige
diseño/gate si cambia cancelación/destino/overwrite; SQL paging/volumen total
y fases32–34 siguen pendientes. No otra issue, DB persistente, hardware,
transporte, dependencias ni cambios Web/Mobile. Checkpoint documental local
requiere autorización de push aparte; no atribuirle una mejora de rendimiento.

### Corte local del ACK anterior (histórico, ya publicado/verificado arriba)

2026-10-18: push autorizado9a23814/efe8bfa cumplido. CI39112802554 SUCCESS
amd64/ARM64 intento1 sobre efe8bfa3ee97122f4d62136cc09fa283a596e38e.
1134/1089 UI/API (1 skip OpenAPI por job),20 application_alerts/24 tick owner/
8 runtime/9 UserRead/27 application_control y cobertura previa ambas;
15 scripts/ambos27 media/runtime/renders/tres artifacts finalizados PASS.
Sin rerun. CI-01 separado. No atribuir esa CI al nuevo ACK worker.

HEAD de producto local e22e0f9; checkpoint documental sucesor identificado en Git.
Implementación LOCAL posterior: AlertReviewJob/Request/Result frozen, recursos
frescos worker, lease de proceso retenida hasta hilo terminado/join/entrega Qt.
Main/Home seleccionan ACK asíncrono con actor/token exacto/generación/página y
WRITE/no cola/retry; standalone conserva sync. Cierre compuesto existente espera
ACK incluso sin vista. READ anterior no libera pending; relectura confirma estado
sin replay/rollback fingido. Avisos post-WRITE llevan generación para no adoptar
fallo antiguo tras hide/show. Boundary Qt contiene error de presentación/cleanup.
27 nuevas sin DB (26 en suite Core anterior a última guarda UI) +un Core ACK
real/actor/evento/notificación/conexiones afines. Oficial1312/1312 PASS399.924s,
Windows Qt windows/fresh Corev7/MariaDB10.6.23 temporal, sin skips/fallos;
contenedor hydrobox-automation-repository-test-20261018030107-878495 eliminado/
ausencia confirmada. Fuente8 archivos congelada/verificada durante/después de
esa suite.175 focales Linux por perfil PASS50.645s/47.409s en ese corte.
Última guarda UI POSTERIOR a oficial: combina contexto obsoleto y error de
redibujado. Negativo reproduce actor/reapertura; primer fix aún adopta aviso al
reabrir porque +1 generación también representa hide/show durante WRITE.
76 focales y matrices176 Windows65.924s/Linux vendor58.209s FALLAN esa variante,
no se reinterpretan como verdes. Fix conserva elegibilidad ANTES de presentar
y revalida después, sin SQL/WRITE/owner nuevos.76 focales corregidas PASS9.716s;
176 focales FINALES por perfil PASS: Windows Qt windows57.522s, Linux offline
vendor42.302s/venv53.232s. SHA256 final de8 archivos coincide con overlay y no
cambió durante/después de esas matrices. Solo views/alert_view.py y su nuevo
test cambian respecto al corte1312; servicio/owner/Core/workflow intactos.
Compile/pip check/diff/staging PASS. No atribuir1312 oficiales a esta
última guarda UI ni repetir Core por un cambio solo de presentación; validación
final focal en Windows/Linux. DESKTOP_ALERT_REVIEW_RESPONSIVENESS.md.
Fallos locales preservados:76/43 matrices por fixture combinado sin repository;
corregido fixture,93 siguientes PASS. Un negativo reproduce aviso antiguo en
hide/show durante READ; fix generación. No declarar esos cortes verdes ni
atribuirlos a SQL/Qt/CI. Fuente8 archivos producto/tests/workflow congelada y
comparada con overlay Linux para cada corte. Sin hardware/SQL/transporte/DB persistente ni
cambios Web/Mobile. Nuevo push/CI requieren autorización separada. Los tres
repos sin cambios no incluidos al finalizar checkpoint.

### Corte del wiring periódico anterior (histórico, ya publicado)

2026-10-18: push autorizado f8aa729/20dd1b3/dd926e4 cumplido. Propia
CI39109315217 SUCCESS amd64/ARM64 intento1, SHA exacto
dd926e4e01804289e57c43c668c336b99f7bd282.1114/1069 UI/API (1 skip OpenAPI
por job),24 alert_tick_controller/8 runtime/9 UserRead (incluido100ms)/27
application_control y cobertura previa ambas;15 scripts/ambos27 media/runtime,
renders y tres artifacts finalizados PASS. Sin rerun. CI-01 separado.
No atribuir esa CI a los cambios locales posteriores.

HEAD de producto local9a23814; el checkpoint documental sucesor se identifica
en Git, no se introduce una referencia circular a su propio hash.
El usuario autorizó conectar conjuntamente tick, admisión ACK y cierre tras
explicación de alcance. Wiring LOCAL: Main retira servicio/timer Qt anteriores,
crea AlertTickController con factory fresca de worker. Lease de proceso excluye
tick/revisión, revalida actor/token exacto/generación/página/cierre tras señales;
no replay ni WRITE de tarjeta antigua. ACK sigue síncrono Qt, sin resolución
ficticia. ApplicationControlRuntime espera control/READ/telemetría Y avisos/join
antes de quit; fallback/finally conserva Qt y bloqueo de instancia. Contadores
acumulados de incertidumbre y notificaciones fallidas sobreviven recuperación.
20 nuevas sintéticas +segundo caso Core activo. Oficial final1285/1285 PASS
401.175s, Windows Qt windows/fresh Corev7/MariaDB10.6.23 temporal, sin skips/
fallos. Contenedor hydrobox-automation-repository-test-20261018020437-a44691
eliminado/ausencia confirmada. Linux offline149 focales por perfil PASS:
vendor48.255s/venv48.525s. Windows148 focales61.020s antes del último caso runner;
20 activas finales3.105s, incluido runner/finally, y todas dentro de la oficial.
No sumar cortes previos ni afirmar149 focales Windows separados. SHA256 de13
archivos producto/tests/workflow coincide con overlay y permanece intacto
durante/después de oficial. Compile/pip check/diff/staging PASS. Sin rerun ni
fallo nuevo en este corte. QA ignorado alert-wiring. Ver
DESKTOP_ALERT_RUNTIME_WIRING.md. No DB persistente, SQL nuevo, transporte,
hardware ni cambios Web/Mobile. Propio push/CI del wiring requieren nueva
autorización; los tres repos sin cambios no incluidos al finalizar checkpoint.

### Corte preparatorio anterior (histórico, ya publicado)

2026-10-18: push autorizado e9f344a +a38b2ab cumplido a origin/feature/db-v2.
Propia CI39107628390 SUCCESS ambos jobs intento1 sobre SHA exacto
a38b2ab528cfea6b0895757bf12ba91762893136.1089/1044 UI/API (1 skip OpenAPI
por job),8 alert_runtime confirmados ambas y cobertura anterior conservada;
15 scripts, ambos27 media/runtime, renders y tres artifacts finalizados PASS.
Sin rerun ni fallo nuevo; CI-01 sigue separado. QA alert-tick/ci.*.

Preparación posterior AISLADA: AlertTickController y AlertTickJob/evaluator,
factory fresca crea AlertService/repositorio en worker, sin conexiones/servicio
Qt compartidos. Counts frozen/copias/diagnósticos sin mensaje ni traceback.
Timers hijos1s/30s, un job no daemon, sin cola ni retry automático, busy durante
entrega y cierre tras hilo terminado/join. Core/SQL/dominio y retry notifier
intactos. Todavía NO seleccionado por Main; tick/ACK activos siguen Qt.
24 nuevas sin DB (21 iniciales PASS antes de tres guardas posteriores) y un
Core con snapshot/reloj aislados, transacciones/notificación reales, conexiones
afines/cerradas.106 focales iniciales por perfil PASS: Windows10.341s, Linux
vendor5.237s/venv5.189s offline. Código final f8aa729.
Primera oficial1199/306.673s falla en test previo UserRead:2 pulsos/mínimo3
en80ms;24 nuevas y Core pasan. Baseline byte-idéntico y sonda100ms reproducen
Windows/archive limpio Linux. Fix separado CI-07 test-only: wait acotado mientras
READ sigue retenida, mínimo3/thread/busy/delivery/filas preservados y caso100ms.
115 focales finales por perfil PASS (Windows9.802s/vendor6.043s/venv5.801s).
Primera DB temporal eliminada/ausencia confirmada. Fix CI-07 20dd1b3 separado.
Segunda oficial final1264/1264 PASS,363.965s, fresh Corev7/MariaDB10.6.23 temporal,
sin skips/fallos. Cleanup/ausencia de
hydrobox-automation-repository-test-20261018014054-8ab036 confirmados. SHA256 de
siete archivos fuente/tests/workflow coincide con overlay Linux; no ediciones
producto/tests durante ni después de la suite final. Compile/pip check/diff/
revisión staging PASS. Primera ejecución1199 fallida y sondas se conservan,
sin rerun remoto. DESKTOP_QT_PROGRESS_PROBE.md. Propio push/CI pendientes.
DESKTOP_ALERT_TICK_PREPARATION.md. No usar CI39107628390 como evidencia del nuevo
owner. Próximo wiring debe incluir admisión común con ACK y espera de control/
READ Y avisos en cierre normal/fallback/finally, sin solapamiento nuevo.
No hardware, SQL nuevo, transporte, DB persistente ni cambios Web/Mobile.

### Baselines del corte anterior

2026-10-17: push autorizado4ed09a8 +28b56be cumplido a origin/feature/db-v2.
Propia CI39089540692 SUCCESS amd64/ARM64 intento1 sobre SHA exacto
28b56be521d2dd44fbfd6a016fbe6d27b97f1237.1081/1036 UI/API (1 skip OpenAPI
por job),27 application_control/29 controller/6 READ/25 telemetry_bridge/25
inbox/25 bridge/30 owner/15 preparación/14 Summary confirmadas ambas;
15 scripts y ambos27 media, runtime, renders y tres artifacts finalizados PASS.
Sin rerun ni fallo nuevo. CI-01 conserva aviso upload-artifact Node20; no se
actualiza incidentalmente. Core DB sigue siendo evidencia local del baseline,
no pruebas ejecutadas por esa CI sin DB. Logs/metadata: QA perf-audit/ci.*.

Auditoría residual contrastada con código y Git: RELEASE_DEBT_INVENTORY decía
erróneamente «factory no activa/control Qt» y pedía un push PDF ya cumplido.
Discrepancia identificada antes de editar; inventario reconciliado, no se rehace
el control/PDF/CRUD publicado. Main._run_alert_tick todavía consulta schema y
ejecuta AlertService.tick en Qt; AlertView._acknowledge sigue WRITE Qt. Tick
abre/repite/resuelve e intenta notificaciones con política propia: no tratarlo
como READ cancelable ni como telemetría del owner DEC-083.

Unidad segura local e9f344a: catch periódico ya no renderiza/retiene str(error),
deduplica por tipo y emite alerts.runtime.suspended con campos acotados.
Tres controles negativos fallaron antes (retención privada, dedupe por texto,
__str__ que falla), pasan después. Seis regresiones nuevas +dos existentes;
71 focales finales por perfil: Windows Qt windows12.069s, Linux vendor10.834s
y venv9.655s offline PASS. Primeras ejecuciones Windows/Linux detectaron una
aserción propia exc_info=None frente al False del logger: corregida test-only,
sin cambio de producto; logs preservados. Otras6 de política/AlertService sin DB
PASS (Windows,0.001s), separadas de las71 por perfil. Compile/pip check/diff PASS, SHA256
de cuatro archivos producto/tests/workflow coincide con overlay probado.
Verificación proporcional sin DB: no se repitieron ni se atribuyen1232 oficiales
del baseline a este nuevo corte. Workflow paths/comandos/guard incorpora los
ocho casos de test_alert_runtime en ambos jobs (antes no estaban en CI).
No cambio AlertService/SQL/retry/cierre ni nuevo trabajo en segundo plano aún.
DESKTOP_ALERT_RUNTIME_AUDIT.md. Propio push/CI de e9f344a +checkpoint pendientes.
Web/Mobile limpios/sin cambios; ninguna acción en Jetson, servidor o DB persistente.

### Baselines anteriores (no instrucciones vigentes de publicación)

2026-10-17: push autorizado fbbacce + bdde06a cumplido a origin/feature/db-v2.
Propia CI39086084333 SUCCESS ambos jobs intento1, SHA exacto
bdde06ae4f84dd8b969477a292b2aa1d164ae731.1019/974 UI/API (1 skip por job),25
telemetry_bridge/25 inbox/25 bridge/30 owner/15 preparación/14 Summary confirmadas
ambas;15 scripts, ambos27 media/runtime y renders/artefactos PASS, sin rerun.
No acredita controller/READ posteriores. QA control-controller/ci.json y ci.log.

Corte anterior63188e8 (publicado con2e37b4d): ControlController Qt de proceso inerte hasta start explícito,
UN owner/bridge/timer y UN slot READ independiente. Tokens de sesión frozen por
identidad/epoch/serial, administrador/operador, None solo toggle DEV explícito;
actor/Decimal preservados, no login/API/ACL DB nuevos. Re-login/reentrada/epoch
externo invalidan presentación; encolar no es aceptación Edge/ACK.

Tras cualquier manual terminada, inicia READ aunque se destruya la página.
Repository fresco en worker separado usa dos métodos existentes; devuelve seis
DTO frozen con desired/reported separados, UUID/status conservadores y UTC, sin
fila/error privado. No snapshot transaccional ni ACK físico: otra orden puede
ser ya la última. Busy hasta READ válida + reconcile exacto. Fallo READ retiene
slot y permite retry SOLO READ explícito, nunca replay WRITE/rollback ficticio.
Logout conserva slot de consulta hasta fin, descarta UI vieja; reentrada que
inicie otra operación/retry no recibe el snapshot/aviso anterior. Workers no
capturan widgets/controller. Telemetría conserva baseline/contadores absolutos.

Timer5s sistémico conserva Automation tras logout/barrera. request_exit detiene
timer/cierra admisión, mantiene Qt vivo, y solo anuncia shutdown_ready tras
OFF/drain/unsubscribe/close/join del owner Y terminar READ admitida. No app.quit
ni diálogo nuevo todavía: interceptar quit/espera visible quedan para wiring.
I/O puede demorar sin SLA; no abort/retry/apagado físico garantizados.

35 nuevas sin DB (29 controller +6 READ), una Core real con conexión READ aparte;
189 focales Windows Qt windows explícito/Linux vendor/venv offline PASS.
1204 oficiales fresh Corev7/MariaDB10.6.23 temporal PASS (389.820s), sin skips/
fallos, incluye código final63188e8 y nueva Core. Cleanup/ausencia del contenedor
hydrobox-automation-repository-test-20261017192712-e357ec confirmados. Compilación/
pip check/diff/revisión staging PASS. Sin fallos nuevos ni rerun remoto. QA ignorado
.hydrobox-review-20261017/control-controller. No cambios producto/tests durante
suite. Paths/comandos/guard de ambos jobs incluyen módulos nuevos; Core solo
local. No Main/Views/gateway/SQL/transporte/hardware/Web/Mobile nuevos.
DESKTOP_CONTROL_CONTROLLER.md. Su push ya se cumplió y su CI39087140651 pasó
ambos jobs intento1,1054/1009 UI/API (1 skip OpenAPI por job);29 controller/6 READ/
25 telemetry_bridge/25 inbox/25 bridge/30 owner ambas,15 scripts/ambos27 media/
runtime/renders/tres artifacts finalizados PASS, sin rerun. SHA exacto
2e37b4dfaaff8fe20378cfa593e604fa26fac20b. Logs/metadata en control-wiring/ci.*.
Esa CI NO acredita el wiring activo posterior.

Integración posterior4ed09a8, ahora publicada/verificada: ApplicationControlRuntime retiene un único owner/
controller/bridge de proceso. Main retira juntos gateway/ingest/subscribe/engine/
timer de Automation Qt. Factory Core fresca afín, producción Disabled/DEV
Simulated, recovery único antes de tick, seis OFF sistémicos y close/drenaje.
ActuatorView activa usa catálogo/estado READ worker y envía toggle con token;
dosis usa el mismo controller con Decimal/actor. READ global sobrevive a páginas/
modales; busy hasta reconciliar, retry SOLO READ desde panel global de Home.
Lecturas periódicas obsoletas se descartan; guardas de sesión/rol/DEV/reentrada.
Close login/Home/señales muestran espera con el tema actual antes de quit,
sin abort/SLA. Qt sigue vivo hasta owner join/READ; fallos OFF/tracking/READ/
telemetría permanecen visibles y se registran incluso sin usuario. Helpers
standalone síncronos quedan explícitos, no una rama activa híbrida.
Código4ed09a8:27 nuevas sin DB y una Core real activa adicional.1232 oficiales
fresh Corev7/MariaDB10.6.23 temporal PASS (359.502s), sin skips/fallos; incluye
versión final completa. Cleanup/ausencia de
hydrobox-automation-repository-test-20261017195929-430737 confirmados. La suite
1227/429.610s anterior precede las cinco regresiones de revisión, no sumarlas.
301 focales finales por perfil PASS: Qt Windows50.811s, Linux vendor43.712s y
Linux venv47.802s offline. SHA-256 de17 archivos producto/tests/workflow coincide
con overlay verificado; sin edición producto/tests durante suites finales ni
después. Compilación/pip check/diff/revisión staging PASS; avisos de reconciliación
y cierre renderizados/inspeccionados con Grafito. No hardware ni latencia HIL.
Primeras pruebas capturaron evento Qt5 inexistente y campos logger inválidos:
corregidos antes de suites finales, logs preservados. No fallos de hardware ni
rerun de CI para ocultarlos. DESKTOP_CONTROL_RUNTIME.md, QA control-wiring.
Fase31/#27 OPEN, fases32–34 pendientes; no otra issue ni acción Jetson.

Historial del bridge extendido anterior (ya publicado/verificado arriba):

2026-10-17: push autorizado c61c982 + b5a282b cumplido a origin/feature/db-v2.
CI39084202831 propia SUCCESS ambos jobs intento1, SHA exacto
b5a282bacaf140de9d20afaba60282acb7c8b5ef.994/949 UI/API (1 skip por job),25
inbox/8 contrato/15 preparación/14 Summary/25 bridge/30 owner confirmadas ambas;
15 scripts, ambos27 media/runtime y renders/artefactos PASS, sin rerun. Aviso
Node20 uploader histórico no bloqueante. Dos Core del inbox solo locales.

Nuevo código localfbbacce: TelemetryDelivery frozen y telemetry_changed queued
en ControlBridge, una sola presentación reemplazable y wake compartido acotado.
Coalescing solo POST ingestión, no altera cola/admisión/persistencia. Contadores
absolutos preservan errores/rechazos aunque el último resultado ya sea éxito;
duplicado no cambia identidad de latest_inserted ni crea una inserción nueva.
Baseline de request_id oculta resultados/snapshots históricos al invalidar sesión,
sin descartar mediciones. Ingestión completada después del baseline se presenta
en nueva generación; requiere READ autorizada futura, no es ACL.

Guardas epoch/generación después de reentrada y sip.isdeleted tras emisiones;
el consumidor también valida contexto dentro de una misma emisión Qt. Cache final
se toma DESPUÉS de receipt+join(0) y se entrega antes de shutdown_ready; después
no se notifica ni se reinicia timer. Callbacks tardíos solo rechazan en inbox
cerrado, sin promesa de notificación GUI tras shutdown. No SQL/puertos en Qt,
fila privada/excepción/widget en DTO ni retención de bridge en owner.

25 pruebas nuevas;154 focales por perfil Windows Qt windows explícito y Linux
vendor/venv offline PASS. Compilación/pip check/diff/revisión staging PASS.
1168 oficiales fresh Corev7/MariaDB10.6.23 temporal PASS (426.395s), sin skips/
fallos; incluye25 nuevas y código final fbbacce. Cleanup/ausencia confirmados de
hydrobox-automation-repository-test-20261017185533-ad9939. Sin cambios de producto/
tests durante la suite; después solo documentación. No nuevos fallos ni rerun CI.
QA ignorado .hydrobox-review-20261017/telemetry-bridge (logs Windows/Linux/CI).
Paths/comandos/guard de ambos jobs incluyen módulo nuevo; CI del inbox NO lo
incluye. No Main/Views/SQL/gateway/transporte/hardware/Web/Mobile nuevos.
DESKTOP_CONTROL_QT_BRIDGE.md. Push propio fbbacce + checkpoint pendiente:
verificar SU CI y después controller global/reconciliación READ aunque se
destruya página, cierre antes de quit, wiring conjunto sin gateway híbrido ni
doble engine. #27 Fase31 OPEN; fases32–34 pendientes, no otra issue ni Jetson.

Historial del inbox anterior (ya publicado/verificado arriba):

2026-10-17: usuario aceptó política y autorizó push2c50a7e/11bc3da tras explicación
de cola RAM y límites. DEC-083 Accepted; no repetir ese gate funcional. Push
cumplido, propia CI39011160167 sobre11bc3da60e082d32b3d84f5a8f6fbf7b55e8ec35
SUCCESS ambos intento1,969/924 UI/API (1 skip por job),ocho caracterizaciones/
15 preparatorias/14 Summary confirmadas ambas;15 scripts y ambos27 media/
runtime/renders/artifacts PASS, sin rerun. No acredita el inbox posterior local.

Implementación localc61c982: TelemetryInbox, integración aislada en ControlExecutor
y factory Core con MeasurementRepository/ingestión frescos. Capacidad32 queued+
active externa y UN slot inline owner reservado para evitar auto-deadlock;
productor no Qt espera, corte atómico rechaza no admitidos explícitamente.
Control ordinario/telemetría alternan, OFF prioritario después de lo iniciado;
logout conserva medidas. Se desuscribe con productores ya despertados, intenta
todos los admitidos, suelta servicio y cierra/join. Sin abort/retry/ACK ni éxito
DB/recuperación durable prometidos. Cache/receipts frozen, último resultado/
última inserción y contadores, sin fila/excepción/widget. Capturado tardío no
retiene servicio ni toca DB cerrada. Bridge de control existente espera join
real incluso durante ingestión; NO transporta todavía las nuevas notificaciones.

25 nuevas sin DB y dos Core temporales:129 focales finales por perfil Windows
Qt windows explícito/Linux vendor/venv offline PASS.1143 oficiales fresh Corev7/
MariaDB10.6 temporal PASS sin skips/fallos; cleanup/ausencia de
hydrobox-automation-repository-test-20261017005245-0e5a9b confirmados. Después
solo se precisó nombre del caso de arranque sin tocar cuerpo;129 finales lo
cubren de nuevo. Compilación/pip check/diff/staging PASS. QA ignorado
.hydrobox-review-20261017/control-inbox. No fallos nuevos ni rerun remoto.
Paths/comandos/guard de ambos jobs incluyen25 casos nuevos; dos Core nuevos
solo locales, no atribuirlos a CI Linux sin DB ni sumar conteos solapados.
No Main/Views/SQL/gateway/transporte/hardware/DB persistente/Web/Mobile nuevos.
DESKTOP_CONTROL_TELEMETRY_POLICY.md. Pedir push propio inbox/checkpoint y verificar
SU CI antes de extender bridge queued y controller/reconciliación/wiring conjunto.

Historial del gate de telemetría (ya aceptado arriba):

Push autorizado c18e01e/e088c52/c5edb3d cumplido: origin en c5edb3d,
SHA c5edb3d486c98917b219ba04cf8def1a56fa0dcb. Propia CI39006924900 SUCCESS ambos
jobs intento1 sin rerun:961/916 UI/API (1 skip cada uno),15 preparatorias,
14 Summary,25 bridge y30 owner presentes en ambos;15 scripts y ambos27 media,
runtime/renders/artifacts PASS. Logs/metadata en QA control-telemetry/. Esa CI
NO incluye los ocho tests posteriores; cinco Core DB siguen con evidencia local.

Local2c50a7e, TEST-ONLY: ocho caracterizaciones del gateway/ingestión existentes,
sin implementar ni conectar inbox nuevo. Callback/READ/WRITE en hilo productor,
concurrencia/reentrada, bloqueo secuencial, unsubscribe capturado, close sin
drenaje, excepción/fanout parcial y False ignorado.104 focales por perfil Windows
Qt windows explícito/Linux vendor/venv offline PASS; compile/pip check/diff y
revisión de staging PASS. Paths/comandos/guard de ambos jobs conservan módulo.
No cambio de producto/SQL: no repetir ni atribuir al corte los1108 oficiales
del padre. QA ignorado control-telemetry/; contenedor Linux --rm/sin red.

HARD GATE I encontrado ANTES de implementar recepción: inbox acotado no puede
conservar flujo ilimitado sin frenar productor, descartar o añadir persistencia.
DESKTOP_CONTROL_TELEMETRY_POLICY.md PROPONE frenar productor no Qt al llenarse;
salida corta admisión con rechazo explícito para no admitidos, termina iniciado,
prioriza seis OFF y luego intenta todos los snapshots admitidos antes de close/
join. Puede demorar publicación/salida; fallo DB/proceso no promete conservación
durable ni ACK. Sin retry/rollback ficticio. Logout no descarta mediciones.
En ese corte la política NO estaba aceptada; posteriormente el usuario aceptó
explícitamente DEC-083 y se cumplió el push propio, como figura arriba. No
otro issue ni hardware. Controller/reconciliación/salida/wiring siguen después.

Historial de preparación (evidencia local previa al push):

Push autorizado94e299e/8749972 cumplido: CI39004595764, SHA exacto
87499729c215c9ac88ba1e8997df313ea6130f3b, ambos jobs SUCCESS intento1, sin rerun.
945/900 UI/API (1 skip por job),25 ControlBridgeTests confirmadas en ambos,
15 scripts y ambos27 media/runtime/renders/artifacts PASS. No acredita la
preparación posterior local.

c18e01e: CoreControlPortsFactory inerte con bool development
explícito; crea recursos nuevos dentro del owner y comparte los mismos servicios
commands/dosing con Automation, no conexiones SQL. Cleanup parcial acotado.
Allowlist única de seis validaciones de dosis → códigos locales → mensajes fijos
en Qt, sin excepción/fila/frames/secretos ni accepted=False inventado. No cambia
normalización/calibración/SQL/gateway/engine ni activa factory desde Main.
20 pruebas nuevas (15 sin DB +5 Core temporal) y test-only e088c52 con variante
de heartbeat real de Inicio.173 finales por perfil Windows Qt windows explícito/
Linux vendor/venv offline PASS.1108 oficiales sobre fresh Corev7/MariaDB10.6
temporal PASS; cleanup/ausencia exacta de
hydrobox-automation-repository-test-20261016231827-1d09ee confirmados.
Compilación/pip check/diff/revisión de staging PASS. Módulo preparatorio en
triggers/comandos/guard de ambos jobs; cinco DB solo en verificador local.
QA ignorado control-preparation/. No cambios previos del usuario.

Conservar fallos: fixture de nutriente incompleto; primera suite1107 con cinco
errores por role_key=worker (canónico operator) y un heartbeat de Inicio;20
focales Core/preparación PASS tras corregir fixture. Sonda timer160ms reproduce
la limitación de ventana fija80ms, no la causa específica del retraso original.
e088c52 espera evento real reteniendo READ, conserva guardas y añade variante.
Segunda suite1108 falló solo en nuestro test Qt, al confundir startup queued
con dosis tras cache ready; sonda reproduce startup+dose. Test corregido por
request_id y retención explícita de arranque, sin cambiar bridge/producto.
Última suite1108 PASS (runner completo fail-fast, sin skips/fallos). No rerun
remoto ni atribuir estos fallos a CI/hardware/SQL sin prueba.
DESKTOP_CONTROL_INTEGRATION_PREPARATION.md. Preparación/test/checkpoint ya
publicados; CI propia y gate de telemetría figuran arriba. Después entrada afín
con política aceptada y controller/reconciliación/salida antes del wiring conjunto,
no gateway híbrido. Sin cambio SQL/calibración/contratos/roles, .env, DB persistente,
hardware, Jetson, servidor, deployment ni Web/Mobile/Firmware/Legacy; #27 OPEN.

Historial del bridge anterior (publicado/verificado arriba):

Usuario autorizó push6b397f6/b887f88: cumplido, origin en b887f88. Propia
CI39002637323 sobre SHA b887f88e2d8005c0dbd486f7075a40199d33fa8b SUCCESS ambos
jobs intento1, sin rerun:920/875 UI/API (1 skip por job),30 ControlExecutorTests
confirmadas en ambos,15 scripts y ambos27 media/runtime/renders/artifacts PASS.
Esa evidencia acredita el owner, no el bridge nuevo.

Local94e299e añade ControlBridge AISLADO: QTimer consulta receipts/snapshot sin
puertos ni esperas, una wake queued y registro acotado entregan DTO frozen en
Qt. Epoch/generación se revisan antes de emitir, incluidas reentrada, logout y
destrucción de Qt. Manual mantiene busy hasta reconcile de request_id/epoch
exactos; el controller futuro debe poseer la relectura aunque navegue la página.
Salida entrega shutdown_ready solo después de OFF/close y join(0) verdadero;
sin abort/retry ni parada física afirmada. Destruir bridge/consumidor no mata al
owner; este no retiene callbacks/QObject. API solo en hilo Qt; no es ACL.
No eventos crudos/ingestión de telemetría nuevos, factory productiva ni wiring
Main/Views existentes. DESKTOP_CONTROL_QT_BRIDGE.md registra esos límites.

25 pruebas nuevas,142 focales por perfil Windows Qt windows explícito/Linux
vendor/venv offline PASS.1087 oficiales sobre fresh Corev7/MariaDB10.6 temporal
PASS; cleanup/ausencia exacta de
hydrobox-automation-repository-test-20261016223229-8c2e34 confirmados. Compilación,
pip check/diff/staging PASS. Módulo en triggers/comandos/guard de ambos jobs.
QA ignorado control-bridge/. Sin nuevos fallos/rerun CI en este corte.
Propio push/CI94e299e/checkpoint cumplidos arriba. Después auditar/preparar integración
conjunta: factories nuevas afines + suscripción/ingestión/eventos de medidas,
mapa seguro de errores, controller/reconciliación y cierre antes de quit, todas
las rutas manual/dosis/recovery/tick/OFF/close sin gateway híbrido. No iniciar/
cerrar otra issue; Fase31/PERF-01/#27 OPEN. No SQL/contratos, hardware/.env/DB
persistente/Jetson/servidor/deployment ni Web/Mobile/Firmware/Legacy modificados.

Historial del owner anterior (ya publicado y con CI propia arriba):

Usuario aceptó DEC-082 y autorizó push1520256/e17843a: cumplido, origin en
e17843a. Consulta de runs confirma que test DB/docs no creó CI Linux nueva;
última runtime sigue673dbc0/38979082421 verde ambos, no acredita el owner nuevo.

Local6b397f6 implementa ControlExecutor aislado, Thread dedicado no-daemon y
Condition/cola acotada. Factory solo al start dentro de owner; gateway/services/
recovery/tick/status/OFF/close afines. Intent/result frozen y receipts sin
callbacks; actor original/None DEV set_state/Decimal dosis y epoch, no QWidget
en jobs. Cola local no es accepted Edge ni UUID durable; no idempotencia/retry.
Descarte de pendientes y STARTED comparten lock. Lo iniciado termina antes de
seis OFF, actor sistema/restore=False; logout reabre admisión/Automation tras
barrera, exit coalesce y cierra después. Errores acotados sin filas/frames;
aceptación conocida/tracking/UUID se conserva, resultado ambiguo accepted=None.
Snapshots solo cache, no puertos desde caller. Sin polling autónomo ni telemetría
queued todavía. No Main/Views/SQL/servicios/gateway existentes modificados,
factory productiva o segundo engine. DESKTOP_CONTROL_OWNER.md.

30 nuevas;28 iniciales nativas PASS. Primer run restringido esperó en socketpair
de new_event_loop: sonda independiente faulthandler vs nativa reprodujo causa de
entorno, se terminó solo el proceso de prueba verificado.1060 oficiales PASS
fresh Corev7/MariaDB10.6 temporal; cleanup/ausencia exacta de
hydrobox-automation-repository-test-20261016172104-83da68 confirmados.
Revisión posterior reprodujo fallo OS Thread.start dejando starting/join roto:
corregido antes de commit y añadidas2 regresiones.117 finales por perfil Windows
Qt windows explícito/Linux vendor/venv offline PASS; suite1060 precede ese
ajuste de arranque, NO afirmar suite completa1062. Compile/pip check/diff/
staging PASS; triggers/comandos/guard del módulo en ambos jobs. QA control-owner/.

Publicación/CI propias6b397f6/checkpoint cumplidas en el corte superior. Bridge
Qt local94e299e posterior, todavía sin wiring parcial a Main/gateway actual.
Un puerto bloqueado aún puede demorar cierre; factory de confianza, no garantía
de ausencia de QWidget por introspección. El bridge posterior mantiene busy
hasta reconcile; slot del owner termina con operación. #27 Fase31 OPEN; no mejora UX/
latencia real, hardware/.env/DB persistente/Jetson/servidor/deployment ni cambios
Web/Mobile/Firmware/Legacy.

Historial de diseño anterior (ya publicado; Proposed fue aceptado después):

Publicados por autorización d242de9/673dbc0. Propia CI38979082421 sobre
SHA673dbc0ea3c0f29f0a4bf5974aeef3a2e352388a SUCCESS ambos intento1:
890 amd64/845 ARM UI/API (1 skip por job),19 toggle manual/17 dosis/1 retenida
catálogo/23 eliminación confirmadas ambas;15 scripts amd64 y ambos27 media/
runtime/renders/artifacts PASS. Sin rerun/SIGSEGV nuevo. Esto valida el runtime
publicado, no el nuevo test-only1520256 ni una implementación asíncrona.

Auditoría de todas las entradas completada: toggle/dosis, recovery/tick,
SAFE_OFF/start/subscribe/status/close. Automation usa lock solo propio y no
se detiene al logout: el timer pertenece a AuthenticationWindow, no a Home.
Gateway no declara thread-safety; InProcessSimulated tiene loop asyncio afín.
No mover gateway iniciado a un pool ni mezclar Qt/owner en un híbrido.
Se corrigió hipótesis previa: mark_failed YA protege restore por estado Y
timestamp. Tres pruebas del repository real caracterizan OFF nuevo de igual
target/timestamp distinto, restauración de intención actual y OFF sin restore,
sin alterar reported. No bug de SQL demostrado ni SQL modificado; no garantía
de reloj único/cross-proceso.

Nuevo test-only local1520256:1032 oficiales fresh Corev7/MariaDB10.6 temporal
PASS; cleanup y ausencia exacta de hydrobox-automation-repository-test-20261016170241-b0d81f
confirmados.76 focales control/Automation/gateway con Qt windows explícito PASS;
compile/pip check/diff/staging PASS. Sonda ignorada secuencial12 PASS es solo
modelo de política, no runtime/hilos/Qt/DB ni parte del conteo oficial.
Este cambio solo tests DB/docs no dispara linux-package.yml; no inventar nueva
CI Linux ni confundir evidencia local con la remota del padre.

DESKTOP_CONTROL_EXECUTION_DESIGN.md inventaría entradas, owner afín/factories,
operación completa, snapshots/cache/eventos queued y plan por etapas. DEC-082
Proposed: descartar manual pendiente antes de STARTED al logout/salida; terminar
lo iniciado, luego batch de seis OFF, sin abort/retry. Logout permite Automation
después de barrera; salida cierra admisión y mantiene Qt/«Cierre en curso» hasta
OFF/close. Una llamada bloqueada puede demorar salida; no SLA ni parada física.
Requiere aceptación funcional explícita antes de wiring; no declarar Accepted
por autorización genérica/push/CI. #27 Fase31 OPEN, sin executor nuevo ni cambios
runtime/SQL/contratos/transportes. Web/Mobile intactos; no .env/DB persistente/
Jetson/servidor/hardware/deployment.

Historial del bloque toggle anterior (ya publicado, no push pendiente):

Publicados por autorización c6b24cb/2474542/1add2a9. Propia CI38976160243,
SHA1add2a909bb59054c72907218d6feb2ccb57391b, SUCCESS ambos jobs intento1:
871 amd64/826 ARM UI/API (1 skip OpenAPI por job),17 dosis,1 retenida catálogos
y23 eliminación confirmadas en cada arquitectura.15 scripts amd64 y ambos
runtime/renders/27 media/artifacts PASS. Sin rerun/SIGSEGV nuevo; conserva rojo
histórico38973294768 y su causa CI-06, no atribuirlo a eliminación/Qt/OS.

Código publicado d242de9: guardas toggle Encender/Apagar. Tres negativos con
puertos falsos reproducen adopción de7→9, reactivación7→9→7 observada y doble
solicitud opuesta por reentrada. Actor original de vista, rol/edge y contexto
revalidados; getter/ID inválido falla cerrado. Conserva None del set_state/DEV
existente, no identidad Core inventada ni compatibilidad anónima nueva para dosis.
Slot local hasta fin de aviso, timer/otros toggles y abrir dosis bloqueados;
tarjetas retiradas/entrega vieja no actúan. Hide invalida entrega, show permite
acciones nuevas de la misma sesión, close expira instancia. Cambio observado
enclavado; sin generación global, no detecta transitorios no observados del
mismo ID. Resultado tardío tras sesión/destrucción/navegación no notifica ni
reconsulta; no cancela/restaura/repite operación aceptada ni afirma ACK.
SAFE_OFF intacto y simulado: seis OFF de sistema/actor None/política sin restore.
No servicio/SQL/gateway/transporte nuevo. Persistencia/submit/tracking/refresco
siguen en Qt: no afirmar rendimiento resuelto ni serialización global.

19 nuevas y58 iniciales PASS;1029 oficiales fresh Corev7/MariaDB10.6 temporal
PASS; cleanup/ausencia exacta de hydrobox-automation-repository-test-20261016163340-a68f49
confirmados.154 por perfil Windows Qt windows explícito/Linux vendor/venv PASS.
Revisión de staging detectó indentación del workflow antes de commit: corregida
y guard en prueba packaging existente;69 finales por los tres perfiles PASS.
La suite1029/matriz154 preceden ese ajuste test/config, no se repitió DB por él.
Compile/pip check/diff/staging PASS; triggers/comandos módulo nuevo ambos jobs.
DESKTOP_ACTUATOR_TOGGLE_LIFECYCLE.md; QA ignorado toggle-lifecycle/.
Siguiente diseño cubre operación completa persistir→submit→tracking/fallo,
no solo lock en gateway. Hipótesis anterior de restore sobre OFF corregida por
la auditoría/SQL/pruebas1520256 descritas arriba. DEC-082 Proposed. #27 sigue Fase31
OPEN; control async, volumen/paging/disco y fases32–34 pendientes. Web/Mobile
sin cambios; no Jetson/servidor/.env/DB persistente/hardware/deployment.

Historial inmediato anterior (publicado, no solicitud de push vigente):

Código c6b24cb: guardas del modal de dosis tras auditoría control.
Tres negativos con puertos falsos reproducen usuario7→9 adoptado, hide/show
reutilizable y reentrada duplicada. Captura ID válido original; guardas antes
de WRITE/READ delivery, cambio observado latched, hide/close/done invalidan
modal one-shot y READ delivery sin liberar slot temprano. Busy hasta terminar
notificación, no reentrada ni re-enable por timer; actor original, rol/gateway
conservados. Ocultar ActuatorView rechaza única raíz; no sobrescribir root activa.
No cancela una solicitud aceptada ni confirma aplicación; resultado tardío tras
sesión/destrucción se descarta. Sin nueva generación global: cambio transitorio
del mismo ID no observado no se detecta. Servicios/SQL/calibración/gateway y
envío Qt síncrono intactos.17 nuevas;60 iniciales y1009 oficiales fresh Corev7/
MariaDB10.6 temporal/cleanup/ausencia del contenedor20261016160806-ea39fb y135
finales por perfil Windows Qt windows explícito/Linux vendor/venv PASS.
DESKTOP_DOSING_MODAL_LIFECYCLE.md. No worker físico/transporte nuevo: gateway
se comparte con ticks y SAFE_OFF y su contrato no declara afinidad/concurrencia.
Auditar toggle/aceptación antes de mover esos WRITE, sin hardware.

CI-06: run38973294768 amd64 falla en fixture catálogos, call_count0 antes de
ejecutar edición async; GeneratorExit secundario. Misma reproducción retenida
en archive limpiofd07e8a anterior a eliminación. Fix test-only local2474542
espera writer/pending/READ en crear/editar y writer en teardown, conserva todas
las aserciones de payload/una llamada. Una nueva regresión retiene cuatro rutas
y comprueba Qt activo; sonda positiva PASS,97 focales iniciales y153 finales por
perfil Windows/Linux PASS. No rerun remoto/causa Qt/OS atribuida. Suite1009
precede nueva prueba test-only; no afirmar oficial1010. Guía
DESKTOP_RULE_CATALOG_TEST_SYNC.md. Compile/pip check/diff/staging PASS.
Push c6b24cb/2474542/1add2a9 cumplido; CI38976160243 verde como consta arriba.

Historial inmediato publicado (no rehacer):

Código17a1578 publicado con11166b2: eliminación de ambas familias(defer_load=True)
en worker tras confirmación Qt con No predeterminado y contexto actual. Tarjeta
copiada y snapshot frozen UUID/versión solo Smart antes del modal/pool; no cambia
el objetivo por mutación del dict durante confirmación. Standalone sync también
copia target antes del modal. Auto conserva borrado lógico, limpiar next_run y
versión positiva sin expected_version. Smart conserva conflicto/not-found y
versión+1. Ambos conservan historial, hora del repository, servicios/SQL/lock/
transacción; borrado lógico no equivale a parada/cancelación/ACK físico.
Writer/pending común hasta READ, usuario/epoch y puerto/snapshot sin QWidget/
getter; delivery bool/mensaje con UUID/deshabilitada/deleted_at UTC naive y
versión/next_run por familia. No retry/rollback fingido post-commit/READ ni
abort de WRITE aceptado al cerrar/sesión/destruir.23 nuevas;75 iniciales y
992/992 oficiales fresh Corev7/MariaDB10.6 temporal/verificador/cleanup y
ausencia del contenedor exacto20261016124523-e8cd4b confirmados.282/282 finales
por perfil Windows Qt windows explícito/Linux vendor/venv, compile/pip check/
diff/staging PASS; sin fallos nuevos. Guía DESKTOP_RULE_DELETE_RESPONSIVENESS.md.
Push autorizado17a1578/11166b2 cumplido: propia CI38973294768 intento1,
SHA11166b224c3f4a7bd48979f3c84ccebc0ae6300c: ARM64 SUCCESS808 UI/API (1 skip),27
media/artifact; amd64 FAILURE853 UI/API (1 fail/1 error secundario/1 skip) por
CI-06.23 eliminación confirmadas ambas;15 scripts amd64 PASS, no acreditar
runtime/renders/media saltados. Sin rerun. Fix local2474542 y evidencia arriba.

Código24e2501 publicado confd07e8a: habilitar/pausar ambas familias(defer_load=True)
en worker. Snapshot frozen de UUID/estado deseado antes de pool y versión solo
Smart. Auto conserva recálculo de next_run con hora de procesamiento, pausa
sin reloj/lectura de calendario y contrato sin expected_version. Smart conserva
conflicto/not-found y no-op con misma versión; no exigir siempre versión+1.
Writer/pending común hasta reconciliación, usuario/epoch, puerto/snapshot sin
QWidget/getter y delivery bool/mensaje acotado. UUID/estado/versión y next_run
según familia; no retry ni rollback fingido post-commit/READ. Cierre/sesión/
destrucción no aborta WRITE aceptado. Confirmar habilitación no confirma equipo.
Servicios/SQL/standalone intactos.22 nuevas;969/969 oficiales fresh Corev7/
MariaDB10.6 temporal/verificador/cleanup y ausencia del contenedor exacto
20261016114141-8f8a2a confirmados.259/259 finales por perfil Windows Qt windows
explícito/Linux vendor/venv, compile/pip check/diff/staging PASS.74 focales tras
adaptar cuatro pruebas READ de supuestos síncronos y corregir nombre del writer
en teardown; sin atribuir esos fallos del fixture a Qt/OS. Guía:
DESKTOP_RULE_TOGGLE_RESPONSIVENESS.md. Push autorizado24e2501/fd07e8a cumplido:
propia CI38949242042 SUCCESS ambos intento1, SHAfd07e8a82608be796b44540e7d42927a2d69ef2b:
830/785 UI/API (1 skip OpenAPI cada uno),22 toggle confirmadas ambas,15 scripts
y ambos27 media/runtime/renders/artifacts; sin rerun. No acredita eliminación
sucesora local. #27 OPEN, Web/Mobile intactos.

Códigob97bb4f publicado con9beb14e: edición AutomationView(defer_load=True) en worker.
Tarjeta copiada antes del editor; snapshot frozen UUID/estado/definición plana/
días/Decimal/fecha/hora/actor, puerto sin QWidget/getter. Conserva activa o
pausada y creador persistido; servicio sigue validando/calculando next_run con
su hora normal. Auto NO recibe expected_version: no se inventa guarda optimista
ni se exige versión observada+1. Resultado bool/mensaje con UUID/estado/versión
positiva y próxima ejecución explícita None o datetime UTC naive según estado.
Writer/pending común con crear/duplicar hasta relectura, usuario/epoch y
READ anterior invalidada. Fallo post-commit/READ no implica rollback/retry;
cierre/sesión/destrucción no abortan WRITE aceptado, incluso en pool.
Servicio/SQL/calendario/actor/transacción/standalone intactos; no toggle/delete
ni control físico.21 nuevas;947/947 oficiales fresh Corev7/MariaDB10.6 temporal/
verificador/cleanup y ausencia del contenedor20261016112459-c705ba confirmados.
237/237 finales por perfil Windows Qt windows explícito/Linux vendor/venv,
165 focales intermedias, compile/pip check/diff/staging PASS; sin fallos nuevos.
DESKTOP_AUTOMATION_EDIT_RESPONSIVENESS.md conserva auditoría y límites.
Push autorizado b97bb4f/9beb14e cumplido: propia CI38940720034 SUCCESS ambos
intento1, SHA9beb14e64f144ce2527f5bbac1f2564b5077da4a:808/763 UI/API (1 skip
OpenAPI cada uno),21 edición Auto confirmadas ambas,15 scripts y ambos27 media/
runtime/renders/artifacts. Sin rerun. No acredita habilitar/pausar sucesor local.

Código1970225 publicado con48aea7a: edición SmartRuleView(defer_load=True) en worker.
Tarjeta copiada antes del editor; snapshot frozen de UUID/expected_version/
estado/definición plana/Decimal/actor, puerto sin QWidget/getter. Conserva
activo o pausado, no aplica snapshot de creación. Writer/pending común con
crear hasta relectura; usuario/epoch y resultado bool/mensaje solo para UUID/
estado/version+1 coincidentes. Conflicto/not-found/validación públicos; fallo
post-commit/READ no implica rollback ni retry. Cerrar/sesión/destruir no aborta
WRITE aceptado, incluso en pool. Servicio/SQL/creador persistido/lock/versión y
standalone sync intactos; no editar Auto/toggle/delete ni control físico.
19 nuevas;926/926 oficiales fresh Corev7/MariaDB10.6 temporal/verificador/
cleanup y ausencia del contenedor20261016110223-27d4f5 confirmados.216/216
finales por perfil Windows Qt windows explícito/Linux vendor/venv,140 focales
intermedias, compile/pip check/diff/staging PASS. No fallo nuevo en estos cortes.
DESKTOP_SMART_RULE_EDIT_RESPONSIVENESS.md conserva auditoría y límites.
Propia CI38938948050 SUCCESS ambos intento1, SHA48aea7a996796e8e31d9f3dbb66ce287e6a05dcc:
787/742 UI/API (1 skip OpenAPI cada uno),19 edición Smart ambas,15 scripts y
ambos27 media/runtime/renders/artifacts; sin rerun. No acredita edición Auto sucesora.
No inicia/cierra issue, #27 OPEN; Web/Mobile sin cambios.

Historial inmediato publicado (no rehacer):

Push autorizado ca8a0e8/8bd1201 cumplido: propia CI38933934180 SUCCESS ambos
jobs intento1, SHA8bd12017b9d62203fa49846b654803aad7d3a6c7:749/704 UI/API
(1 skip OpenAPI cada uno),13 revisión ambas,15 scripts y ambos27 media;
runtime/renders/artifacts verde, sin rerun. Valida las proporciones de acciones
Hortalizas, no la creación Smart sucesora. No rehacer el ajuste visual.

Código5d486d2 publicado con044939d: Home defer_load crea Smart Rules pausadas en worker.
Snapshot frozen plano de definición/Decimal/creador, puerto sin QWidget/getter;
writer/pending compartido hasta relectura y guardas usuario/epoch. Resultado
bool/mensaje con UUID/pausa/versionado comprobados, sin exigir next_run_at de
Automatizaciones. Servicio/SQL/expected_version de otras operaciones intactos;
cierre/sesión/destrucción no abortan WRITE aceptado. Fallo post-commit o READ
posterior no implica rollback ni retry. Standalone sigue sync.
19 nuevas;907/907 oficiales fresh Corev7/MariaDB10.6 temporal/verificador/
cleanup y ausencia del contenedor20261016104744-75db0c confirmados.197/197
finales por perfil Windows Qt windows explícito/Linux vendor/venv, compile/
pip check/diff/staging PASS. Primer pase intermedio58 corrigió índice SQL de
una aserción nueva, sin cambio de producto/SQL;166 focales intermedias PASS.
DESKTOP_SMART_RULE_CREATION_RESPONSIVENESS.md conserva auditoría y límites.
Propia CI38936085755 SUCCESS ambos intento1, SHA044939dd35f8596e77ddb16440d382b689b99a3a:
768/723 UI/API (1 skip OpenAPI cada uno),19 creación Smart ambas,15 scripts y
ambos27 media/runtime/renders/artifacts; sin rerun. No acredita edición sucesora.
#27 sigue OPEN; no acciones Jetson ni Web/Mobile.

Historial inmediato de UI (publicado; no rehacer):

Push autorizado3652ffe/28eccb6 cumplido: propia CI38889298917 SUCCESS ambos
jobs intento1, SHA28eccb65be7f1c5378104f7696e2427270acfafb:748/703 UI/API,
12 revisión por arquitectura,15 scripts y ambos27 media; pipeline runtime/
renders/artifacts verde. Revisión UI, creación/duplicación pausadas y alta
gestionada ya publicadas/verificadas. No rehacerlas ni atribuir esta CI al sucesor.

Seguimiento visual solicitado: centrar Actualizar respecto a Cambiar cultivo
y darle tamaño parecido. Prueba nueva reprodujo6px de desfase; ahora grupo de
acciones arriba en encabezado, ambos centrados entre sí, misma fuente16px y
padding10x20, sin alto fijo ni pérdida de outline/token. Captura nativa Grafito:
Actualizar119x58/Cambiar184x56, ambos centroY60. No cambios de selección,
callbacks, SQL, guardas, identidad o hardware. Código ca8a0e8:13 regresiones en
módulo existente, una nueva de proporciones; contención anterior preservada.
88/88 finales Windows Qt windows explícito, Linux vendor y Linux venv
system-site-packages PASS; compile/pip check/diff/staging completo PASS.
DESKTOP_REVIEW_20261016.md conserva resultados y fallos intermedios anteriores;
este slice visual no repite la suite DB887 del corte previo ni se la atribuye.
Propio push/CI del seguimiento cumplidos con8bd1201/38933934180 arriba;
#27/PERF-01 siguen abiertos. No usar la CI visual como propia de Smart Rules.

Historial del corte de alta (publicado):

2026-10-16: push autorizado b8f78b7/1bf954d/8da5d43 cumplido. Propia
CI38876751940 SUCCESS ambos intento1, SHA8da5d43690af00ec196f68cb793f4b4188d2d860:
681/636 UI/API,18 edición/16 desactivación/13 Cultivos/19 lifecycle confirmadas
por logs en cada arquitectura,15 scripts y ambos27 media/renders/runtime/upgrade/
remove/artifacts. Sin rerun/SIGSEGV nuevo; CI-05 publicado/verificado, no rehacerlo.
Alta gestionada sucesora local99d2baf: snapshot frozen/role capturado, hash/create_user
fuera de Qt, slot/pending común con edición/desactivación hasta relectura,
guardas actor/epoch, bool/mensaje sin fila de cuenta privada en delivery.
create_user hace commit antes de get_by_id: fallo posterior no significa rollback
ni retry. Duplicados se bloquean antes de validar contraseña ya limpiada;
una primera regresión detectó y corrigió ese falso modal. exec_ real/Aceptar y
Cancelar durante alta probados; cerrar no aborta WRITE aceptado ni duplica READ.
Bootstrap/standalone/SQL/rol/estado/permisos intactos. Evidencia en
DESKTOP_USER_REGISTRATION_RESPONSIVENESS.md; su propio push/CI pendientes.
19 nuevas,839/839 oficiales fresh Corev7/MariaDB10.6 temporal, verificador/cleanup
PASS; ausencia del contenedor exacto20261016030043-112ee9 confirmada.
142/142 Windows Qt nativo, Linux vendor y Linux venv system-site-packages;
compile/pip check/diff/staging PASS. No rerun remoto ni cambios Web/Mobile,
hardware, secretos o DB persistente.

Historial del corte anterior (publicado; no usar su CI como la del alta nueva):

Push autorizado16c9fae/4cf69c4 cumplido: propia CI38836808930 SUCCESS ambos
jobs intento1, SHA4cf69c4f30ac6ff60d25c44b400e5550f16ab7c1. 662/617 UI/API,
16 regresiones de desactivación confirmadas en cada arquitectura, 15 scripts y
ambos27 media/renders/runtime/upgrade/remove/artifacts. Sin rerun/SIGSEGV nuevo.
No acredita la nueva edición local. Se generaliza un solo writer/pending por
página para edición y desactivación, snapshot frozen/puertos puros, hash/SQL
fuera de Qt, bool/mensaje público sin fila de cuenta en delivery. El commit
seguido de get_by_id puede ser ambiguo: no retry ni rollback fingido. Contraseña
vacía conserva hash; actor/epoch y compat standalone intactos. Alta sigue sync.
DESKTOP_USER_EDIT_RESPONSIVENESS.md conserva auditoría/evidencia y límites.
Código local1bf954d; test-only CI-05 b8f78b7. Primera suite819: un fallo en
aserción temporal anterior de Cultivos (2 pulsos en60ms, mínimo3), edición18
PASS. Control negativo reproduce la aserción, fix espera acotada/caso lento
conserva progreso/thread/busy/WRITE retenido/relectura; DESKTOP_QT_PROGRESS_PROBE.md.
Resultado final820/820 oficiales fresh Corev7/MariaDB10.6 temporal, verificador/
cleanup PASS y sin contenedor restante;123/123 Windows Qt nativo, Linux vendor
y Linux venv system-site-packages. Compile/pip check/diff/staging PASS. Ningún
rerun remoto. Tres repos sin cambios ajenos; Web/Mobile intactos. Propio push/CI
de los nuevos commits pendientes; no #27 cerrado ni hardware/Jetson.

Historial de bloques anteriores (ya publicados; no rehacer):

Push autorizado de los cinco commits `2e5aab1`/`549caa6`/`c51fc54`/`01b9d5b`/
`4bb4512` cumplido. `38697424027` SUCCESS ambos jobs intento 1, SHA exacto
`4bb451254071d62da314dc0dc06fe6083825446a`: 585/540 UI/API (1 skip cada uno),
15 scripts y ambos 27 media/controller, runtime/renders/upgrade/remove/artifacts.
Logs confirman las cinco regresiones de Mi cuenta y las ocho de temas/clics en
ambas arquitecturas. Sin rerun/SIGSEGV nuevo. No cubre el sucesor `15fd367`.

Se retomó PERF-01: documento PDF/memoryviews seguían vivos tras cerrar el
temporal y durante la espera de confirmación Qt. `15fd367` separa escritura
y entrega, libera buffers antes de ofrecer la ruta y conserva ownership,
guardas, cancelación, cleanup y rename Qt. Seis pruebas nuevas, GC deshabilitado;
730 oficiales/cleanup y 128 focales Windows/Linux por perfil. Una muestra
tracemalloc de 8 MiB al ofrecer el stage pasa de 8 400 486 a 10 297 bytes;
no peak/RSS/SLA/end-to-end. Ver DESKTOP_HISTORY_PDF_STAGE_RETENTION.md.

El usuario priorizó once capturas nuevas y compatibilidad de paletas en selección
de usuario, clave y ambos logins antes de continuar. `c51fc54` adapta
`clicked(bool)` en los dos botones de creación, sin cambiar el decorador ni las
guardas de sesión/WRITE; dos pruebas nuevas pulsan el botón real y recorren el
editor/catálogos/cancelación. `01b9d5b` normaliza acentos legacy, resuelve
variantes explícitas sobre reglas locales, deja Actualizar sin relleno en
Sensores/Historial/Usuarios/Cultivos, compacta el distintivo del cultivo actual
y alinea registro a la derecha. Seis pruebas nuevas de las tres paletas,
roles, persistencia y cambios en vivo; ambos jobs CI/guard incluyen el módulo.
Ver `DESKTOP_THEME_REVIEW_20261015.md`. Este bloque visual ya está publicado
y verificado por su propia CI, no por el run anterior.

Mapa inicial: `DESKTOP_VISUAL_REVIEW_20261010.md`. Segunda revisión (13 imágenes,
ambos roles, cámara fullscreen y optimización): `DESKTOP_VISUAL_FOLLOWUP.md`.
Tercera revisión (nueve imágenes): `DESKTOP_VISUAL_ROUND3.md`, que reemplaza la
distribución de Inicio y ubicación de utilidades de las anteriores.
El ajuste posterior `22bc594` amplía cámara y tarjetas según la última captura;
ver el apartado «Ajuste final de tamaños» de `DESKTOP_VISUAL_ROUND3.md`.

- Inicio: seis tarjetas arriba, dos gráficas apiladas a la izquierda, cámara a
  la derecha y seis gauges en tarjetas individuales debajo. Clic abre fullscreen
  y permite conexión API explícita; Volver/Esc/X conservan preview y un único
  peer. Salir de Inicio/logout/expiración/fallo detiene sesión. Sin captura Desktop
  ni streaming físico probado: vídeo solo sintético en tests.
  Cámara sin límite cuadrado fijo: ocupa todo el ancho de la columna derecha;
  columnas 1:1, gauges con altura mínima 132 px y sensores 160 px lógicos.
- Cada vista posee su scroll; Automation ya no tiene wrapper exterior/doble
  scroll. Sidebar compacto, con ancho según fuente y texto.
- Avisos abre panel de notificaciones con tarjetas, instrucciones claras,
  filtros y una acción «Ya la revisé». ACK humano sigue distinto de resolución.
- Preferencias ofrece paletas HydroBox/Océano/Grafito y tamaño/contraste locales
  QSettings. Mi cuenta edita nombre/correo/teléfono de la sesión Core, conserva
  apellidos/rol/estado/contraseña, valida datos y guarda fuera del hilo Qt con
  rollback por duplicado. El usuario actual queda fuera de Gestión. No hay
  editor de credenciales, identidad API ni paletas arbitrarias.
- Modales/alertas con borde blanco; login conserva su ventana al cerrar errores;
  acceso Admin con separación; buscador centrado; PDF con estado/tooltip;
  calendario/flechas tematizados; iconos a densidad física; textos de estado e
  historial Automation en español/hora local.
- Navegación Automation reutiliza lectura reciente 10 s; Actualizar y
  mutaciones recargan inmediatamente. No se cambió scheduling ni SQL.
- Avisos se reutiliza y vuelve a mostrar contenido después de cambios de fuente.
  Modales centrados en la pantalla del propietario, bordes scoped, tarjetas
  recuperadas, logo 112 px, grupo sidebar/logo centrado y hover explícito.
- Avisos/Preferencias fuera de la navegación, anclados en la esquina inferior
  izquierda. Gradientes de tarjetas limitados al QFrame propietario: textos e
  iconos no heredan el fondo celeste. Scroll y detalles de hortalizas
  transparentes, sin tarjeta/rectángulo adicional detrás.
- BackgroundCall mueve lecturas de listas, cuenta, características/contexto de
  dosis y actualización periódica sensores/actuadores fuera de UI; un job por
  frontera, resultados queued y entrega descartada al destruir la vista.
  Guardar preferencias pinta «Aplicando cambios…» antes de aplicar; el tema no
  reinicializa Fusion/paleta/locale ni repule estados sin cambios.

## Verificación

### Retención PDF y publicación confirmada 2026-10-15

`38697424027` SUCCESS ambos jobs intento 1 sobre `4bb4512`, conforme al detalle
anterior. Nuevo slice `15fd367`: **730/730** oficiales fresh Core v7/MariaDB
temporal, contenedor `hydrobox-automation-repository-test-20261015012228-b728c4`
eliminado por el verificador. **128/128** focales Windows nativo y **128/128**
en cada perfil Linux vendor/venv. Incluyen PDF real, staging/cancelación/
contexto, snapshots, gráficas, READ, BackgroundCall y visual ambos roles.
Seis métodos nuevos sin discovery duplicado, ambos jobs CI/triggers/guard.
Compile/pip/diff PASS; no SQL ni dependencias nuevas. Una ejecución restringida
falló os.replace con WinError 5 también en baseline; con acceso a temporales
pasaron 28 focales y los 128 finales, sin cambiar la prueba ni atribuirlo a Qt.
No DB persistente/hardware/secretos ni contratos modificados. QA/medición y
límites en la guía de retención; no volver a implementar el staging previo.

### Seguimiento visual 2026-10-15

Suite oficial **724/724**, fresh Core v7/MariaDB temporal y cleanup confirmado.
**99/99 Windows nativo**, más **6/6 finales** tras aislar explícitamente el
servicio de nutrientes de la nueva fixture. Linux vendor **99/99** y **6/6
finales**; Linux venv **99/99** y **6/6 finales**. Compilación, pip check y
diff check PASS. Capturas Qt nativo sintéticas, no aceptación física: la pasada
offscreen Windows omitía glifos y no se usó para certificar legibilidad.
La primera comprobación de contorno muestreó el botón deshabilitado durante
READ; esperar el estado habilitado corrige la fixture, no la lógica de carga.
Un helper QA montado se editó mientras bash aún lo leía y cortó el segundo
perfil; se repitió con script independiente estable, sin atribuirlo a la app.
No DB persistente modificada, SQL nuevo, permisos, contratos, hardware ni
configuración del usuario cambiados. Detalle y límites en la guía de revisión.

- **Spine `38116391101` SUCCESS** sobre Desktop `1fa25e6`, Web `c5c7b8d`,
  Mobile `7edf927`: artifact `hydrobox.ecosystem-integration-evidence.v1`,
  outcome=passed y seis pasos. Mirrors, Sync HTTPS/SQLite, MQTT mTLS efímero,
  simulación Desktop/Edge/Firmware/Core, Web focal y Android completos.
  Edge 183 (4 skips), Firmware peer 2, Desktop 277 (2 skips de codecs
  opcionales), Web 84/1617 assertions; Android Node/JVM/lint/APK y build
  SUCCESSFUL en 9m10s. Codecs cubiertos por Linux histórico separado; no HIL.
  Evidencia local fuera de Git `.hydrobox-review-20261011/spine-38116391101/`.
  Este run precede los cambios locales ERR-02 y no los acredita.
- **ERR-02 slice `6def269` + `626cdbb` PUBLICADO / CI LINUX SUCCESS**: rangos Hortalizas/Inicio,
  lectura/gráficas Historial usan logs estructurados sin str(error)/SQL/PII.
  Fallos invalidan límites/tooltips antiguos y gráficas parciales; historial
  distingue error de vacío y permite retry sin cachear el fallo. PDF bloqueado
  tras fallo de gráfica, también por llamada directa; éxito sin ruta en log.
  Primer corte 10 regresiones/44 focales Windows y Linux/287 Python. La revisión
  de adapters reales detectó que devolvían [] antes de entrar a la vista:
  `626cdbb` añade strict keyword-only opt-in, error público fijo y logs acotados
  también en conexión/UTC. Retornos legacy por defecto, SQL/periodos/UTC y datos
  válidos preservados. **14 regresiones nuevas; 41/41 focales Windows y 54/54
  Linux** aislado sin red; **291/291 Python finales** con MariaDB temporal,
  fresh Core v7 y cleanup confirmado. **8/8 empaquetado**, compilación y pip/diff
  check PASS. CI Linux añade regresión a ambos runners; no ARM64/JetPack físico
  ejecutado para este módulo. Aviso correcto: reabrir app, no navegar por vistas
  reutilizadas. Ese slice dejó gráficos iniciales/otras lecturas y mutaciones
  con deuda; el seguimiento local de abajo atiende las gráficas. ERR-02 no se cierra globalmente.
  Ver `DESKTOP_PRESENTATION_ERROR_BOUNDARY.md`; no saneamiento universal ni
  solución de PERF-01/PDF async/errores de escritura por este corte.
- **CI del primer slice `38118120722` SUCCESS** sobre `8640143`: amd64
  12 scripts/entorno + 106 UI/API (1 skip OpenAPI sin checkout Web), ARM64
  56 UI/API (1 mismo skip), incluidos 14 tests de ERR-02 y la propagación
  repository→adapter→vista. Ambos jobs verifican además 27 media/controller con
  H.264/VP8 sintéticos, runtime y artifacts. Instalación/upgrade/remove amd64
  y runtime nativo ARM64 verdes. No JetPack/HIL ni nueva CI transversal.
  Web `38118123216` sobre `04ea933` SUCCESS: Composer audit sin avisos,
  223 Laravel/2440 assertions, npm audit 0, Vite, 13 Node cámara + 7 estilos.
- **ERR-02 seguimiento `e56dae9` PUBLICADO / CI LINUX SUCCESS**: frontera de
  lectura/conversión/construcción/primer draw de gráficas iniciales. Inicio
  distingue error de vacío con aviso fijo, no muestra canvas parcial ni imprime
  diagnóstico SQL/PII/secreto. Figure sin manager global pyplot y deleteLater
  del canvas que falla. Conserva valores, missing/zero, límite/UTC/orden/estilos
  y layout aceptado; lecturas/draw aún síncronos, PERF-01 no resuelto. **8 pruebas
  nuevas (22 en módulo); 49/49 focales Windows, 62/62 Linux sin red; 299/299
  Python con MariaDB temporal/Core v7 y cleanup confirmado**, compilación/pip/
  diff check PASS. Evidencia Linux fuera de Git en
  `.hydrobox-review-20261011/err02-charts/`. No CI ni aceptación física de este
  seguimiento en el corte local; CI nueva confirmada abajo. Ese corte dejó
  catálogo/info sensores y selector/cambio de cultivo, tratados ahora por
  `614b6a6`; logout/Home y escritura/cleanup PDF siguen pendientes.
  Helper save_measurements_every_6h sigue ligado al hardware_thread inactivo;
  no se reactiva. Ver alcance/límites en DESKTOP_PRESENTATION_ERROR_BOUNDARY.md.
- **CI `38119646178` SUCCESS** sobre `88874c7`: amd64 12 scripts/entorno +
  114 UI/API; ARM64 64 UI/API (1 skip OpenAPI en cada runner por Web ausente).
  Incluye 22 regresiones ERR-02 y fallos de gráfica hasta Qt real. Ambos jobs
  además pasan 27 media/controller y runtime/artifacts, H.264/VP8 sintéticos.
  No JetPack/HIL ni cobertura del slice local posterior.
- **ERR-02 catálogos/selección `614b6a6` PUBLICADO / CI LINUX SUCCESS**:
  strict opt-in en catálogo/info sensores, mensajes seguros y limpieza de datos
  anteriores; sync/deferred y apertura de diálogo sin diagnóstico crudo.
  Hortalizas/selector distinguen error de empty, limpian referencias/spacers;
  label del botón usa snapshot sin query extra. Guardando… + guard pendiente;
  no selección optimista, éxito solo tras escritura confirmada, relectura sin
  retry automático ni rollback fingido ante resultado ambiguo. **13 regresiones
  nuevas (35 en módulo), 62/62 focales Windows, 75/75 Linux sin red; 312/312
  Python oficiales con MariaDB temporal/Core v7, cleanup confirmado**.
  Compilación/pip/diff check PASS. Sin SQL/transacción/roles/contratos nuevos;
  Hortalizas sigue admin-only, Sensores/Características compartidos. Lectura/
  escritura inicial aún síncrona; QTimer difiere, no mueve de hilo ni acredita
  paint/latencia real. Evidencia fuera de Git `err02-catalog/`. CI propia
  `38121107833` sobre `88a2533` SUCCESS: amd64 12 scripts/entorno + 127 UI/API,
  ARM64 77 UI/API (1 skip OpenAPI en cada runner por Web ausente); incluye 35
  regresiones del módulo. Ambos jobs además pasan 27 media/controller,
  runtime y artifacts; lifecycle amd64 y paquete/runtime ARM64 nativo verdes.
  No JetPack/HIL ni nuevo spine; este run precede ERR-03 local.
- **Auditoría residual ampliada (estática, no explotación demostrada)**:
  login/registro exponen excepciones arbitrarias en recuperación/sesión/alta:
  `admin_login_view`, `worker_login_view`, `registration_view` (**ERR-03**).
  Gestión de usuarios ERR-01 fue acotada, no un saneamiento de toda identidad.
  ERR-02 también conserva actuator_view/info/dosing (tracking_error), refresh
  Automation/Smart Rules, logout/Home y escritura/cleanup PDF. No cerrarlo
  globalmente ni confundir mensajes ValueError de dominio con diagnóstico seguro
  sin allowlist. La identidad del siguiente bloque se trata debajo; ERR-02
  residual permanece abierto, sin rediseñar recuperación ni permisos.
- **ERR-03 `411918b` PUBLICADO / CI LINUX SUCCESS**: mensajes allowlist/fijos
  y logs acotados sin traceback/SQL/PII/password en login de ambos roles,
  establecimiento de sesión, recuperación/password y registro normal/bootstrap.
  Rechaza ValueError arbitrario; conserva validaciones locales y conflicto 1062.
  Escritura incierta no afirma rollback ni reintenta; fallo no muestra éxito/
  cierre/navegación. SQL, bcrypt, throttling, filtros admin activo, roles y
  políticas de recuperación/sesión intactos. No saneamiento universal ni
  aprobación de seguridad de la recuperación existente. **16 nuevas regresiones,
  71/71 focales Windows, 80/80 Linux sin red, 328/328 Python oficiales** con
  MariaDB temporal/fresh Core v7 y cleanup confirmado; compilación/pip/diff
  check PASS. Workflow añade identidad/auth security a ambos jobs Linux.
  No DB persistente, hardware ni nueva aceptación visual; lecturas/escrituras
  aún síncronas. Ver `DESKTOP_IDENTITY_ERROR_BOUNDARY.md`. Evidencia fuera de
  Git `err03-identity/`. CI propia `38170104376` sobre `12c45ea` SUCCESS:
  amd64 12 scripts/entorno + 148 UI/API, ARM64 98 UI/API (1 skip OpenAPI por
  runner sin checkout Web), incluidos 16 tests identidad y auth security.
  Ambos jobs además pasan 27 media/controller, runtime y artifacts; lifecycle
  amd64 y paquete nativo ARM64 verdes. No JetPack/HIL ni nuevo spine.
- **ERR-02 control/dosificación `f261f39` PUBLICADO / CI SUCCESS EN RERUN**:
  catálogo/info/refresco Actuadores seguros, error vs vacío y eliminación de
  datos/cards/controles antiguos o parciales. Sync/deferred; contexto nutriente
  fallido no se cachea como éxito vacío y bloquea dosis. Mutación/tracking con
  avisos fijos/allowlist, sin rollback/retry/ACK fingidos. Services mantienen
  UUID/estados/flujo/retornos; tracking_error None|string fijo y persistencia
  de error/log sin diagnóstico crudo/traceback. Bug real: modal recibía padre
  Qt ActuatorView, no gateway/sesión de app; control_owner explícito ahora
  separa ambos, preserva ID/gateway y can_control&&allow_dose_management.
  Ruta real admin/trabajador probada; no habilita gateway productivo ni
  crea nutrient_applications. **22 regresiones nuevas, 99/99 focales Windows,
  121/121 Linux sin red, 350/350 Python oficiales** con MariaDB temporal/fresh
  Core v7 y cleanup confirmado. Compilación/pip/diff PASS; no SQL ni DB
  persistente/hardware. Cortes 120 Linux/349 Python preceden fix de propietario,
  no acreditan fuente final. Primer focal detenido tras identificar procesos;
  repetición diagnosticada pasó, no se atribuye ese bloqueo al producto.
  Workflow añade control y services compat a ambos jobs. Evidencia fuera de
  Git `err02-control/`; ver `DESKTOP_CONTROL_ERROR_BOUNDARY.md`. CI
  `38172760558` sobre `769080b`, intento 2 SUCCESS: amd64 12 scripts/entorno +
  176 UI/API, ARM64 retenido del intento 1 con 126 UI/API (1 skip OpenAPI por
  runner); incluye 22 control/services compat. Ambos además pasan 27 media/
  controller, runtime y artifacts; renders amd64 del rerun verdes. El primer
  intento amd64 terminó exit 139 en render, no en tests; causa no demostrada.
- **CI-02 recurrente / fix `219a8a9` PUBLICADO Y CI SUCCESS**: primer SIGSEGV sin stack en
  renderer responsive, no reproducido entonces en 11 renders Linux locales.
  `38178177732` / `0a8d90c` vuelve a fallar amd64 tras tests OK; faulthandler
  muestra único frame Python en salida de main (línea 440 de ese SHA). ARM64
  SUCCESS, sin rerun del segundo fallo. Sonda de fuente publicada encuentra
  11 top-level widgets vivos después de close/main: defecto de ownership
  confirmado, relación causal con SIGSEGV pendiente. main mantiene QApplication
  mientras finally detiene timers/destruye widgets y procesa DeferredDelete,
  sin omitir render/errores ni cambiar Qt/OS. 2 regresiones subprocess Windows/
  Linux PASS; 10 runs Linux completos exit 0. CI `38179656840` / `03d6d1b`
  SUCCESS ambos jobs, primer intento: 253/193 UI/API (1 skip cada uno), incluidos
  2 lifecycle, renders y artifacts completos. Defecto de ownership corregido y
  verificado remotamente; mecanismo nativo exacto SIGSEGV no probado, conservar
  ambos fallos/vigilancia, no declarar garantía futura. Ver DESKTOP_RENDERER_LIFECYCLE.md.
- **ERR-02 reglas `fd2bc51` PUBLICADO / CI LINUX SUCCESS**: Automation/Smart
  Rules sync/queued distinguen error de vacío, limpian tarjetas anteriores/
  parciales y liberan Actualizar. Contadores desconocidos y cache inválida ante
  fallo, no éxito vacío reciente. CRUD/toggle/duplicate con fallback/allowlist y
  conflicto/not-found tipado seguros; argumentos/versiones intactos, no retry/
  rollback fingido. Editor/historial cleanup incluso al fallar construcción/
  exec/definition; DST inline fijo, dispatched != ejecución. Services/engine/
  SQL/schedulers/permisos intactos. **13 regresiones nuevas, 109/109 focales
  Windows, 131/131 Linux sin red + render responsive final, 363/363 Python
  oficiales** con MariaDB temporal/fresh Core v7 y cleanup confirmado.
  Compilación/pip/diff PASS; no hardware/DB persistente ni aceptación visual
  nueva. Workflow añade módulo/vistas a ambos jobs y diagnóstico CI-02.
  Ver `DESKTOP_RULE_ERROR_BOUNDARY.md`, evidencia fuera de Git `err02-rules/`.
  CI propia `38174275713` sobre `a8b24cb` SUCCESS ambos jobs, primer intento:
  amd64 12 scripts/entorno + 201 UI/API, ARM64 151 UI/API (1 skip OpenAPI por
  runner), incluidos 13 tests reglas/vistas; ambos pasan 27 media/controller,
  runtime/artifacts. Renders responsive/review/preferencias y lifecycle amd64
  verdes, paquete nativo ARM64 verde. Sin reaparición CI-02; no cerrar su causa.
- **ERR-02 cierre/PDF `aa0c326` PUBLICADO / CI LINUX SUCCESS**: Core identity
  inválida antes de cleanup/I/O, selector antes de cerrar Homes, timers y Homes
  independientes ante fallos, sin fallback que muestre pila autenticada. Cámara
  invalida sesión antes de stop receptor; fallo no conserva principal ni salta
  cleanup remoto best-effort. Logs lifecycle/shutdown/OFF acotados; seis OFF y
  restore=False intactos, no retry/ACK ficticio. PDF staging sibling + reemplazo
  atómico solo tras writer/cleanup, temporales protegidos, guard reentrada y
  error seguro. QA real detectó TypeError por `col_widths` en Table: corregido
  a `colWidths`, con regresión writer real. **16 regresiones nuevas, 66 focales
  Windows, 101 Linux sin red + render, 379/379 Python oficiales** con MariaDB
  temporal/fresh Core v7/cleanup. Compilación/pip/diff PASS. Guía PDF aplicada:
  fixture 50 filas/zero/missing, cuatro páginas renderizadas e inspeccionadas;
  pypdf verifica 50 filas/3 cabeceras/4 pies. Fuentes Poppler warning no afecta
  resultado observado; no OS/fonts cambiados. Evidencia fuera de Git
  `err02-exit-export/`. No SQL/DB persistente/hardware ni aceptación física nueva.
  Ver DESKTOP_EXIT_EXPORT_ERROR_BOUNDARY.md. Writer sigue síncrono y figuras
  UI-owned, no promesa de paint/latencia; cleanup si OS lo impide/lectores en
  vuelo/ownership restante requieren auditoría. No saneamiento universal.
  CI propia `38176226791` sobre `835d59a` SUCCESS primer intento: amd64
  12 scripts/entorno + 227 UI/API, ARM64 167 UI/API (1 skip OpenAPI por runner),
  incluidos 16 tests cierre/PDF y writer ReportLab real; ambos además pasan 27
  media/controller, runtime/artifacts. Renders/lifecycle amd64 y paquete nativo
  ARM64 verdes. Sin reaparición CI-02 ni causa/fix del incidente demostrado.
- **PERF-01 Usuarios `087d16d` PUBLICADO / CI SUCCESS en corte sucesor**: Home admin usa
  defer_load; list_users fuera del constructor UI, snapshots de identidad en
  Qt y resultado queued. Actualizar/Cargando y error inline/retry, filtros
  actuales/exclusión propia intactos. BackgroundCall.cancel_delivery descarta
  entrega sin cancelar SQL ni liberar slot antes de terminar; señal finished
  en UI. Refresh durante lectura invalida resultado y coalesce una relectura,
  sin retry de mutación. Hide limpia/desprende filas; show carga nuevo snapshot;
  sesión distinta descarta entrega. API load_data sync de compat conservada;
  escrituras/SQL/transacciones/roles sin cambios, Worker no tiene esta página.
  **8 nuevas regresiones**, query bloqueada por Event, timer Qt avanza durante
  80 ms y construcción <500 ms en fixture, worker/UI threads separados. No SLA
  real de DB/Jetson/clicks. **387/387 Python oficiales** con MariaDB temporal/
  fresh Core v7/cleanup; **98/98 Linux sin red + render**; 36 existentes Windows
  + 8 nuevas PASS, compilación/pip/diff PASS. Fixture visual espera resultado
  solo en QA. Ver DESKTOP_USER_READ_RESPONSIVENESS.md, evidencia fuera de Git
  `perf01-users/`. Publicado con `0a8d90c`: 235 UI/API amd64 OK (1 skip),
  incluidos Usuarios; ARM64 SUCCESS, pero renderer amd64 falla (CI-02).
  Ese run fallido se conserva; sucesor `38179656840` con renderer corregido
  SUCCESS ambos jobs. PDF async/escrituras/renders grandes/CTRL-01/HIL/deployment
  siguen pendientes; no cerrar PERF-01 ni #27 globalmente.
- **PERF-01 Cultivos `a2dd80c` PUBLICADO / CI LINUX SUCCESS**: Home admin
  usa defer_load para catálogo/rangos, delivery queued y sin SQL en tarjetas.
  Selector async pertenece al diálogo exacto; cierre/reapertura/hide/sesión
  descartan entrega. Actualizar y carga/error/vacío visibles; rangos fallidos
  no generan límites cero. Una lectura catálogo en vuelo, relectura coalesced.
  Escritura sigue síncrona/bool, una sola, sin marca optimista ni retry;
  identidad capturada antes de QTimer impide escribir tras cambio de sesión.
  Relectura postwrite async conserva Guardando y señal solo tras confirmación,
  sin rollback ficticio. Lectura antigua no libera guardia de write encolado.
  **16 nuevas regresiones** con demoras de catálogo/rangos y threads/timers.
  **405/405 Python oficiales** con MariaDB temporal/fresh Core v7/cleanup;
  **95/95 focales Windows y 95/95 Linux sin red + render responsive**. Incluyen
  2 renderer lifecycle; compile/pip/diff PASS. Compat sync conservada;
  no SLA real ni solución global de escrituras/Historial/PDF.
  Publicado con `03d6d1b`, CI `38179656840` SUCCESS ambos jobs primer intento:
  amd64 12 scripts/entorno + 253 UI/API, ARM64 193 UI/API (1 skip OpenAPI por
  runner), incluidos 16 Cultivos + 2 renderer lifecycle. Ambos pasan 27 media/
  controller, runtime/artifacts; renders y paquete lifecycle amd64 verdes.
  Ver DESKTOP_CROP_READ_RESPONSIVENESS.md. #27 permanece OPEN.
- **PERF-01 Inicio `5d4319b` PUBLICADO / CI LINUX SUCCESS**: ambos roles usan
  catálogo/rangos en worker; generation/identidad/permiso de delivery descartan
  datos antiguos. Una lectura en vuelo, última petición coalesced; hide/cierre
  limpian, show lee selección vigente, cambio oculto no inicia trabajo extra.
  Actualizar rangos/Cargando/retry y límites desconocidos, sin SQL en delivery.
  Cierre de Home desprende Summary también oculto; inyección de cleanup fallido
  produjo exit 1 Qt en primer ciclo y fue corregida con guardas independientes
  de cámara. **13 nuevas regresiones**, **418/418 Python oficiales** con MariaDB
  temporal/fresh Core v7/cleanup final; **103/103 focales Windows y Linux**,
  render responsive y revisión de páginas Linux PASS. QA esperaba abrir detalle
  Hortalizas antes de recibir recarga: reproducido y corregido solo en helper/
  renderer QA, con assert de detalle abierto. Windows offscreen sin texto no
  aceptado; captura Qt Windows trabajador 1536×864/DPR 1.25 y Linux Inicio/
  Hortalizas detalle inspeccionados. Compilación/pip/diff PASS. Ver
  DESKTOP_SUMMARY_READ_RESPONSIVENESS.md, evidencia fuera de Git `perf01-summary/`.
  Figuras/draw/escrituras siguen síncronos; no SLA real ni #27 cerrado.
  Publicado con `14b8dbb`: CI `38195887145` SUCCESS amd64/ARM64, primer intento.
  amd64 12 scripts/entorno + 266 UI/API, ARM64 206 UI/API (1 skip OpenAPI cada
  uno), incluidos 13 Inicio; ambos pasan 27 media/controller, runtime/artifacts,
  y amd64 renders/lifecycle de paquete. No reaparición SIGSEGV ni rerun.
- **PERF-01 Avisos `e49a67c` PUBLICADO / CI LINUX SUCCESS**: Home ambos roles
  crea panel lazy sin consulta inicial; show lee schema/listado en worker con
  métodos capturados, sin widgets. Generation/identidad/hide/cierre invalidan
  filas y delivery, una lectura en vuelo/relectura coalesced; cada reapertura
  una query, sin refresh duplicado de Home. Conteo desconocido al cargar/error,
  cero solo en vacío exitoso; filtros actuales y error parcial limpio.
  Repro previo fake: lectura vieja devolvía open tras refresh acknowledged.
  Compat sync ahora cancela delivery antiguo; postwrite async no puede restaurarlo.
  Revisión humana sigue síncrona, guardada contra reentrada/otra identidad, UUID
  una vez/acción, sin retry/rollback/resolución/ACK físico fingidos. Confirmada
  + refresh fallido explica ambos resultados; no presenta outcome a otra sesión.
  Una construcción de tarjetas por snapshot; finished libera botones existentes.
  Cleanup protegido/finally modal, sin saneamiento universal de exec. **16 nuevas
  regresiones, 434/434 Python oficiales** con MariaDB temporal/fresh Core v7/
  cleanup; **94/94 focales Windows y Linux**, render responsive/review ambos
  roles PASS. Linux admin aviso/worker vacío y Qt Windows error/revisado
  inspeccionados con texto. Compile/pip/diff PASS. Ver
  DESKTOP_ALERT_READ_RESPONSIVENESS.md, evidencia `perf01-alerts/` fuera de Git.
  No DB persistente/Jetson/hardware/servidor; otros readers/draw/escrituras pendientes.
  Publicado con `cd13bbc`: `38200350594` SUCCESS ambos jobs, primer intento.
  amd64 12 scripts/entorno + 284 UI/API, ARM64 224 UI/API (1 skip OpenAPI cada
  uno), 16 Avisos + 2 legacy incluidos; ambos 27 media/controller, runtime/
  artifacts; amd64 renders/lifecycle paquete. Sin rerun ni SIGSEGV nuevo.
- **PERF-01 Sensores `bb67569` PUBLICADO / CI LINUX SUCCESS**: ambos roles
  crean página lazy sin catálogo/telemetría ni timer al construir Home. Show
  consulta snapshot en worker; métodos repository capturados sin widgets,
  generation/identidad y delivery queued. Manual refresh coalesced prioriza
  catálogo; ticks en vuelo no invalidan resultado ni acumulan backlog. Hide/
  cierre/Home detienen sondeo y limpian datos; show carga vigente. Catálogo
  error/vacío no mantiene timer ni vacío falso; telemetría fallida conserva
  catálogo pero limpia valores/freshness previos. Repro fake cd13bbc retenía
  0 pH/Actualizada tras fallo y timer oculto activo: corregido, no evidencia física.
  Retry explícito, cleanup protegido y compat sync que descarta delivery viejo
  sin cancelar SQL. Política UTC/zero/missing/keys intacta. **16 regresiones
  nuevas; 450/450 Python oficiales** MariaDB temporal/fresh Core v7/cleanup;
  **123/123 focales Windows y Linux**, renders responsive/review ambos roles
  PASS. Sensores Linux worker y Qt Windows cero/fallo inspeccionados con texto;
  primera captura antes de layout se rechazó/repetió en QA, sin espera productiva.
  Fixture geometría espera Sensores solo QA. Compile/pip/diff PASS. Ver
  DESKTOP_SENSOR_READ_RESPONSIVENESS.md, evidencia `perf01-sensors/` fuera de Git.
  Características ya async pero ownership/lifecycle sigue separado/pendiente;
  Regla/Historial/figuras/PDF/escrituras y #27 global abiertos. Sin DB persistente,
  Jetson, hardware, servidor, framework o contratos modificados.
  Publicado con `a7537d3`: `38202311514` SUCCESS amd64/ARM64 primer intento,
  amd64 12 scripts/entorno + 304 UI/API, ARM64 244 UI/API (1 skip OpenAPI cada
  uno), 16 Sensores + 4 OperationalStatusView incluidos; ambos 27 media/
  controller, runtime/artifacts y amd64 renders/lifecycle paquete. Sin rerun.
- **Características sensor `394f17b` PUBLICADO / CI LINUX SUCCESS**: repro fake
  en a7537d3: diálogo cerrado recibía pH antiguo al terminar la consulta. Ahora
  generation/key/sesión Core explícita/permisos de delivery guardan metadata,
  sin widgets en worker ni autorización API/DB nueva. Reject/finished/hide/
  close limpian y cancelan delivery, no SQL; reopen en vuelo coalesce lectura
  nueva. Actualizar/retry, error frente a ausencia, key equivocada/formatos
  inválidos y campos parciales seguros. SensorView conserva diálogo exacto/
  sin reentrada, lo cierra al hide/Home y hace detach antes de deleteLater.
  **12 nuevas regresiones**; primera fixture sustituía el propio handler Qt
  protegido y produjo exit 1, corregida sin omitir cleanup fallido. Primer full
  462 tuvo 2 fallos en >=3 ticks/80 ms (Info/Inicio), no de producción demostrado:
  ahora exige actividad UI mientras Event confirma consulta aún bloqueada,
  sin convertir cadence Qt en SLA. **462/462 Python finales** con MariaDB
  temporal/fresh Core v7/cleanup; **115/115 focales Windows/Linux**, **25/25 de
  revalidación timing final por plataforma**, render responsive/review ambos
  roles PASS. Qt Windows lectura/error y Linux diálogo inspeccionados. Compile/
  pip/diff PASS. Ver DESKTOP_SENSOR_INFO_LIFECYCLE.md, evidencia `perf01-sensor-info/`
  fuera de Git. Constructor/lectura sync compat conservados; sin DB persistente,
  hardware/servidor/Jetson/contratos/framework. Reglas/figuras/PDF/escrituras/#27 abiertos.
  Publicado con `dc15548`: `38207086514` SUCCESS ambos jobs, primer intento;
  amd64 12 scripts/entorno + 316 UI/API, ARM64 256 UI/API (1 skip OpenAPI por
  runner), 12 Características incluidas, ambos 27 media/controller; runtime/
  artifacts y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo.
- **Lectores de Reglas `be21198` PUBLICADOS / CI LINUX SUCCESS**: repro fake en
  dc15548 confirma query en constructor y tarjeta tardía tras hide en ambas
  vistas. Home admin deferred; worker sin páginas/permisos nuevos. Mixin UI
  captura service query no-Qt y sesión en Qt; generation/owner/accept, una
  query en vuelo y un último refresh coalesced, cache descartada al hide/close.
  Home no duplica show + refresh. Contadores desconocidos pendiente/fallo;
  None inválido distinto de lista vacía, render parcial limpio y retry visible.
  Guard pre-interacción invalida snapshot previo y bloquea reentrada mientras
  CREATE/EDIT/toggle/duplicate/delete siguen sync/versiones intactas. READ al
  salir de interacción (también cancelada/fallida), no retry WRITE/rollback/ACK
  fingido; espera query vieja/fin de mutación y no arranca oculta/cerrada.
  Compat sync conserva comportamiento, no garantiza single-flight/latencia.
  **19 nuevas regresiones; 481/481 Python oficiales**, MariaDB temporal/fresh
  Core v7/cleanup. **151/151 focales intermedios Windows/Linux, 70/70 finales
  por plataforma**; responsive/review Linux ambos roles, estados loading/ready/
  error Qt Windows/Linux PASS e inspeccionados. Compile/pip/diff PASS. Evidence
  fuera de Git `perf01-rule-reads/`; ver DESKTOP_RULE_READ_RESPONSIVENESS.md.
  Publicado con `b69ee14`: `38211588255` SUCCESS ambos jobs primer intento;
  amd64 12 scripts/entorno + 335 UI/API, ARM64 275 UI/API (1 skip OpenAPI por
  runner), 19 lectores incluidas, ambos 27 media/controller, runtime/artifacts
  y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo. Ownership modal/
  guardas WRITE se verifican en el slice sucesor publicado descrito abajo.
- **Reglas modales/WRITE `912b7c0` PUBLICADO / CI LINUX SUCCESS**: repro en
  b69ee14 cambiaba Core ID 7→8 dentro de confirmación Yes y ambos delete se
  invocaban una vez (solo Mock). Ahora ID de snapshot + epoch página guardan
  interacción, definición con creator capturado y segundo check justo antes
  de service. Hide/reopen mismo ID también invalida; provider roto fail-closed.
  Un único editor/confirmación/historial activo por página, cierre/reentrada/
  finally independientes y construcción parcial limpia sin destruir hijos
  anteriores. Observer opcional de confirmación conserva padre Qt superior.
  Expiración queda inline/unknown con retry READ explícito, no modal sobre
  Home cerrado ni reread que borre el aviso. Services/versiones/DST/roles/SQL
  intactos; no nueva autorización DB ni aborto/rollback tras handoff a WRITE.
  **19 regresiones nuevas; 500/500 Python oficiales**, MariaDB temporal/fresh
  Core v7/cleanup; **185/185 focales Windows/Linux**, responsive/review ambos
  roles Linux y modales/aviso Qt Windows/Linux renderizados e inspeccionados.
  Compile/pip/diff PASS. Ver DESKTOP_RULE_MODAL_LIFECYCLE.md; QA fuera de Git
  `perf01-rule-modals/`. En ese corte catálogos de editor/historial/WRITE eran
  sync; el corte sucesor local mueve catálogos, no WRITE, a worker.
  No SQL/contratos/framework/hardware/DB persistente/Jetson; #27 sigue OPEN.
  Publicado con `262a3af`: `38217592720` SUCCESS ambos jobs primer intento;
  amd64 12 scripts/entorno + 354 UI/API, ARM64 294 UI/API (1 skip OpenAPI por
  runner), 19 modales incluidas, ambos 27 media/controller, runtime/artifacts
  y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo.
- **Catálogos de editores Reglas `d686ebb` PUBLICADOS / CI LINUX SUCCESS**:
  Home admin muestra preparación centrada/cancelable con progreso indeterminado;
  captura métodos no-Qt y consulta ambos catálogos active_only=True en worker.
  Solo snapshot completo/current ID/epoch/petición/modal abre el formulario
  existente en Qt. Reader por página conserva slot SQL tras cancel/deleteLater;
  coalescing y reapertura esperan dato nuevo, no resultado del diálogo anterior.
  Fallo/None vs empty, retry READ explícito, sin editor parcial/auto-retry WRITE.
  Constructors sync compat, services/versiones/creator/roles/SQL intactos.
  No nueva transacción atómica ni autorización DB. **17 nuevas regresiones**,
  **517/517 Python oficiales** con MariaDB temporal/fresh Core v7/cleanup,
  **202/202 focales Windows/Linux**, responsive/review ambos roles Linux y
  preparación/error/handoff Qt Windows/Linux PASS e inspeccionados. QA inicial
  específico falló al restaurar Mock.side_effect; se corrigió solo el script
  fuera de Git para parchear el método repo, captura repetida PASS. Sin omitir
  pruebas/renderer ni cambio productivo para ocultarlo. Compile/pip/diff PASS.
  Ver DESKTOP_RULE_CATALOG_RESPONSIVENESS.md; evidencia `perf01-rule-catalogs/`.
  CI nueva incluye módulo ambos jobs, no cubierto por run de guardas anterior.
  Siguiente READ async historial de ejecuciones; luego Historial/figuras/PDF/
  escrituras. No DB persistente, hardware, Jetson/servidor, contratos/framework.
  Publicado con `aab4834`: `38222219355` SUCCESS ambos jobs primer intento;
  amd64 12 scripts/entorno + 371 UI/API, ARM64 311 UI/API (1 skip OpenAPI por
  runner), 17 catálogos incluidas, ambos 27 media/controller, runtime/artifacts
  y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo.
- **Historial ejecuciones `ce582e6` PUBLICADO / CI VERDE**: Home admin
  abre ventana inmediata/loading/cerrar; captura query service y UUID opcional
  en Qt, worker limit=200, tabla Qt read-only con orden/columnas/helpers actuales.
  Reader por página, petición/modal/Core ID/epoch, coalescing/reopen con datos
  actuales y slot SQL retenido al cancelar. Hide/close limpia filas y descarta
  delivery. Refresh elimina filas anteriores; fallo/None/render parcial vs empty
  y retry READ explícito sin auto-retry. Sesión/provider invalidan con aviso de
  lectura (no «no se envió» después de READ). Reentrada/WRITE bloqueados durante
  modal; compat sync preservada. No WRITE/ACK/SQL/roles/contratos nuevos.
  **18 regresiones nuevas, 535/535 Python oficiales**, MariaDB temporal/fresh
  Core v7/cleanup; **220/220 focales Windows/Linux**, responsive/review ambos
  roles Linux y loading/table/empty/error Qt Windows/Linux PASS/inspeccionados.
  Compile/pip/diff PASS; ver DESKTOP_RULE_EXECUTION_HISTORY_RESPONSIVENESS.md.
  QA fuera de Git `perf01-rule-execution-history/`. Publicado con `81ce1ba`:
  `38225873712` SUCCESS ambos jobs primer intento; amd64 12 entorno/scripts +
  389 UI/API, ARM64 329 UI/API (1 skip OpenAPI por runner), ambos 27 media,
  runtime/artifacts y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo.
- **TZ-01 datos corregidos `8a6e596` PUBLICADO / CI VERDE**: venv y
  vendor Linux viejo pytz 2022.1/IANA2022a daban 07:00/-05 en México central
  2026-10-12T12:00Z. Pin común pytz 2026.5/IANA2026e ahora da 06:00/-06;
  Desktop/Linux/Jetson comparten datos pip puros, sin fallback apt. Qt5/
  dependencias nativas/políticas DST/contratos UTC intactos. 21 horarios + 2
  packaging nuevos, **558/558 oficiales** fresh Core v7/MariaDB temporal/cleanup,
  **53/53 focales Windows**, **53/53 Linux vendor y otros 53/53 venv tipo Jetson**
  con prioridad real sobre librería vieja externa. Compile/pip/Bash/diff PASS.
  Guía DESKTOP_TIMEZONE_DATA.md, QA fuera de Git tz01/. No hardware/JetPack
  real ni DB persistente. CI nueva exige import bajo vendor y tests ambos jobs.
  No recalcula next_run_at/once/históricos persistidos; revisión operativa
  explícita antes de calendario físico, CTRL-01/OPS-01 siguen gated.
  Publicado con `34e3bf9`: `38284259117` SUCCESS ambos jobs primer intento;
  amd64 14 scripts/entorno + 416 UI/API, ARM64 356 UI/API (1 skip OpenAPI por
  runner), 21 horarios/6 calendario/import bajo vendor, ambos 27 media/controller,
  runtime/artifacts y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo.
- **TZ-02 periodos `1e526d8` PUBLICADO / CI VERDE**:
  endpoints civiles relocalizados en su fecha (pytz/dateutil), no offset viejo;
  meses anclados al final original sin perder días por clipping febrero.
  Default OS rule-bearing Windows registry/POSIX, sin UTC fallback ni lectura
  de HYDROBOX_TIMEZONE. OS-local vs Automation/IANA preservado, no unificación
  silenciosa. Endpoint calculado gap/fold falla READ explícitamente; final
  aware aportado/tuples/orden/[start,end)/UTC/snapshots/WRITE intactos.
  **27 nuevas regresiones, 585/585 oficiales**, Core v7/MariaDB temporal/cleanup;
  **120/120 Windows y 120/120 Linux vendor + otros 120/120 venv tipo Jetson**.
  Sonda nativa Windows tzwinlocal y Linux TZ fixture dentro del contenedor PASS;
  compile/pip/diff PASS. Fixture clock inicial corregido sin debilitar isinstance.
  Ver DESKTOP_TELEMETRY_PERIOD_TIMEZONE.md; QA tz02/ sin red/.env. No nueva
  dependencia/layout/SQL/DB persistente/hardware ni exactitud OS histórica universal.
  Alinear zona OS/sitio/calendarios viejos sigue siendo revisión operativa gated.
  Publicado con `3cfc6a6`; `38292151664` SUCCESS ambos jobs intento 1: amd64
  14 entorno/scripts + 443 UI/API, ARM64 383 UI/API (1 skip OpenAPI cada uno),
  27 periodos y ambos 27 media, runtime/artifacts/amd64 renders/upgrade/remove.
  Sin rerun ni SIGSEGV nuevo. No cubre Historial nuevo.
- **PERF-01 Historial general `66bc6b0` PUBLICADO / CI VERDE**:
  Home admin/trabajador lazy sin DB al construir; ports/filtro capturados,
  worker registros/agregados/labels validados y Qt presenta sin nuevas queries.
  Single-flight/generación/Core ID/filtro/hide/close/Home, coalescing/reopen/
  timer debounce propio; cache/tabla/plots/PDF invalidados antes de READ.
  Error/None/malformado vs empty, retry explícito, render parcial limpiado sin
  volver a invocar renderer fallido. PDF revalida contexto tras diálogo nativo;
  figuras/write PDF siguen síncronos/Qt-owned. Default sync preservado.
  22 nuevas regresiones; **606 oficiales** Core v7/DB temporal/cleanup PASS
  antes del último ajuste aislado de ancho (tabla fills tarjeta sin AlignCenter).
  Ese ajuste + regresión nueva: **131/131 focales finales Windows**, **131/131
  Linux vendor + otros 131/131 venv tipo Jetson**, compile/pip/diff PASS.
  Review Linux ambos roles/1080-100 y loading/table/graphs/error/empty Linux/
  Windows nativo PASS; tabla/progreso/error inspeccionados, no aceptación humana
  nueva. QA fuera Git perf01-history/, sin red/.env/DB persistente. CI añade
  módulo ambos jobs. Guía DESKTOP_HISTORY_READ_RESPONSIVENESS.md. Volumen/memoria,
  clocks/conexiones independientes (no snapshot DB atómico), draw/canvases/PDF/
  escrituras siguen por auditar. Publicado con `3eb2b02`, `38297903083` SUCCESS
  ambos jobs intento 1: 465/405 UI/API (1 skip por runner), 22 READ Historial,
  ambos 27 media/controller, runtime/renders/upgrade/remove/artifacts. Sin rerun
  ni SIGSEGV nuevo. No cubre PDF nuevo, no cerrar PERF-01/#27.
- **PERF-01 PDF `b692c06` PUBLICADO / CI VERDE**: Home ambos roles
  captura datos/ID/generación/filtro tras chooser, worker con proceso Agg+
  ReportLab puro/sin Qt/Core/.env/destino ni env secreto. Plantilla de ejes
  compartida; cada proceso posee sus figuras, no rcParams concurrentes.
  Event/cancel/timeout120s/kill-drain solo su child, slot retained; guards
  de reentrada/chooser/callback anidado/contexto y commit staging/replace Qt
  solo actual. Error/cancel no reemplaza old target ni expone paths/diagnóstico.
  15 regresiones propias; primer 643 oficial verde incluía 22 fixtures
  redescubiertas, import corregido y guard close añadido; **622 oficiales**
  Core v7/DB temporal/cleanup PASS, sin duplicados. **98/98 focales finales
  Windows y 98/98 Linux vendor + otros 98/98 venv tipo Jetson**, compile/pip/diff.
  QA PDF 52 filas/4 páginas + anual, render/texto/contraste/leyendas/pies/
  numeración inspeccionados; avisos de fuentes Poppler contrastados con PDFium,
  sin instalar fuentes globales ni atribuir bug OS. Última presentación anual
  focal/PDF real, no otra suite completa. Habilidad PDF guio legibilidad,
  pies/numeración/captions espaciados sin retirar series/filas ni cambiar UI.
  Review Linux ambos roles PASS; QA fuera Git perf01-pdf/, sin red/.env.
  Guía DESKTOP_HISTORY_PDF_RESPONSIVENESS.md; CI añade módulo ambos jobs.
  UI draw/constructor y commit bytes a disco aún sync; memoria/JSON/volumen/
  SQL paging/red y escrituras por auditar, no SLA global ni release #27.
  Publicado con `761c33d`, CI propia `38303472107` SUCCESS ambos jobs intento 1:
  480/420 UI/API (1 skip cada uno), las 15 propias y ambos 27 media/renders/
  runtime/upgrade/remove/artifacts. El siguiente slice acota trabajo GUI oculto.
- **PERF-01 gráficas Historial `54aaea8` PUBLICADO / CI VERDE**: Home ambos
  roles no crea canvases ni dibuja al construir/cargar con desplegable cerrado.
  Tabla/PDF independientes, primera apertura crea 3 canvases/4 ejes en Qt,
  snapshot actual reutilizado; refresh cerrado no dibuja, visible sí. Apertura
  comprueba contexto/sesión/filtro, hide/close limpian datos/ejes/marca; factory
  parcial owned/deleteLater y template/draw fallidos invalidan todo con retry
  READ explícito. rc_context sin estilo global persistente; sync compat/empty
  redraw conservados, no figuras Qt en worker ni SQL/contratos/rediseño nuevos.
  15 nuevas + 1 PDF para carrera finished de export cancelado tras promedios
  incompletos: guarda común exige graph_ready, sin habilitar ni escribir target.
  **637/637 oficiales** fresh Core v7/DB temporal/cleanup antes de esa última
  guarda aislada; primer ciclo falló defer/Mock y empty redraw, corregidos sin
  omitir casos. Final **116/116 Windows**, Linux vendor y venv tipo Jetson
  **115/115 previos + 53/53 finales cada uno**; compile/pip/diff PASS. No otra
  suite oficial por una condición aislada cubierta proporcionalmente.
  Muestra sintética única Windows/offscreen: constructor 191.2→45.9 ms, carga
  cerrada 534.4→15.6 ms, canvases/draw 3/3→0/0; primera apertura 281.0 ms.
  No SLA ni volumen/Jetson medidos; draw visible y limpieza de ejes siguen Qt.
  Capturas Qt Windows nativo/Linux offscreen tabla/gráficas/error 1080-100 ambos
  roles inspeccionadas; QA perf01-draw fuera Git, sin red/.env; fixture empty/
  tema del harness corregidos, no fix productivo por ese fallo QA.
  Guía DESKTOP_HISTORY_GRAPH_DEMAND.md, módulo en triggers/ambos jobs CI.
  Volumen/memoria/JSON/SQL paging/commit disco/escrituras por auditar;
  #27/PERF-01/CTRL-01/OPS-01 abiertos, no aceptación física/piloto nuevos.
  Publicado con `be71f56`, CI propia `38320960352` SUCCESS ambos jobs intento 1:
  496/436 UI/API (1 skip cada uno), 15 demand/16 PDF, ambos 27 media/renders/
  runtime/upgrade/remove/artifacts. No cubre el seguimiento local de copias.
- **PERF-01 copias Historial `7aa6a55` PUBLICADO / CI VERDE**: worker READ
  congela filas/agregados/labels en tuples; `all_data` diferido comparte filas,
  tabla sigue 15 por página sin consultar otra vez. PDF captura referencias
  tras chooser/contexto sin scan completo en Qt. Sync compat conserva lists;
  adapters/repos/SQL/periodos/contratos/renderer/layout/WRITE sin cambios.
  JSON normaliza/codifica bloques de 512 filas a BytesIO, libera intermedios;
  Event antes/después de bloques/final. Mismo JSON completo UTF-8/all rows,
  valores/None/Decimal/datetime/Unicode/order/allow_nan=False; error/cancel no
  inicia child ni entrega parcial. Guards/delivery/env/timeout/kill-drain/commit
  previos conservados. No figuras Qt en worker ni corte artificial de filas.
  **651/651 oficiales** fresh Core v7/DB temporal/cleanup PASS antes de añadir
  solo el test extra del proceso real multi-bloque; código productivo sin
  cambios posteriores. **14 nuevas, 130/130 focales finales Windows, 130/130
  Linux vendor y 130/130 venv tipo Jetson**, incluido child 513 filas/24 páginas.
  Compile/pip/diff PASS. Tres aserciones READ esperan tuple interno, no se
  omiten valores/order/sesión. Fuente QA be71f56 + mounts explícitos en
  perf01-volume fuera Git, Linux temporal sin red/.env/wheel pinneado.
  Tracemalloc sintético 80 000 filas, excluye fuente/repository/child: peak
  padre 22.81→4.69 MiB, stdin 4 080 104 bytes ambos; no RSS ni SLA/Jetson.
  Periodo/JSON/PDF completos siguen en memoria, READ total/child/SQL paging/
  draw visible/disco/escrituras pendientes. No timeout de serialización nuevo,
  solo cancel Event por bloque; celda grande puede costar más. Guía
  DESKTOP_HISTORY_SNAPSHOT_VOLUME.md, módulo en triggers/ambos jobs CI.
  #27/PERF-01/CTRL-01/OPS-01 abiertos; Web/Mobile limpios sin cambios.
  Publicado con `a889c3f`, CI propia `38323036901` SUCCESS ambos jobs intento 1:
  510/450 UI/API (1 skip cada uno), 14 copias y ambos 27 media/renders/runtime/
  upgrade/remove/artifacts. No cubre el seguimiento local de staging.
- **PERF-01 staging PDF `6b16b41` PUBLICADO / CI VERDE LIMITADA POR CI-03**: auditoría reproduce
  bloqueo Qt con write sintético 250 ms (timer solo tras terminar). Home ambos
  roles conserva un job render/stage: worker crea/abre/escribe memoryview en
  bloques <=1 MiB/cierra/limpia NamedTemporaryFile exclusivo en padre elegido;
  short-write/incomplete/cancel bloquean entrega. Child sin destino/Core/secretos,
  JSON/renderer/layout/SQL/contratos/roles/WRITE intactos, sync compat conservada.
  Receipt plain Lock/Event y ready queued en Qt; misma request/receipt/ID/
  generación/filtro/snapshot antes de claim y os.replace final en Qt. finally
  acknowledge permite cleanup worker aun con error/cierre anidado. Busy slot
  hasta cleanup; no Path huérfano al cancelar delivery. QObject.destroyed usa
  callback solo Event y se desconecta al terminar. Cancel/lease ready120s
  retiran stage antes de claim; tras claim no unlink bajo os.replace.
  **18 nuevas, 670/670 oficiales** fresh Core v7/DB temporal/cleanup PASS;
  **148/148 Windows nativo**, **148/148 Linux vendor** y **148/148 venv tipo
  Jetson**. Cubren IO lento/timer Qt, thread/chunks, estados/cancel/lease,
  short/write/create/rename/delivery/cleanup, sesión/filtro/refresh/hide/close/
  provider tras stage y destrucción durante write o tras ready, nested close.
  Compile/pip/diff PASS; QA perf01-staging fuera Git, fuente a889c3f + mounts
  explícitos, sin red/.env/wheel pinneado. Guía DESKTOP_HISTORY_PDF_STAGING.md;
  módulo nuevo en triggers/ambos jobs CI. No layout/renderer nuevo ni HIL.
  os.replace/guardas/logging siguen Qt y pueden bloquear en disco/red lentos;
  Event entre syscalls no los aborta. Sin timeout universal/fsync ni cleanup
  garantizado ante kill/corte eléctrico; warning tipado, no scan/delete global.
  Datos/JSON/PDF completos siguen en memoria; volumen total/SQL paging/draw
  visible/escrituras de dominio/manuales/aceptación pendientes, no SLA global.
  #27/PERF-01/CTRL-01/OPS-01 abiertos, Web/Mobile sin cambios/Jetson sin acción.
  Publicado con `5031915`: `38325214996` SUCCESS intento 1 ambos jobs,
  528/434 UI/API (1 skip cada uno), ambos 27 media/renders/runtime/artifacts.
  Se detecta pérdida de cobertura ARM, no dar por conservadas las pruebas.
- **CI-03 `1dc30d2` PUBLICADO / COBERTURA RESTAURADA EN CI PROPIA**:
  audit desde SHA confirma que 6b16b41 quitó sensor_read_responsiveness,
  sensor_info_lifecycle, operational_status_views y alert_view del comando
  ARM: 34 pruebas. Suite oficial 670 sí las incluía. Sin rerun del SHA viejo;
  no fallo Qt/OS ni regresión funcional demostrada por esta omisión.
  Lista multilinea restaura TODOS los módulos previos y conserva staging.
  Guarda nueva parsea comandos unittest de ambos jobs (no triggers/comentarios),
  falló antes/pasó después, ampliada también a Avisos en `60f3086`.
  Publicados con `87d78f5`: `38327422582` SUCCESS ambos jobs intento 1,
  guard + cuatro módulos confirmados, 549/489 UI/API (1 skip cada uno),
  runtime/renders/artifacts. Conservar la pérdida histórica y diagnóstico.
- **PERF-01 compact READ `60f3086` PUBLICADO / CI PROPIA VERDE**: nuevo port
  get_history_rows selecciona solo 6 valores/captured_at, cursor tuple7, mismo
  start>=/end</params/ORDER captured_at DESC,batch_id DESC, sin LIMIT/offset.
  API get_snapshots completa intacta; cinco adapters cambian port conservando
  firmas/listas tuple7/strict/fallback/política OS/None/zero/Decimal/microsegundos.
  Conversor verifica ancho/tipo y reutiliza utc_naive_to_local, sin timestamps
  guardados ni dominio WRITE nuevos. Mocks de errores ahora apuntan al port real.
  **13 unit + 2 integration nuevas**, más guarda CI; **685/685 oficiales**
  fresh Core v7/DB temporal/cleanup PASS antes de guarda CI posterior. Integration
  real: compact == full, ties por ID, límites/zero/missing/all-missing y adapter.
  Upgrade v6→v7/fresh/mariadb-check PASS/cleanup en otro contenedor; database/
  DDL/migrations/views sin cambios. **239/239 Windows y 239/239 Linux vendor
  y 239/239 venv tipo Jetson**, incluyendo los tres módulos de sensor/estado;
  final **13/13 Windows packaging/Avisos** y **26/26 cada perfil Linux**
  compact/packaging/Avisos con guarda de los cuatro módulos. Compile/pip/diff PASS.
  Tracemalloc fakecursor 80k: pipeline dict-full→tuple compact peak62.70→19.06
  MiB, todas las filas/7 campos; no RSS/server/red/tiempos/Jetson/SLA reales.
  QA perf01-projection fuera Git, source1dc30d2 + mounts explícitos sin red/
  .env/wheel pinneado. Guía DESKTOP_HISTORY_COMPACT_READ.md; unit/compat en
  ambos jobs, integration solo suite DB aislada; triggers ambos módulos.
  No paginación SQL ni bounded-memory total: periodo/JSON/PDF siguen completos.
  Draw visible/metadata disco/escrituras/manuales/aceptación pendientes;
  #27/PERF-01/CTRL-01/OPS-01 abiertos, no acción Jetson/hardware/DB persistente.
  Publicado con `87d78f5`: `38327422582` SUCCESS ambos jobs intento 1, 13 compact
  + compat, 549/489 UI/API (1 skip cada uno), ambos 27 media/renders/runtime/
  upgrade/remove/artifacts. No cubre el seguimiento local de consumo por bloques.
- **PERF-01 stream READ `dc5c4a2` PUBLICADO / CI PROPIA VERDE**: adapter consume
  stream_history_rows en context manager, un SELECT y cursor tuple/unbuffered,
  fetchmany(512); no lista cruda completa + lista convertida. Contratos públicos
  list/tuple7/get_history_rows raw list/get_snapshots metadata siguen intactos,
  mismos bounds/order/valores/conversión OS. Batch None/malformado/>512 falla;
  error tardío no devuelve prefijo. Iterator cerrado y conexión propia descartada
  en EOF/error/salida; unread_result True evita cursor.close que Pure driver
  rechaza, no drain/reuse/pool/GC finalizer. Error/default/log privado preservados.
  **10 unit + 2 integration nuevas, 698/698 oficiales** fresh Core v7/MariaDB
  temporal/cleanup PASS. DB real: 515 rows y cierre con unread True, desconexión/
  iterator cerrado y nueva lectura completa; mapper falla tras primera fila
  con pendientes, sin datos parciales ni mensaje privado. **251/251 Windows
  nativo**, **251/251 Linux vendor** y **251/251 venv tipo Jetson**; cuatro
  módulos restaurados/guard/Historial/PDF/copies/staging/periodos/visual incluidos.
  Compile/pip/diff PASS; SQL/DDL/migrations/views sin texto nuevo, sin otra suite
  upgrade por este método de consumo (predecesor ya verificó fresh/v6→v7).
  Peak fake80k Python raw materializado→direct batches19.07→11.11 MiB,
  todas las filas; no RSS/server/red/tiempos/SLA/Jetson. QA perf01-stream fuera
  Git, source87d78f5 + mounts explícitos sin red/.env/wheel pinneado. Guía
  DESKTOP_HISTORY_STREAM_READ.md, fuentes primarias Connector/Python verificadas;
  unit ambos jobs/triggers, integration solo suite Core temporal.
  Lista convertida/snapshot/JSON/PDF completos todavía en memoria, no SQL
  paging/bounded-memory end-to-end ni snapshot DB atómico. Hide/refresh cancela
  delivery, no query-kill/SQL abort ni nuevo timeout; slot conservado. Draw Qt/
  metadata disco/escrituras/manuales/aceptación siguen pendientes;
  #27/PERF-01/CTRL-01/OPS-01 abiertos, Web/Mobile sin cambios/Jetson sin acción.
  Publicado con `535464a`: `38330053483` SUCCESS ambos jobs intento 1,
  559/499 UI/API (1 skip cada uno), diez stream ambas arquitecturas y ambos 27
  media/renders/runtime/upgrade/remove/artifacts. No cubre el nuevo ajuste PDF.
- **PERF-01 PDF page-volume `0dc3b51` PUBLICADO / CI PROPIA VERDE**: renderer
  aislado Home ambos roles elimina data=[headers]+rows del periodo completo.
  Slice directo de hasta 23 filas/header por página, índice cero/condiciones <;
  mismo orden/valores/paginación/gráficas/pies/layout/protocolo. Sync writer
  compat intacto. Cinco regresiones propias: límites 0/1/22/23/24/46/47/513,
  referencias/no mutación, 80k fuente virtual solo slices23/no full-copy,
  fallo Table sin save y real0/23/24/46/47 con1/2/3/3/4 páginas.
  **703/703 oficiales** fresh Core v7/MariaDB temporal/cleanup PASS;
  **256/256 Windows nativo, Linux vendor y venv tipo Jetson cada uno**.
  Compile/pip/diff PASS; no SQL nuevo/DB persistente/upgrade adicional.
  QA perf01-page-volume fuera Git, source535464a + mounts sin red/.env/pin;
  habilidad PDF, reporte24 filas/3 páginas byte-identical bajo invariant solo
  QA, Poppler render/inspección de cada página y pypdf filas/headers/pies PASS.
  Baseline full-copy rechazada reproducida; probe cp1252 falló/fijado UTF-8,
  no cambio producción. CI module ambos jobs/triggers; guard ampliada compact/
  stream/page-volume falló omisión ARM inicial/pasó tras añadir al comando.
  Guía DESKTOP_HISTORY_PDF_PAGE_VOLUME.md. No RSS/latencia/ahorro global/SLA;
  lista convertida/snapshot/JSON/payload/ReportLab/PDF final completos aún,
  sin streaming end-to-end/SQL paging/snapshot DB atómico. Draw Qt/metadata/
  rename/logging/escrituras/manuales/aceptación pendientes; #27/PERF-01/CTRL-01/
  OPS-01 abiertos. No Jetson/servidor/hardware/deployment ni cambios Web/Mobile.
  Publicado con `7407771`: `38333106002` SUCCESS ambos jobs intento 1,
  564/504 UI/API (1 skip cada uno), cinco page-volume ambos y ambos 27 media/
  renders/runtime/upgrade/remove/artifacts; no cubre retención/gutter siguientes.
- **PERF-01 frames `dd605e3` PUBLICADO / CI PROPIA VERDE**: _Work descarta callable
  en finally antes de emitir; error/cause/context sin traceback frames, visited
  termina ciclos/nodos compartidos. Conserva objeto/tipo/args/errno/cadenas,
  éxito intacto, callbacks/finished Qt/cancel solo delivery/slot hasta fin.
  Siete regresiones GC desactivado en fixture/weakrefs fallan antes/pasan después,
  incluidos queued sin processEvents/cancel/owner destruido. Fixture teardown
  corregido primero, no GC global en producción. **710/710 oficiales** Core v7/
  MariaDB temporal/cleanup; **417/417 Linux vendor/venv cada uno**. Windows
  416/417: sidebar1.5px único FAIL, no bug de retención, corregido abajo.
  Guía DESKTOP_BACKGROUND_RETENTION.md, fuentes primarias Python3.10; sin SQL,
  dependencias/hardware/DB persistente ni nuevos retries. args/atributos propios
  todavía pueden retener datos; no RSS/latencia/global bounded-memory/SLA.
- **Sidebar gutter `38cfeb8` PUBLICADO / CI PROPIA VERDE**: probe Windows publicado
  7407771 y actual ambos roles/text100/120 idénticos a20/100ms: Qt gutter11
  frente al fijo10, center117/space237 y137/277. No culpar BackgroundCall,
  esperar más o ampliar <=1. Usa margen real/layout y width+16+gutter; sin layout
  inyectado usa0 (primer final falló dos smoke Home, corregido sin quitar tests).
  Una regresión gutters9/11/15 ambos roles; originaltexto100/120 intacta.
  **36/36 finales Windows nativo, Linux vendor y venv tipo Jetson cada uno**,
  responsive/visual/Home/renderer/frames; **11/11 packaging Windows y Linux**.
  710 oficiales anteriores se distinguen, no repetir DB por margen sin SQL.
  Compile/pip/diff PASS; QA source7407771 + mounts sin red/.env/wheel común.
  Guía DESKTOP_SIDEBAR_NATIVE_GUTTER.md; VisualFollowup/Home smoke añadidos ARM,
  triggers/guard real ambos jobs, no pérdida de cobertura. #27/PERF-01 abiertos,
  sin nueva aceptación física/#26 ni cambios Web/Mobile/Jetson/servidor/secretos.
  Publicados con `86100f5`: `38372793520` SUCCESS ambos jobs intento 1,
  572/527 UI/API (1 skip cada uno), siete retención/nueva gutter confirmadas
  ambos y ambos 27 media/renders/runtime/upgrade/remove/artifacts.
- **ERR-04 Mi cuenta `2e5aab1` LOCAL / PUSH PENDIENTE**: auditoría detectó
  SettingsDialog mostrando str(error) para cualquier ValueError, reprodujo
  SQL/correo/clave sintéticos queued con ProfileService real/repo fake ambos
  roles. Helper allowlist seis ValueError fijos; fallback guardado no confirmado,
  log solo operación update_profile/tipo/outcome, sin texto/frames/campos.
  Validación local/actor/CRUD/transacción/writer ya async/éxito/retry explícito
  intactos, no WRITE transfer/retry automático/rollback/ACK fingido. Cinco nuevas,
  **716/716 oficiales** Core v7/MariaDB temporal/cleanup PASS; **116/116 Windows
  nativo, Linux vendor y venv tipo Jetson cada uno**. Incluyen frames/gutter
  publicados, identidad/Preferencias/visual/Home/guard. Compile/pip/diff PASS;
  SQL/deps sin cambios, no upgrades repetidos por presentación. QA profile-boundary
  fuera Git/source86100f5 + mounts sin red/.env/wheel común. Módulo ambos jobs/
  triggers/guard; DESKTOP_PROFILE_ERROR_BOUNDARY.md. No nueva garantía de sesión/
  lifecycle ni saneamiento universal de Preferencias; READ cuenta intacta.
  #27/PERF-01/CTRL-01/OPS-01 abiertos, Web/Mobile sin cambios, sin acción Jetson/
  hardware/servidor/DB persistente/secretos/deployment.
- **CI Linux `38104538905` SUCCESS** sobre `dda4fd1`: amd64 92 UI/API (1 skip
  OpenAPI sin Web) + 27 media/controller; ARM64 42 API/frontera (1 mismo skip)
  + 27 media/controller. H.264/VP8 sintéticos pasan en ambos runners. No JetPack/HIL.
- Transversal `38104538873` FAILURE: 275 pruebas Desktop, 1 error porque el
  checkout Web fijo era anterior a las rutas cámara; Edge 183 (4 skips) y peer
  Firmware 2 sin errores antes. El fix `a87724a` pasa **13/13 focales**, incluyendo el contrato
  leído desde el SHA pinneado, y los mirrors pasan byte a byte (28 operaciones
  Mobile). La repetición **38105257873 SUCCESS**, sobre `b1242db`, confirma
  mirrors, simulación contractual (7 pasos), Edge 183 (4 skips), Firmware peer 2,
  Desktop 276 (2 skips de codecs opcionales), Web 84 focales (1617 assertions),
  Android build y ecosistema (6 pasos). Los codecs los verifica la CI Linux
  separada; no convertir skips del spine ni simulación en vídeo físico.
- **HISTÓRICO CAM-03 Web `4f24b43`, BACKEND CI VERDE / FRONTEND AUDIT FAILURE**: verificador
  `scripts/verify-web.ps1 -SkipInstall` PASS, sintaxis 302 archivos PHP,
  **223/223 Laravel (2440 assertions)** con SQLite en memoria, **13/13 Node**,
  Vite build y locks sin cambios. Guarda HTTPS/mismo origen para POST/DELETE,
  Location adversarial, sin redirects/cookies/referrer, SDP acotado y timeout,
  CSP solo SCADA, generación/TTL/cleanup tardío y LIVE solo al reproducir.
  Ver `Web/docs/WB_009_CAMERA_MEDIA_HARDENING.md`. No API/SQL/scope incompatible
  ni DB persistente modificados. CI `38106924831` no ejecutó build/Node por audit.
- **CAM-03 Mobile `7edf927`, PUBLICADO / CI `38107521544` SUCCESS**: **12/12 Node**
  ejecutan el script exacto de la plantilla Kotlin con DOM/peer/fetch/timers
  sintéticos. HTTPS/origen/Location confinado, sin redirects/cookies/referrer,
  SDP/timeout, generación/TTL/teardown tardío y playing, conservando CSP.
  Policy nativa y parser API rechazan URL/token inválidos antes de Compose;
  JSON embebido escapa delimitadores HTML. Se añaden 6 JVM (82 @Test en source);
  testDebugUnitTest/lintDebug/assembleDebug pasan en CI, BUILD SUCCESSFUL.
  Verificador local sigue detenido por JDK ausente; no build local ni WebView
  físico. Avisos de Actions Node20 y próximo runner Ubuntu quedan en CI-01. Ver
  `Mobile/docs/MB_009_CAMERA_MEDIA_HARDENING.md`. Mirrors canónicos PASS (28
  operaciones), sin cambio de API/SQL ni credenciales/hardware.
- **HISTÓRICO SEC-WEB-01 / Web `20f6f97`, CI AUDIT BLOQUEADO**: lock reproducible con npm ci, build
  y 13/13 Node verdes; assets idénticos. Parche concurrently 9.2.5 → shell-quote
  1.12.0 y source-map-js 1.2.2 elimina esos dos avisos, sin upgrade mayor.
  Audit aún falla con 7 entradas (5 high, 2 moderate), cadena Tailwind 3/braces
  sin parche + selector-parser antiguo. No aplicar audit fix --force (Tailwind
  4) ni overrides mayores ciegos; requiere corte propietario de diseño/decisión
  y regresión visual. Ver `Web/docs/FRONTEND_DEPENDENCY_AUDIT_20261010.md`.
- **DEC-081 Accepted / Web `c5c7b8d` PUBLICADO / CI `38115890458` SUCCESS**: Tailwind
  4.3.3 + plugin Vite/forms 0.5.11, solo Web. Preserva paleta v3, Figtree,
  selector .dark, controles y cascada especificidad/orden con adaptador build.
  27 templates solo equivalencias de clases + leading responsive de landing;
  auditoría de contenido completo confirma sin lógica PHP/JS/rutas/permisos
  cambiados. JS bundle igual; CSS v3 sustituido por v4 + manifest coherente.
  **npm ci/audit 0/build PASS; 223 Laravel (2440 assertions), 13 Node cámara y
  7 Node estilos PASS**. Verificador canónico completo PASS, 305 PHP válidos,
  locks sin mutar durante ejecución. Mirrors canónicos PASS (28 operaciones).
  40 pares UI sintéticos, 10 Blade × claro/oscuro × 1280×800/390×844: colores,
  fuentes, headings/geometría redondeada/overflow coinciden 40/40. Regresión
  inicial de precedencia CSS fue reproducida y corregida, no aceptada por build.
  Screenshots/JSON fuera de Git en `.hydrobox-review-20261010/web-tailwind4/`;
  server estático temporal cerrado. No charts interactivos, modales/Chatify
  activos, píxel perfecto integral, Firefox/Safari físicos ni hardware probados.
  Ver `Web/docs/FRONTEND_TAILWIND4_IMPLEMENTATION.md`. Mínimos Web aceptados
  Chrome/Chromium 111+, Firefox 128+, Safari 16.4+; API/DB/Desktop/Mobile intactos.
- **Corte propietario remoto confirmado**: Web `38115890458` backend/frontend
  SUCCESS, Composer audit sin avisos, 223 Laravel/2440 assertions, npm audit 0,
  Vite y 13 Node cámara + 7 estilos. Mobile `38107521544` mantiene su SUCCESS.
  **6/6 tests de contratos/pins locales**, incluida comparación byte a byte
  de manifests extraídos de los SHA nuevos; harness `-ContractsOnly` PASS con
  cuatro comprobaciones canónicas/28 operaciones y evidencia fuera de Git.
  No suite DB repetida, build Android local ni spine completo nuevo ejecutados.
- Diferencia CSS CI/local investigada con tres builds efímeros Linux/Node 22:
  frontend CI sin Composer omite seis utilities vendor no usadas por Blade/JS,
  sin cambios de declaraciones compartidas. Con vistas vendor iguales, CSS
  Linux/Windows byte-idéntico; no regresión ni motivo para rediseño. Ver Web
  `FRONTEND_TAILWIND4_IMPLEMENTATION.md`. Contenedores terminados/removidos.
- **275/275 Python** finales con MariaDB temporal, Core v7 y cleanup, con fuentes
  Windows disponibles. **75/75** focales Windows tras mover construcción/TLS del
  receptor al worker. Linux amd64 aislado sin red externa: 77 ejecutadas,
  **76 correctas + 1 skip** OpenAPI sin Web montado. H.264 y VP8 cifrados entre
  peers loopback sintéticos, sin dispositivo/API/relay reales.
- Extra media: 13 dependencias fijadas, resolución binary-only Windows/Linux
  amd64/ARM64 OK, instalación venv Windows + pip check correctos, pip-audit sin
  vulnerabilidades conocidas. No garantiza seguridad integral de codec/OS ni
  rendimiento Jetson. GLib/Fontconfig/FreeType faltantes en Linux mínimo quedaron
  declarados para `.deb` amd64; no se modificó el OS/paquetes del host.
- Login/preview/fullscreen sintéticos de ambos roles revisados en
  `.hydrobox-review-20261010/camera-receiver-ui-final/`, fuera de Git. El script
  comprueba que existan fuentes; no aceptar renders sin texto como QA.
- CI publicada `38099983599` acabó FAILURE solo por ARM64/Python sin Qt apt;
  amd64 SUCCESS. Fix y tests opcionales nuevos preparados en ambos jobs;
  corregido y confirmado en `38104538905`. No declarar release listo.
- **246/246 Python** del corte cámara: suite oficial con MariaDB temporal,
  fresh Core v7 y cleanup confirmado. **67/67** focales UI/API; revalidación
  final de API/frontera física **41/41**, compilación, pip check y diff check OK.
  Incluye 39 tests nuevos; el cross-repo OpenAPI pasa en este workspace y tiene
  skip explícito en checkout Desktop aislado. No equivale a API/TLS/relay ni
  vídeo reales. Publicado hasta `d697c7d`; resultado CI actualizado arriba.
- **207/207 Python** contra MariaDB temporal en el corte local HD-022, fresh
  Core v7 y cleanup OK.
- **42/42 SQL** y upgrades v2→v3→v4→v5→v6→v7 en la validación anterior;
  no se modificó SQL en esta revisión.
- Primera revisión: **43 pruebas focales Windows** y **22 Linux**; ajuste sidebar:
  **10/10 Windows y Linux**. Compilación, pip check y diff check correctos.
- Renders de páginas reales con repositorios simulados, registros y modales en
  los cuatro perfiles; Windows Qt windows y Linux offscreen revisados.
  El manifiesto registra viewport/DPR efectivo y clasificación; no equivale a
  aceptación sobre monitor/compositor/JetPack físico.
- CI Linux ampliada para tests/renders; las iteraciones iniciales no se
  publicaron hasta la aceptación. El cierre #26 tiene CI verde abajo.
- Segunda revisión: **21/21 focales Linux**, regressions de ambos roles y
  fuentes 90/100/110/120 %. Benchmark UI simulado Qt Windows: mediana 14.81 ms
  Admin / 19.23 ms Trabajador; máximo 33.53 / 27.67 ms. No mide DB/red/Jetson
  reales ni significa que todos los flujos sean asíncronos.
- Tercera revisión: **23/23 focales Windows/offscreen y Linux/offscreen**.
  Windows Qt windows: ambos roles en los cuatro viewports con DPR efectivo
  1.25 del host; Linux contenedor: ambos roles, viewport 1536×864 y escala 1.25.
  Fixtures con seis hortalizas/rangos, detalles abiertos y órdenes sent sin ACK.
  Ver manifiestos locales y límites en `DESKTOP_VISUAL_ROUND3.md`.
- Ajuste de tamaños: **23/23 focales Windows/offscreen** y ocho capturas Qt
  Windows de Inicio (cuatro viewports, ambos roles). Sin scroll extra en los
  perfiles normales. No se repitió la suite DB ni Linux en este cambio de layout;
  sus resultados anteriores permanecen históricos, no evidencia nueva.
- Preferencias: **31/31 focales Windows y Linux/offscreen**, ambos roles,
  tres paletas y fuente 120 %. Capturas de ambos tabs/Home revisadas; ver
  `DESKTOP_PREFERENCES.md`. Confirmación de sesión, errores/rollback y reintento.
- DB DEV local fue actualizada v4→v7 el 2026-09-27; no se volvió a modificar
  durante esta tarea. No usar `hydrophonic_sys` para pruebas.
- Corte visual aceptado `911fb7f`: **35/35 focales Windows/offscreen**, compilación y
  diff check. Renders Windows de ambos roles; tests de colores en tres paletas.
  Publicado junto con checkpoints en `0dc2fd1`; CI `38088172455` SUCCESS amd64/
  arm64, 46/46 UI del paquete instalado y 11 de scripts/entorno. No es prueba
  física Jetson ni deployment.
- ERR-01 `a01b578`: 4 regresiones de diagnóstico seguro; suite total 207/207,
  compileall, pip check y diff check OK. No se cambió SQL/DB persistente ni se
  ejecutó SQL nuevo. Ya publicado hasta `d697c7d`; CI del corte arriba.

## Contexto de ecosistema que sigue vigente

El usuario prepara una computadora propia como alternativa de servidor,
aproximadamente para evaluar en una semana, **no elegida ni desplegada aún**.
Si no resulta adecuada se conserva el servidor universitario. Ver nueva sección
`DEPLOYMENT_READINESS.md`: CPU/RAM/disco/OS/red/capacidad por confirmar; TLS,
ACL, relay, backups y gates se mantienen. La disponibilidad de red externa
no se presume por probar en LAN. No hay automatización ni deployment programado.
Cuando haga falta intervenir Jetson, entregar al usuario pasos concretos con
preflight/salida esperada/rollback; no necesita actuar en ella en este corte.

Core v7; Edge moderno y firmware host simulado; serial/GPIO/PoolKit/cámara física
retirados del Desktop. `desired != reported`, `sent != ACK`; ninguna
dosificación se registra aplicada por un clic. Web/Mobile usan los contratos
versionados ya publicados. `DEC-074` mantiene WebRTC WHIP/WHEP con sesiones
efímeras y relay universitario. Desktop ya tiene receiver WHEP opcional local,
conectado a UI. Core login/offline no cambió, Qt5 conservado; extra media instalado
solo en venv/test container y resuelto para tres targets. No acredita JetPack,
relay físico, NAT/TURN ni captura. El bearer humano conserva scopes generales
del rol API; el cliente limita sus operaciones a cámara/auth/me, no fabrica un
token server-side solo cámara. Grant media separado y sin persistencia.
Captura/encoder, relay/TURN, servidor, PKI, wiring/calibración/HIL y deployment
reales permanecen bajo sus gates. ML sigue después de operación/dataset fiable.

## Cierre confirmado

`76f3302` publicado y CI `38085836723` SUCCESS en amd64/arm64. El paquete
amd64 pasó 43/43 tests UI y 11 de scripts/entorno; instalación/upgrade/remove,
runtime y artifacts verificados. Suite Python local: 200/200 con MariaDB
temporal aislada y cleanup. #26 CLOSED / COMPLETED en GitHub, con DEC-079.
El aviso Node 20 del uploader es deuda no bloqueante para inventario #27.

## Siguiente acción EXACTA

Vigente2026-10-24: base93f959b PUBLICADA encc7eda1; CI propia40079357703 pasa
verificaciones ecosystem, falla exclusivamente uploader/cuota, no verde integral.
Canal/CLI administrativos097d9a2 LOCAL probados (Edge353 Windows/Linux), sin
activar configuración/servicios ni credenciales Jetson. Push nuevo requiere
autorización. Después auditar registro aditivo de intenciones locales antes de
resultados Sync, sin reejecución ni nuevo contrato incompatible implícito. No
repetir herramienta sudo ni activar hardware/provisión reales. WRITE exige
registro aditivo de intención antes de resultados Sync; preview cámara local,
calendario/headless, auditoría/manuales y aceptación A13–A18 siguen pendientes.
Las instrucciones históricas inferiores no sustituyen este siguiente paso.

Antes de reanudar implementación, conservar el alcance offline OBLIGATORIO de
DEC-088 / DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md en esta misma #27. El acceso
local de recuperación es excepción explícita/limitada, no otro login cotidiano,
credencial universal ni permiso para fallback Core implícito. Concretar contrato,
seguridad y arbitraje del canal local antes de cablear el root definitivo;
cubrir A13–A18 antes del cierre. No confundir la aceptación de este requisito
con autorización general de pushes futuros. Web0fda12f y Desktopb6d3083/99eb7e7
ya se publicaron por autorización posterior; no repetir ese gate.

Vigente2026-10-20: B YA ACEPTADA (DEC-086), no volver a pedir A/B. Web874339c y
Desktop7e309aa/f300aeb YA publicados. Limpieza95 .deb/6.72GB autorizada y cumplida;
94 artifacts restantes intactos,6 paquetes de los3 últimos runs verdes y todas
las capturas/evidencias conservados. No repetir borrado ni ampliar targets.
Propia CI39493320734 FAILURE ambos intento1 por cuota todavía rechazada tras limpieza:
1646/1601 UI/API PASS (6 skips OpenAPI/job), scripts26 amd64, media27 ARM64 PASS,
media amd64 SKIPPED tras uploader. GitHub indica recálculo6–12h; no garantía
inmediata ni CI verde. No desactivar uploader ni repetir runs a ciegas. Verificar
una CI nueva/rerun cuando cuota permita subida, incluyendo pasos omitidos;
no es necesario repetir además a58ef69 si la candidata posterior cubre todo.
d36da49/c558d5d YA publicados por autorización; propia CI39495437655 FAILURE
ambos intento1 por cuota uploader, UI/API1670/1625 PASS (7 skips OpenAPI/job),
scripts27 amd64/media27 ARM64 PASS; media amd64 SKIPPED tras uploader. No CI
verde integral ni nuevos borrados/reruns. Consumidor WRITE preparado: create
pausado/version1, PATCH If-Match/version+1,412 explícito, resultado incierto y
GET automático separado sin retry.410 focalizadas Windows/Linux y6 Laravel PASS.
Controller76539fb/053f828 YA publicados por autorización. Propia CI39500819490
FAILURE ambos intento1 por cuota uploader,1689/1644 UI/API PASS (7 skips
OpenAPI/job), scripts28 amd64/media27 ARM64 PASS; media amd64 SKIPPED. No nuevos
borrados/reruns ni CI verde. Vista/editor API f6fa780/26529ea YA publicados por
autorización; propia CI39509710857 FAILURE ambos por cuota uploader,1708/1663
UI/API PASS (7 skips/job), scripts29 amd64/media27 ARM64 PASS; media amd64
SKIPPED. Web2256351 + Desktop5135638/bf3ab65 YA publicados por autorización:
CI Web39512254928 backend SUCCESS262/2736, frontend FAILURE npm audit2 high;
Desktop39512267271 FAILURE cuota uploader,1721/1676 UI/API PASS (8 skips/job),
scripts30 amd64/media27 ARM64 PASS; media amd64 SKIPPED. No CI verde global.
Webbc289da YA publicado; CI39569533585 SUCCESS backend/frontend intento1,
262 Laravel/2736 aserciones,20 Node/audits/build PASS. Desktop88a370c/4d38cd9
YA publicados; modal historial API global/por UUID
fuera de Qt, límite previo200 explícito, refresco/recovery por timer15s existente;
480 focalizadas Windows/Linux y62 finales PASS. Propia CI39569554043 FAILURE
ambos cuota uploader:1733/1688 UI/API PASS (8 skips/job), scripts30 amd64/media27
ARM64 PASS; media amd64 SKIPPED. No repetir borrado/rerun ni declarar verde.
3f86568 publicado cona2c05eb conecta duplicación pausada/eliminación versionada mediante API
existente y writer/controller/confirmación, sin activar ejecución;496 focalizadas
Windows/Linux, compile7/pip check/diff PASS. Push autorizado cumplido;
propia CI39631658185 sobrea2c05eb FAILURE ambos intento1 por cuota uploader:
1741/1696 UI/API ejecutadas PASS+8 omitidas/job, scripts30 amd64/media27 ARM64
PASS; media amd64 SKIPPED tras uploader, no CI integral verde. Sin nuevos borrados/reruns.
Alcance pausado confirmado por el usuario y checkpointeca5d69 YA publicado;
sin CI propia nueva por paths documentales, no atribuirle un verde de runtime.
Web0fda12f publicado completa5 endpoints humanos/OpenAPI sin modificar contratos
previos/manifest Mobile/feed Edge.297 Laravel/2965 aserciones memoria y3 Core
MariaDB reales25 aserciones PASS, precisión/CHECK/espera lock y412 observados;
48 finales/PHP-l8/Pint/diff PASS. No cambios persistentes ni UI/Main nuevos.
Push autorizado cumplido Web0fda12f/Desktopb6d3083/99eb7e7. Propia CI Web39658334073
SUCCESS backend/frontend intento1; Desktop docs-only sin run nuevo. Consumidor
Smart Rules b8ffcbf publicado con7f58485: MISMA APIHumanSession/contrato humano, UUID/version/
Decimal, sin IDs/DB/fallback/credencial Edge ni WRITE retry;387 Windows/Linux
PASS en su corte. Propia CI39664964900 FAILURE ambos intento1 SOLO cuota uploader,
UI/API1781/1736 enumeradas,9 omitidas/job (1772/1727 ejecutadas PASS),31 scripts
amd64/media27 ARM64 PASS; media amd64 SKIPPED. Sin nuevo borrado/rerun ni verde
integral. Preparación posterior6e685ea publicada con3e9efe6 comparte lifecycle del controller
existente y añade fuente de Reglas/catálogos:32 nuevas+guarda CI,455 focalizadas
Windows/Linux PASS en su corte. Propia CI39689732207 FAILURE ambos intento1 SOLO
cuota uploader,1804/1759 UI/API ejecutadas PASS+9 omitidas/job;32 casos nuevos
por job/scripts32 amd64/media27 ARM64 PASS, media amd64 SKIPPED. No rerun/borrado.
Wiring opcional LOCALe7c90a5 de lista/editor terminado y477 Windows/Linux PASS;
no otro owner/cache/spool/timer ni dependencia de Actualizar. Solicitar NUEVO
push Desktop de e7c90a5 y continuidad, verificar CI propia; después auditar
Avisos (lectura y ACK humano) con misma sesión API y rutas Core restantes. No activar Main
ni mutaciones de reglas activas. Cuentas/root/autoridad/aceptación pendientes.
Acción de ejecución y UUID, no nombre/versión históricos inventados ni acción actual.
No declarar «sin ejecuciones» filtrando solo una página global; no introducir
cache/spool/pager/arquitectura nueva, ejecución/ACK ni activar Main.
Listado UI ya recorre cursores completos en worker, conteos consultados no
atómicos; no backend agregado nuevo por este slice. Wiring Main de Smart Rules,
activación/Edge/scheduler siguen pendientes; duplicar/delete publicados, CI arriba.
No habilitar horarios ni activar Main por inferencia. No reutilizar feed sync
de dispositivo como CRUD humano ni inventar equivalencia entre modelos.
Actuadores/modal dosis YA admiten writer opcional probado, misma sesión/source,
sin DB/gateway/actor Core ni WRITE retry/ml→tiempo. Sin writer siguen lectura.
Vigencia manual5min coincide con Web auditado. No rehacer controller/consumer
ni activar Main/hardware: barrera global/API root aún pendiente. Lecturas
Actuadores/características ya admiten API por inyección explícita, como monitoreo/selección;
Main aún NO la suministra: falta cubrir rutas de dominio antes de activar el
root global. Sin nueva arquitectura/pager/cache ni refresco exclusivamente
manual. Cámara compartida en Main, wiring global de control y autoridad OFF/scheduler
siguen pendientes/gated. La deuda del feed
readings=[] sigue visible antes de migrar Historial/PDF. Selección preparada sobre
POST atómico+GET, no rehacer como PATCH+POST ni agregar retries de WRITE.
No conectar APIPrincipal al setter numérico Core ni activar Main con rutas
alcanzables todavía incompatibles; no segundo login/cuenta/API ni cache/spool.
Seguir el alcance finito de DESKTOP_API_IDENTITY_MIGRATION.md: ports restantes,
usuarios/perfil/reset aditivos, Main/cámara con una instancia y aceptación.
No habilitar control físico ni resolver OFF/scheduler/ambigüedad por inferencia;
no retry de WRITE ni ACK inventado. Mantener matriz/manuales/aceptación visibles.
DEPLOYMENT_READINESS contiene datos recibidos/requisito de acceso; comprobar
versión DB mantenida y runbooks antes de #28, sin despliegue/hardware real.
DEC-085 retirada; NO spool/cache/pager ni congelación manual. #27 abierta.

### Historial de instrucciones sustituidas (no volver a ejecutarlas)

En su corte: push c6b24cb/2474542/1add2a9 cumplido; CI38976160243 SUCCESS ambos
intento1,871/826 UI/API (1 skip por job),17 dosis/1 retenida catálogo/23 delete
confirmadas ambos;15 scripts/ambos27 media/runtime/renders/artifacts verdes.
Conservar fallo38973294768 y su causa CI-06; sin rerun.
Push d242de9/673dbc0 cumplido; propia CI38979082421 SUCCESS ambos intento1:
890/845 UI/API (1 skip por job),19 toggle/17 dosis/1 retenida catálogo/23 delete
ambas;15 scripts y ambos27 media/runtime/renders/artifacts verdes, sin rerun.
Push1520256/e17843a cumplido y DEC-082 aceptada por el usuario tras pregunta
explícita de política+push. No repetir gate funcional ya aceptado. Ese checkpoint
no disparó CI Linux por paths; no atribuirle jobs viejos.
Push6b397f6/b887f88 cumplido: CI39002637323 SUCCESS ambos intento1,920/875
UI/API (1 skip por job),30 owner confirmadas en ambos;15 scripts/27 media/
runtime/renders/artifacts verdes, sin rerun. No acredita bridge nuevo.
Push94e299e/8749972 cumplido: CI39004595764 SUCCESS ambos intento1,945/900
UI/API (1 skip por job),25 bridge confirmadas ambas;15 scripts/ambos27 media/
runtime/renders/artifacts PASS. No acredita preparación posterior.
c18e01e + e088c52 + c5edb3d publicados por autorización; CI39006924900 SUCCESS
ambos intento1,961/916 UI/API (1 skip cada uno),15 preparatorias/14 Summary
confirmadas ambas y cobertura anterior/guard/scripts/runtime/renders/27 media/
artifacts verdes. Sin rerun. Cinco Core DB solo locales, no atribuirles CI Linux.
1108 oficiales/cleanup y173 finales por perfil pertenecen a ese corte previo.
No usar39004595764 como evidencia de preparación ni39006924900 como CI de
los ocho tests nuevos de telemetría.
Push2c50a7e/11bc3da cumplido; propia CI39011160167 SUCCESS ambos intento1,
969/924 UI/API (1 skip cada uno),ocho caracterizaciones/15 preparatorias/14
Summary confirmadas ambas y resto del pipeline verde. Usuario aceptó DEC-083
tras explicación: no repetir gate funcional ni considerarlo autorización de
pushes nuevos. Inbox c61c982 publicado con b5a282b, propia CI39084202831
SUCCESS ambos intento1,994/949 UI/API (1 skip cada uno),25 inbox/8 contrato/
15 preparación/14 Summary/25 bridge/30 owner ambas; scripts/27 media/runtime/
renders/artifacts PASS. Dos Core DB solo locales. No usar39011160167 como CI
del inbox ni39084202831 como CI de la nueva extensión Qt.
fbbacce publicado con bdde06a; propia CI39086084333 SUCCESS ambos intento1,
1019/974 UI/API (1 skip por job),25 telemetry_bridge/25 inbox/25 bridge/30 owner/
15 preparación/14 Summary ambas y resto del pipeline verde. No acredita lo nuevo.
Controller63188e8 publicado con2e37b4d; propia CI39087140651 SUCCESS ambos
intento1,1054/1009 UI/API (1 skip por job),29 controller/6 READ y módulos previos
confirmados ambas, resto del pipeline y tres artifacts verdes. Core solo local.
Wiring conjunto4ed09a8 publicado con28b56be, propia CI39089540692 SUCCESS ambos
intento1:1081/1036 UI/API (1 skip por job),27 activas y cobertura previa confirmadas,
resto del pipeline verde. No rehacerlo ni atribuirle cambios posteriores.
Diagnóstico e9f344a publicado cona38b2ab; propia CI39107628390 SUCCESS ambos
intento1:1089/1044 UI/API (1 skip por job),8 runtime y resto del pipeline verde.
Preparación posterior aislada de tick de avisos: DESKTOP_ALERT_TICK_PREPARATION.md.
Código f8aa729 +fix test-only CI-07 20dd1b3 publicados condd926e4; propia
CI39109315217 SUCCESS ambos intento1,1114/1069 UI/API,24 controller/8 runtime/9
UserRead/27 activas y pipeline previo conservado. Wiring conjunto LOCAL ya
selecciona owner en Main, lease común con ACK y espera control/READ Y avisos en
cierre normal/fallback/finally. No reimplementarlo. Fuente/tests congelados y
evidencia final en el bloque actual/DESKTOP_ALERT_RUNTIME_WIRING.md.
Wiring9a23814 publicado conefe8bfa, propia CI39112802554 SUCCESS ambos intento1,
1134/1089 UI/API y20 activas/cobertura previa/pipeline conservados. ACK humano
worker implementado después y ahora publicado; no repetir el wiring ni su push.
ACK e22e0f9/77e785b ya publicado: propia CI39144022656 SUCCESS ambos intento1,
27 alert_review/20 application_alerts y cobertura previa/pipeline confirmados.
Auditoría residual publicada7387481; dibujo70ab7c3/2d8ce87 publicado/verificado
por propia CI39147802369 SUCCESS ambos intento1. No volver a pedir ese push ni
rehacer dibujo/PDF/READ ya migrados. Ver bloque actual.
DEC-084 Accepted: job puro af9cb77 publicado con0119da5/cac269b, CI39150496148
verde ambos intento1. Coordinador LOCAL/AISLADO posterior en
DESKTOP_HISTORY_PDF_CONTROLLER.md. Código92a0fb0 revisado/commit local, pedir
NUEVO push con el checkpoint de continuidad;
tras propia CI, Main/Home/HistoryView/selector/admisión/cierre conjunto con pruebas.
No rehacer preparación/render/PDF
ya existentes, ni atribuir single-flight global o barrera PDF a este job aislado.
No widgets en worker, control/avisos duplicados o cancelación ficticia de syscall.
Aceptación de política no autoriza push nuevo.
#27/Fase31 OPEN; no otra issue/fase, SQL paging/volumen/fases32–34 siguen abiertos.
La integración conjunta ya existe publicada: no reimplementar el owner ni
restaurar gateway Qt/doble engine. Revisar admisión/presentación, cobertura de
cierre normal/fallback y trabajo Qt residual con evidencia antes de declarar
rendimiento integral completado. Conservar espera hasta shutdown_ready, tokens,
READ global y contadores finales bridge.telemetry.state aun sin usuario.
Conservar contadores absolutos/baseline y coalescing POST ingestión; no descartar
admitidos. DESKTOP_CONTROL_CONTROLLER.md y DESKTOP_CONTROL_RUNTIME.md. Wiring
CONJUNTO de manual/dosis/recovery/tick/SAFE_OFF/telemetría/close sin compartir
gateway Qt/owner ni doble engine ya implementado y publicado. Conservar
Qt5/SQL/contratos; solo simulación, Fase31/#27 sigue OPEN. El bridge aislado ya
transporta cache de telemetría, NO acredita autorización/latencia integral real.
Ver DESKTOP_CONTROL_EXECUTION_DESIGN.md; otros gates siguen vigentes. Preservar
actor/intent/UUID/persistencia/tracking y resultado ambiguo antes de mover WRITE. No implementar
transporte real ni operar bombas. No inicia/cierra otra issue; control físico
separado, sin mover
lo físico de golpe ni cambiar actor/transacción/retry/desired-reported/sent-ACK.
Conservar frontera aceptación/cierre/resultado ambiguo y deuda. El historial
inferior no autoriza republicar commits viejos ni rehacer slices publicados.

Las prioridades históricas inferiores ya se publicaron como documenta el estado
superior; no son solicitudes de push vigentes ni autorizan rehacer trabajo.

1. El commit/push previo solicitado está cumplido: `911fb7f`, `bc6cc9e` y
   `0dc2fd1` en origin, CI verde. #26 conserva su cierre histórico.
2. Publicaciones autorizadas Web `c5c7b8d`/`248985d` y Desktop
   `b9fbeca`/`1fa25e6` cumplidas. Web `38115890458` y `38116395335` SUCCESS.
   Run conjunto `38116391101` SUCCESS y artifact inspeccionado. Verifica refs:
   Web `c5c7b8d8d075475720056ea35e9263bb27b86c73`, Mobile
   `7edf927acb14156d0e6e8127186dedaebd571511` (código con CI propietaria verde,
   no el checkpoint documental posterior). Inspeccionar resultado/evidencia;
   no mezclar el spine histórico con este corte ni omitir checks. No
   cerrar #27 ni pedir credenciales/instalar OS para «mostrar vídeo» por ahora.
   Una prueba real requiere resolver OPS-01 y sus gates de infraestructura/HIL.
3. Push autorizado `e56dae9`/`88874c7` cumplido, Linux `38119646178` SUCCESS.
   Push autorizado `614b6a6`/`88a2533` cumplido: `38121107833` SUCCESS ambos
   jobs con 35 regresiones. Push autorizado `411918b`/`12c45ea` cumplido,
   Linux `38170104376` SUCCESS con identidad en ambos runners.
   Push autorizado `f261f39`/`769080b` cumplido: Linux `38172760558` intento 2
   SUCCESS; primer SIGSEGV de renderer se conserva como CI-02, no fix demostrado.
   Push autorizado `fd2bc51`/`a8b24cb` cumplido, `38174275713` SUCCESS ambos
   jobs primer intento. Push autorizado `aa0c326`/`835d59a` cumplido:
   `38176226791` SUCCESS ambos jobs, primer intento. Push autorizado
   `087d16d`/`0a8d90c` cumplido: `38178177732` FAILURE amd64 en salida del
   renderer, ARM64 SUCCESS, stack conservado. No rerun. Push autorizado
   `219a8a9`/`a2dd80c`/`03d6d1b` cumplido: `38179656840` SUCCESS ambos jobs,
   primer intento, 16 Cultivos/2 lifecycle/renders/codecs/artifacts verificados.
   Push autorizado `5d4319b`/`14b8dbb` cumplido: `38195887145` SUCCESS ambos
   jobs primer intento, 266/206 UI/API (1 skip por runner), 13 Inicio, 27 media
   por arquitectura/renders/runtime/artifacts. Push autorizado
   `e49a67c`/`cd13bbc` cumplido: `38200350594` SUCCESS ambos jobs primer intento,
   284/224 UI/API (1 skip por runner), 16 Avisos + 2 legacy, 27 media por
   arquitectura/renders/runtime/artifacts. Push autorizado `bb67569`/`a7537d3`
   cumplido: `38202311514` SUCCESS ambos jobs primer intento, 304/244 UI/API
   (1 skip por runner), 16 Sensores/4 OperationalStatusView, 27 media por
   arquitectura/renders/runtime/artifacts. Push autorizado `394f17b`/`dc15548`
   cumplido: `38207086514` SUCCESS ambos jobs, primer intento, 316/256 UI/API
   (1 skip por runner), 12 Características y ambos 27 media/renders/runtime/artifacts.
   Push autorizado `be21198`/`b69ee14` cumplido: `38211588255` SUCCESS ambos
   jobs primer intento, 335/275 UI/API (1 skip por runner), 19 lectores y ambos
   27 media/controller, renders/runtime/artifacts. Push autorizado
   `912b7c0`/`262a3af` cumplido: `38217592720` SUCCESS ambos jobs primer intento,
   354/294 UI/API (1 skip por runner), 19 modales y ambos 27 media/controller,
   renders/runtime/artifacts. Push autorizado `d686ebb`/`aab4834` cumplido:
   `38222219355` SUCCESS ambos jobs primer intento, 371/311 UI/API (1 skip por
   runner), 17 catálogos y ambos 27 media/controller/renders/runtime/artifacts.
   Push autorizado `ce582e6`/`81ce1ba` cumplido: `38225873712` SUCCESS ambos
   jobs primer intento; 389/329 UI/API (1 skip cada uno), 18 historial y ambos
   27 media/controller/renders/runtime/artifacts. Push autorizado `8a6e596`/
   `34e3bf9` cumplido: `38284259117` SUCCESS ambos jobs primer intento, 416/356
   UI/API (1 skip cada uno), 21 horarios/6 calendario/import vendor y ambos
   27 media/renders/runtime/artifacts. Push autorizado `1e526d8`/`3cfc6a6`
   cumplido: `38292151664` SUCCESS ambos jobs intento 1, 443/383 UI/API
   (1 skip cada uno), 27 periodos y ambos 27 media/renders/runtime/artifacts.
   Push autorizado `66bc6b0`/`3eb2b02` cumplido, `38297903083` SUCCESS ambos
   jobs intento 1: 465/405 UI/API (1 skip cada uno), 22 READ Historial,
   ambos 27 media/renders/runtime/artifacts. Push `b692c06`/`761c33d` cumplido:
   `38303472107` SUCCESS ambos jobs intento 1, 480/420 UI/API (1 skip cada uno),
   15 PDF y ambos 27 media/renders/runtime/artifacts. Push `54aaea8`/`be71f56`
   cumplido: `38320960352` SUCCESS ambos jobs intento 1, 496/436 UI/API
   (1 skip cada uno), 15 gráficas/16 PDF y ambos 27 media/renders/runtime/
   artifacts. Push `7aa6a55`/`a889c3f` cumplido: `38323036901` SUCCESS ambos
   jobs intento 1, 510/450 UI/API (1 skip cada uno), 14 copias y ambos 27 media/
   renders/runtime/artifacts. Push `6b16b41`/`5031915` cumplido, `38325214996`
   SUCCESS ambos jobs intento 1; 528/434 UI/API (1 skip cada uno), ambos 27
   media/renders/runtime/artifacts. ARM perdió 34 tests (CI-03), no reinterpretar
   verde como cobertura completa. Push `1dc30d2`/`60f3086`/`87d78f5` cumplido:
   `38327422582` SUCCESS ambos jobs intento 1, 549/489 UI/API (1 skip cada uno),
   cuatro módulos restaurados/guard y ambos 27 media/renders/runtime/artifacts.
   Push `dc5c4a2`/`535464a` cumplido: `38330053483` SUCCESS ambos jobs intento 1,
   559/499 UI/API (1 skip cada uno), diez stream y ambos 27 media/renders/
   runtime/artifacts. Push `0dc3b51`/`7407771` cumplido: `38333106002` SUCCESS
   ambos intento 1, 564/504 UI/API (1 skip cada uno), cinco page-volume ambos
   y ambos 27 media/renders/runtime/artifacts.
   Push `dd605e3`/`38cfeb8`/`86100f5` cumplido: `38372793520` SUCCESS ambos
   intento1, 572/527 UI/API (1 skip cada uno), retención/gutter confirmadas y
   ambos 27 media/renders/runtime/artifacts. Push `2e5aab1`/`549caa6`/`c51fc54`/
   `01b9d5b`/`4bb4512` cumplido: `38697424027` SUCCESS ambos intento 1,
   585/540 UI/API (1 skip cada uno), cinco perfil/ocho temas-clics confirmadas,
   15 scripts y ambos 27 media/renders/runtime/artifacts. Push autorizado
   `15fd367`/`51f118f` cumplido: `38699565376` SUCCESS ambos jobs intento 1,
   SHA51f118f; 591/546 UI/API, seis retención confirmadas en ambos, 15 scripts
   y ambos 27 media/renders/runtime/upgrade/remove/artifacts. Nuevo bloque
   local de input JSON: writer de lotes512 a temporal del worker, stdin por
   handle sin bytes JSON completos en padre, protocolo/renderer sin cambios.
   Código f2f44b3: 11 nuevas, 741/741 oficiales fresh Corev7/cleanup,
   139/139 focales Windows nativo, Linux vendor y Linux venv; compilación,
   pip check/diff PASS. Muestra100k filas: live-at-spawn6.31MB→21–39KB
   Python trazados; no RSS/latencia/end-to-end. Detalle en
   DESKTOP_HISTORY_PDF_INPUT_STREAM.md. Push autorizado `f2f44b3`/`a9186cc`
   cumplido: propia CI38825858316 SUCCESS ambos intento1, SHAa9186cc,
   602/557 UI/API, 11 input-PDF confirmadas en ambos, 15 scripts y ambos27
   media/renders/runtime/upgrade/remove/artifacts. Sin rerun/SIGSEGV publicado.
   Auditoría WRITE: Mi cuenta ya usa BackgroundCall, no rehacerlo. Cultivos
   aún escribía sync en Qt; se reprodujo selección antigua tras hide/show
   mismo ID. Guarda local usuario+epoch/request one-shot y timer hijo, sin
   mover WRITE/SQL ni fingir rollback. Código4cee604: 12 nuevas, 753/753
   oficiales fresh Corev7/cleanup, 74/74 focales Windows nativo, Linux vendor
   y Linux venv; compilación/pip check/diff PASS.
   DESKTOP_CROP_SELECTION_LIFECYCLE.md conserva diagnóstico de
   variante local con hook destroyed que falló nativamente y se descartó;
   timer hijo pasa las mismas suites sin omisiones. No atribuir a Qt/OS.
   Push autorizado4cee604/78fcf9b cumplido: propia CI38828001544 SUCCESS
   ambos intento1, SHA78fcf9b, 614/569 UI/API, 12 lifecycle confirmadas en
   ambos, 15 scripts y ambos27 media/renders/runtime/upgrade/remove/artifacts.
   Nuevo slice local: Home defer_load admite WRITE una vez en worker, port/ID
   sin QWidget/actor mutable; slot independiente de epoch ocupado hasta fin.
   Hide/close/destrucción no abortan una escritura aceptada (incluso en cola
   del pool); descartan presentación. Relectura posterior sin retry/rollback
   fingido, sesión/epoch guardan confirmación; compat sync permanece.
   Código d1a661c: 12 nuevas, 765/765 oficiales fresh Corev7/cleanup y86/86
   focales Windows nativo, Linux vendor y Linux venv; compilación/pip check/
   diff PASS. Detalle y límites en
   DESKTOP_CROP_WRITE_RESPONSIVENESS.md. Push autorizado `d1a661c`/`a7cd978`
   cumplido; propia CI38830040398 SUCCESS ambos intento1, SHAa7cd978,
   626/581 UI/API, 12 WRITE Cultivos confirmadas en ambos, 15 scripts y ambos27
   media/renders/runtime/upgrade/remove/artifacts; sin rerun/SIGSEGV nuevo.
   Auditoría siguiente: edición/desactivación sin parent/contexto y registro
   sin guarda podían escribir tras cambiar de sesión o página. Nuevo1546073:
   contexto usuario/epoch y una raíz con confirmaciones hijas; snapshot de target,
   guardas antes de SQL/después de hash y antes de presentar/emitir, sin retry
   ni cancelación/rollback de SQL. Hide/destrucción no revive intención vieja;
   registro standalone/bootstrap compatible. Hash/WRITE siguen síncronos.
   19 nuevas, 784/784 oficiales fresh Corev7/cleanup y75/75 focales Windows,
   Linux vendor y Linux venv; compile/pip check/diff PASS. CI-04: orden visual
   ThemeCompatibility→DesktopUx reproduce una aserción de color raw obsoleta
   también en archive limpio a7cd978 (17 tests, un fallo). Orden oficial/CI
   PASS; documentado sin omitir la aserción ni culpar Qt/OS.
   DESKTOP_USER_MODAL_LIFECYCLE.md. Push autorizado1546073/7f20ae9 cumplido:
   propia CI38832353569 SUCCESS ambos intento1, SHA7f20ae9; 645/600 UI/API,
   19 lifecycle Usuarios confirmadas por logs en cada arquitectura, 15 scripts
   y ambos27 media/renders/runtime/upgrade/remove/artifacts. Sin rerun/SIGSEGV.
   CI-04 corregido localmente en039d07d: fixture declara paleta HydroBox/100 %/
   sin contraste, ThemeFilter local no instalado en QApplication y normalización
   explícita de los tres campos; exige token primary/borde2px, conserva geometría
   y no modifica UI/QSettings/filtro global. Regresión nueva en procesos frescos
   comprueba ambos órdenes de dos casos reales. Control negativo Linux7f20ae9
   sin fix falla en la aserción raw prevista; patch completo pasa.
   76/76 focales Windows nativo, Linux vendor y Linux venv; 29/29 Windows
   invertidas (visual+packaging+regresión) y17/17 invertidas por perfil Linux.
   Compilación/pip check/diff PASS. No nuevo runtime/SQL: sin repetir MariaDB;
   784 oficiales anteriores pertenecen a1546073, no incluyen la regresión nueva.
   DESKTOP_VISUAL_TEST_ISOLATION.md. Push autorizado039d07d/9964f0a cumplido:
   propia CI38835196285 SUCCESS ambos intento1, SHA9964f0a; 646/601 UI/API,
   regresión CI-04 confirmada en cada arquitectura, 15 scripts y ambos27 media/
   renders/runtime/upgrade/remove/artifacts; sin rerun/SIGSEGV nuevo.
   Nuevo16c9fae: Home defer_load acepta desactivación en BackgroundCall con
   operation/target_id/public_error puros; no QWidget/getter actor en worker.
   Una llamada, True estricto confirma; resultado ambiguo conserva mensaje
   público, sin retry/rollback fingido. Guarda usuario/epoch antes de dispatch y
   presentación; cerrar/hide/destruir no aborta escritura aceptada (incluso en
   pool). Slot por página hasta fin; pending hasta relectura. READ anterior no
   libera busy; señal interna coalescida/confirmación visible tras relectura.
   Cambios de vida descartan presentación y releen estado actual, no revive SQL.
   Sin SQL/permisos/transacción nuevos; último admin y compat sync conservados.
   Alta/edición siguen sync. 16 nuevas, 801/801 oficiales fresh Corev7/cleanup y
   92/92 focales Windows nativo, Linux vendor y Linux venv; compile/pip check/
   diff PASS. DESKTOP_USER_WRITE_RESPONSIVENESS.md. Push16c9fae/4cf69c4 cumplido,
   propia CI38836808930 SUCCESS ambos intento1, 662/617 UI/API y16 nuevas
   confirmadas en ambos; sin rerun/SIGSEGV nuevo. Edición/hash worker y CI-05
   sucesores locales, propia publicación/CI pendientes; Web/Mobile sin cambios.
   Verificar ambos jobs, 18 nuevas edición/16 WRITE Usuarios/19 lifecycle,
   regresión de órdenes,
   nueva frontera perfil/identidad, frames/gutter/page-volume/stream/compat,
   módulos restaurados/guard,
   además del resto del pipeline; no usar CI anterior como propia;
   si reaparece SIGSEGV ampliar diagnóstico nativo. No usar retries para
   ocultarlo ni declarar Qt/OS culpable sin evidencia.
4. Identidad/control/reglas/cierre/PDF publicados/CI verde histórica; Usuarios
   Cultivos/Inicio/Avisos/Sensores/Características publicados/CI verde;
   lectores/guardas/catálogos/historial Reglas y TZ-01 publicados/CI verde.
   TZ-02 y READ/PDF/gráficas/copias/staging Historial publicados; staging CI
   con CI-03 histórica documentada y corregida en propia CI. Fix CI `1dc30d2`
   y compact READ `60f3086` y stream READ `dc5c4a2` publicados;
   preparación tablas PDF `0dc3b51` y frames `dd605e3`/gutter `38cfeb8` publicados;
   error boundary Mi cuenta y seguimiento visual publicados con `4bb4512`;
   retención PDF durante entrega del temporal `15fd367` publicada con51f118f/CI verde.
   No rehacerlos ni unificar política OS/IANA incidentalmente.
   Input JSON f2f44b3 publicado cona9186cc/CI verde; no rehacerlo.
   Guarda4cee604 y worker WRITE Cultivos d1a661c publicados/CI propia verde;
   no rehacerlos. Guarda de Usuarios1546073 y CI-04/039d07d publicados/CI propia
   verde; desactivación async16c9fae publicada con4cf69c4/CI38836808930 verde.
   Edición/hash async1bf954d y CI-05 b8f78b7 publicados con8da5d43/CI38876751940
   verde ambos intento1,681/636 UI/API. No rehacerlos. Alta gestionada async
   publicada con d61316f/CI38880774819 verde,700/655 UI/API y19 nuevas ambas;
   slot común por página/relectura/contexto/snapshot frozen sin
   fila privada en delivery; DESKTOP_USER_REGISTRATION_RESPONSIVENESS.md.
   No rehacerla. Duplicar Automatizaciones e68b8ce publicada con08c5c02,
   propia CI38882119558 verde ambos intento1,717/672 UI/API y17 nuevas ambas;
   copia pausada/sin próxima ejecución/creador original, no rehacerla.
   Crear Automatizaciones pausadas181655f publicada con2ddf6e5,
   propia CI38885230796 SUCCESS ambos intento1,736/691 UI/API y19 nuevas ambas;
   snapshot frozen/
   creador/guardas y writer común con duplicación hasta relectura;
   DESKTOP_RULE_CREATION_RESPONSIVENESS.md.19 nuevas,875 oficiales/cleanup y165
   focales Windows/Linux por perfil PASS. No rehacerla. Revisión UI posterior
   publicada con28eccb6/CI38889298917 SUCCESS ambos intento1,748/703 UI/API,
   12 revisión ambas. No rehacerla. Ajuste de proporciones/centrado de acciones
   Hortalizas publicado con8bd1201, CI38933934180 SUCCESS ambos intento1,
   749/704 UI/API y13 revisión ambas; DESKTOP_REVIEW_20261016.md. No rehacerlo.
   Creación pausada Smart5d486d2 publicada con044939d,907 oficiales/197 focales
   por perfil PASS; propia CI38936085755 SUCCESS ambos intento1,768/723 UI/API
   y19 nuevas ambas. DESKTOP_SMART_RULE_CREATION_RESPONSIVENESS.md. No rehacerla.
   Edición Smart1970225 publicada con48aea7a,926 oficiales/216 focales por perfil
   PASS; propia CI38938948050 SUCCESS ambos intento1,787/742 UI/API y19 nuevas
   ambas. DESKTOP_SMART_RULE_EDIT_RESPONSIVENESS.md, no rehacerla.
   Edición Auto publicada b97bb4f/9beb14e,947 oficiales/237 focales por perfil
   PASS; propia CI38940720034 SUCCESS ambos intento1,808/763 UI/API y21 nuevas
   ambas. DESKTOP_AUTOMATION_EDIT_RESPONSIVENESS.md, no rehacerla.
   Habilitar/pausar Auto y Smart publicados24e2501/fd07e8a,969 oficiales/259
   focales por perfil PASS; propia CI38949242042 SUCCESS ambos intento1,830/785
   UI/API y22 nuevas ambas. DESKTOP_RULE_TOGGLE_RESPONSIVENESS.md, no rehacerlos.
   Eliminación Auto y Smart publicada17a1578/11166b2,992 oficiales/282 focales
   por perfil PASS; propia CI38973294768 ARM verde/amd64 roja por CI-06.
   DESKTOP_RULE_DELETE_RESPONSIVENESS.md, no rehacerla ni omitir el fallo.
   Guardas dosis publicadas c6b24cb,1009 oficiales/135 por perfil antes del fix test-only
   2474542;153 finales por perfil tras fix PASS. DESKTOP_DOSING_MODAL_LIFECYCLE.md
   y DESKTOP_RULE_CATALOG_TEST_SYNC.md. Push1add2a9/CI38976160243 verde ambos.
   Toggle manual locald242de9,1029 oficiales/154 por perfil y69 finales tras
   ajuste test/config PASS; DESKTOP_ACTUATOR_TOGGLE_LIFECYCLE.md. Su propia
   publicación/CI pendientes. Después diseño de operación completa/control/
   afinidad con SAFE_OFF solo en simulación y otras WRITE
   por fronteras, sin cambiar actor ni política física.
   No retry automático ni promesa de rollback por error de la lectura posterior;
   no agrupar cambios de contrato incidentalmente. Después Reglas/control.
   No mover de golpe
   las operaciones físicas ni cambiar actor/transacción/retry/ACK.
   Auditar retención/volumen total de READ/
   child, SQL paging, metadata/rename final en disco y escrituras restantes.
   Staging payload ya worker-owned; rename/guardas/logging siguen Qt, sin SLA
   para red/disco. Snapshot/JSON hijo/PDF final siguen completos en memoria;
   input JSON del padre ahora en disco por lotes. Hay I/O/espacio temporal
   adicional; no menor latencia/RSS/SLA demostrado. Draw permanece Qt.
   Consumo crudo ya por batches/contexto; resultado convertido completo aún
   en memoria, no rehacer proyección/stream ni fingir paginación SQL.
   PDF child ya sin segunda lista completa de referencias para tables;
   no rehacer este ajuste ni confundirlo con streaming del documento completo.
   BackgroundCall ya libera callable/frames tras terminar; no rehacerlo ni
   confundirlo con abort de operación/limpieza de todos los atributos de error.
   `15fd367` también libera documento/memoryviews tras cerrar el temporal, antes
   de esperar a Qt; no rehacerlo ni confundirlo con memoria acotada del render.
   Input JSON nuevo no usa serialize_history_pdf en export real; helper bytes
   compatible se conserva. No rehacerlo ni llamar streaming end-to-end.
   No renderer async nuevo ni SQL paging implementado por este slice.
   No rehacer PDF ni pasar figuras Qt a worker. No cambiar
   timestamps UTC persistidos ni mover otras WRITE incidentalmente.
   Preservar desired/reported,
   sent/ACK y resultado ambiguo sin rollback/retry físico fingido.
   Después PERF-01 por fronteras: lecturas/snapshots queued y PDF con ownership
   seguro de figuras, demoras inyectadas y retry visible. CTRL-01 requiere
   diseño de transporte real. No cerrar #27, cambiar framework
   sin decisión, merge, provisioning, hardware o deployment por estos tests.
