"""Pure Matplotlib axes template shared by Qt and the isolated PDF renderer."""
import numpy as np


def draw_history_graphs(self, filter_name, values, labels):
    """self is an axes owner: Qt caller or a plain renderer namespace."""
    # NaN is Matplotlib's gap marker, never a synthetic zero. JSON/PDF input
    # retains None; normalize only in this renderer, not in the data snapshot.
    missing = lambda value: np.nan if value is None else float(value)
    values = ([missing(value) for value in values] if filter_name == "Todo" else
              [[missing(value) for value in row] for row in values])
    for axis in (self.ax1, self.ax1_orp, self.ax2, self.ax3):
        axis.clear()
    if filter_name == "Todo":
        # Obtener promedios generales
        averages = values
        if averages and all(p is not None for p in averages):
            avg_ph, avg_orp, avg_water_temperature, avg_water_level, avg_air_temperature, avg_air_humidity = averages

            # Configuración común para gráficas de barras
            bar_width = 0.35
            index = np.arange(2)  # Dos grupos de barras

            # Gráfica 1 (pH y ORP)
            self.ax1.bar(index[0], avg_ph, bar_width, color='#60D4B8', label='pH')
            self.ax1_orp.bar(index[1], avg_orp, bar_width, color='#4A90E2', label='ORP')
            self.ax1.set_title('Promedios de pH y ORP', color='white')
            self.ax1.set_xticks(index)
            self.ax1.set_xticklabels(['pH', 'ORP'], color='white')
            self.ax1.set_ylabel('pH')
            self.ax1_orp.set_ylabel('ORP (mV)', color='#4A90E2')
            self._set_dual_axis_legend()

            # Añadir etiquetas de valores
            if np.isfinite(avg_ph):
                self.ax1.text(0, avg_ph, f"{avg_ph:.2f}", ha='center', va='bottom', color='white')
            if np.isfinite(avg_orp):
                self.ax1_orp.text(1, avg_orp, f"{avg_orp:.2f}", ha='center', va='bottom', color='white')

            # Gráfica 2 (Temperaturas)
            self.ax2.bar(index[0], avg_water_temperature, bar_width, color='#60D4B8', label='Temp Agua')
            self.ax2.bar(index[1], avg_air_temperature, bar_width, color='#4A90E2', label='Temp Ambiente')
            self.ax2.set_title('Promedios de Temperaturas', color='white')
            self.ax2.set_xticks(index)
            self.ax2.set_xticklabels(['Temp Agua', 'Temp Ambiente'], color='white')
            self.ax2.legend()

            # Añadir etiquetas de valores
            for i, val in enumerate([avg_water_temperature, avg_air_temperature]):
                if np.isfinite(val):
                    self.ax2.text(i, val, f"{val:.2f}", ha='center', va='bottom', color='white')

            # Gráfica 3 (Humedad y Nivel)
            self.ax3.bar(index[0], avg_air_humidity, bar_width, color='#60D4B8', label='Humedad')
            self.ax3.bar(index[1], avg_water_level, bar_width, color='#4A90E2', label='Nivel Agua')
            self.ax3.set_title('Promedios de Humedad y Nivel', color='white')
            self.ax3.set_xticks(index)
            self.ax3.set_xticklabels(['Humedad', 'Nivel Agua'], color='white')
            self.ax3.legend()

            # Añadir etiquetas de valores
            for i, val in enumerate([avg_air_humidity, avg_water_level]):
                if np.isfinite(val):
                    self.ax3.text(i, val, f"{val:.2f}", ha='center', va='bottom', color='white')

    elif filter_name == "Mes anterior":
        weeks_data = values
        if weeks_data and len(weeks_data) > 0 and all(all(v is not None for v in s) for s in weeks_data):
            week_labels = labels
            ph_values = [s[0] for s in weeks_data]
            orp_values = [s[1] for s in weeks_data]
            water_temperature_values = [s[2] for s in weeks_data]
            air_temperature_values = [s[4] for s in weeks_data]
            humidity_values = [s[5] for s in weeks_data]
            water_level_values = [s[3] for s in weeks_data]

            # Gráfica 1 (pH y ORP)
            self.ax1.plot(week_labels, ph_values, 'o-', color='#60D4B8', label='pH')
            self.ax1_orp.plot(week_labels, orp_values, 'o-', color='#4A90E2', label='ORP')
            self.ax1.set_title('Variación semanal de pH y ORP', color='white')
            self.ax1.set_ylabel('pH')
            self.ax1_orp.set_ylabel('ORP (mV)', color='#4A90E2')
            self._set_dual_axis_legend()

            # Añadir etiquetas de valores
            for i, (ph, orp) in enumerate(zip(ph_values, orp_values)):
                if np.isfinite(ph) and np.isfinite(orp):
                    self.ax1.annotate(
                        f"{ph:.2f}", (i, ph), xytext=(0, 8),
                        textcoords="offset points", ha='center', color='white'
                    )
                    self.ax1_orp.annotate(
                        f"{orp:.2f}", (i, orp), xytext=(0, -14),
                        textcoords="offset points", ha='center', color='#8EC5FF'
                    )

            # Gráfica 2 (Temperaturas)
            self.ax2.plot(week_labels, water_temperature_values, 'o-', color='#60D4B8', label='Temp Agua')
            self.ax2.plot(week_labels, air_temperature_values, 'o-', color='#4A90E2', label='Temp Ambiente')
            self.ax2.set_title('Variación semanal de Temperaturas', color='white')
            self.ax2.legend()

            # Añadir etiquetas de valores
            for i, (water_temperature, air_temperature) in enumerate(zip(water_temperature_values, air_temperature_values)):
                if np.isfinite(water_temperature) and np.isfinite(air_temperature):
                    self.ax2.text(i, water_temperature, f"{water_temperature:.2f}", ha='center', va='bottom', color='white')
                    self.ax2.text(i, air_temperature, f"{air_temperature:.2f}", ha='center', va='bottom', color='white')

            # Gráfica 3 (Humedad y Nivel)
            self.ax3.plot(week_labels, humidity_values, 'o-', color='#60D4B8', label='Humedad')
            self.ax3.plot(week_labels, water_level_values, 'o-', color='#4A90E2', label='Nivel Agua')
            self.ax3.set_title('Variación semanal de Humedad y Nivel', color='white')
            self.ax3.legend()

            # Añadir etiquetas de valores
            for i, (humidity, water_level) in enumerate(zip(humidity_values, water_level_values)):
                if np.isfinite(humidity) and np.isfinite(water_level):
                    self.ax3.text(i, humidity, f"{humidity:.2f}", ha='center', va='bottom', color='white')
                    self.ax3.text(i, water_level, f"{water_level:.2f}", ha='center', va='bottom', color='white')

    elif filter_name in ["Último trimestre", "Último semestre", "Último año"]:
        months = 3 if filter_name == "Último trimestre" else 6 if filter_name == "Último semestre" else 12
        months_data = values
        if months_data and len(months_data) > 0 and all(all(v is not None for v in m) for m in months_data):
            month_labels = labels
            ph_values = [s[0] for s in months_data]
            orp_values = [s[1] for s in months_data]
            water_temperature_values = [s[2] for s in months_data]
            air_temperature_values = [s[4] for s in months_data]
            humidity_values = [s[5] for s in months_data]
            water_level_values = [s[3] for s in months_data]

            # Gráfica 1 (pH y ORP)
            self.ax1.plot(month_labels, ph_values, 'o-', color='#60D4B8', label='pH')
            self.ax1_orp.plot(month_labels, orp_values, 'o-', color='#4A90E2', label='ORP')
            self.ax1.set_title(f'Variación mensual de pH y ORP ({filter_name.lower()})', color='white')
            self.ax1.set_ylabel('pH')
            self.ax1_orp.set_ylabel('ORP (mV)', color='#4A90E2')
            self._set_dual_axis_legend()

            # Añadir etiquetas de valores
            for i, (ph, orp) in enumerate(zip(ph_values, orp_values)):
                if np.isfinite(ph) and np.isfinite(orp):
                    self.ax1.annotate(
                        f"{ph:.2f}", (i, ph), xytext=(0, 8),
                        textcoords="offset points", ha='center', color='white'
                    )
                    self.ax1_orp.annotate(
                        f"{orp:.2f}", (i, orp), xytext=(0, -14),
                        textcoords="offset points", ha='center', color='#8EC5FF'
                    )

            # Gráfica 2 (Temperaturas)
            self.ax2.plot(month_labels, water_temperature_values, 'o-', color='#60D4B8', label='Temp Agua')
            self.ax2.plot(month_labels, air_temperature_values, 'o-', color='#4A90E2', label='Temp Ambiente')
            self.ax2.set_title(f'Variación mensual de Temperaturas ({filter_name.lower()})', color='white')
            self.ax2.legend()

            # Añadir etiquetas de valores
            for i, (water_temperature, air_temperature) in enumerate(zip(water_temperature_values, air_temperature_values)):
                if np.isfinite(water_temperature) and np.isfinite(air_temperature):
                    self.ax2.text(i, water_temperature, f"{water_temperature:.2f}", ha='center', va='bottom', color='white')
                    self.ax2.text(i, air_temperature, f"{air_temperature:.2f}", ha='center', va='bottom', color='white')

            # Gráfica 3 (Humedad y Nivel)
            self.ax3.plot(month_labels, humidity_values, 'o-', color='#60D4B8', label='Humedad')
            self.ax3.plot(month_labels, water_level_values, 'o-', color='#4A90E2', label='Nivel Agua')
            self.ax3.set_title(f'Variación mensual de Humedad y Nivel ({filter_name.lower()})', color='white')
            self.ax3.legend()

            # Añadir etiquetas de valores
            for i, (humidity, water_level) in enumerate(zip(humidity_values, water_level_values)):
                if np.isfinite(humidity) and np.isfinite(water_level):
                    self.ax3.text(i, humidity, f"{humidity:.2f}", ha='center', va='bottom', color='white')
                    self.ax3.text(i, water_level, f"{water_level:.2f}", ha='center', va='bottom', color='white')

    self.ax2.set_ylabel('Temperatura (°C)')
    # Configuración común para todas las gráficas
    for ax in [self.ax1, self.ax2, self.ax3]:
        if filter_name != "Todo" and labels:
            # Autoscaling to finite samples alone would hide empty intervals.
            ax.set_xlim(-0.5, len(labels) - 0.5)
            ax.set_xticks(np.arange(len(labels)))
            ax.set_xticklabels(labels)
        ax.grid(True, color='#403A59', linewidth=0.7, alpha=0.65)
        ax.set_facecolor('#1f2232')
        ax.tick_params(axis='x', colors='white', rotation=0)  # Texto horizontal
        ax.tick_params(axis='y', colors='white')
        for spine in ax.spines.values():
            spine.set_color('#514A69')
    self.ax1_orp.tick_params(axis='y', colors='#4A90E2')
    self.ax1_orp.set_facecolor('none')
    for spine in self.ax1_orp.spines.values():
        spine.set_color('#514A69')
