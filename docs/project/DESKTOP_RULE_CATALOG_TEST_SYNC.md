# CI-06 — esperar escrituras aceptadas en pruebas de catálogos

2026-10-16. Fix2474542 publicado conc6b24cb/1add2a9. Test-only,
Fase31 / Desktop #27 OPEN. No runtime/SQL/servicios nuevos.

Propia CI38976160243 SUCCESS ambos jobs intento1,871/826 UI/API (1 skip por
job), nueva prueba retenida/17 dosis/23 eliminación presentes ambas;15 scripts
y ambos27 media/runtime/renders/artifacts PASS. Sin rerun del fallo anterior.

## Incidente y causa reproducible

Push autorizado17a1578/11166b2 cumplido. Propia CI38973294768, intento1,
SHA11166b224c3f4a7bd48979f3c84ccebc0ae6300c: ARM64 SUCCESS,808 UI/API con1
skip OpenAPI,27 media y artifact; amd64 FAILURE en Verify packaged runtime
and instance lock,853 UI/API con1 fail/1 error secundario/1 skip. Sus15 scripts
pasaron, pero no acreditar runtime/renders/media posteriores saltados por el
fallo. Los23 tests de eliminación aparecen en ambas arquitecturas y no son la
aserción fallida. No rerun para ocultar el incidente.

test_confirmed_edit_keeps_version_and_selected_keys afirma update_automation
una vez inmediatamente después de edit_rule. Desde la edición async, el método
devuelve cuando la escritura fue aceptada, no necesariamente ejecutada. El
worker aún pendiente explica call_count0. GeneratorExit del generador/subTest
es secundario a esa aserción; no evidencia de un crash nativo ni de pérdida de
escritura. La prueba de crear tenía el mismo supuesto temporal latente.

Una sonda QA retiene edit_automation antes de invocar el puerto: reproduce la
misma aserción call_count0 y GeneratorExit en el árbol actual y en archive limpio
fd07e8a, anterior a eliminación. No atribuir el incidente a borrado lógico ni a
Windows/Linux. No se midió ni se exige un plazo de ejecución inmediato del pool.

## Corrección

wait_write usa wait acotado existente para terminar writer/pending/reconciliación
READ antes de comprobar payload. Se conservan todas las aserciones: exactamente
una llamada, UUID, actor, actuator_key, sensor_key y expected_version por familia.
También en crear, preservando nombre/actor y conteos de catálogos. teardown
espera además al writer antes de destruir. No cambia sleeps para disimular el
error, no elimina tests ni acepta menos llamadas, no toca producto.

Una nueva regresión recorre crear/editar × Auto/Smart con escritura retenida:
el método ya devolvió, call_count0, writer/pending activos, Qt progresa; al liberar
espera reconciliación y exige una llamada con payload/versión correctos. La
sonda del caso original ahora pasa cuando la prueba espera explícitamente:
el control de liberación está en Qt, no un callback Qt ejecutado por worker.
97 focales iniciales PASS; módulo ya incluido/guardado en ambos jobs CI.
153/153 finales por perfil Windows Qt windows explícito/Linux vendor/venv PASS,
Linux offline/network none sobre imagen existente. Sonda original positiva PASS.
Compilación/diff/staging completo PASS; sin retry remoto. Publicación/CI propias
cumplidas arriba. No se suprimió la aserción ni se declara verde el run fallido.

## Alcance de evidencia

El bloque de producto c6b24cb pasó1009 oficiales fresh Corev7/MariaDB10.6
temporal/cleanup y135 focales por perfil Windows Qt windows explícito/Linux
vendor/venv ANTES de este cambio test-only. No presentarlos como suite completa
con la nueva prueba adicional. El ajuste final se valida focalmente sin repetir
DB completa por costumbre; su propia CI publicada pasó como consta arriba.
QA ignorado .hydrobox-review-20261016/catalog-write-sync/ y dose-lifecycle/.

Ambos jobs/catálogos/dosis/eliminación y resto del pipeline ya verificados.
Sucesor locald242de9 protege toggle manual y conserva SAFE_OFF simulado;
su PROPIA CI aún pendiente. DESKTOP_ACTUATOR_TOGGLE_LIFECYCLE.md. Después de ella,
diseño de operación completa/ownership compatible con SAFE_OFF/ticks.
#27/PERF-01/CTRL-01/OPS-01 abiertos;
sin hardware/servidor/.env/DB persistente ni Web/Mobile/Firmware/Legacy.
