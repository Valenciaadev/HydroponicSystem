# HydroBox — Readiness de ecosistema y despliegue

## Verificación real de acceso privado — 2026-11-09

Intervención autorizada por el propietario: Debian y Jetson unidas a Tailscale,
HTTPS privado habilitado y política acotada guardada por el propietario. Desde
Jetson: certificado válido sin-k, ready200/Core12, me401, loginvacío422 y login200;
transporte del Desktop instalado también reconoce401/422. DB/FPM privados.
Desktop de Jetson configurado para la misma API con backup0600, conservando SDK.
Cuenta administradora y membresía creadas; el propietario debe establecer su
contraseña y completar primer acceso. No se acredita login válido por los probes.

Runbook: SERVER_PRIVATE_API_ACCESS.md. Lo anterior sustituye los pendientes
históricos de enlace privado de este documento, NO los de publicación pública,
SMTP de aplicación, respaldos externos, Edge/MQTT, medios o aceptación física.
No declarar HD-023/piloto/#27 terminados por HTTPS privado. No nuevas migraciones,
firmware o servicios físicos en esta intervención.

Actualizado: **2026-11-09**.

Este documento distingue la integración comprobable en desarrollo, la
preparación del producto para un piloto y la operación real. No autoriza
deployment, uso de secretos, cambios de hardware ni flasheo de firmware.

## Corte actual y prioridad

Desktop/B/offline continúa en #27. A13–A18 son requisitos de cierre aceptados
por el usuario; la aceptación física correspondiente no se traslada a una issue
posterior. A19–A21 y la equivalencia Web/Mobile siguen después de completar ese
bloque Desktop, y también son obligatorios antes del cierre.

Hay software preparado para lectura/control local, calendarios headless,
retención y cámara de la misma sesión con Core/cámara/Desktop compuestos opt-in.
Las pruebas nativas de vídeo son sintéticas: no equivalen a una Jetson instalada
ni a un Nano con firmware válido. El .deb Desktop contiene el cliente, no Edge ni
firmware. Descargar el .deb por sí solo no prepara las pruebas físicas.

Antes del martes2026-11-10 se revisará la información que enviará el usuario:
variante/chip y sketch del Nano, sensores/módulos, conexiones/pinmap, alimentación,
polaridad de relés y datos de calibración. No asumir ATmega328P, puerto, bootloader,
coeficientes, niveles ni energizar cargas. Serial nativa ya fue probada en PTY,
pero su composición/CLI física y el board adapter permanecen gated.

La fuente de cámara y el núcleo son procesos independientes de la interfaz.
Cerrar sesión/ventana de Desktop no envía OFF en B ni detiene otros viewers.
El pipeline físico y publicación real todavía necesitan validación/topología;
las pruebas con publicador remoto simulado no acreditan Web/Mobile real.
SHA, CI y evidencia vigente en CURRENT_STATE. No seleccionar como release un
artefacto por nombre solamente: debe corresponder al SHA y perfil verificados.

## 1. Hitos de funcionamiento conjunto

### A. Spine técnico integrado — IMPLEMENTADO / VERIFICADO

Desktop #32 (`HD-027`) cerró la integración contractual reproducible entre
Desktop/Core, Web/API, Mobile, Edge y Firmware mediante CI, contratos golden y
simulación. Este hito prueba compatibilidad técnica; **no** acredita servidor
universitario, broker institucional, Jetson, Arduino, cámara ni bombas reales.

### B. Ecosistema de software listo para piloto — PENDIENTE

El checkpoint coordinado de software se alcanza cuando estén cerrados:

- Desktop #27 (`HD-022`): pulido, documentación, testing integral y aceptación
  end-to-end;
- Web #10 (`WB-009`): regresión, observabilidad y hardening Web/API después de
  completar Web #7–#9;
- Mobile #10 (`MB-009`): release, accesibilidad, seguridad y regresión después
  de completar Mobile #8–#9.

Este checkpoint requiere que Desktop #21–#23 (`HD-016`–`HD-018`) y sus
consumidores Web/Mobile estén terminados. No implica todavía deployment real.

### C. Ecosistema físico listo para operar — PENDIENTE / HARDWARE GATED

Además del checkpoint B, Desktop #18 (`HD-013`) debe acreditar adaptación y
calibración contra hardware real, incluyendo pruebas HIL seguras. Desktop #28
(`HD-023`) gobierna el deployment piloto autorizado y el periodo de operación
estable. Ese es el primer punto en que puede afirmarse que las tres aplicaciones
y el sitio físico funcionan conjuntamente en el entorno real.

