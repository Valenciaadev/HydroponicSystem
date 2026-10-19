# Desktop — migración B: un mismo flujo API

2026-10-19. **B aceptada por el usuario; migración parcial, no terminada.**
Desktop #27/Fase31 sigue OPEN. Sustituye como destino el doble login de DEC-080.
No autoriza deployment, secretos, hardware ni contratos incompatibles.
No implementar A como paso intermedio.

## Resultado exigido

Desktop, Web y Mobile usan la misma autoridad de cuentas, permisos y sitio del
backend existente. Desktop no autentica en Core para después pedir otro login
API: una sesión humana API debe servir a sus funcionalidades, incluida cámara.
El servidor autoriza cada operación. La UI no eleva privilegios mediante
selector de rol, ID local o coincidencia de correo.

No se crea otro backend/API, almacén de usuarios ni sincronizador de passwords.
La migración no fusiona las cuentas Core y API existentes: no borrar usuarios/
historial ni vincularlos automáticamente por email/ID.

## Primer bloque implementado: 3ae8d96

- [APIConfig](../../config/api.py): origen HTTPS/sitio sin relay. Nombres no
  secretos HYDROBOX_API_BASE_URL y HYDROBOX_API_SITE_KEY. No carga .env ni activa
  Main; no adopta silenciosamente la configuración antigua de cámara.
- [APIClient](../../services/api_client.py): extracción del transporte seguro
  existente y token/refresh/logout/me. Misma CA/hostname, sin redirects ni
  proxies heredados, respuesta acotada/envelope v1 y errores públicos fijos.
  La identidad general exige profile:read, no camera:read ni relay configurado.
  Este adapter cubre autenticación; no afirma soportar todavía todos los
  DTO/listados paginados de dominio.
- [APIHumanSession](../../services/api_session.py): login, invalidación local,
  expiración, renovación serializada y cleanup best-effort comunes. Tokens solo
  en memoria; sin contraseña retenida, Qt o DB. Refresh incierto no se repite.
  Dos workers comparten una rotación; cada revalidación consulta rol/sitio/scopes
  actuales. Otro UUID nunca sustituye una identidad de la misma generación,
  aunque conserve el correo. La propiedad principal presenta datos locales;
  no sustituye autorización server-side de una futura mutación.
- [CameraAPI](../../services/camera_api.py) y
  [CameraSession](../../services/camera_session.py) ya reutilizan estas bases,
  no copias del código de autenticación ni otro token store. Conservan sus
  endpoints, camera:read y aliases de imports anteriores.

**Compartir implementación aún no significa que Main y cámara compartan la
misma instancia.** El arranque sigue Core y la UI de cámara mantiene
temporalmente su diálogo/expiración anteriores. No presentar esto como B
terminada ni extender el sidecar a control. Cambiar Main ahora dejaría vistas
dependientes de IDs Core sin actor válido. Al integrar la sesión global, la
expiración de un grant de vídeo no deberá cerrar el login del usuario.

## Trabajo restante finito y orden

1. Preparar formulario/controlador de login API en segundo plano con resultado
   APIPrincipal, rol/sitio de me y logout/cancelación seguros. Probar sin ID Core
   ficticio ni cambiar prematuramente el arranque.
2. Migrar ports de lecturas/mutaciones Desktop a API con la misma sesión.
   Conservar workers/guardas útiles, filtros y refresco automático; no convertir
   fallos de escritura en reintentos automáticos. No doble INSERT Core + POST
   para commands/dosing; conservar resultado ambiguo y sent != ACK.
3. Completar contratos aditivos faltantes en v1: gestión de usuarios, edición
   de perfil/password y recuperación. Reutilizar cuentas/servicios del backend
   Web; documentar autorización, validación y revocación, probar Laravel aislado
   y actualizar OpenAPI. No reset local ni cambios incompatibles para Mobile.
4. Integrar Main y cámara con UNA instancia API. Retirar del arranque normal
   login Core, selección de rol que pretenda autorizar y login API adicional
   de cámara; retirar DB directa de las rutas migradas. Probar ambos roles,
   cambio de cuenta/sitio, expiración/revocación y caída de red.
5. Verificar cierre/operación conjunta. OFF sistémicos/Automation sin usuario y
   Edge offline conservan sus límites de autoridad de la propuesta CTRL-01;
   B no autoriza usar tokens humanos revocados ni inventar un principal de
   servicio. No activar un wiring productivo que contradiga DEC-082.

No finalizar B por mostrar un login exitoso: todas las rutas alcanzables deben
respetar identidad API, sin fallback Core implícito. Producción sigue Disabled
hasta completar transporte/autoridad/aceptación. Servidor, relay, calibración y
pruebas físicas siguen separados.

## Evidencia de este bloque

32 pruebas nuevas en [test_api_identity](../../tests/test_api_identity.py), más
una guarda de cobertura en [test_linux_packaging](../../tests/test_linux_packaging.py).
128 tests finales PASS Windows (1.481s) y Linux Python3.10 (3.048s): contratos/
transporte/sesión de cámara, controlador Qt, auth/errores de identidad, UX y
packaging. Ambos jobs linux-package incluyen el módulo nuevo; CI propia remota
pendiente de autorización de push.

Dos casos usan sesión + adapter + transporte reales con respuestas HTTPS
controladas: no son una sesión contra Laravel desplegado. Compilación de nueve
archivos, pip check y diff checks PASS. Un comando inicial de UI incluyó por
error test_desktop_ux (inexistente): produjo ImportError además de 31 tests
verdes; corregido a test_desktop_ux_regressions, suites finales sin omisiones.
Linux: contenedor efímero sin red, workspace solo lectura y temporales en /tmp;
sin MariaDB persistente. Ningún cambio Web/Mobile/Edge/Firmware ni servidor.
