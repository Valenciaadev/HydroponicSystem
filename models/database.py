import os
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib.pyplot as plt
import mysql.connector
from dateutil.relativedelta import relativedelta
from dotenv import load_dotenv
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from PyQt5.QtWidgets import QLabel


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)

DB_HOST = os.environ.get("HYDROBOX_DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("HYDROBOX_DB_PORT", "3306"))
DB_USER = os.environ.get("HYDROBOX_DB_USER", "hydro")
DB_PASSWORD = os.environ.get("HYDROBOX_DB_PASSWORD")
DB_NAME = os.environ.get("HYDROBOX_DB_NAME", "hydrophonic_sys")


def connect_db():
    """Open a database connection using the HydroBox environment variables."""
    if not DB_PASSWORD:
        print("ERROR en `connect_db()`: HYDROBOX_DB_PASSWORD no está configurada.")
        return None

    try:
        return mysql.connector.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            port=DB_PORT,
            use_pure=(os.name == "nt"),
            connection_timeout=5,
        )
    except mysql.connector.Error as error:
        print(f"ERROR en `connect_db()`: {error}")
        return None


def update_crop_selection(crop_id):
    """Select exactly one crop in the legacy `seleccion_hortalizas` table."""
    connection = connect_db()
    if connection is None:
        return False

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id_hortaliza FROM seleccion_hortalizas WHERE seleccion = 1 LIMIT 1"
        )
        current = cursor.fetchone()
        if current and current["id_hortaliza"] == crop_id:
            return True

        cursor.close()
        cursor = connection.cursor()
        cursor.execute("UPDATE seleccion_hortalizas SET seleccion = 0")
        cursor.execute(
            "UPDATE seleccion_hortalizas SET seleccion = 1 WHERE id_hortaliza = %s",
            (crop_id,),
        )
        connection.commit()
        return True
    except Exception as error:
        connection.rollback()
        print(f"Error al actualizar el cultivo seleccionado: {error}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_sensors_data(crop_id):
    """Return all sensors and configured ranges for one crop."""
    connection = connect_db()
    if connection is None:
        return []

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                s.id_sensor,
                s.nombre,
                cs.valor_min_acept,
                cs.valor_max_acept
            FROM sensores AS s
            LEFT JOIN config_sensores AS cs
                ON s.id_sensor = cs.id_sensor
                AND cs.id_hortaliza = %s
            ORDER BY s.id_sensor
            """,
            (crop_id,),
        )
        return [
            {
                "id": row["id_sensor"],
                "name": row["nombre"],
                "min": row["valor_min_acept"] or 0,
                "max": row["valor_max_acept"] or 0,
            }
            for row in cursor.fetchall()
        ]
    except Exception as error:
        print(f"Error al obtener sensores del cultivo: {error}")
        return []
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        connection.close()


def get_crops():
    """Return crops using English keys while preserving the legacy DB schema."""
    connection = connect_db()
    if connection is None:
        return []

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id_hortaliza, nombre, seleccion FROM seleccion_hortalizas ORDER BY id_hortaliza"
        )
        return [
            {
                "id": row["id_hortaliza"],
                "name": row["nombre"],
                "selected": bool(row["seleccion"]),
            }
            for row in cursor.fetchall()
        ]
    except Exception as error:
        print(f"Error al obtener cultivos: {error}")
        return []
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        connection.close()


def get_all_averages():
    """Return averages for all recorded measurements."""
    connection = connect_db()
    if connection is None:
        return []

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                AVG(ph_value) AS avg_ph,
                AVG(ce_value) AS avg_orp,
                AVG(tagua_value) AS avg_water_temperature,
                AVG(us_value) AS avg_water_level,
                AVG(tam_value) AS avg_air_temperature,
                AVG(hum_value) AS avg_air_humidity
            FROM registro_mediciones
            """
        )
        return cursor.fetchone()
    except Exception as error:
        print(f"Error al obtener promedios generales: {error}")
        return []
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        connection.close()


def get_date_ranges(weeks=False, months=False):
    """Build display labels for weekly or monthly chart ranges."""
    ranges = []
    today = datetime.now()

    if weeks:
        for offset in range(4):
            end_date = today - timedelta(weeks=offset)
            start_date = end_date - timedelta(weeks=1)
            ranges.append(f"{start_date.strftime('%b %d')} - {end_date.strftime('%b %d')}")
        return list(reversed(ranges))

    if months:
        for offset in range(months):
            end_date = today - relativedelta(months=offset)
            start_date = end_date - relativedelta(months=1)
            ranges.append(f"{start_date.strftime('%b')} - {end_date.strftime('%b')}")
        return list(reversed(ranges))

    return []