El alcance posterior aceptado para #27 incluye A17: reglas y calendarios
habilitados/versionados deben continuar en Edge sin servidor ni interfaz.
Este requisito prevalece sobre el alcance básico original de Smart Rules. ML/IA no bloquea ninguno de estos hitos y permanece después de datos y
operación real confiables.

## 2. Ventana de intervención del servidor

### Servidor doméstico preparado — inventario recibido, no desplegado

La VM de servidor no es la estación gráfica Desktop ni requiere instalar PyQt
para alojar Web/API/DB. Los requisitos Python/Qt del cliente y el perfil Jetson
no se trasladan a Debian 13 por compartir proyecto. Instalación, publicación
y conectividad se resolverán en el runbook del host autorizado.

El usuario confirmó el 2026-10-19 una VM exclusiva para HydroBox en su servidor
doméstico. Inventario reportado, no inspección remota:

- anfitrión Dell Vostro 470 con Intel Core i7 de tercera generación y 16 GB RAM;
- Proxmox VE; VM Debian 13 trixie x86-64/KVM, 4 vCPU, 6 GB RAM y disco de 120 GB;
- aproximadamente 105 GiB libres en la VM, conectividad IP saliente y DNS probados;
- VM192.168.0.17 con reserva DHCP reportada; el anfitrión192.168.0.50 requiere
  asegurar su exclusión del rango dinámico según el informe recibido;
- Jetson permanecerá en la red de la universidad, no en la LAN doméstica.

Ampliación reportada para C02: Docker Engine29.9.2/Compose5.6.1, logs json-file
10MB×3, backups diarios Proxmox y restauración aislada comprobada; sin servicios
productivos ni publicación IPv4 entrante. Ruta elegida /srv/hydrobox con deploy,
data, secrets y backup-staging. Informe del operador2026-11-09: Laravel12,
MariaDB11.4/Core12 y Nginx ya desplegados; tres contenedores healthy y
http://127.0.0.1:18080/_c02/ready respondió status=ready/core=12 dentro de VM.
Este informe sustituye el estado anterior de candidato sin desplegar; no es una
inspección remota realizada aquí ni identifica el SHA Web instalado.
Aplicación enlazada solo al loopback de VM: todavía SIN URL API HTTPS validada
ni solicitudes/autenticación comprobadas desde Jetson. No usar ese loopback como
URL de la Jetson ni inventar hostname/sitio o exponer puertos desde esta tarea.
Respaldos MariaDB locales cifrados cada30min, monitor10min y correo verificados
según informe; automatización de externos pausada. RPO1h/RTO8h siguen objetivos
que requieren evidencia de recuperación de aplicación, sin deducirlos solo del
cron o health. El usuario coordina servidor con GPT; no modificar ese entorno
ni instalar SQLite Edge en Debian.

Acceso confirmado por el usuario: Web y Mobile deben funcionar desde fuera de
casa solo iniciando sesión, SIN instalar/activar VPN. Publicar aplicación/API
mediante HTTPS; administración y enlace Jetson restringidos, DB no pública.
No hay dominio comprado. Elegir el mecanismo concreto de publicación/enlace
sigue pendiente: comprobar IP pública/CGNAT, permisos de la red universitaria,
TLS y conectividad real antes de comprar dominio o abrir puertos. Una red
privada para operadores/Jetson es una opción, no una instalación autorizada ni
un requisito que trasladar al usuario final. Cambiar de host no evita el
firewall universitario ni demuestra que el vídeo alcance rendimiento suficiente.

La asignación parece razonable para un piloto pequeño; no acredita capacidad
medida, salud del disco, energía/uptime ni backups. Faltan destino de respaldo
fuera del anfitrión y prueba de restauración. No se recibió inventario de
servicios instalados. No solicitar secretos ni interpretar estos datos como
autorización para provisionar o desplegar.

