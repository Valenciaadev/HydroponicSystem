# HydroBox — Auditoría read-only del Edge legacy

Actualizado: **2026-09-05**

Estado: **HD-001 COMPLETADO — CONTENCIÓN DOCUMENTAL / NO APTO PARA EJECUCIÓN**

## 1. Alcance y reglas aplicadas

La referencia auditada es:

`Legacy-Reference/hydrobox-edge/`

La revisión fue exclusivamente estática. No se importó código, no se inició
ningún proceso, no se abrió serial/GPIO/cámara, no se conectó a MQTT ni MySQL y
no se reutilizó ningún entorno virtual. No se modificó `Legacy-Reference/` ni
`Firmware/`.

Esta carpeta es **LEGACY / READ-ONLY REFERENCE**. No debe instalarse ni
ejecutarse como servicio productivo. Su utilidad es conservar evidencia de la
arquitectura histórica y extraer requisitos para el Edge moderno.

## 2. Inventario recuperado

| Archivo | Responsabilidad observada | Clasificación |
|---|---|---|
| `.env.example` | Nombres y placeholders de configuración | LEGACY / SANITIZED EXAMPLE |
| `.gitignore` | Exclusiones locales | LEGACY |
| `SECURITY.md` | Registro de sanitización y riesgos conocidos | LEGACY / SECURITY RECORD |
| `mqtt_config.py` | Configuración MQTT, topics y MySQL mediante entorno | LEGACY |
| `hydrobox_sensors_publisher.py` | PoolKit serial, Arduino ambiental serial, ultrasónico por GPIO y publicación MQTT | LEGACY / HARDWARE |
| `hydro_actuators_gateway.py` | Consumo MQTT, comandos seriales y dosificación temporizada | LEGACY / HARDWARE |
| `pump_control.py` | Utilidad CLI para publicar una orden de bomba | LEGACY / UNSAFE FOR USE |
| `gateway_heartbeat.py` | Heartbeat y presencia MQTT | LEGACY |
| `db_bridge.py` | Snapshot MQTT hacia tablas MySQL legacy | LEGACY / DATA BRIDGE |
| `backup_bridge.txt` | Copia exacta de `db_bridge.py` | LEGACY / DUPLICATE |
| `camera_stream.py` | Stream MJPEG mediante Flask/Picamera2 | LEGACY / MEDIA |
| `codigo_arduino.txt` | Copia textual del firmware candidate | CURRENT CANDIDATE COPY |
| `comandos.txt` | Notas operativas sanitizadas | LEGACY / READ-ONLY |

No existen manifests reproducibles visibles (`requirements.txt`,
`pyproject.toml`, lockfile), contenedor ni unidades `.service`/`.timer` dentro
de la referencia. `comandos.txt` menciona herramientas operativas de systemd y
MQTT, pero los artefactos de servicio no fueron recuperados.

## 3. Dependencias observadas

Dependencias externas inferidas de imports:

- Paho MQTT;
- PyMySQL;
- pySerial;
- RPi.GPIO;
- Flask;
- Picamera2;
- OpenCV.

No se pudo confirmar su versión, compatibilidad con Jetson/Python, licencia
efectiva del conjunto ni procedimiento reproducible de instalación.

## 4. Configuración sensible y sanitización

Solo se registran nombres, nunca valores:

- MQTT: `MQTT_HOST`, `MQTT_PORT`, `MQTT_USER`, `MQTT_PASS`, `MQTT_BASE`,
  `MQTT_CLIENT_ID_PREFIX`;
- MySQL: `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`,
  `MYSQL_DATABASE`, `MYSQL_CONNECT_TIMEOUT`;
- serial: `HYDRO_ACT_PORT`, `HYDRO_ACT_BAUD`, `SER_DEV_PK`, `SER_DEV_AMB`,
  `SER_BAUD`;
- ultrasónico: `US_TRIG`, `US_ECHO`, `US_ALTURA_TOTAL`.

La copia recuperada declara haber sido sanitizada. Una búsqueda estática en los
13 archivos no encontró claves privadas, URLs con credenciales embebidas,
asignaciones sensibles concretas ni valores sensibles no-placeholder en
`.env.example`. Esto no demuestra que las credenciales históricas nunca hayan
sido expuestas.