def get_weekly_averages(weeks=4):
    """Return averages for the requested number of recent 7-day windows."""
    connection = connect_db()
    if connection is None:
        return []

    try:
        cursor = connection.cursor()
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7 * weeks)
        results = []

        for offset in range(weeks):
            week_start = start_date + timedelta(days=7 * offset)
            week_end = week_start + timedelta(days=7)
            cursor.execute(
                """
                SELECT
                    COALESCE(AVG(ph_value), 0) AS avg_ph,
                    COALESCE(AVG(ce_value), 0) AS avg_orp,
                    COALESCE(AVG(tagua_value), 0) AS avg_water_temperature,
                    COALESCE(AVG(us_value), 0) AS avg_water_level,
                    COALESCE(AVG(tam_value), 0) AS avg_air_temperature,
                    COALESCE(AVG(hum_value), 0) AS avg_air_humidity
                FROM registro_mediciones
                WHERE fecha BETWEEN %s AND %s
                """,
                (week_start, week_end),
            )
            results.append(cursor.fetchone() or (0, 0, 0, 0, 0, 0))

        return results
    except Exception as error:
        print(f"Error al obtener promedios por semanas: {error}")
        return []
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        connection.close()


def get_monthly_averages(months):
    """Return averages for recent month-sized windows."""
    connection = connect_db()
    if connection is None:
        return []

    try:
        cursor = connection.cursor()
        end_date = datetime.now()
        results = []

        for offset in range(months):
            month_end = end_date - relativedelta(months=offset)
            month_start = month_end - relativedelta(months=1)
            cursor.execute(
                """
                SELECT
                    COALESCE(AVG(ph_value), 0) AS avg_ph,
                    COALESCE(AVG(ce_value), 0) AS avg_orp,
                    COALESCE(AVG(tagua_value), 0) AS avg_water_temperature,
                    COALESCE(AVG(us_value), 0) AS avg_water_level,
                    COALESCE(AVG(tam_value), 0) AS avg_air_temperature,
                    COALESCE(AVG(hum_value), 0) AS avg_air_humidity
                FROM registro_mediciones
                WHERE fecha BETWEEN %s AND %s
                """,
                (month_start, month_end),
            )
            results.append(cursor.fetchone() or (0, 0, 0, 0, 0, 0))

        return results
    except Exception as error:
        print(f"Error al obtener promedios por meses: {error}")
        return []
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        connection.close()


def get_admin_access_code():
    """Return the legacy administrator access code stored in `usuarios.clabe`."""
    connection = connect_db()
    if connection is None:
        return None

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT us.clabe
            FROM administradores AS ad
            JOIN usuarios AS us ON ad.id_usuario = us.id
            LIMIT 1
            """
        )
        result = cursor.fetchone()
        return result[0] if result else None
    except mysql.connector.Error as error:
        print(f"ERROR en `get_admin_access_code()`: {error}")
        return None
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        connection.close()


def create_line_graph():
    """Create the recent-measurements chart used by the summary view."""
    connection = connect_db()
    if connection is None:
        return QLabel("Error al cargar la gráfica")

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT fecha, ph_value, ce_value, tagua_value, us_value, tam_value, hum_value
            FROM registro_mediciones
            ORDER BY fecha DESC
            LIMIT 10
            """
        )
        rows = cursor.fetchall()
    except Exception as error:
        print(f"Error en la consulta para la gráfica de líneas: {error}")
        return QLabel("Error al cargar la gráfica")
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        connection.close()

    if not rows:
        return QLabel("Sin datos para mostrar")

    try:
        dates = [row[0].strftime("%d/%m %H:%M") for row in rows][::-1]
        ph_values = [row[1] for row in rows][::-1]
        orp_values = [row[2] for row in rows][::-1]  # DB v1 column: ce_value
        water_temperatures = [row[3] for row in rows][::-1]
        water_levels = [row[4] for row in rows][::-1]
        air_temperatures = [row[5] for row in rows][::-1]
        air_humidities = [row[6] for row in rows][::-1]
    except Exception as error:
        print(f"Error al procesar datos de la gráfica: {error}")
        return QLabel("Error al procesar los datos")

    figure, axes = plt.subplots(figsize=(7, 4))
    figure.patch.set_facecolor("#1f2232")
    axes.set_facecolor("#1f2232")

    axes.plot(dates, ph_values, label="pH", color="#00FFFF", linewidth=2)
    axes.plot(dates, orp_values, label="ORP", color="#FF00FF", linewidth=2)
    axes.plot(dates, water_temperatures, label="Temp. Agua", color="#FFFF00", linewidth=2)
    axes.plot(dates, water_levels, label="Ultrasónico", color="#00FF00", linewidth=2)
    axes.plot(dates, air_temperatures, label="Temp. Aire", color="#FFA500", linewidth=2)
    axes.plot(dates, air_humidities, label="Humedad", color="#FF1493", linewidth=2)

    axes.set_title("Mediciones recientes", color="white")
    axes.set_xlabel("Fecha y hora", color="white")
    axes.set_ylabel("Valores", color="white")
    axes.tick_params(axis="x", rotation=45, colors="white")
    axes.tick_params(axis="y", colors="white")
    axes.legend(
        loc="upper left",
        facecolor="#2c3e50",
        edgecolor="white",
        labelcolor="white",
        fontsize="small",
    )
    axes.grid(True, color="#2a3b4d", alpha=0.5, linestyle="--", linewidth=0.5)
    for spine in axes.spines.values():
        spine.set_color("white")
    plt.tight_layout()
    return FigureCanvas(figure)


