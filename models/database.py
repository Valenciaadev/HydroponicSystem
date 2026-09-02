import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib.pyplot as plt
import mysql.connector
from dateutil.relativedelta import relativedelta
from dotenv import load_dotenv
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from PyQt5.QtWidgets import QLabel

from models.repositories.crop_repository import CropRepository
from models.repositories.measurement_repository import MeasurementRepository
from models.repositories.sensor_repository import SensorRepository


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)

DB_HOST = os.environ.get("HYDROBOX_DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("HYDROBOX_DB_PORT", "3306"))
DB_USER = os.environ.get("HYDROBOX_DB_USER", "hydro")
DB_PASSWORD = os.environ.get("HYDROBOX_DB_PASSWORD")
DB_NAME = os.environ.get("HYDROBOX_DB_NAME", "hydrophonic_sys")

CROP_REPOSITORY = CropRepository()
MEASUREMENT_REPOSITORY = MeasurementRepository()
SENSOR_REPOSITORY = SensorRepository()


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
    """
    Preserve the legacy bool contract while selecting a crop
    through HydroBox DB v2 crop cycles.
    """
    try:
        CROP_REPOSITORY.select_crop(
            crop_id=crop_id,
            source="desktop",
        )

        return True

    except Exception as error:
        print(
            "Error al actualizar el cultivo "
            f"seleccionado en DB v2: {error}"
        )

        return False


def get_sensors_data(crop_id):
    """
    Preserve the Desktop sensor-range contract using DB v2.

    The stable identity is exposed as `key`. The numeric `id`
    remains available only for compatibility with existing UI
    code that may still inspect it.

    Missing ranges preserve the legacy adapter behavior and are
    exposed as zero without changing the canonical DB value.
    """
    try:
        sensors = (
            SENSOR_REPOSITORY
            .get_crop_ranges(crop_id)
        )

        return [
            {
                "id": row["sensor_id"],
                "key": row["sensor_key"],
                "name": row["name"],
                "unit": row["unit_symbol"],
                "min": (
                    row["min_value"]
                    if row["min_value"] is not None
                    else 0
                ),
                "max": (
                    row["max_value"]
                    if row["max_value"] is not None
                    else 0
                ),
            }
            for row in sensors
        ]

    except Exception as error:
        print(
            "Error al obtener sensores/rangos "
            f"desde DB v2: {error}"
        )

        return []


def get_sensors_catalog():
    """
    Return the logical DB v2 sensor catalog for Desktop UI.
    """
    try:
        sensors = (
            SENSOR_REPOSITORY
            .list_sensors()
        )

        return [
            {
                "id": row["sensor_id"],
                "key": row["sensor_key"],
                "name": row["name"],
                "unit": row["unit_symbol"],
                "description": row["description"],
                "display_order": row["display_order"],
                "active": bool(
                    row["is_active"]
                ),
            }
            for row in sensors
        ]

    except Exception as error:
        print(
            "Error al obtener catálogo de sensores "
            f"desde DB v2: {error}"
        )

        return []


def get_sensor_info(sensor_key):
    """
    Return one logical sensor using its stable sensor_key.
    """
    try:
        row = (
            SENSOR_REPOSITORY
            .get_sensor_by_key(sensor_key)
        )

        if row is None:
            return None

        return {
            "id": row["sensor_id"],
            "key": row["sensor_key"],
            "name": row["name"],
            "unit": row["unit_symbol"],
            "description": row["description"],
            "display_order": row["display_order"],
            "active": bool(
                row["is_active"]
            ),
        }

    except Exception as error:
        print(
            "Error al obtener información del sensor "
            f"desde DB v2: {error}"
        )

        return None


def get_crops():
    """
    Return the legacy crop dictionary contract backed by
    HydroBox DB v2.

    selected is derived from the single active crop_cycle.
    """
    try:
        crops = (
            CROP_REPOSITORY
            .list_crops()
        )

        return [
            {
                "id": row["crop_id"],
                "name": row["name"],
                "selected": bool(
                    row["selected"]
                ),
            }
            for row in crops
        ]

    except Exception as error:
        print(
            "Error al obtener cultivos "
            f"desde DB v2: {error}"
        )

        return []


_MEASUREMENT_KEYS = (
    "ph",
    "orp",
    "water_temperature",
    "water_level",
    "air_temperature",
    "air_humidity",
)


def _to_utc_naive(value):
    """Convert an aware datetime to the DB v2 UTC DATETIME contract."""
    return value.astimezone(
        timezone.utc
    ).replace(
        tzinfo=None
    )


def _utc_naive_to_local(value):
    """
    Convert a DB v2 UTC DATETIME to the local timezone expected
    by the current Desktop UI.
    """
    if value is None:
        return None

    return (
        value
        .replace(tzinfo=timezone.utc)
        .astimezone()
        .replace(tzinfo=None)
    )


def _averages_to_legacy_tuple(row, empty_value=None):
    """
    Preserve the six-position tuple contract consumed by HistoryView.
    """
    if not row:
        return tuple(
            empty_value
            for _ in _MEASUREMENT_KEYS
        )

    return tuple(
        (
            row.get(key)
            if row.get(key) is not None
            else empty_value
        )
        for key in _MEASUREMENT_KEYS
    )


def _snapshot_to_legacy_tuple(row):
    """
    Preserve the legacy history tuple contract:

        0 pH
        1 ORP
        2 water temperature
        3 water level
        4 air temperature
        5 air humidity
        6 local captured datetime
    """
    return (
        row["ph"],
        row["orp"],
        row["water_temperature"],
        row["water_level"],
        row["air_temperature"],
        row["air_humidity"],
        _utc_naive_to_local(
            row["captured_at"]
        ),
    )


def _local_period_start_utc(months):
    """
    Reproduce the user-facing legacy period filters using local
    midnight, then convert the boundary to the DB v2 UTC contract.
    """
    local_now = datetime.now().astimezone()

    local_midnight = local_now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )

    local_start = (
        local_midnight
        - relativedelta(months=months)
    )

    return _to_utc_naive(
        local_start
    )