La baseline probada del repositorio es MariaDB 10.6; su soporte comunitario
[terminó el 2026-07-06](https://mariadb.org/mariadb-server-10-6-reaches-end-of-life-on-july-6th/).
Antes de desplegar, validar Core fresh/upgrade y consumidores con una versión
mantenida compatible con Debian 13. No instalar 10.6 por costumbre ni declarar
compatibilidad productiva de otra versión sin pruebas aisladas.

El cambio de host no elimina API/Web, MariaDB privada, MQTT TLS/ACL, relay de
vídeo, backups/restauración, logs ni supervisión. Se mantienen arquitectura y
gates existentes; no abrir DB/broker/SSH a Internet por defecto ni provisionar
ahora. Este documento será parametrizado para el host que finalmente se acepte.

Web #4 (`WB-005`) terminó el **diseño** de infraestructura; no instaló ni
configuró infraestructura real.

1. Durante Desktop #27 (`HD-022`) se prepara y verifica el runbook, inventario,
   configuración abstracta, preflight, rollback y criterios de aceptación.
2. Antes de Desktop #28 (`HD-023`) se solicita al responsable del servidor la
   información no secreta necesaria y se entrega una guía paso a paso.
3. Dentro de `HD-023`, y solo con autorización explícita, se aprovisiona o se
   guía manualmente la instalación real.

El alcance previsto del servidor es:

- DNS y TLS/HTTPS;
- reverse proxy;
- Web Laravel y API central;
- MariaDB central en red privada;
- broker MQTT con TLS, identidades y ACL;
- workers, colas y scheduler que confirme el runtime Web definitivo;
- firewall y permisos mínimos;
- secretos fuera de Git;
- backups con restore drill;
- logs, métricas, health checks y reinicio supervisado.

No se deben enviar credenciales por documentación, commits ni conversación. El
responsable puede ejecutar el runbook manualmente o conceder acceso controlado;
ninguna de las dos opciones se presume de antemano.

## 3. Ventana de intervención de Jetson

Edge tiene pruebas unitarias/integración/contratos, peer C++ host, PTY y vídeo
sintético nativo. La Jetson real se necesita para A13–A18 de #27, adaptación y
calibración de HD-013 y después operación autorizada HD-023. No hay aceptación
física por ejecutar fixtures de HD-018 en CI.

Antes de actuar sobre la Jetson se entregará un runbook con inventario,
preflight, comandos, resultado esperado, diagnóstico y rollback.

El usuario confirmó que realizará los pasos manualmente cuando sean necesarios.
Avisar antes de cada intervención con qué se hará, comandos concretos, salida
esperada y cómo regresar al estado anterior. No pedir cambios físicos ni
instalaciones preventivas mientras solo se valide software/CI. El receiver
Desktop opcional requiere verificar OS/Python/glibc de esa Jetson antes de
instalarlo; resolver wheels ARM64 no acredita compatibilidad JetPack.

Como mínimo se deberá confirmar/configurar:

- inventario ya recibido: Orin Nano8GB, L4T36.4.7/Ubuntu22.04 ARM64,
  GStreamer1.20.3 y MX Brio705 con plugins/caps MJPEG720p30 conocidos; completar
  Python3.10.12/glibc2.35 y fkppl UID/GID1000 ya recibidos; completar roles de
  servicios, espacio y estado de instalación. Ver guía de receptor Jetson; no
  repetir versiones/grupos ya recibidos;
- usuario de servicio y permisos mínimos;
- runtime/dependencias Edge y servicio `systemd`;
- red, DNS, hora, firewall, logs y rotación;
- identidad/certificados para API y MQTT, inyectados fuera del repositorio;
- conexión Arduino estable por `/dev/serial/by-id/...`, reglas `udev` y grupo
  serial;
- adapter de cámara, roles/UIDs, endpoints y mismo boot/namespace monotónico
  antes de activar captura física o declarar A15 aceptado;
- almacenamiento offline, reconexión, health y arranque automático;
- HIL y calibración sin energizar actuadores fuera de un procedimiento seguro.

Pinout, wiring, niveles eléctricos, flasheo y activación de bombas son HARD
GATES. El usuario puede ejecutar manualmente las instrucciones o proporcionar
un entorno de acceso autorizado; instalar Codex en la Jetson o el servidor es
opcional, no un requisito.

## 4. Secuencia desde el estado actual

```text
HD-016 alertas
→ HD-017 seguridad
→ HD-018 cámara
→ consumidores Web/Mobile y hardening final (WB-008/WB-009, MB-007–MB-009)
→ HD-013 calibración/HIL cuando el hardware esté disponible
→ HD-022 / WB-009 / MB-009: checkpoint software listo para piloto
→ preflight y autorización de servidor + Jetson
→ HD-023: deployment piloto y operación real
```

La documentación canónica debe anunciar el gate antes de solicitar acceso,
secretos o acciones físicas, y registrar después la evidencia realmente
obtenida sin convertir supuestos en estado IMPLEMENTADO.