**REQUIRED EXTERNAL ACTION:** toda credencial que haya estado en la copia
histórica debe considerarse comprometida y rotarse/revocarse en los sistemas
reales por un operador autorizado. No se pudo confirmar desde el workspace si
esa rotación ya ocurrió. Nunca se deben recuperar, probar ni reutilizar los
valores históricos.

## 5. Flujos legacy observados

### Sensores

```text
PoolKit serial + Arduino ambiental serial + ultrasónico Raspberry GPIO
→ último valor acumulado en memoria
→ hydrobox/sensors/json y topics raw MQTT
```

El payload combinado usa el tiempo de publicación y conserva indefinidamente
el último valor de cada sensor. No existe freshness individual ni invalidación
por antigüedad. Una lectura vieja puede mezclarse con lecturas recientes.

### Actuadores

```text
hydrobox/actuators/+/set
→ gateway Python
→ escritura serial
→ publicación MQTT de estado
```

La escritura serial exitosa se presenta como `ok`, pero el gateway no lee ni
correlaciona `OK:<cmd>`; por tanto no existe ACK físico robusto. Las dosis se
temporizan en threads Python con una conversión ml→segundos explícitamente
aproximada.

### Datos

```text
hydrobox/sensors/json
→ snapshot en memoria
→ tablas registro_mediciones / seleccion_hortalizas
```

El bridge usa directamente el esquema MySQL legacy, sustituye algunos valores
ausentes por cero y registra ORP en una columna cuyo nombre representa otra
métrica. No es compatible con DB v2/Core v3.

### Cámara

```text
Picamera2 → OpenCV/JPEG → Flask MJPEG /stream.mjpg
```

La cámara se inicializa al importar el módulo; el servidor escucha en todas las
interfaces y no se observa autenticación, TLS, autorización ni cleanup explícito
de Picamera2.

## 6. Contrato físico recuperado

`codigo_arduino.txt` y
`Firmware/arduino/current-candidate/Arduino_junto.ino` son iguales después de
normalizar finales de línea y quitar whitespace final. Esto vincula la copia
legacy con el **CURRENT CANDIDATE / BASELINE**, pero no confirma qué binario está
flasheado ni convierte el firmware en definitivo.

El candidate acepta el protocolo textual legacy para lámpara, ventilador,
bomba de agua, tres dosificadores y control de muestreo; responde con un
`OK:<cmd>` primitivo. No hay command ID, versión de protocolo, ACK por etapas,
deduplicación, expiración, heartbeat, watchdog ni failsafe verificable.

La comparación estática encontró una contradicción peligrosa:

- el firmware candidate interpreta `BAON` como bomba de agua activa y `BAOFF`
  como inactiva;
- `hydro_actuators_gateway.py` envía `BAOFF` cuando recibe `on=true` y `BAON`
  cuando recibe `on=false`.

No se corrige aquí. El contrato físico definitivo y su simulación pertenecen a
`HD-005`/`HD-006`; cualquier prueba con relés reales requiere el HARD GATE de
hardware.

Además, los defaults recuperados de `HYDRO_ACT_PORT` y `SER_DEV_AMB` apuntan al
mismo puerto. Si se ejecutan simultáneamente el gateway de actuadores y el
publicador de sensores, ambos compiten por el Arduino serial.

## 7. Matriz de riesgos