def get_all_averages():
    """Return DB v2 averages using the legacy six-value tuple contract."""
    try:
        row = MEASUREMENT_REPOSITORY.get_averages()

        return _averages_to_legacy_tuple(
            row,
            empty_value=None,
        )

    except Exception as error:
        print(
            "Error al obtener promedios generales "
            f"desde DB v2: {error}"
        )
        return []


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
    """
    Return recent seven-day averages in chronological order.

    The public tuple contract remains unchanged.
    """
    if weeks <= 0:
        return []

    try:
        end_local = datetime.now().astimezone()

        start_local = (
            end_local
            - timedelta(days=7 * weeks)
        )

        results = []

        for offset in range(weeks):
            week_start_local = (
                start_local
                + timedelta(days=7 * offset)
            )

            week_end_local = (
                week_start_local
                + timedelta(days=7)
            )

            row = MEASUREMENT_REPOSITORY.get_averages(
                start_at=_to_utc_naive(
                    week_start_local
                ),
                end_at=_to_utc_naive(
                    week_end_local
                ),
            )

            results.append(
                _averages_to_legacy_tuple(
                    row,
                    empty_value=0,
                )
            )

        return results

    except Exception as error:
        print(
            "Error al obtener promedios por semanas "
            f"desde DB v2: {error}"
        )
        return []



