# HydroBox: acceso privado de API y Desktop

Estado al 9 de noviembre de 2026: conectividad privada y establecimiento de
contraseña verificados. El propietario confirmó inicio de sesión en Desktop
de la Jetson y cambio de cultivo. La aceptación completa de interfaz y hardware
continúa pendiente.

## Accesos y alcance

- Web privada: https://hydrobox.tailcf7397.ts.net/
- API compartida: https://hydrobox.tailcf7397.ts.net/api/v1
- VM Debian: 192.168.0.17, Tailscale 100.88.166.23.
- Jetson: 192.168.0.22, Tailscale 100.73.5.85.
- Laptop administradora: Tailscale 100.113.226.19.

Los dos equipos se unieron con autorización expresa del propietario. MagicDNS
se habilitó solo en Jetson; Debian conserva su resolución DNS previa. Serve
publica HTTPS únicamente dentro de la tailnet, sin Funnel, rutas de subred,
exit-node ni Tailscale SSH. La publicación pública para Web/Mobile sin VPN
sigue pendiente; estas direcciones privadas no la sustituyen.

La política central conserva laptop -> Proxmox TCP22/8006. Solo añade laptop y
Jetson -> VM TCP443, con tests de rechazo para SSH/HTTP/DB/FPM de la VM y para
Jetson -> Proxmox. El propietario guardó esa política en su panel.

## Comprobaciones ejecutadas

- Filtro de la VM actualizado: una regla recibida frente al filtro vacío anterior.
- Desde Jetson, con DNS normal y validación de certificado: ready200/Core12,
  GET /api/v1/me401, POST /api/v1/auth/token vacío422 y GET /login200.
- Desde laptop, ready200/Core12 con certificado válido.
- Transporte HTTPSJSONTransport del paquete Desktop instalado en Jetson: errores
  tipados unauthorized401 e invalid_response422, sin enviar credenciales.
- Tres contenedores saludables; MariaDB y PHP-FPM sin puertos publicados.
- Tailscaled habilitado; Serve configurado en background. No se probó reinicio
  completo ni conexión real desde la universidad.

No se deshabilitó TLS ni se sustituyó el login por desarrollo. No se activaron
Edge, firmware, MQTT, cámara, calendarios ni actuadores para estas pruebas.

## Despliegue activo en Debian

Directorio: /srv/hydrobox/deploy/workspace/Web/infra/c02

Compose activo: compose.yaml + compose.private-api.yaml, con images.lock.env y
candidate.env. El override monta nginx/private-api.conf. El backend continúa
vinculado a 127.0.0.1:18080; Serve termina HTTPS y Nginx comunica ese contexto a
PHP sin fiarse de encabezados de esquema enviados por clientes.

APP_URL se actualizó al origen HTTPS privado. Las demás líneas de app.env se
compararon sin cambios; la copia anterior se conserva exclusivamente en la VM,
en /root/hydrobox-prep-20261109/app.env.before-private-api, permisos0400.
Solo se recrearon Nginx y PHP-FPM con las imágenes existentes. La base no se
recreó ni migró. Nunca ejecutar los bootstrap/fresh/seeders C02 sobre esta DB.

El instalador inicial de Nginx en HOME de la VM conserva una versión anterior
con un flag inválido para compose run y guards de primera ejecución. No repetirlo.
La validación se completó con compose run sin --no-build; compose up sí conserva
--no-build --pull never --no-deps. La configuración fue validada antes de activar.

## Cuenta y establecimiento de contraseña

La primera cuenta administradora y su membresía se crearon en una transacción,
con el correo elegido por el propietario. Se generó una contraseña aleatoria
que se descartó; nadie debe intentar recuperar ni reutilizar una contraseña de
instalación. No crear de nuevo la cuenta al recuperar el contexto.

