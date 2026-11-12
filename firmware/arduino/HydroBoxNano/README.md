# HydroBox Nano — candidato de firmware

Preparado el12 de noviembre de2026. Perfil **Nano clásico ATmega328P** todavía
pendiente de confirmar leyendo el chip. Compilar para ese perfil no identifica
la placa fotografiada ni acredita el cableado. No es un binario autorizado para
flashear o hacer funcionar las cargas.

## Qué abrir y editar

Abre `HydroBoxNano.ino` en Arduino IDE. Conserva en la misma carpeta
`HardwareConfig.h`, `NanoRuntime.h` y `BootCounter.h`.

La configuración se encuentra **al principio de `HardwareConfig.h`**. Los pines
no confirmados valen `-1`; no se ha asignado ninguno a partir del color de cables.
Puedes usar nombres Arduino como `A0` al confirmar el pin; los comentarios también
incluyen su numeración. D0/D1 se reservan a USB/serial; A6/A7 no son salidas.

| Variable | Componente lógico |
|---|---|
| `PIN_BOMBA_AGUA` | Bomba de recirculación |
| `PIN_VENTILADOR` | Ventilación |
| `PIN_LAMPARA_LED` | Iluminación |
| `PIN_BOMBA_FLORA_MICRO` | Dosificadora BD1 / FloraMicro |
| `PIN_BOMBA_FLORA_BLOOM` | Dosificadora BD2 / FloraBloom |
| `PIN_BOMBA_FLORA_GROW` | Dosificadora BD3 / FloraGrow |
| `PIN_SENSOR_PH_ANALOGICO` | Salida analógica del módulo de pH |
| `PIN_SENSOR_ORP_ANALOGICO` | Salida analógica del módulo de ORP |
| `PIN_SENSOR_TEMPERATURA_AGUA` | Reserva hasta confirmar sonda/interfaz |
| `PIN_SENSOR_TEMPERATURA_HUMEDAD_AIRE` | Reserva hasta confirmar sonda/interfaz |
| `PIN_SENSOR_NIVEL_TRIG`, `PIN_SENSOR_NIVEL_ECHO` | Reservas; no seleccionan modo ultrasónico |

Por cada relé se deben confirmar además su `NIVEL_ACTIVO_*` (0=LOW,1=HIGH),
su `MAX_ENCENDIDO_*_MS` y finalmente `CABLEADO_Y_NIVELES_CONFIRMADOS`. Un0 en
tiempo máximo o una polaridad desconocida bloquea el arranque operativo. No
poner números de prueba como si fueran límites eléctricos del cultivo.

El código entregado se deja **bloqueado intencionadamente**: sin configurar
GPIO/ADC ni escribir EEPROM. Contesta al HELLO válido con `HARDWARE_FAULT`,
no inventa `READY`, estados seguros o ACK exitosos. Poner solo un pin no basta
para habilitar una placa cuyo mapa y niveles todavía no están confirmados.

## Qué implementa

- Protocolo físico existente **HBX/1**, CRC-16/CCITT-FALSE y frames de entrada
  hasta512bytes; sin `String`, contenedores dinámicos ni reservas de heap.
- HELLO/capabilities/SESSION, heartbeat, snapshots y seis claves de sensores.
- `set_state` y `run_for` para agua, ventilador y lámpara; las dosificadoras
  aceptan únicamente `run_for`. `all_off` preempta las ejecuciones admitidas.
- UUID, rechazo de órdenes vencidas, conflicto de payload, deduplicación y QUERY.
- OFF antes de serial, watchdog **de pérdida de heartbeat de5s**, max-on local
  y duración supervisados mientras se vacía TX, sin `delay()` ni `pulseIn()`.
- `accepted` separado de `completed`; evidencia `output_applied` acredita el
  pin de salida, **no** caudal, giro, luz o cantidad de nutrientes.
- Telemetría cada15s. Una lectura faltante se emite `missing`, nunca cero falso.

No usar los aliases históricos `BAON`, `BON1`, etc. Edge ya construye los frames
versionados: no hace falta pegar órdenes manuales para el funcionamiento normal.
Arduino no ejecuta calendarios ni reglas inteligentes; esas decisiones son de Edge.

La velocidad es **115200** y debe coincidir con `SERIAL_BAUD` de Edge al preparar
la integración. El default del repositorio Edge es9600; todavía no se cambió
la Jetson. Un Monitor Serial no sustituye la negociación y el CRC de Edge.

## Sensores y calibración pendientes