def get_monthly_averages(months):
    """
    Return month-sized averages in chronological order.

    This also fixes the legacy mismatch where month labels were
    oldest-to-newest but their values were newest-to-oldest.
    """
    if months <= 0:
        return []

    try:
        end_local = datetime.now().astimezone()

        start_local = (
            end_local
            - relativedelta(months=months)
        )

        results = []

        for offset in range(months):
            month_start_local = (
                start_local
                + relativedelta(months=offset)
            )

            month_end_local = (
                month_start_local
                + relativedelta(months=1)
            )

            row = MEASUREMENT_REPOSITORY.get_averages(
                start_at=_to_utc_naive(
                    month_start_local
                ),
                end_at=_to_utc_naive(
                    month_end_local
                ),
            )

            results.append(
                _averages_to_legacy_tuple(
                    row,
                    empty_value=0,
                )
            )

        return results

    except Exception as error:
        print(
            "Error al obtener promedios por meses "
            f"desde DB v2: {error}"
        )
        return []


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
    """
    Create the recent-measurements chart using HydroBox DB v2.
    """
    try:
        rows = (
            MEASUREMENT_REPOSITORY
            .get_recent_snapshots(limit=10)
        )

    except Exception as error:
        print(
            "Error en la consulta DB v2 para "
            f"la gráfica de líneas: {error}"
        )
        return QLabel(
            "Error al cargar la gráfica"
        )

    if not rows:
        return QLabel(
            "Sin datos para mostrar"
        )

    try:
        chronological_rows = list(
            reversed(rows)
        )

        dates = [
            _utc_naive_to_local(
                row["captured_at"]
            ).strftime("%d/%m %H:%M")
            for row in chronological_rows
        ]

        def values_for(key):
            return [
                (
                    float(row[key])
                    if row[key] is not None
                    else None
                )
                for row in chronological_rows
            ]

        ph_values = values_for("ph")
        orp_values = values_for("orp")

        water_temperatures = values_for(
            "water_temperature"
        )

        water_levels = values_for(
            "water_level"
        )

        air_temperatures = values_for(
            "air_temperature"
        )

        air_humidities = values_for(
            "air_humidity"
        )

    except Exception as error:
        print(
            "Error al procesar datos DB v2 "
            f"de la gráfica: {error}"
        )
        return QLabel(
            "Error al procesar los datos"
        )

    figure, axes = plt.subplots(
        figsize=(7, 4)
    )

    figure.patch.set_facecolor(
        "#1f2232"
    )

    axes.set_facecolor(
        "#1f2232"
    )

    axes.plot(
        dates,
        ph_values,
        label="pH",
        color="#00FFFF",
        linewidth=2,
    )

    axes.plot(
        dates,
        orp_values,
        label="ORP",
        color="#FF00FF",
        linewidth=2,
    )

    axes.plot(
        dates,
        water_temperatures,
        label="Temp. Agua",
        color="#FFFF00",
        linewidth=2,
    )

    axes.plot(
        dates,
        water_levels,
        label="Ultrasónico",
        color="#00FF00",
        linewidth=2,
    )

    axes.plot(
        dates,
        air_temperatures,
        label="Temp. Aire",
        color="#FFA500",
        linewidth=2,
    )

    axes.plot(
        dates,
        air_humidities,
        label="Humedad",
        color="#FF1493",
        linewidth=2,
    )

    axes.set_title(
        "Mediciones recientes",
        color="white",
    )

    axes.set_xlabel(
        "Fecha y hora",
        color="white",
    )

    axes.set_ylabel(
        "Valores",
        color="white",
    )

    axes.tick_params(
        axis="x",
        rotation=45,
        colors="white",
    )

    axes.tick_params(
        axis="y",
        colors="white",
    )

    axes.legend(
        loc="upper left",
        facecolor="#2c3e50",
        edgecolor="white",
        labelcolor="white",
        fontsize="small",
    )

    axes.grid(
        True,
        color="#2a3b4d",
        alpha=0.5,
        linestyle="--",
        linewidth=0.5,
    )

    for spine in axes.spines.values():
        spine.set_color(
            "white"
        )

    plt.tight_layout()

    return FigureCanvas(
        figure
    )