def create_bar_graph():
    """Create the aggregate-measurements chart used by the summary view."""
    connection = connect_db()
    if connection is None:
        return QLabel("Error al cargar la gráfica de barras")

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                AVG(ph_value) AS avg_ph,
                AVG(ce_value) AS avg_orp,
                AVG(tagua_value) AS avg_water_temperature,
                AVG(us_value) AS avg_water_level,
                AVG(tam_value) AS avg_air_temperature,
                AVG(hum_value) AS avg_air_humidity
            FROM registro_mediciones
            """
        )
        row = cursor.fetchone()
    except Exception as error:
        print(f"Error en la consulta para la gráfica de barras: {error}")
        return QLabel(f"Error al cargar la gráfica de barras: {error}")
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        connection.close()

    if not row or all(value is None for value in row):
        return QLabel("Sin datos para mostrar")

    categories = [
        "Sensor de pH",
        "Sensor de ORP",
        "Temperatura Agua",
        "Nivel de agua",
        "Temperatura Ambiente",
        "Sensor humedad",
    ]
    values = [float(value) if value is not None else 0.0 for value in row]

    figure = plt.figure(figsize=(10, 4))
    figure.patch.set_facecolor("#1f2232")
    axes = figure.subplots()
    axes.set_facecolor("#1f2232")

    colors = ["#00FFFF", "#FF00FF", "#FFFF00", "#00FF00", "#FFA500", "#6495ED"]
    bars = axes.bar(categories, values, color=colors, edgecolor="white", linewidth=1)
    for bar in bars:
        height = bar.get_height()
        axes.text(
            bar.get_x() + bar.get_width() / 2,
            height,
            f"{height:.2f}",
            ha="center",
            va="bottom",
            color="white",
            fontweight="bold",
            fontsize=10,
        )

    axes.set_title("Promedio de Mediciones", color="white", fontsize=12, pad=20)
    axes.tick_params(axis="x", colors="white", labelsize=9, rotation=20)
    axes.tick_params(axis="y", colors="white", labelsize=10)
    axes.set_ylabel("Valor promedio", color="white", fontsize=11)
    axes.grid(axis="y", color="#2a3b4d", alpha=0.3, linestyle="--")
    for spine in axes.spines.values():
        spine.set_color("white")
        spine.set_linewidth(1.5)
    plt.tight_layout()
    return FigureCanvas(figure)


def _get_measurements(where_clause="", params=()):
    connection = connect_db()
    if connection is None:
        return []

    try:
        cursor = connection.cursor()
        cursor.execute(
            f"""
            SELECT ph_value, ce_value, tagua_value, us_value, tam_value, hum_value, fecha
            FROM registro_mediciones
            {where_clause}
            ORDER BY fecha DESC
            """,
            params,
        )
        return cursor.fetchall()
    except Exception as error:
        print(f"Error al obtener historial de mediciones: {error}")
        return []
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        connection.close()


def get_all_measurements():
    return _get_measurements()


def get_measurements_by_month():
    return _get_measurements("WHERE fecha >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)")


def get_measurements_by_quarter():
    return _get_measurements("WHERE fecha >= DATE_SUB(CURDATE(), INTERVAL 3 MONTH)")


def get_measurements_by_semester():
    return _get_measurements("WHERE fecha >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)")


def get_measurements_by_year():
    return _get_measurements("WHERE fecha >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)")


def save_measurements_every_6h(
    ph=None,
    orp=None,
    water_temperature=None,
    water_level=None,
    air_temperature=None,
    air_humidity=None,
):
    """Persist one sensor snapshot. Scheduling is handled by HydroBoxHardwareThread."""
    connection = connect_db()
    if connection is None:
        print("No se pudo conectar para guardar datos.")
        return False

    cursor = None
    try:
        cursor = connection.cursor()
        recorded_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            """
            INSERT INTO registro_mediciones
                (ph_value, ce_value, tagua_value, us_value, tam_value, hum_value, fecha)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                ph,
                orp,  # DB v1 stores ORP in the legacy ce_value column; DB v2 will rename it.
                water_temperature,
                water_level,
                air_temperature,
                air_humidity,
                recorded_at,
            ),
        )
        connection.commit()
        print(
            "Guardado: "
            f"pH={ph}, ORP={orp}, TAgua={water_temperature}, Nivel={water_level}, "
            f"TAire={air_temperature}, Hum={air_humidity} @ {recorded_at}"
        )
        return True
    except Exception as error:
        connection.rollback()
        print(f"Error al guardar datos en DB: {error}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