El enlace inicial utilizó el broker Laravel existente. El propietario YA
estableció su contraseña y el servidor confirmó versión de cuenta actualizada
y cero registros de reset pendientes. No volver a usar, leer ni emitir ese enlace.
El siguiente comando se conserva solo como referencia histórica del procedimiento
que ejecutó el propietario desde su terminal SSH:

```sh
sudo cat /root/hydrobox-prep-20261109/admin-password-setup-url.txt
```

No copiar ese enlace, su token ni la contraseña a chats, documentos o Git. La
metadata segura del archivo hermano admin-password-setup-meta.json registra la
caducidad de60min. Si caducó, revisar primero el estado de la cuenta y renovar
solo el enlace inicial con un procedimiento explícito; no repetir el bootstrap.
El generador rechaza inicializar de nuevo una cuenta con account_version mayor1.

Se verificaron26 comprobaciones en un proyecto/DB Docker efímeros: rollback del
alta si falla membresía, duplicados, UUID/rol, token guardado solo como hash,
consumo al establecer contraseña, versión de cuenta y rechazo de repetición,
además del ensayo de respaldo/restauración. No fueron pruebas sobre la DB real.

MAIL_MAILER de la aplicación permanece en log en esta etapa: no se ha validado
el envío habitual de recuperación por correo. El procedimiento inicial anterior
no requiere correo saliente ni envía mensajes.

## Desktop en Jetson

Configuración: ~/.config/hydrobox/desktop.env, permisos0600. Solo se añadieron
HYDROBOX_API_BASE_URL y HYDROBOX_API_SITE_KEY del sitio ya configurado, con permiso
específico. El identificador no se reproduce aquí. Copia previa:
~/.config/hydrobox/desktop.env.before-private-api-20261109, permisos0600.

El menú utiliza ~/.local/share/applications/hydrobox-desktop.desktop con el mismo
ID de aplicación y el PYTHONPATH del runtime opcional ya instalado. No se recreó
venv ni se reinstalaron SDK, paquete o dependencias de cámara.

El usuario ya confirmó acceso desde Desktop de la Jetson y cambio de cultivo.
El inicio normal utiliza HydroBox desde el menú y su cuenta API compartida.
No lanzar GUI con sudo ni forzar DISPLAY desde SSH. El script anterior
jetson-ui-check-d8afdc3.sh solo prueba ausencia de configuración y ya no sirve
como launcher normal cuando API está configurada.

Resumen instalado comprobado: config_exists=true, api=valid, local=absent,
user_launcher_exists=true. Recuperación local/Edge aún no provisionados.

## Respaldos y rollback

Se corrigió la carrera de arranque del respaldo con el helper
/usr/local/sbin/hydrobox-c02-wait-db y el drop-in
/etc/systemd/system/hydrobox-c02-backup.service.d/10-wait-for-db.conf.
Espera máximo180s por MariaDB saludable antes de ejecutar el dump existente.
Unidad anterior: /root/hydrobox-prep-20261109/backup.service.before.
Sintaxis, systemd verify, preflight y ejecución del servicio pasaron; no se
probó un reinicio real. Backup y backup-check volvieron a success y el archivo
cifrado posterior al alta pasó checksum. Copia externa sigue pendiente; esto no
certifica por sí solo RPO/RTO.

Rollback del acceso privado, solo si se decide revertirlo: desactivar el handler
Serve nuevo, volver al Compose base sin el override y restaurar APP_URL desde la
copia root protegida, recreando únicamente servicios afectados. No borrar DB,
volúmenes, copias, cuenta o archivos de secretos. Retirar únicamente el grant
HTTPS añadido si se revierte la política; conservar los permisos previos.

## Pendientes

La contraseña, el primer acceso Desktop y el cambio de cultivo ya están
confirmados. Continuar aceptación del resto de la interfaz y prueba fuera de casa.
Después continuar Edge/HIL con inventario real y
las restricciones de #27. Publicación pública, SMTP de aplicación, copia externa
y medios de cámara reales continúan separados y pendientes.
