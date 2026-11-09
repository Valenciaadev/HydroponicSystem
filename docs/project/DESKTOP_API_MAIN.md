# Main online B — composición y cierre

2026-10-23. Main8cc27c2 y recuperación/aceptación cc29cd4 publicados con0e48062.
No deployment ni aceptación física. Desktop
#27/Fase31 sigue OPEN. Ver CURRENT_STATE para hashes y CI del corte exacto.
CI propia40037547116 sobre0e48062: ejecución/build/lifecycle AMD64/ARM64 PASS,
2136/2083 enumerados (11 omitidos/job),40 scripts y36 media ARM64 PASS. Fallo
solo uploader/cuota; media AMD64 SKIPPED, no verde integral. Diseño offline
posterior PROPUESTO en DESKTOP_LOCAL_OFFLINE_DESIGN.md, todavía sin implementar.

## Selección y alcance

`main.create_authentication_window` selecciona `APIAuthenticationWindow` cuando
existen ambos ajustes compartidos:

- `HYDROBOX_API_BASE_URL`: URL HTTPS terminada en `/api/v1`.
- `HYDROBOX_API_SITE_KEY`: sitio autorizado por el backend.

No se modificó ninguna configuración real. Una configuración parcial/inválida
falla antes de crear el root; un error de TLS/login/API no selecciona Core.
Sin ajustes API ni locales, production muestra ahora Configuración pendiente en
el mismo root compartido: ningún login, sesión, cliente API o Core es creado.
La compatibilidad legacy sin settings queda limitada a development explícito;
no satisface B ni DEC-088 y conserva su cierre anterior. No es eliminación total
del código Core/legacy. La ruta API no permite el bypass Admin de development.
Ver DESKTOP_UNCONFIGURED_STARTUP.md y CURRENT_STATE para pruebas/CI de este cambio.

La cámara usa opcionalmente `HYDROBOX_CAMERA_RELAY_ORIGIN` HTTPS. En B toma
base/sitio/transporte de la sesión humana compartida, no las variables antiguas
de login de cámara. Sin relay no activa el sidecar ni solicita otra contraseña.
El despliegue de cámara requiere además su migration/familias y receptor/relay;
la selección local no los instala ni prueba una cámara real.

## Un solo flujo online

La inicialización de APIClient/CA/APIHumanSession ocurre en el BackgroundCall
existente, fuera de Qt. APILoginController y APILoginDialog existentes reciben
esa sesión. Tras token/me, HomeAPIPorts conecta Home y sus vistas existentes;
UUID, rol, sitio y scopes proceden del servidor, sin actor numérico Core.

Historial reutiliza HistoryPDFController de proceso y un token opaco nuevo por
login, distinto del UUID de la cuenta. Preferencias mantiene QSettings de
apariencia local y perfil/password de la misma API. No inicia control runtime,
tick de alertas/scheduler, gateway físico, DB fallback o un segundo login API.
Los puertos legacy de OFF de Main se construyen solo si se invoca esa ruta.

El timer del root observa únicamente estado local, busy, generación/autoridad
y expiración, cada100ms; NO genera otro polling HTTP. Las vistas conservan sus
READ/timers/actualización automática ya existentes. No se exige Actualizar para
completar el nuevo ciclo de sesión ni se reintentan mutaciones ambiguas.

## Orden de salida y cambio de sesión

1. Corta nuevas admisiones y el token de contexto PDF. Cierra formularios y
   presentación/timers, no la identidad que aún usa trabajo iniciado.
2. BackgroundCall.cancel_pending descarta la entrega y libera la operación si
   el runnable todavía no la reclamó. Conserva running/owner hasta completar
   su entrega Qt. Un runnable ya reclamado termina, incluso si espera el lock
   de la sesión; no se interrumpe HTTP/SQL ni se afirma rollback.
3. Retiene Home y controllers hasta terminar READ, WRITE y su consulta posterior,
   PDF, limpieza del receptor/grant y frames de modales. Un PDF todavía no
   admitido se cancela; el reemplazo ya admitido termina una sola vez y se
   espera su thread/resultado. No se elimina el archivo guardado al salir.
4. La limpieza del playback de ESTE viewer precede al logout humano mientras
   la identidad siga válida. API401/TTL mantienen sus límites de seguridad;
   no se usa una identidad posterior para limpiar una anterior.
5. Invalida tokens locales y hace un logout remoto best-effort en worker, sin
   replay. Solo después retira vistas/controllers y ofrece nuevo login o sale.
   Un cierre remoto no confirmado se comunica en el nuevo login; al salir se
   conserva el aviso visible hasta un cierre explícito, sin volver a enviar.
