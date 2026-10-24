# #27 — Perfil propuesto de recuperación local

2026-10-23. **PROPUESTO, NO ACTIVADO.** Continúa DEC-088/091; no sustituye
el login API B. Los límites visibles al operador se enviaron al usuario para
confirmación antes de implementar autenticación. Sin provisión real, listener,
sesión local disponible en UI, control físico ni credenciales nuevas.

## 1. Qué cambia y qué no

Una cuenta propia de cada Jetson permite entrar explícitamente a recuperación
si falta el servidor, incluso después de reiniciar. Primera entrega: sensores y
estado reportado, solo lectura. Cámara/control seguirán sus gates de integración;
no quedan habilitados por aprobar este perfil. No administra cuentas, cultivos,
reglas o contraseñas centrales ni convierte un 401/403 en permiso local.

Cerrar/vencer esta sesión solo retira sus permisos y su visor. Edge, reglas y
fuente de cámara para otros consumidores siguen independientes, como DEC-090.
No apagar seis actuadores, detener cultivo o revocar familias API de terceros.

## 2. Credencial y almacenamiento propuestos

- Sin contraseña universal ni creación al primer login. Provisión/rotación
  explícita por administrador del SO, con permiso para actuar sobre ese equipo.
  La herramienta no acepta contraseña por argumento, URL o variable de entorno;
  entrada oculta/confirmada o descriptor seguro, nunca logs/Git/JSON de diagnóstico.
- Contraseña/frase de 15–128 caracteres, hasta 512 bytes UTF-8; permitir espacios
  y Unicode, sin trim/truncamiento/normalización implícita ni reglas arbitrarias
  de mayúsculas/símbolos. Recomendar una frase única guardada fuera del equipo.
- Perfil fijo candidato: `scrypt`, `N=65536`, `r=8`, `p=2`; salt aleatorio de
  16 bytes, derivado de 32 bytes, comparación constante con `compare_digest`.
  OpenSSL `maxmem=96 MiB` explícito. Memoria principal estimada de 64 MiB, NO
  garantía de RSS total. No SHA simple, copia de password Laravel ni token API.
- Usar stdlib Python 3.10/OpenSSL, sin nueva dependencia runtime. OWASP prefiere
  Argon2id; scrypt es su alternativa cuando no está disponible. Edge hoy solo
  declara Paho: la elección evita sumar otra biblioteca para una única cuenta.
  No es una alegación de superioridad de scrypt ni certificación FIPS.
- Salt, derivado, versión del formato/perfil y generación de credencial se
  guardarán en el SQLite privado existente; no DB nueva. Validar tamaños/perfil
  exactos antes de derivar: una fila corrupta no elige coste ilimitado ni algoritmo.
  No credencial válida => recuperación no disponible, nunca alta automática.
- Provisión/rotación será serializada por el único owner Edge, con autorización
  administrativa del SO distinta del usuario UI. No abrir SQLite desde Desktop
  ni otro proceso escritor, detener el cultivo o exponer reset por la contraseña
  de recuperación. El contrato administrativo IPC se revisará antes de conectarlo.
- Rotar invalida sesiones; una verificación que ya estaba en curso debe comparar
  la generación después del hash, antes de admitir la sesión. Fallos de storage
  no crean sesión ni dejan una rotación parcialmente efectiva.

