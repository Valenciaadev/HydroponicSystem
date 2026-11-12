# Candidato Arduino Nano — 12 de noviembre de2026

## Solicitud y evidencia disponible

El dueño autorizó preparar código para compilar, usando las once fotos recibidas
y dejando pines desconocidos al principio con nombres explícitos. Indicó no
intentar acceder a la Jetson apagada; si hiciera falta, detenerse y pedirlo.
No fue necesario usarla. No hubo SSH, flasheo, serial ni cambios de servidor.

Observado: placa de formato Nano sobre bornera, ocho relés, dos interfaces BNC
(una marcada ORP), placa azul y sondas/cables. No se identificaron de forma
concluyente chip/bootloader, todas las uniones, polaridades, fuentes o modelos
de sondas. Los valores de pines quedaron TODOS en-1, no inferidos por color.

## Implementación

`firmware/arduino/HydroBoxNano/HydroBoxNano.ino` es el entrypoint. El primer
archivo de configuración es `HardwareConfig.h`; explica actuadores/BD1–BD3,
pines, polaridades y límites pendientes. `NanoRuntime.h` implementa memoria
fija sin heap/STL y `BootCounter.h` el contador EEPROM con commit/CRC.

El perfil conserva el protocolo HBX/1 y las doce keys existentes; no introduce
aliases legacy, otro protocolo ni cambios en Edge/Web/Mobile. Handshake real
con PhysicalSession de Edge probado. `accepted` no equivale a actuación y
`completed` no equivale a caudal: solo output_applied/safe_state_applied con
readback del pin. El núcleo C++ host original no se traslada al AVR por sus
estructuras dinámicas; se conserva y continúa pasando sus pruebas.

Pines/polaridades/max-on pendientes impiden configurar GPIO. Boot namespace0
impide escribir EEPROM/anunciar boot falso. Con lo entregado, HELLO responde
HARDWARE_FAULT; no READY ni ACK de actuación ficticios. Se comprobó contra el
`.ino` real con fakes Arduino: cero llamadas GPIO/ADC/EEPROM.

Cuatro registros de UUID, ventana60s, backpressure sin expulsar dentro de la
ventana y hasta tres temporizados activos. Un slot queda disponible durante
esos activos para all_off; una cache completamente llena puede devolver BUSY.
No es capacidad ilimitada ni perfil de piloto validado. Watchdog de enlace5s,
telemetría15s y serial115200 son parámetros de este candidato; Edge default9600
se conserva y deberá configurarse explícitamente al integrar con hardware.

pH/ORP: adquisición analógica lineal opt-in con coeficientes por cuenta ADC,
sin calibración prestada ni tensión inventada. Los otros cuatro canales tienen
pines reservados pero requieren identificar sus modelos/interfaces y añadir
drivers. No se prometen lecturas por llenar únicamente esos cuatro pines.
La memoria debe medirse de nuevo al añadir drivers.

EEPROM0..95 reservada, ocho slots, contador/CRC/commit. Cualquier registro
no vacío incierto/corrupto bloquea el arranque: no se usa un contador anterior
que pueda repetir un boot_id. Corte durante commit puede requerir reprovisión
explícita futura; no se incluyó borrado/reset automático de EEPROM.

## Verificación ejecutada

- Arduino CLI oficial1.6.0 en contenedor, Arduino AVR Boards1.8.6, AVR GCC
  7.3.0-atmel3.6.1-arduino7. CLI Linux SHA256
  `321ee249f44c78053234fec0f36101092bc6021bf24939e15e0cc2449c5ed250`.
  Windows Application Control bloqueó el EXE oficial: no se cambió esa protección;
  se usó el binario Linux verificado en Docker. Datos/herramientas solo workspace.
- Cuatro builds: default bloqueado y configurado FICTICIO, CPU atmega328 y
  atmega328old. No upload. ELF size independiente: default14470flash/1497SRAM,
  ficticio16808flash/1509SRAM; quedan551/539bytes respectivamente. Gate SRAM1536,
  flash30720. Los cuatro ELF no enlazan malloc/calloc/realloc/free/operator new.
  Fuentes de los perfiles compilados cotejados byte a byte con los entregados.
  No certificar stack/ISR ni incluir binarios ficticios en la entrega.
- Verificador real `firmware/scripts/verify-docker.ps1` PASS: núcleo anterior
  (15 válidos+7 negativos golden, runtime, application, trace39 por oráculo),
  contador (14 posiciones de corte,1000 rotaciones/corrupción), `.ino` bloqueado
  y14 pruebas de protocolo Nano con Edge/oráculo Python. Logs privados
  `.artifacts/nano-firmware-reviewed-verify.log` y `nano-compile-reviewed.log`.
- Catorce casos repetidos con UBSan/bounds y halt_on_error: PASS2.000s, sin
  comportamiento indefinido reportado. Scripts PowerShell analizados sin errores.
  No se ejecutó el verificador C++ Windows porque no hay compilador C++ nativo;
  su alternativa Docker sí se ejecutó completa.
- Verificador Docker repetido con el archivo PowerShell realmente en CRLF:
  PASS,14 casos y suites previas. Se normaliza el here-string antes de entregarlo
  a sh; `.gitattributes` mantiene LF para el script Bash del firmware.
- Durante revisión se reprodujo y corrigió un caso de replay de all_off que
  consumía la terminación pendiente de otro temporizado. Negativo sobre copia
  temporal falla como corresponde; el caso corregido pasa sin actuación extra.
  Evidencia en `.artifacts/nano-runtime-reviewed-ubsan.log` y
  `.artifacts/nano-negative-alloff/negative-result.log`. No fue un despliegue.
- Primer intento de prueba nueva falló por nombre de clase de reloj del fixture;
  se corrigió a FakeClock y pasó. El primer intento de compile antes de terminar
  la instalación de core falló; no se contabiliza como compilación válida.
- Compilaciones reportan warnings unused-parameter de new.cpp del core oficial
  Arduino, sin warnings de los fuentes propios en el build host con -Werror.

## Qué queda antes de cargar/probar

Confirmar chip/bootloader, mapa pin-a-pin, nivel activo por canal y límites
eléctricos; identificar las cuatro sondas/interfaces pendientes y calibrar pH/ORP.
Recompilar tras esos cambios; revisar memoria, serial y tiempos. Preparar plan
de carga/banco con aprobación separada y Jetson disponible solo cuando el dueño
lo indique. Faltan integración física/HIL, cortes, USB, GPIO reales, stack,
reset/brownout y señal eléctrica segura durante bootloader. #27 sigue abierta.

La cámara queda en su checkpoint anterior: recuperación aceptada estable, login
normal con corte residual. TLS0b064f4 tiene CI Package42985304255 y
Ecosystem42985304145 SUCCESS, consultadas hoy; NO desplegado por esta tarea.
