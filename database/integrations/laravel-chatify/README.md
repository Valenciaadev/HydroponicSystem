# Integración Laravel / Chatify

Este directorio documenta el contrato entre HydroBox DB v2 y las capas administradas por Laravel, Sanctum y Chatify.

## Principio de propiedad

HydroBox utiliza una única base de datos lógica, pero no todos los objetos pertenecen al mismo responsable.

### HydroBox Core

La definición oficial de las entidades compartidas del dominio se encuentra en `database/core`.

El Core es responsable, entre otras entidades, de:

- `users`
- roles y estados de usuario
- cultivos y ciclos
- sensores y rangos
- telemetría
- actuadores y comandos
- nutrientes y aplicaciones
- sync outbox

### Laravel / Sanctum / Chatify

Las tablas internas necesarias exclusivamente para el funcionamiento de Laravel, Sanctum o Chatify continúan siendo propiedad de las migraciones del proyecto Web.

No deben duplicarse dentro de `database/core` como una segunda fuente de verdad.

## Compatibilidad de users

La tabla Core `users` mantiene los campos requeridos actualmente para interoperar con Laravel y Chatify, incluyendo:

- `id`
- `name`
- `email`
- `email_verified_at`
- `password`
- `remember_token`
- `avatar`
- `active_status`
- `dark_mode`
- `messenger_color`
- `created_at`
- `updated_at`

Los campos específicos del perfil de HydroBox se separan en `user_profiles`.

## Validaciones futuras de integración

Esta integración deberá comprobar, cuando se adapte el backend Web a DB v2:

- Compatibilidad del modelo Laravel `User`.
- Compatibilidad de autenticación.
- Compatibilidad con Sanctum.
- Compatibilidad de los campos requeridos por Chatify.
- `ch_messages`.
- `ch_favorites`.
- Tablas internas requeridas por Laravel.
- Tablas requeridas por Sanctum.
- Relaciones y claves foráneas necesarias.
- Comportamiento de altas, cambios de estado y autenticación de usuarios.

## Regla

Cuando exista una diferencia entre la definición de una entidad compartida y una migración del proyecto Web, debe definirse explícitamente cuál capa es propietaria del objeto.

No deben mantenerse dos definiciones independientes del mismo objeto de dominio.
