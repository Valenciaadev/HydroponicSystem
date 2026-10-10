from datetime import datetime, timezone

from models.repositories.base import RepositoryBase


class UserRepository(RepositoryBase):
    """
    Persistence boundary for HydroBox identities.

    DB v2 stores all account identities in users and uses
    roles/user_statuses instead of separate administrator and
    worker tables.
    """

    @staticmethod
    def _utc_now_naive():
        return (
            datetime.now(timezone.utc)
            .replace(tzinfo=None)
        )

    @staticmethod
    def _normalize_email(email):
        email = str(
            email or ""
        ).strip().lower()

        if not email:
            raise ValueError(
                "El correo electrónico "
                "es obligatorio."
            )

        return email

    @staticmethod
    def _display_name(
        first_name,
        paternal_last_name=None,
        maternal_last_name=None,
    ):
        parts = [
            str(first_name or "").strip(),
            str(paternal_last_name or "").strip(),
            str(maternal_last_name or "").strip(),
        ]

        return " ".join(
            part
            for part in parts
            if part
        )

    @staticmethod
    def _validate_user_id(user_id):
        try:
            user_id = int(user_id)

        except (
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                "user_id debe ser un entero válido."
            ) from error

        if user_id <= 0:
            raise ValueError(
                "user_id debe ser mayor que cero."
            )

        return user_id

    def _get_role_id(
        self,
        cursor,
        role_key,
    ):
        role_key = str(
            role_key or ""
        ).strip()

        cursor.execute(
            """
            SELECT role_id
            FROM roles
            WHERE role_key = %s
              AND is_active = 1
            LIMIT 1
            """,
            (role_key,),
        )

        row = cursor.fetchone()

        if row is None:
            raise ValueError(
                f"Rol inválido o inactivo: {role_key}"
            )

        return row["role_id"]

    def _get_status_id(
        self,
        cursor,
        status_key,
    ):
        status_key = str(
            status_key or ""
        ).strip()

        cursor.execute(
            """
            SELECT user_status_id
            FROM user_statuses
            WHERE status_key = %s
              AND is_active = 1
            LIMIT 1
            """,
            (status_key,),
        )

        row = cursor.fetchone()

        if row is None:
            raise ValueError(
                "Estado de usuario inválido "
                f"o inactivo: {status_key}"
            )

        return row["user_status_id"]

    def get_by_email(
        self,
        email,
        active_only=False,
        role_key=None,
    ):
        """
        Return one canonical user record by email.

        Password hash is included because authentication needs it;
        callers must never expose it in UI/logs.
        """
        email = self._normalize_email(
            email
        )

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            sql = """
                SELECT
                    u.id,
                    u.name,
                    u.email,
                    u.password,

                    r.role_key,
                    r.name AS role_name,

                    us.status_key,
                    us.name AS status_name,

                    up.first_name,
                    up.paternal_last_name,
                    up.maternal_last_name,
                    up.phone,

                    u.avatar,
                    u.created_at,
                    u.updated_at

                FROM users AS u

                INNER JOIN roles AS r
                    ON r.role_id = u.role_id

                INNER JOIN user_statuses AS us
                    ON us.user_status_id =
                       u.user_status_id

                LEFT JOIN user_profiles AS up
                    ON up.user_id = u.id

                WHERE u.email = %s
            """

            params = [
                email,
            ]

            if active_only:
                sql += """
                    AND us.status_key = 'active'
                """

            if role_key is not None:
                sql += """
                    AND r.role_key = %s
                """

                params.append(
                    str(role_key).strip()
                )

            sql += """
                LIMIT 1
            """

            cursor.execute(
                sql,
                tuple(params),
            )

            return cursor.fetchone()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_by_id(
        self,
        user_id,
    ):
        user_id = self._validate_user_id(
            user_id
        )

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT
                    u.id,
                    u.name,
                    u.email,
                    u.password,

                    r.role_key,
                    r.name AS role_name,

                    us.status_key,
                    us.name AS status_name,

                    up.first_name,
                    up.paternal_last_name,
                    up.maternal_last_name,
                    up.phone,

                    u.avatar,
                    u.created_at,
                    u.updated_at

                FROM users AS u

                INNER JOIN roles AS r
                    ON r.role_id = u.role_id

                INNER JOIN user_statuses AS us
                    ON us.user_status_id =
                       u.user_status_id

                LEFT JOIN user_profiles AS up
                    ON up.user_id = u.id

                WHERE u.id = %s
                LIMIT 1
                """,
                (user_id,),
            )

            return cursor.fetchone()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def has_active_administrator(self):
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT EXISTS(
                    SELECT 1
                    FROM users AS u

                    INNER JOIN roles AS r
                        ON r.role_id = u.role_id

                    INNER JOIN user_statuses AS us
                        ON us.user_status_id =
                           u.user_status_id

                    WHERE r.role_key = 'administrator'
                      AND us.status_key = 'active'
                ) AS has_admin
                """
            )

            row = cursor.fetchone()

            return bool(
                row["has_admin"]
            )

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def count_active_administrators(self):
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT COUNT(*) AS total
                FROM users AS u

                INNER JOIN roles AS r
                    ON r.role_id = u.role_id

                INNER JOIN user_statuses AS us
                    ON us.user_status_id =
                       u.user_status_id

                WHERE r.role_key = 'administrator'
                  AND us.status_key = 'active'
                """
            )

            return int(
                cursor.fetchone()["total"]
            )

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def list_users(
        self,
        active_only=True,
    ):
        """
        Return users ordered by creation/id.

        active_only=True preserves the current Desktop behavior:
        a deactivated account disappears from the normal manager.
        """
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            sql = """
                SELECT
                    u.id,
                    u.name,
                    u.email,

                    r.role_key,
                    r.name AS role_name,

                    us.status_key,
                    us.name AS status_name,

                    up.first_name,
                    up.paternal_last_name,
                    up.maternal_last_name,
                    up.phone,

                    u.avatar,
                    u.created_at,
                    u.updated_at

                FROM users AS u

                INNER JOIN roles AS r
                    ON r.role_id = u.role_id

                INNER JOIN user_statuses AS us
                    ON us.user_status_id =
                       u.user_status_id

                LEFT JOIN user_profiles AS up
                    ON up.user_id = u.id
            """

            if active_only:
                sql += """
                    WHERE us.status_key = 'active'
                """

            sql += """
                ORDER BY
                    u.created_at,
                    u.id
            """

            cursor.execute(
                sql
            )

            return cursor.fetchall()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def create_user(
        self,
        *,
        first_name,
        paternal_last_name,
        maternal_last_name,
        email,
        phone,
        password_hash,
        role_key,
        status_key="active",
    ):
        first_name = str(
            first_name or ""
        ).strip()

        paternal_last_name = str(
            paternal_last_name or ""
        ).strip()

        maternal_last_name = str(
            maternal_last_name or ""
        ).strip()

        phone = str(
            phone or ""
        ).strip()

        password_hash = str(
            password_hash or ""
        ).strip()

        if not first_name:
            raise ValueError(
                "El nombre es obligatorio."
            )

        if not password_hash:
            raise ValueError(
                "El hash de contraseña "
                "es obligatorio."
            )

        email = self._normalize_email(
            email
        )

        display_name = self._display_name(
            first_name,
            paternal_last_name,
            maternal_last_name,
        )

        now = self._utc_now_naive()

        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()

            cursor = connection.cursor(
                dictionary=True
            )

            role_id = self._get_role_id(
                cursor,
                role_key,
            )

            status_id = self._get_status_id(
                cursor,
                status_key,
            )

            cursor.execute(
                """
                INSERT INTO users
                (
                    role_id,
                    user_status_id,
                    name,
                    email,
                    password,
                    created_at,
                    updated_at
                )
                VALUES
                (
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s
                )
                """,
                (
                    role_id,
                    status_id,
                    display_name,
                    email,
                    password_hash,
                    now,
                    now,
                ),
            )

            user_id = (
                cursor.lastrowid
            )

            cursor.execute(
                """
                INSERT INTO user_profiles
                (
                    user_id,
                    first_name,
                    paternal_last_name,
                    maternal_last_name,
                    phone,
                    created_at,
                    updated_at
                )
                VALUES
                (
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s
                )
                """,
                (
                    user_id,
                    first_name,
                    paternal_last_name or None,
                    maternal_last_name or None,
                    phone or None,
                    now,
                    now,
                ),
            )

            connection.commit()

            return self.get_by_id(
                user_id
            )

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def update_user(
        self,
        user_id,
        *,
        first_name,
        paternal_last_name,
        maternal_last_name,
        email,
        password_hash=None,
    ):
        user_id = self._validate_user_id(
            user_id
        )

        first_name = str(
            first_name or ""
        ).strip()

        paternal_last_name = str(
            paternal_last_name or ""
        ).strip()

        maternal_last_name = str(
            maternal_last_name or ""
        ).strip()

        if not first_name:
            raise ValueError(
                "El nombre es obligatorio."
            )

        email = self._normalize_email(
            email
        )

        display_name = self._display_name(
            first_name,
            paternal_last_name,
            maternal_last_name,
        )

        now = self._utc_now_naive()

        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()

            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT id
                FROM users
                WHERE id = %s
                FOR UPDATE
                """,
                (user_id,),
            )

            if cursor.fetchone() is None:
                raise ValueError(
                    "El usuario no existe."
                )

            if password_hash:
                cursor.execute(
                    """
                    UPDATE users
                    SET
                        name = %s,
                        email = %s,
                        password = %s,
                        updated_at = %s
                    WHERE id = %s
                    """,
                    (
                        display_name,
                        email,
                        str(password_hash),
                        now,
                        user_id,
                    ),
                )

            else:
                cursor.execute(
                    """
                    UPDATE users
                    SET
                        name = %s,
                        email = %s,
                        updated_at = %s
                    WHERE id = %s
                    """,
                    (
                        display_name,
                        email,
                        now,
                        user_id,
                    ),
                )

            cursor.execute(
                """
                INSERT INTO user_profiles
                (
                    user_id,
                    first_name,
                    paternal_last_name,
                    maternal_last_name,
                    created_at,
                    updated_at
                )
                VALUES
                (
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s
                )
                ON DUPLICATE KEY UPDATE
                    first_name =
                        VALUES(first_name),
                    paternal_last_name =
                        VALUES(paternal_last_name),
                    maternal_last_name =
                        VALUES(maternal_last_name),
                    updated_at =
                        VALUES(updated_at)
                """,
                (
                    user_id,
                    first_name,
                    paternal_last_name or None,
                    maternal_last_name or None,
                    now,
                    now,
                ),
            )

            connection.commit()

            return self.get_by_id(
                user_id
            )

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def update_own_profile(self, user_id, *, first_name, email, phone):
        """Only personal fields; preserve surnames, role, status and password."""
        user_id = self._validate_user_id(user_id)
        email = self._normalize_email(email)
        now = self._utc_now_naive()
        connection, cursor = self._connect(), None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            cursor.execute("""
                SELECT u.id, r.role_key, us.status_key,
                       up.paternal_last_name, up.maternal_last_name
                FROM users u
                JOIN roles r ON r.role_id = u.role_id
                JOIN user_statuses us ON us.user_status_id = u.user_status_id
                LEFT JOIN user_profiles up ON up.user_id = u.id
                WHERE u.id = %s FOR UPDATE
            """, (user_id,))
            row = cursor.fetchone()
            if not row or row["status_key"] != "active" or row["role_key"] not in {"administrator", "operator"}:
                raise ValueError("Tu cuenta no está disponible para editar.")
            name = self._display_name(first_name, row["paternal_last_name"], row["maternal_last_name"])
            cursor.execute("""
                UPDATE users SET name = %s,
                    email_verified_at = IF(email = %s, email_verified_at, NULL),
                    email = %s, updated_at = %s WHERE id = %s
            """, (name, email, email, now, user_id))
            cursor.execute("""
                INSERT INTO user_profiles (user_id, first_name, phone, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE first_name = VALUES(first_name),
                    phone = VALUES(phone), updated_at = VALUES(updated_at)
            """, (user_id, first_name, phone or None, now, now))
            connection.commit()
            return {"id": user_id, "name": name, "first_name": first_name,
                    "paternal_last_name": row["paternal_last_name"],
                    "maternal_last_name": row["maternal_last_name"], "email": email, "phone": phone}
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def update_password(
        self,
        user_id,
        password_hash,
    ):
        user_id = self._validate_user_id(
            user_id
        )

        password_hash = str(
            password_hash or ""
        ).strip()

        if not password_hash:
            raise ValueError(
                "El hash de contraseña "
                "es obligatorio."
            )

        now = self._utc_now_naive()

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor()

            cursor.execute(
                """
                UPDATE users
                SET
                    password = %s,
                    updated_at = %s
                WHERE id = %s
                """,
                (
                    password_hash,
                    now,
                    user_id,
                ),
            )

            if cursor.rowcount == 0:
                raise ValueError(
                    "El usuario no existe "
                    "o no cambió."
                )

            connection.commit()

            return True

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def deactivate_user(
        self,
        user_id,
    ):
        """
        Disable an account instead of physically deleting it.

        This preserves user identity for historical references.
        """
        user_id = self._validate_user_id(
            user_id
        )

        now = self._utc_now_naive()

        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()

            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT
                    u.id,
                    r.role_key,
                    us.status_key
                FROM users AS u

                INNER JOIN roles AS r
                    ON r.role_id = u.role_id

                INNER JOIN user_statuses AS us
                    ON us.user_status_id =
                       u.user_status_id

                WHERE u.id = %s
                FOR UPDATE
                """,
                (user_id,),
            )

            user = cursor.fetchone()

            if user is None:
                raise ValueError(
                    "El usuario no existe."
                )

            if (
                user["status_key"]
                == "inactive"
            ):
                connection.commit()
                return True

            if (
                user["role_key"]
                == "administrator"
            ):
                cursor.execute(
                    """
                    SELECT COUNT(*) AS total
                    FROM users AS u

                    INNER JOIN roles AS r
                        ON r.role_id = u.role_id

                    INNER JOIN user_statuses AS us
                        ON us.user_status_id =
                           u.user_status_id

                    WHERE r.role_key = 'administrator'
                      AND us.status_key = 'active'
                    FOR UPDATE
                    """
                )

                active_admins = int(
                    cursor.fetchone()["total"]
                )

                if active_admins <= 1:
                    raise ValueError(
                        "No se puede desactivar "
                        "el último administrador activo."
                    )

            inactive_status_id = (
                self._get_status_id(
                    cursor,
                    "inactive",
                )
            )

            cursor.execute(
                """
                UPDATE users
                SET
                    user_status_id = %s,
                    updated_at = %s
                WHERE id = %s
                """,
                (
                    inactive_status_id,
                    now,
                    user_id,
                ),
            )

            connection.commit()

            return True

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()
