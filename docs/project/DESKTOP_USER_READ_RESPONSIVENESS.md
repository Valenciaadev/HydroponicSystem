# PERF-01 — Lecturas de Gestión de usuarios

2026-10-11. HD-022 / Desktop #27 abierto. Publicado `087d16d`/`0a8d90c`;
CI `38178177732` global RED por renderer amd64, ARM64 SUCCESS; sucesor
`38179656840` / `03d6d1b` SUCCESS ambos jobs, primer intento, tras fix renderer.

## Alcance

Home administrativo crea UserManagementView con defer_load=True: consulta
list_users(active_only=True) en BackgroundCall, no dentro del constructor UI.
La función worker captura únicamente el método del repository; identidad se
lee en el hilo Qt antes de arrancar. El resultado vuelve queued al mismo hilo
Qt, se convierte al DTO legacy y excluye la cuenta propia como antes.
Actualización tras CRUD usa esa misma lectura async, sin mover escrituras.

Actualizar/Cargando y aviso inline distinguen carga/error/vacío. Error no
abre modal ni filtra diagnóstico privado; botón permite retry explícito.
Al recibir snapshot se aplican búsqueda/rol actuales, no filtros antiguos.
Payloads, validaciones, SQL, roles, transacciones y mutaciones no cambian.
La vista sigue siendo administrativa; no se añade a Home del trabajador.

## Ownership y resultados obsoletos

- BackgroundCall.cancel_delivery descarta callbacks, no cancela ni revierte
  la operación. running permanece True hasta terminar. No permite queries
  superpuestos; finished se emite en el hilo UI tras completar/desprender resultados.
- Un refresh tras mutation mientras hay lectura en vuelo descarta ese resultado
  y acumula una sola relectura, después de que termine la anterior. No se
  reintenta la mutación ni se comparte conexión/cursor Qt con el worker.
- Hide limpia filas y descarta entrega; show solicita snapshot nuevo. Una
  identidad diferente al recibir resultado impide aplicar filas de otra sesión.
  El slot se libera y no se restaura la lista antigua.
- load_data síncrono mantiene compatibilidad para callers/fixtures y también
  descarta entrega antigua; no representa una ruta async por sí mismo.

El helper agrega una señal finished; consumers previos conservan start/running
y callbacks salvo que pidan cancel_delivery explícitamente. No se traslada
ownership del scheduler, transporte, cámara, escritura de usuario o figuras.

## Evidencia

8 regresiones nuevas en test_user_read_responsiveness. Event bloquea consulta
con timeout de seguridad 2 s; timer Qt avanza durante 80 ms de espera; el
constructor no espera esa consulta y termina <500 ms en fixture. Se comprueban
thread worker distinto y aplicación de widgets en UI, cancelación de entrega
de éxito/fallo sin liberar slot temprano, coalescing de tres refresh, sesión
cambiada, hide/show, error/retry/filtros vigentes, partial render y vacío normal.
No son mediciones de DB/red/Jetson reales ni SLA de todos los clicks.

Primer fixture hide/show falló porque su padre Qt nunca estaba visible; se
ajustó a una jerarquía visible real y el caso pasa. La fixture de revisión
visual espera explicitamente el resultado antes de comprobar geometría/datos,
sin convertir esa espera de QA en un bloqueo de producción.
Regresiones existentes Windows: 36/36 PASS; nuevas 8/8 PASS, compile/pip/diff
check correctos. **387/387 Python oficiales** con MariaDB temporal/fresh Core
v7 y cleanup confirmado; **98/98 focales Linux** sin red/.env y render responsive
PASS. No SQL ni DB persistente modificados. Publicado: CI `38178177732`
pasa 235 UI/API amd64 (1 skip), incluidos Usuarios, pero falla al finalizar
renderer; ARM64 SUCCESS. Ese run se conserva fallido; el sucesor
`38179656840` SUCCESS valida el fix publicado. Ver CI-02 en
DESKTOP_RENDERER_LIFECYCLE.md.
Evidencia fuera de Git `.hydrobox-review-20261011/perf01-users/`.

## Pendiente

PERF-01 sigue abierto. READ/WRITE Cultivos, Historial/PDF y catálogos de Reglas
tienen slices posteriores publicados; CURRENT_STATE conserva refs/CI exactas.
DESKTOP_USER_MODAL_LIFECYCLE.md documenta guarda1546073 publicada con7f20ae9:
propia CI38832353569 SUCCESS ambos intento1, 645/600 UI/API y19 lifecycle
Usuarios en cada arquitectura. Altas/ediciones/desactivación usuario/epoch,
parentage y no reentrada. Esa guarda no era WRITE background. Sucesor publicado
16c9fae añade desactivación en worker para Home defer_load, slot/pending hasta
relectura, contexto y resultado ambiguo sin retry/rollback fingido; 16 nuevas,
801 oficiales/cleanup y92 focales Windows/Linux por perfil PASS. Con4cf69c4:
propia CI38836808930 SUCCESS ambos intento1, 662/617 UI/API y16 nuevas por
arquitectura, ambos27 media/renders/runtime/artifacts; sin rerun/SIGSEGV nuevo.
DESKTOP_USER_WRITE_RESPONSIVENESS.md. Edición/hash async1bf954d publicada,
slot/pending común con desactivación hasta relectura, contexto/resultado ambiguo
sin fila privada en delivery; DESKTOP_USER_EDIT_RESPONSIVENESS.md, propia
CI38876751940 SUCCESS ambos intento1,681/636 UI/API y18 nuevas ambas.
Alta gestionada async sucesora local99d2baf, mismo slot/pending y guardas;
DESKTOP_USER_REGISTRATION_RESPONSIVENESS.md, propio push/CI pendientes.
Bootstrap, standalone y
READ legacy permanecen síncronos.
Otras escrituras/volumen/draw/metadata siguen pendientes. No interrupción del
SQL en vuelo, cancelación física, paging nuevo,
marco UI nuevo, Docker/OS/infraestructura real ni aceptación visual física.
CI-02 conserva ambos SIGSEGV; corrección renderer independiente ya verificada
en `38179656840`. No equivale a demostrar el mecanismo nativo exacto.