Referencia criptográfica: [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
y [hashlib de Python 3.10](https://docs.python.org/3.10/library/hashlib.html).
El límite de longitud se apoya en [OWASP Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

## 3. Sesiones e intentos: propuesta funcional pendiente de aceptación

| Comportamiento | Propuesta | Motivo y límite |
|---|---|---|
| Duración máxima | 8 horas desde autenticación | Limita sesión abandonada; después se vuelve a autenticar, nunca detiene Edge. |
| Inactividad | 30 minutos desde petición autenticada válida | El refresco automático cuenta: observar sensores no exige pulsar Actualizar o simular actividad. Ocultar/cerrar deja de renovar. Límite absoluto sigue vigente. |
| Intentos | Cinco contraseñas incorrectas dentro de cinco minutos => espera de 30 segundos | Frena ensayo local sin reset remoto ni bloqueo permanente. Una nueva contraseña incorrecta durante la ventana repite la espera; peticiones durante espera no la prolongan. |
| Coste simultáneo | Un hash en segundo plano, sin cola de hashes | Peticiones extra reciben ocupado; desconectar/cancelar no libera el slot hasta terminar la derivación iniciada. No hash en event loop de comandos. |

Estos tiempos son decisiones propuestas para HydroBox, NO números prescritos
por OWASP. La recomendación general es limitar intentos y aplicar expiración
por servidor; [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

Sesiones opacas aleatorias de 32 bytes, solo memoria, ligadas al canal/peer
validado por el SO, a generación de credencial y a esta instancia de Edge.
No transferibles entre conexiones/reinicio ni renovadas sin límite por polling;
reconectar requiere autenticación explícita. No persistir tokens ni aceptar
rol/UID/sitio enviados por el cliente como autoridad. No es JWT/API secundario.

Vencimientos en memoria con reloj monotónico, no prolongados por atrasar UTC.
Intentos/espera auditados y durables en el mismo store: reconectar no evade el
límite. Tras restart/reloj UTC incierto, una espera previa puede exigir hasta
30 segundos monotónicos, pero no crecer indefinidamente sin otro fallo real.
No prometer resistencia a un administrador root malicioso o atacante que sigue
intentando: puede causar indisponibilidad mientras conserve acceso local.
No registrar password, salt, derivado ni identificador secreto de sesión.

Fallos de auditoría/persistencia impiden nuevas admisiones de autenticación;
lecturas autenticadas ya vigentes deben informar salud del store, sin ocultar
el fallo ni inventar valores. El worker físico no se termina por error del visor.
No eventos de auth desconocidos en Sync v1: auditoría local, sin outbox nueva.

## 4. Prueba reproducible de recursos (no autenticación)

`edge/scripts/profile_recovery_password.py` usa solo datos sintéticos y salida
de métricas, sin DB/red/Edge/hardware. No lee argumentos de contraseña ni
configuración del producto. No selecciona un perfil automáticamente ni hace
fallback si OpenSSL rechaza coste/memoria. Compara dos perfiles OWASP; cinco
muestras por candidato más warmup y control negativo, en un worker y sin cola.

Desde la raíz Desktop, con el Python 3.10 del entorno de Edge:

```text
python edge/scripts/profile_recovery_password.py
```

En Windows se usó `./.venv/Scripts/python.exe`. Linux: contenedor local sin red,
fuente readonly, Python 3.10.22/OpenSSL 3.5.7. Windows: 3.10.11/OpenSSL 1.1.1t.
Fecha local 2026-10-23; ambos ejecutados en la laptop, NO en la Jetson.

| Candidato | Memoria principal estimada / maxmem | Windows mediana / máximo | Linux mediana / máximo |
|---|---|---|---|
| scrypt N=2^17,r=8,p=1 | 128 / 192 MiB | 350.755 / 357.282 ms | 414.098 / 436.754 ms |
| scrypt N=2^16,r=8,p=2 | 64 / 96 MiB | 325.479 / 356.281 ms | 352.105 / 372.029 ms |

El máximo de retraso del loop sintético fue 21/22 ms en Windows y 0.976/1.465 ms
en Linux (128/64 MiB). Son observaciones, no umbrales CI ni garantías de latencia.
Duraciones incluyen observación/polling de 10 ms; no son microbenchmark exacto
del KDF. No se midió RSS ni convivencia con captura/serial real. Los resultados
solo justifican investigar 64 MiB sin bajar de las alternativas OWASP examinadas.

Antes de activar en Jetson: repetir manualmente sin carga física peligrosa,
comprobar disponibilidad de scrypt, presupuesto de RAM/RSS real y latencia con
los componentes autorizados. Objetivo orientativo: verificación menor de un
segundo y sin perjudicar heartbeat/control; no gate basado en esta laptop.
Si no cumple, revisar perfil/recursos: no bajar coste o cambiar a hash débil
automáticamente. No se solicita instalar librerías, cambiar JetPack o provisionar
credenciales reales para ejecutar este probe sintético.

## 5. Secuencia inmediata y pruebas de aceptación

1. Confirmar comportamiento de sección3 y perfil técnico de sección2. La
   propuesta no equivale a aprobación del usuario por estar en un commit.
2. Implementar credencial/formato, persistencia/migración aditiva y política de
   sesión/intentos con fakes y SQLite temporal, sin listener ni provisión real.
3. Probar contraseña incorrecta, corrupción, coste desconocido, límites exactos,
   giro/retroceso de reloj, restart, busy/cancelación, logout/rotación durante
   verificación y storage lleno. Verificación en worker sin bloquear heartbeat.
4. Conectar IPC autenticado solo lectura: permisos/peer de Linux real, sesiones
   no transferibles y snapshots de sensores/estado; UI con refresco automático.
   No control físico, reset administrativo o cámara local implícitos.

Pruebas del probe usan derivación simulada para no cargar cada CI con hashes de
128 MiB. Comprueban coste/memoria fijos, un worker, métricas sin secretos,
controles negativos y fallo sin fallback. El KDF real se midió únicamente en
las ejecuciones opt-in descritas. Eso no prueba autenticación, IPC o Jetson.

Validación final local: seis pruebas nuevas; suite Edge233 enumerados/229 PASS/
4 opt-in skips Windows14.007s y Linux sin red24.538s. Compilación/pip check/diff
PASS. Las cuatro omisiones históricas siguen siendo dos peers firmware, MQTT
y Sync cross-repo; no se añadieron skips. CI del probe aún no publicada.
