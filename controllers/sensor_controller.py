import mysql.connector
from models.database import connect_db

def insertar_sensor(nombre, bus, address, tasa_flujo, modo_salida):
    try:
        conn = connect_db()

        if conn is None:
            return False

        cursor = conn.cursor()

        query = """
            INSERT INTO sensores (
                nombre,
                bus,
                address,
                tasa_flujo,
                modo_salida,
                created_at,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, NOW(), NOW())
        """

        values = (nombre, bus, address, tasa_flujo, modo_salida)

        cursor.execute(query, values)
        conn.commit()

        cursor.close()
        conn.close()
        return True

    except mysql.connector.Error as err:
        print(f"Error al insertar sensor: {err}")
        return False
