import logging
import math
from datetime import datetime

from matplotlib.figure import Figure
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtGui import QPalette
from PyQt5.QtWidgets import QApplication, QLabel
from config.logging_config import get_logger, log_event

from models.repositories.crop_repository import CropRepository
from models.repositories.measurement_repository import MeasurementRepository
from models.repositories.sensor_repository import SensorRepository
from models.telemetry_compatibility import (
    MEASUREMENT_KEYS as _MEASUREMENT_KEYS,
    averages_to_legacy_tuple as _averages_to_legacy_tuple,
    date_range_labels,
    history_row_to_legacy_tuple as _history_row_to_legacy_tuple,
    local_period_start_utc as _local_period_start_utc,
    recent_month_periods,
    recent_week_periods,
    to_utc_naive as _to_utc_naive,
    utc_naive_to_local as _utc_naive_to_local,
)


CROP_REPOSITORY = CropRepository()
MEASUREMENT_REPOSITORY = MeasurementRepository()
SENSOR_REPOSITORY = SensorRepository()
LOGGER = get_logger(__name__)


class DesktopReadError(RuntimeError):
    """A failed read is not an empty dataset; the message is always public-safe."""


def _read_failed(error, operation, strict):
    # Compatibility callers keep their fallback; UI reads can distinguish
    # unavailability from an empty result without exposing the cause.
    log_event(LOGGER, logging.ERROR, "desktop.compatibility.read.failed",
              component="database_adapter", operation=operation,
              exception_type=type(error).__name__, outcome="failed")
    if strict:
        raise DesktopReadError("No se pudo completar la lectura de Core.") from None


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
        log_event(LOGGER, logging.ERROR, "desktop.compatibility.write.failed",
                  component="database_adapter", operation="crop_selection",
                  exception_type=type(error).__name__, outcome="failed")

        return False


def get_sensors_data(crop_id, *, strict=False):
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
        _read_failed(error, "crop_ranges", strict)

        return []


def get_sensors_catalog(*, strict=False):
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
        _read_failed(error, "sensor_catalog", strict)

        return []


def get_sensor_info(sensor_key, *, strict=False):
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
        _read_failed(error, "sensor_info", strict)

        return None


def get_crops(*, strict=False):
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
        _read_failed(error, "crops", strict)

        return []


def get_all_averages(*, strict=False):
    """Return DB v2 averages using the legacy six-value tuple contract."""
    try:
        row = MEASUREMENT_REPOSITORY.get_averages()

        return _averages_to_legacy_tuple(
            row,
            empty_value=None,
        )

    except Exception as error:
        _read_failed(error, "averages", strict)
        return []


def get_date_ranges(weeks=False, months=False):
    """Build display labels for weekly or monthly chart ranges."""
    return date_range_labels(weeks=weeks, months=months)



def get_weekly_averages(weeks=4, *, strict=False):
    """
    Return recent seven-day averages in chronological order.

    The public tuple contract remains unchanged.
    """
    if weeks <= 0:
        return []

    try:
        results = []
        for week_start_local, week_end_local in recent_week_periods(weeks):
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
        _read_failed(error, "weekly_averages", strict)
        return []



def get_monthly_averages(months, *, strict=False):
    """
    Return month-sized averages in chronological order.

    This also fixes the legacy mismatch where month labels were
    oldest-to-newest but their values were newest-to-oldest.
    """
    if months <= 0:
        return []

    try:
        results = []
        for month_start_local, month_end_local in recent_month_periods(months):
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
        _read_failed(error, "monthly_averages", strict)
        return []


def create_line_graph(*, rows=None):
    builder = _create_line_graph if rows is None else lambda: _create_line_graph(rows)
    return _create_chart(builder, "recent_chart")


def create_bar_graph(*, averages=None):
    builder = _create_bar_graph if averages is None else lambda: _create_bar_graph(averages)
    return _create_chart(builder, "average_chart")