6. El finally de Main conserva entrega Qt y el instance lock si un app.quit
   externo se adelantó al drenaje. No abandona trabajos por ocultar la ventana.

DEC-090: esta ruta NO envía seis OFF ni detiene captura/publicación Edge. Cierra
solo el receptor/grant propio y su familia auth; Web/Mobile de otra familia,
incluso misma cuenta, se conservan por el contrato Web publicado. Revocaciones
globales de seguridad siguen siendo globales. No se garantiza continuidad física
por no enviar OFF: Jetson, Edge, red, alimentación y relay deben estar operativos.

## Evidencia y límites

`tests/test_api_application.py` prueba login/Home reales con APIClient y
transporte sintético: ambos roles, CA/factory y HTTP fuera de Qt, contexto por
login, no Core/OFF, cancelación en cola, WRITE iniciado+GET antes de logout,
READ, TTL/rol/generación, reentrada al construir Home, inicialización/login
tardíos, barrera modal, PDF real en temporales antes/después de admisión,
receptor simulado+DELETE de grant antes de logout, errores sin replay y lock.
La suite de retención prueba la reclamación/cancelación del worker sin liberar
el slot ni capturas prematuramente. CI incluye el módulo en AMD64 y ARM64.
380 regresiones finales Windows PASS sin omisiones. Linux AMD64 aislado:2028
enumerados/107 módulos multilínea en suborden del job ARM PASS,10 omitidos;
no incluía camera_api inline, ejecutado aparte junto a media/controller:86
PASS,1 omitido por OpenAPI sin checkout Web montado. No runner ARM nativo ni
todos en un único comando idéntico a CI. CI propia40024818286 sobre5085ea2
pasa ejecución/runtime AMD64/ARM64:2131/2078 enumerados (11 omitidos/job),36
media ARM64; falla solo uploader/cuota, sin verde integral.

No prueba Laravel desplegado, credenciales reales, migraciones productivas,
publicación remota ni hardware. Aceptación aislada posterior descrita abajo;
DEC-088, publicación/operación real y aceptación conjunta con hardware pendientes.
No cerrar B/#27 ni prometer offline por este wiring.

## Recuperación y aceptación con Laravel real

cc29cd4 añade al login existente un botón de recuperación Web. Abre únicamente
`/forgot-password` bajo la misma base/prefijo Laravel HTTPS, sin email ni tokens
en URL, y limpia el password escrito. Bloqueado durante login y en formularios
finalizados/ocultos; no invalida la sesión ni crea otro flujo de reset. Error al
abrir navegador es público/fijo. Conserva tema y muestra la URL API ya existente.
5 pruebas nuevas y85 finales Windows/Linux PASS. Broker Web ya existente:
38 Laravel/190 aserciones de recuperación/perfil PASS, sin correo real.

Para repetir la aceptación explícita desde Desktop:

```powershell
./scripts/verify-desktop-api.ps1
```

Requiere Docker con `mariadb:10.6.23`, Web/vendor del lock, PHP con pdo_mysql/
pdo_sqlite, venv Desktop y cryptography de tests (disponible con el receptor
opcional). Admite PythonPath/PhpPath/WebRoot explícitos. El script resuelve el
shim Herd a PHP_BINARY, usa TEMP/TMP del workspace, restaura variables al salir
y no carga la configuración real de ninguna aplicación. No usar como servidor.

Prueba7/7 Windows64.615s PASS: inicializa Core v7 desde SQL canónico en un
contenedor MariaDB tmpfs propio, puerto IPv4 loopback aleatorio y label/marker
antes de escribir/limpiar; auth Laravel SQLite `:memory:` con migraciones
explícitas, DB_URL anulada y clave solo sintética. Sirve HTTPS loopback con CA
efímera confiada solo por el proceso de prueba; conserva validación de cert/IP.
No reemplaza APIClient/transporte/sesión ni respuestas de endpoints Laravel.

Verifica roles y ocho páginas, perfil/alta con GET automático, comando `pending`
y cierre sin seis OFF, respuesta perdida tras commit sin POST repetido/ACK,
otro grant/familia de la misma cuenta que sobrevive al logout Desktop, cambio
de password con rechazo de la antigua y login normal nuevo, y GET200 del broker
Web abierto por el botón. Solo receptor físico, fullscreen y rutas Core locales
prohibidas se sustituyen en el test. No WHEP/WHIP, SMTP ni dispositivo reales.

El soporte vive en tests/support y no se incluye en el .deb. El opt-in
HYDROBOX_API_WEB_INTEGRATION=1 evita iniciar servicios en suites normales.
Todos los contenedores propios se limpian por marca; no usa volúmenes ni DB
del usuario, no cambia confianza TLS del sistema ni prepara deployment real.
