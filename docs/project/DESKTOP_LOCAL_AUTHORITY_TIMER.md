# Devolución automática de autoridad — DEC-095

2026-11-03. Misma autoridad/coordinador/store/worker; no otro servicio, cola,
tabla, contrato de red o permiso IPC. La interfaz WRITE sigue pendiente.

Guardar en el journal existente, junto con la primera admisión, un ancla de
tiempo monotónico y su época de arranque. Linux usa el UUID del kernel de ese
arranque; otros entornos sin esa identidad usan una época por instancia. Un
reloj sintético puede fijar su época para probar reinicios. El ancla se liga
al hash de la intervención original. Duplicados nunca la vuelven a crear.

Durante el mismo arranque, incluso tras reiniciar Edge, el tiempo restante
sale del reloj monotónico; cambios UTC no lo renuevan ni adelantan. Si cambia
el arranque completo, obtener solo el resto hasta occurred_at+300000ms usando
UTC y persistir inmediatamente un ancla de la nueva época. UTC anterior a la
admisión o regresión monotónica de la misma época son errores explícitos de
reloj: no inventar vencimiento ni otra intervención. Tras un arranque completo
se necesita una hora UTC válida; no se pretende medir apagado sin reloj fiable.
Registros internos anteriores con admisión física probada pero sin ancla usan
esa misma fecha original; nunca reciben cinco minutos nuevos. Metadata sola
sigue sin ser admisión. No se reescribe la procedencia ni la orden original.

Al vencer, una transacción registra local_period_elapsed como sucesor de la
cabeza actual y retira exclusivamente el hold de su comando. No borrar historia,
otra intervención o ALL_OFF global. La publicación usa el mismo Sync causal.
El worker de recuperación existente comprueba los tres actuadores aunque el
enlace físico no esté listo; cerrar UI/sesión no interviene en el temporizador.

La regla se reevalúa con su definición/evidencia actual. Una intención vieja
de otra generación no satisface el memo de estado ni reutiliza su UUID; el
identificador interno incluye la generación. Se conservan frescura, cooldown y
safety, y una actuación local incierta sigue requiriendo QUERY antes de otra
contradictoria. La devolución no es un ACK ni un COMMAND automático por sí sola.

Implementado localmente. Un reloj no verificable registra un diagnóstico acotado
por intervención y conserva ese actuador en local; los demás continúan. Sin
cabezas locales el tick solo lee, no abre transacciones de escritura. La nueva
intervención reemplaza su hold por causalidad, incluso si UTC retrocede; el
comportamiento previo de holds no locales conserva su máximo. No se añade
configuración de activación. La regla tampoco guarda un memo de éxito cuando
el intento ya terminó failed/expired.

Verificación CPython3.10:26 casos nuevos;74 focales PASS15.114s. Suite final
559 enumeradas por plataforma: Windows513 PASS/46 skips71.388s y Linux550 PASS/
9 skips54.702s, omisiones existentes. Compile/diff y ocho contratos/espejos PASS.
Linux en imagen existente sin red, fuentes solo lectura y copia nativa efímera;
sin DB persistente, credencial real, dispositivo físico o servidor modificados.
Logs del workspace: `.artifacts/recovery-20261103/local-timer-*-final.txt`.

Un fixture inicial esperaba OFF de una regla que nunca se activaba; se corrigió
para definir explícitamente una regla activa OFF, conservando el motor previo.
La revisión detectó el hold residual tras UTC atrás y añadió la regresión antes
de cerrar el bloque. No se relajaron límites ni se omitieron fallos.

437b712/072dfa5 publicados con autorización: Ecosystem41613330059 SUCCESS.
Ese run cubre la admisión anterior, no este temporizador posterior. La admisión
humana sigue sin composición ni IPC/UI WRITE; la devolución sí usa el worker
existente para admisiones demostradas. Próximo: conectar control local a IPC y
Desktop manteniendo v1 read-only compatible, sin hardware/deployment. #27 OPEN.