class _SummaryChartCanvas(FigureCanvas):
    def __init__(self, figure):
        super().__init__(figure)
        application = QApplication.instance()
        if hasattr(application, "hydrobox_palette_key"):
            self._apply_palette(application.palette(), redraw=False)
        application.paletteChanged.connect(self._apply_palette)

    @pyqtSlot(QPalette)
    def _apply_palette(self, palette, *, redraw=True):
        background = palette.color(QPalette.Base).name()
        self.figure.set_facecolor(background)
        for axes in self.figure.axes:
            axes.set_facecolor(background)
            legend = axes.get_legend()
            if legend is not None:
                legend.get_frame().set_facecolor(palette.color(QPalette.AlternateBase).name())
        if redraw:
            self.draw_idle()


def _create_chart(builder, operation):
    """Keep the QWidget contract, but distinguish failed from empty charts."""
    widget = None
    try:
        widget = builder()
        if isinstance(widget, FigureCanvas):
            # Catch initial rendering failures before exposing a partial chart.
            widget.draw()
        return widget
    except Exception as error:
        if isinstance(widget, FigureCanvas):
            widget.deleteLater()
        _read_failed(error, operation, False)
        widget = QLabel("No se pudo cargar la gráfica")
        widget.setProperty("presentationFailed", True)
        return widget


def _create_line_graph(rows=None):
    """
    Render supplied UTC rows, or query Core only for compatibility callers.
    """
    if rows is None:
        rows = MEASUREMENT_REPOSITORY.get_recent_snapshots(limit=10)

    if not rows:
        return QLabel(
            "Sin datos para mostrar"
        )

    chronological_rows = list(reversed(rows))
    dates = [
        _utc_naive_to_local(row["captured_at"]).strftime("%d/%m %H:%M")
        for row in chronological_rows
    ]

    def values_for(key):
        return [
            float(row[key]) if row[key] is not None else None
            for row in chronological_rows
        ]

    ph_values = values_for("ph")
    orp_values = values_for("orp")
    water_temperatures = values_for("water_temperature")
    water_levels = values_for("water_level")
    air_temperatures = values_for("air_temperature")
    air_humidities = values_for("air_humidity")

    # No pyplot global manager: a failed construction must not retain figures.
    figure = Figure(figsize=(7, 4))
    axes = figure.subplots()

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

    figure.tight_layout()

    return _SummaryChartCanvas(figure)



def _create_bar_graph(averages=None):
    """
    Render supplied API averages (missing stays missing), or query Core.
    """
    row = MEASUREMENT_REPOSITORY.get_averages() if averages is None else averages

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
            else (math.nan if averages is not None else 0.0)
        )
        for key in _MEASUREMENT_KEYS
    ]

    figure = Figure(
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
        if not math.isfinite(height):
            continue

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

    figure.tight_layout()

    return _SummaryChartCanvas(figure)


def _get_measurements(start_at=None, *, strict=False):
    """
    Return DB v2 telemetry using the tuple contract expected by
    the current HistoryView.
    """
    try:
        with MEASUREMENT_REPOSITORY.stream_history_rows(start_at=start_at) as rows:
            return [_history_row_to_legacy_tuple(row) for row in rows]

    except Exception as error:
        _read_failed(error, "measurements", strict)
        return []


def get_all_measurements(*, strict=False):
    return _get_measurements(strict=strict)


def get_measurements_by_month(*, strict=False):
    return _get_measurements(
        start_at=_local_period_start_utc(1), strict=strict
    )


def get_measurements_by_quarter(*, strict=False):
    return _get_measurements(
        start_at=_local_period_start_utc(3), strict=strict
    )


def get_measurements_by_semester(*, strict=False):
    return _get_measurements(
        start_at=_local_period_start_utc(6), strict=strict
    )


def get_measurements_by_year(*, strict=False):
    return _get_measurements(
        start_at=_local_period_start_utc(12), strict=strict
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