Las fotos muestran Nano sobre bornera, ocho relés, dos interfaces con BNC
(una marcada ORP), sondas y otra placa azul. No permiten confirmar modelos,
interfaces ni todas las uniones pin a pin. No se tomó el orden de relés como
identidad de las cargas.

Se implementó la lectura **analógica lineal** de pH/ORP, deshabilitada hasta
confirmar esa interfaz y calibrarla. Los coeficientes son unidades por cuenta
ADC y offset; así no se inventa una tensión de referencia de5V exactos. Deben
establecerse con las soluciones y el procedimiento de los módulos reales.

Temperatura de agua, temperatura/humedad de aire y nivel conservan sus pines
declarados y devuelven `missing/NOT_CONFIGURED`. **Aún falta su driver**, porque
no se identificó con certeza si las sondas son OneWire, DHT, I2C, UART, NTC u
otra interfaz. Asignar esos pines no añade el driver. No se adivinó DS18B20,
DHT22 ni un modo TRIG/ECHO por la apariencia de la carcasa.

## Límites del perfil Nano

El Nano clásico tiene2KB de SRAM; ver [documentación oficial](https://store.arduino.cc/products/arduino-nano).
El núcleo STL anterior sigue como referencia host; este perfil utiliza memoria
fija y su propia implementación probada del mismo protocolo.

- Cuatro registros de UUID durante al menos60s; hasta tres `run_for` simultáneos
  para reservar capacidad a `all_off`. Si no hay espacio, se responde BUSY.
  No se elimina una orden dentro de su ventana para aceptar otra.
- No habilita WDT de bloqueo del microcontrolador: antes debe identificarse el
  bootloader y ensayarse su reset. El watchdog de enlace sí está implementado.
- El contador de boot reserva EEPROM0..95, con CRC y commit al final, rotando
  ocho registros. `IDENTIFICADOR_PLACA_PARA_BOOTS=0` impide provisionarlo.
  Elegir un identificador estable propio antes del primer uso y uno nuevo al
  borrar EEPROM o reemplazar la placa. Un registro incierto/corrupto bloquea
  el protocolo: **no retrocede a un boot antiguo ni borra EEPROM automáticamente**.
  Un corte a mitad de escritura puede requerir reprovisión explícita posterior.
- USB, stack real, alimentación, polaridades, tiempos eléctricos, mediciones,
  safe state durante bootloader y reset/brownout siguen pendientes de HIL.

## Compilar sin cargar

1. Abrir el `.ino` con sus tres headers.
2. Instalar **Arduino AVR Boards1.8.6** (versión usada en esta verificación).
3. Seleccionar **Arduino Nano / ATmega328P** solamente si coincide con el chip.
   El perfil old bootloader también debe verificarse antes de cualquier carga.
4. Usar **Verificar/Compilar**, no Subir. No se necesita tener placa conectada.
5. Tras cambiar configuración o añadir drivers, volver a comprobar flash y SRAM.

El verificador del repositorio `firmware/scripts/verify-nano.sh` compila cuatro
variantes: configuración pendiente/configuración ficticia y ambos bootloaders.
El segundo perfil es **solo para medir el código completo: NUNCA subirlo**.
Exige como máximo1536bytes de SRAM estática y30720bytes de flash. El resto de
SRAM se reserva a stack/interrupciones; no equivale a una prueba física de stack.
No se incluyen binarios ficticios en el paquete para entregar al equipo.

Para repetir esas compilaciones en un entorno Linux aislado, instalar primero
Arduino CLI1.6.0 y el core `arduino:avr@1.8.6` en la carpeta de herramientas.
Desde la raíz del repositorio Desktop:

```bash
export HB_ARDUINO_CLI=/ruta/a/arduino-cli
export HB_ARDUINO_CONFIG_FILE=/ruta/a/arduino-cli.yaml # opcional
export HB_AVR_SIZE=/ruta/al/toolchain/avr-size
export HB_NANO_BUILD_ROOT=/ruta/a/una/carpeta/nueva
bash firmware/scripts/verify-nano.sh
```

El script rechaza una carpeta de build existente, no instala herramientas,
no enumera puertos y no sube programas. Conserva logs/ELF para inspección.

Resultado de esta versión: cuatro compilaciones correctas con Arduino CLI1.6.0.
Default:14470bytes de flash y1497 de SRAM. Perfil ficticio completo:
16808bytes de flash y1509 de SRAM. Ambos bootloaders dieron esos mismos tamaños;
no se enlazaron funciones de heap. Catorce casos host contra Edge/oráculo, pruebas
de boot/EEPROM y arranque bloqueado pasaron; también UBSan/bounds. Los drivers
pendientes y el hardware real todavía no están validados.