def create_bar_graph():
    """
    Create the aggregate-measurements chart using HydroBox DB v2.
    """
    try:
        row = (
            MEASUREMENT_REPOSITORY
            .get_averages()
        )

    except Exception as error:
        print(
            "Error en la consulta DB v2 para "
            f"la gráfica de barras: {error}"
        )
        return QLabel(
            "Error al cargar la gráfica de barras"
        )

    if (
        not row
        or all(
            row.get(key) is None
            for key in _MEASUREMENT_KEYS
        )
    ):
        return QLabel(
            "Sin datos para mostrar"
        )

    categories = [
        "Sensor de pH",
        "Sensor de ORP",
        "Temperatura Agua",
        "Nivel de agua",
        "Temperatura Ambiente",
        "Sensor humedad",
    ]

    values = [
        (
            float(row.get(key))
            if row.get(key) is not None
            else 0.0
        )
        for key in _MEASUREMENT_KEYS
    ]

    figure = plt.figure(
        figsize=(10, 4)
    )

    figure.patch.set_facecolor(
        "#1f2232"
    )

    axes = figure.subplots()

    axes.set_facecolor(
        "#1f2232"
    )

    colors = [
        "#00FFFF",
        "#FF00FF",
        "#FFFF00",
        "#00FF00",
        "#FFA500",
        "#6495ED",
    ]

    bars = axes.bar(
        categories,
        values,
        color=colors,
        edgecolor="white",
        linewidth=1,
    )

    for bar in bars:
        height = bar.get_height()

        axes.text(
            bar.get_x()
            + bar.get_width() / 2,
            height,
            f"{height:.2f}",
            ha="center",
            va="bottom",
            color="white",
            fontweight="bold",
            fontsize=10,
        )

    axes.set_title(
        "Promedio de Mediciones",
        color="white",
        fontsize=12,
        pad=20,
    )

    axes.tick_params(
        axis="x",
        colors="white",
        labelsize=9,
        rotation=20,
    )

    axes.tick_params(
        axis="y",
        colors="white",
        labelsize=10,
    )

    axes.set_ylabel(
        "Valor promedio",
        color="white",
        fontsize=11,
    )

    axes.grid(
        axis="y",
        color="#2a3b4d",
        alpha=0.3,
        linestyle="--",
    )

    for spine in axes.spines.values():
        spine.set_color(
            "white"
        )

        spine.set_linewidth(
            1.5
        )

    plt.tight_layout()

    return FigureCanvas(
        figure
    )


def _get_measurements(start_at=None):
    """
    Return DB v2 telemetry using the tuple contract expected by
    the current HistoryView.
    """
    try:
        rows = (
            MEASUREMENT_REPOSITORY
            .get_snapshots(
                start_at=start_at
            )
        )

        return [
            _snapshot_to_legacy_tuple(row)
            for row in rows
        ]

    except Exception as error:
        print(
            "Error al obtener historial de mediciones "
            f"desde DB v2: {error}"
        )
        return []


def get_all_measurements():
    return _get_measurements()


def get_measurements_by_month():
    return _get_measurements(
        start_at=_local_period_start_utc(1)
    )


def get_measurements_by_quarter():
    return _get_measurements(
        start_at=_local_period_start_utc(3)
    )


def get_measurements_by_semester():
    return _get_measurements(
        start_at=_local_period_start_utc(6)
    )


def get_measurements_by_year():
    return _get_measurements(
        start_at=_local_period_start_utc(12)
    )


def save_measurements_every_6h(
    ph=None,
    orp=None,
    water_temperature=None,
    water_level=None,
    air_temperature=None,
    air_humidity=None,
):
    """
    Persist one sensor snapshot into HydroBox DB v2.

    Scheduling remains the responsibility of
    HydroBoxHardwareThread.

    The bool return contract is preserved for the current
    hardware thread.
    """
    try:
        result = (
            MEASUREMENT_REPOSITORY
            .save_snapshot(
                ph=ph,
                orp=orp,
                water_temperature=water_temperature,
                water_level=water_level,
                air_temperature=air_temperature,
                air_humidity=air_humidity,
                source_key="desktop",
            )
        )

        if result is None:
            print(
                "No hay lecturas válidas "
                "para guardar en DB v2."
            )
            return False

        local_recorded_at = (
            datetime.now()
            .astimezone()
            .strftime("%Y-%m-%d %H:%M:%S")
        )

        print(
            "Guardado DB v2: "
            f"pH={ph}, "
            f"ORP={orp}, "
            f"TAgua={water_temperature}, "
            f"Nivel={water_level}, "
            f"TAire={air_temperature}, "
            f"Hum={air_humidity} "
            f"@ {local_recorded_at}"
        )

        return True

    except Exception as error:
        print(
            "Error al guardar datos en DB v2: "
            f"{error}"
        )
        return False