| Severidad | Riesgo confirmado | Consecuencia posible | Tratamiento/owner |
|---|---|---|---|
| CRÍTICA | Orden manual MQTT publicada con `retain=true` | Reejecución involuntaria al reconectar/suscribirse; activación física inesperada | Prohibir uso legacy; política no-retained + IDs/expiry/dedupe en `HD-003`/`HD-006` |
| CRÍTICA | Semántica `BAON`/`BAOFF` invertida entre gateway y firmware candidate | Bomba ejecuta lo contrario de la intención | Resolver mediante simulador y contrato versionado en `HD-005`/`HD-006`; hardware real GATED |
| ALTA | Escritura serial se reporta como estado sin leer/correlacionar ACK | Falso estado físico y dosificación no confirmada | ACK/reporting end-to-end en `HD-006`/`HD-009` |
| ALTA | MQTT sin configuración TLS visible y auth opcional | Intercepción, suplantación o control no autorizado | Identidad de dispositivo, TLS y ACL en `HD-003`/`HD-004`/Fase 27 |
| ALTA | Credenciales históricas potencialmente expuestas | Acceso no autorizado si siguen vigentes | Rotación/revocación externa; nunca reutilizar valores legacy |
| ALTA | Dosificación por sleep/thread, sin watchdog ni apagado garantizado ante caída | Bomba dosificadora puede quedar activa | Firmware failsafe/watchdog y protocolo seguro en `HD-006`/`HD-008` |
| ALTA | Dos procesos abren el mismo Arduino serial por defecto | Exclusión de puerto, pérdida de lecturas o comandos | Un único owner serial decidido en `HD-002`/`HD-003` |
| ALTA | Stream MJPEG sin auth/TLS y bind público | Exposición de vídeo en la red local | Sustituir/endurecer en `HD-018` y Fase 28 |
| ALTA | Bridge directo a MySQL legacy sin TLS visible | Credenciales/datos expuestos y bypass de API/dominio | Retirar bridge; API/sync seguro en Fases 17–19 |
| MEDIA | Cache de sensores sin freshness individual | Datos viejos publicados con timestamp reciente | Envelope con source timestamp/freshness en `HD-003`/`HD-011` |
| MEDIA | Ausente se convierte en cero en el bridge | Datos falsos y decisiones erróneas | Preservar missing/null; contratos canónicos en `HD-003` |
| MEDIA | Dependencias sin versiones ni runtime reproducible | Instalaciones divergentes y fallos difíciles de reproducir | Runtime limpio y manifests en `HD-004` |
| MEDIA | Uso directo de PoolKit y Raspberry GPIO | Arquitectura física fragmentada/no portable a Jetson | Retiro por Arduino único en `HD-005`/`HD-008` |
| MEDIA | Logs/topics debug contienen comandos, payloads y filas | Exposición operativa y falta de redacción | Logging estructurado/redacción/ACL en `HD-004`/Fase 25 |
| BAJA | `backup_bridge.txt` duplica exactamente `db_bridge.py` | Ambigüedad sobre archivo canónico | No copiarlo al Edge moderno; conservar solo como evidencia legacy |

## 8. Contención aceptada para el repositorio

1. Mantener `Legacy-Reference/hydrobox-edge` como referencia read-only.
2. No ejecutar scripts, servicios, notas operativas ni utilidades MQTT legacy.
3. No reutilizar `.venv`, credenciales, endpoints ni defaults recuperados.
4. No copiar código legacy al runtime moderno sin una revisión explícita y
   tests contra contratos nuevos.
5. Tratar cualquier credencial histórica como comprometida y completar su
   rotación fuera del repositorio antes de conectar nuevos servicios.
6. Diseñar un único owner serial antes de implementar Edge moderno.
7. Usar mocks/simuladores hasta que wiring, niveles eléctricos y pinout sean
   verificados bajo el HARD GATE de hardware.

## 9. Evidencia que no pudo confirmarse

- qué versión, si alguna, se ejecuta hoy en Raspberry/Jetson;
- qué servicios systemd existieron realmente y con qué permisos;
- qué firmware está actualmente flasheado;
- wiring, pinout y niveles eléctricos reales;
- broker, base y cámara actualmente desplegados;
- ACL/TLS/firewall reales fuera del código recuperado;
- si todas las credenciales históricas fueron rotadas;
- versiones compatibles de las dependencias en Jetson.

## 10. Criterios de cierre HD-001

- [x] Inventario estático y responsabilidades documentados.
- [x] Nombres de configuración sensible registrados sin valores.
- [x] MQTT, DB, serial, GPIO y cámara auditados sin ejecución.
- [x] Dependencias y ausencia de manifests reproducibles registradas.
- [x] Riesgos priorizados con ownership por fase.
- [x] Plan de contención y rotación definido sin credenciales reales.
- [x] `Legacy-Reference/` y `Firmware/` preservados sin cambios.

El siguiente paso es `HD-002`: comparar y decidir ownership/ubicación
versionada de Edge y Firmware. Es un HARD GATE arquitectónico; no se moverá ni
copiará código antes de la decisión explícita.
