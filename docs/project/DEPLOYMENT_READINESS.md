# HydroBox — Readiness de ecosistema y despliegue

Actualizado: **2026-10-10**.

Este documento distingue la integración comprobable en desarrollo, la
preparación del producto para un piloto y la operación real. No autoriza
deployment, uso de secretos, cambios de hardware ni flasheo de firmware.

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

Smart Rules (`HD-019`) no es requisito para el control básico del piloto salvo
que sus criterios de aceptación se incluyan expresamente en el alcance del
piloto. ML/IA no bloquea ninguno de estos hitos y permanece después de datos y
operación real confiables.

## 2. Ventana de intervención del servidor universitario

### Alternativa de servidor propio — en evaluación, no desplegada

El usuario está preparando/mejorando una computadora antigua y estima poder
evaluarla aproximadamente en una semana. Si resulta adecuada, desea usarla
como alternativa al servidor universitario para el piloto; si no, se conserva
el plan universitario. Es una posibilidad comunicada, **no una selección final
de infraestructura, fecha garantizada ni autorización de deployment**.

Antes de elegir se solicitarán datos no secretos: CPU/arquitectura, RAM,
almacenamiento y estado del disco, OS, disponibilidad/energía y red. La ubicación
de Jetson y los clientes también importa: un ensayo en la misma LAN no demuestra
acceso Mobile desde otra red. IP pública/CGNAT, DNS/TLS y conectividad se deberán
comprobar, no asumir que desaparecen todos los problemas de red/firewall.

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

La implementación Edge actual está validada mediante simulación. La Jetson se
necesita durante `HD-013` y de nuevo en `HD-023`; la cámara añade trabajo en
`HD-018`.

Antes de actuar sobre la Jetson se entregará un runbook con inventario,
preflight, comandos, resultado esperado, diagnóstico y rollback.

El usuario confirmó que realizará los pasos manualmente cuando sean necesarios.
Avisar antes de cada intervención con qué se hará, comandos concretos, salida
esperada y cómo regresar al estado anterior. No pedir cambios físicos ni
instalaciones preventivas mientras solo se valide software/CI. El receiver
Desktop opcional requiere verificar OS/Python/glibc de esa Jetson antes de
instalarlo; resolver wheels ARM64 no acredita compatibilidad JetPack.

Como mínimo se deberá confirmar/configurar:

- modelo, arquitectura, JetPack/Ubuntu y recursos disponibles;
- usuario de servicio y permisos mínimos;
- runtime/dependencias Edge y servicio `systemd`;
- red, DNS, hora, firewall, logs y rotación;
- identidad/certificados para API y MQTT, inyectados fuera del repositorio;
- conexión Arduino estable por `/dev/serial/by-id/...`, reglas `udev` y grupo
  serial;
- camera adapter y permisos cuando se ejecute `HD-018`;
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
