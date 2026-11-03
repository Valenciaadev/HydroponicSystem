# Control local IPC v2 — integración de DEC-095

2026-11-03. Mismo socket Unix/owner, verificación de peer, acceso de recuperación,
coordinador, escritor y store. No otro daemon/puerto/DB. V1 conserva exactamente
login/snapshot/logout y sus dos scopes de lectura. V2 añade set_state y consulta
de command_status; el canal fija su versión en la primera solicitud y no permite
cambiarla para utilizar un token v1 como permiso de control. La contraseña local
sigue siendo independiente de cuentas Web; no concede administración SaaS.

V2 login anuncia actuators.local.control solo cuando el mismo coordinador está
disponible. set_state tiene UUID generado por Desktop, actuator_key reversible y
state entero0/1; nunca actor/generación/canal elegidos por el cliente. El owner
obtiene/revalida la sesión y conserva la admisión atómica ya implementada. V2
snapshot conserva las seis lecturas y seis estados e incorpora prioridad local
de los tres actuadores y el último comando de ese canal. El resultado de una
orden es recibido/aceptado/completado/fallido/expirado según evidencia original;
enviar no actualiza el estado reportado. command_status no reenvía ni renueva.

Si cierra el canal durante la espera, se retira la sesión antes de la guarda.
Si la orden ya fue admitida, se drena la operación sin cancelarla ni enviar OFF,
antes de liberar el store. Misma cola/lock y límites existentes; el deadline de
respuesta no cambia la evidencia de admisión. Error de transporte tras intento
conserva UUID/estado recibido, nunca un fallo físico inventado.

Desktop mantiene LocalReadClient v1. El cliente de control usa v2 contra Edge
actualizado; no degrada ni reenvía automáticamente credenciales/órdenes ante un
protocolo desconocido. Una instalación nueva de Desktop con control requiere
Edge v2 actualizado, mientras clientes v1 anteriores siguen leyendo ese Edge.
La UI usa el mismo BackgroundCall/slot y refresco automático. Solo muestra
Encender/Apagar para fan/led_lamp/water_pump si el grant lo permite. Pérdida de
respuesta exige consultar estado, nunca repetir WRITE; cierre no detiene cultivo
ni cámara. No hay calibración/dosing, run_for ni ALL_OFF humano en este contrato.

Verificación solo simulada/DB efímera; sin habilitar adapter físico real,
provisionar secretos, configurar Jetson/servidor ni desplegar. #27 sigue abierta.

## Evidencia del corte local

569 pruebas Edge enumeradas por plataforma: Windows514 PASS/55 skips64.504s;
Linux560 PASS/9 skips54.157s. Las nueve omisiones Windows nuevas pertenecen a
IPC Linux SO_PEERCRED; las anteriores no cambian. Diez casos IPC finales pasan
1.760s, incluyendo lectura de terminal, generación de contraseña y EOF/cierre.
Cliente/UI/Main:67 Windows PASS21.152s y68 Linux PASS22.497s. Las pruebas Linux
usan socket real y Desktop cliente real; Qt→socket de lectura también pasa.
12 casos Desktop nuevos y10 Edge; compile/diff y ocho espejos PASS. CI de
paquetes registra los módulos nuevos para AMD64/ARM64; sin CI propia nueva aún.
Logs locales .artifacts/recovery-20261103/local-control-*-final.txt. Contenedores
efímeros sin red/fuentes readonly; SQLite temporal/peer simulado. La transición
terminal de prueba es sintética, no una comprobación de hardware ni HIL.
