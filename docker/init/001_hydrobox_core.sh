#!/bin/bash

set -Eeuo pipefail
shopt -s nullglob

HYDROBOX_DATABASE_ROOT="/opt/hydrobox/database"
MARIADB_SOCKET="${MARIADB_SOCKET:-/run/mysqld/mysqld.sock}"

log() {
    printf '%s [HydroBox DB v2] %s\n' \
        "$(date --iso-8601=seconds)" \
        "$*"
}

die() {
    log "ERROR: $*" >&2
    exit 1
}

run_sql_file() {
    local file="$1"

    log "Ejecutando: ${file#"$HYDROBOX_DATABASE_ROOT/"}"

    MYSQL_PWD="$MARIADB_ROOT_PASSWORD" \
        mariadb \
        --protocol=socket \
        --socket="$MARIADB_SOCKET" \
        -uroot \
        < "$file"
}

run_sql_dir() {
    local directory="$1"
    local files=("$directory"/*.sql)

    if [ "${#files[@]}" -eq 0 ]; then
        log "Sin archivos SQL: ${directory#"$HYDROBOX_DATABASE_ROOT/"}"
        return 0
    fi

    local file

    for file in "${files[@]}"; do
        run_sql_file "$file"
    done
}

if [ ! -d "$HYDROBOX_DATABASE_ROOT" ]; then
    die "No se encontró $HYDROBOX_DATABASE_ROOT"
fi

if [ -z "${MARIADB_ROOT_PASSWORD:-}" ]; then
    die "MARIADB_ROOT_PASSWORD no está configurada"
fi

if [ ! -S "$MARIADB_SOCKET" ]; then
    die "No existe el socket temporal de MariaDB: $MARIADB_SOCKET"
fi

log "Iniciando instalación del Core oficial"

run_sql_dir "$HYDROBOX_DATABASE_ROOT/scripts/init"

run_sql_dir "$HYDROBOX_DATABASE_ROOT/core/ddl/tables"
run_sql_dir "$HYDROBOX_DATABASE_ROOT/core/ddl/functions"
run_sql_dir "$HYDROBOX_DATABASE_ROOT/core/ddl/procedures"
run_sql_dir "$HYDROBOX_DATABASE_ROOT/core/ddl/triggers"
run_sql_dir "$HYDROBOX_DATABASE_ROOT/core/ddl/views"

run_sql_dir "$HYDROBOX_DATABASE_ROOT/core/dml/catalogs"
run_sql_dir "$HYDROBOX_DATABASE_ROOT/core/dml/seeds"

if [ -n "${MARIADB_USER:-}" ]; then

    app_user="$MARIADB_USER"
    app_host="${MARIADB_USER_HOST:-%}"

    if [[ ! "$app_user" =~ ^[A-Za-z0-9._-]+$ ]]; then
        die "MARIADB_USER contiene caracteres no permitidos para este bootstrap"
    fi

    if [[ ! "$app_host" =~ ^[%A-Za-z0-9._:-]+$ ]]; then
        die "MARIADB_USER_HOST contiene caracteres no permitidos para este bootstrap"
    fi

    log "Otorgando permisos de hydrobox al usuario de aplicación: ${app_user}@${app_host}"

    MYSQL_PWD="$MARIADB_ROOT_PASSWORD" \
        mariadb \
        --protocol=socket \
        --socket="$MARIADB_SOCKET" \
        -uroot <<EOSQL
GRANT ALL PRIVILEGES
ON \`hydrobox\`.*
TO '${app_user}'@'${app_host}';
EOSQL
fi

log "Instalación del Core oficial completada"
