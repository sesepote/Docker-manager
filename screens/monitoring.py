"""
Monitoring - Monitorización avanzada de Docker
Sistema completo de métricas, gráficos y logs en tiempo real
"""
from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Label, Static, DataTable, Select, ProgressBar
from textual.screen import Screen
from textual.reactive import reactive
from datetime import datetime
from collections import deque
import asyncio
from typing import Dict, List, Deque

# Importar desde la ubicación correcta
import sys
sys.path.append('..')
from utils import DockerUtils


class MetricGraph(Static):
    """Widget para mostrar gráfico de métricas en ASCII"""
    
    def __init__(self, title: str, max_points: int = 60, **kwargs):
        super().__init__(**kwargs)
        self.title = title
        self.max_points = max_points
        self.data_points: Deque[float] = deque(maxlen=max_points)
        self.border_title = title
    
    def add_data_point(self, value: float):
        """Añadir nuevo punto de datos"""
        self.data_points.append(value)
        self.update_graph()
    
    def update_graph(self):
        """Renderizar gráfico ASCII"""
        if not self.data_points:
            self.update("Sin datos")
            return
        
        height = 8
        width = len(self.data_points)
        
        if width == 0:
            self.update("Sin datos")
            return
        
        # Normalizar datos
        max_val = max(self.data_points) if max(self.data_points) > 0 else 1
        normalized = [int((val / max_val) * (height - 1)) for val in self.data_points]
        
        # Construir gráfico
        lines = []
        for row in range(height - 1, -1, -1):
            line = ""
            for col, val in enumerate(normalized):
                if val >= row:
                    line += "█"
                else:
                    line += " "
            
            # Añadir escala
            if row == height - 1:
                lines.append(f"{max_val:>6.1f}│{line}")
            elif row == 0:
                lines.append(f"{'0':>6}│{line}")
            elif row == height // 2:
                lines.append(f"{max_val/2:>6.1f}│{line}")
            else:
                lines.append(f"{'':>6}│{line}")
        
        # Línea de tiempo
        if width > 0:
            time_line = "       └" + "─" * width
            lines.append(time_line)
            lines.append(f"        {width}s atrás" + " " * (width - 10) + "ahora")
        
        self.update("\n".join(lines))


class LiveMetricBar(Static):
    """Barra de progreso con valor en tiempo real"""
    
    value = reactive(0.0)
    label_text = reactive("")
    absolute_value = reactive("")
    
    def __init__(self, label: str, max_val: float = 100.0, unit: str = "%", **kwargs):
        super().__init__(**kwargs)
        self.label_text = label
        self.max_val = max_val
        self.unit = unit
    
    def compose(self) -> ComposeResult:
        yield Label(self.label_text, classes="metric-label")
        yield ProgressBar(total=100, show_eta=False, id=f"bar-{self.id}")
        yield Label("0.0%", id=f"value-{self.id}", classes="metric-value")
    
    def watch_value(self, new_value: float):
        """Actualizar valor"""
        try:
            # Actualizar barra
            progress = self.query_one(ProgressBar)
            percentage = min(max((new_value / self.max_val) * 100, 0), 100)
            progress.update(progress=percentage)
            
            # Actualizar label
            value_label = self.query_one(f"#value-{self.id}", Label)
            
            # Determinar color según umbral
            value_label.remove_class("metric-normal", "metric-warning", "metric-critical")
            if percentage >= 90:
                value_label.add_class("metric-critical")
            elif percentage >= 70:
                value_label.add_class("metric-warning")
            else:
                value_label.add_class("metric-normal")
            
            # Formatear texto
            if self.absolute_value:
                value_label.update(f"{self.absolute_value} ({percentage:.1f}%)")
            else:
                value_label.update(f"{new_value:.1f}{self.unit}")
        except:
            pass
    
    def watch_absolute_value(self, new_absolute: str):
        """Actualizar valor absoluto"""
        try:
            value_label = self.query_one(f"#value-{self.id}", Label)
            percentage = (self.value / self.max_val) * 100 if self.max_val > 0 else 0
            if new_absolute:
                value_label.update(f"{new_absolute} ({percentage:.1f}%)")
        except:
            pass


class ContainerMetricCard(Static):
    """Tarjeta con métricas de un contenedor específico"""
    
    def __init__(self, container_id: str, container_name: str, **kwargs):
        super().__init__(**kwargs)
        self.container_id = container_id
        self.container_name = container_name
        self.border_title = f"📦 {container_name[:25]}"
    
    def compose(self) -> ComposeResult:
        yield Label(f"ID: {self.container_id[:12]}", classes="container-id-label")
        with Horizontal(classes="metric-row-compact"):
            yield Label("CPU: 0%", id=f"cpu-{self.id}", classes="metric-mini")
            yield Label("RAM: 0%", id=f"ram-{self.id}", classes="metric-mini")
        with Horizontal(classes="metric-row-compact"):
            yield Label("NET: 0 KB/s", id=f"net-{self.id}", classes="metric-mini")
            yield Label("I/O: 0 KB/s", id=f"io-{self.id}", classes="metric-mini")
    
    def update_metrics(self, stats: Dict):
        """Actualizar métricas del contenedor"""
        try:
            cpu = stats.get('cpu_percent', 0)
            mem = stats.get('mem_percent', 0)
            net = stats.get('net_io', 'N/A')
            io = stats.get('block_io', 'N/A')
            
            self.query_one(f"#cpu-{self.id}", Label).update(f"CPU: {cpu:.1f}%")
            self.query_one(f"#ram-{self.id}", Label).update(f"RAM: {mem:.1f}%")
            self.query_one(f"#net-{self.id}", Label).update(f"NET: {net}")
            self.query_one(f"#io-{self.id}", Label).update(f"I/O: {io}")
        except:
            pass


class LogViewer(Static):
    """Visor de logs en tiempo real con colores"""
    
    def __init__(self, max_lines: int = 100, **kwargs):
        super().__init__(**kwargs)
        self.max_lines = max_lines
        self.log_lines: Deque[str] = deque(maxlen=max_lines)
        self.border_title = "📋 Logs en Tiempo Real"
    
    def add_log(self, timestamp: str, source: str, message: str, level: str = "INFO"):
        """Añadir línea de log con formato"""
        # Determinar color según nivel
        color_map = {
            "ERROR": "[bold red]",
            "WARN": "[bold yellow]",
            "WARNING": "[bold yellow]",
            "INFO": "[bold green]",
            "DEBUG": "[dim]"
        }
        
        color = color_map.get(level.upper(), "")
        end_color = "[/]" if color else ""
        
        log_line = f"{color}{timestamp} [{source}] {message}{end_color}"
        self.log_lines.append(log_line)
        self.update_display()
    
    def update_display(self):
        """Actualizar visualización de logs"""
        if not self.log_lines:
            self.update("[dim]Esperando logs...[/]")
        else:
            self.update("\n".join(self.log_lines))
    
    def clear_logs(self):
        """Limpiar logs"""
        self.log_lines.clear()
        self.update_display()


class MonitoringScreen(Screen):
    """Pantalla de monitorización avanzada"""
    
    # CSS específico (corregir ruta si es necesario)
    CSS_PATH = "../styles/monitoring.tcss"
   
    auto_update_enabled = reactive(True)
    is_updating = reactive(False)
    selected_container = reactive("all")
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.update_task = None
        self.update_interval = 2  # Actualizar cada 2 segundos
        
        # Historial de métricas globales
        self.cpu_history: Deque[float] = deque(maxlen=60)
        self.ram_history: Deque[float] = deque(maxlen=60)
        self.net_history: Deque[float] = deque(maxlen=60)
        
        # Cache de contenedores
        self.container_cards: Dict[str, ContainerMetricCard] = {}
    
    def compose(self) -> ComposeResult:
        with Container(classes="monitoring-container"):
            yield Label("📈 MONITORIZACIÓN", classes="screen-title")
            
            # Barra de estado
            with Horizontal(classes="monitoring-status-bar"):
                yield Label("🟢 Monitoreando", id="monitoring-status")
                yield Label(datetime.now().strftime('%H:%M:%S'), id="monitoring-time")
                yield Label("Contenedores: 0", id="monitoring-count")
            
            with Horizontal(classes="monitoring-layout"):
                # ============================================================
                # PANEL IZQUIERDO: MÉTRICAS GLOBALES Y GRÁFICOS
                # ============================================================
                with Vertical(classes="monitoring-left-panel scroll"):
                    yield Label("📊 MÉTRICAS GLOBALES", classes="panel-title")
                    
                    # Métricas en tiempo real
                    with Container(classes="metrics-container"):
                        yield LiveMetricBar("CPU Promedio", max_val=100, unit="%", id="global-cpu")
                        yield LiveMetricBar("RAM Promedio", max_val=100, unit="%", id="global-ram")
                        yield LiveMetricBar("RED (Entrada)", max_val=100, unit="MB/s", id="global-net-in")
                        yield LiveMetricBar("RED (Salida)", max_val=100, unit="MB/s", id="global-net-out")
                    
                    # Información del sistema
                    with Container(classes="system-info-panel"):
                        yield Label("💻 INFORMACIÓN DEL SISTEMA", classes="section-title-small")
                        yield Label("Docker: Cargando...", id="docker-version-info", classes="info-line")
                        yield Label("Contenedores: 0 / 0", id="containers-info", classes="info-line")
                        yield Label("Imágenes: 0", id="images-info", classes="info-line")
                        yield Label("Volúmenes: 0", id="volumes-info", classes="info-line")
                        yield Label("Redes: 0", id="networks-info", classes="info-line")
                    
                    # Gráficos históricos
                    yield Label("📉 GRÁFICOS (últimos 60s)", classes="panel-title")
                    with Container(classes="graphs-container"):
                        yield MetricGraph("CPU %", id="graph-cpu")
                        yield MetricGraph("RAM %", id="graph-ram")
                        yield MetricGraph("Red MB/s", id="graph-net")
                
                # ============================================================
                # PANEL DERECHO: CONTENEDORES Y LOGS
                # ============================================================
                with Vertical(classes="monitoring-right-panel scroll"):
                    # Selector de contenedor
                    with Horizontal(classes="container-selector-bar"):
                        yield Label("Contenedor:", classes="selector-label")
                        yield Select(
                            [("Todos los contenedores", "all")],
                            id="container-select",
                            classes="container-select"
                        )
                    
                    # Contenedores individuales
                    yield Label("📦 MÉTRICAS POR CONTENEDOR", classes="panel-title")
                    with VerticalScroll(classes="containers-metrics-scroll", id="containers-metrics"):
                        yield Label("Esperando contenedores...", classes="empty-message")
                    
                    # Logs en tiempo real
                    yield Label("📋 LOGS EN TIEMPO REAL", classes="panel-title")
                    with Container(classes="logs-container"):
                        yield LogViewer(max_lines=50, id="log-viewer")
                    
                    # Tabla de procesos top
                    yield Label("⚡ TOP PROCESOS", classes="panel-title")
                    with Container(classes="top-container"):
                        yield DataTable(id="top-table", classes="top-table")
            
            # Controles
            with Horizontal(classes="monitoring-controls"):
                yield Button("⏸ Pausar", id="btn-toggle-monitoring", classes="btn-warning")
                yield Button("🔄 Actualizar", id="btn-refresh-monitoring", classes="btn-refresh")
                yield Button("🗑️ Limpiar Logs", id="btn-clear-logs", classes="btn-secondary")
                yield Button("⬅️ Volver", id="btn-back", classes="btn-back")
    
    async def on_mount(self):
        """Inicializar al montar"""
        # Configurar tabla top
        table = self.query_one("#top-table", DataTable)
        table.add_columns("Contenedor", "CPU %", "RAM %", "NET I/O", "BLOCK I/O")
        
        # Iniciar monitorización
        await self.update_monitoring()
        self.start_auto_update()
    
    def on_unmount(self):
        """Detener al desmontar"""
        self.stop_auto_update()
    
    def start_auto_update(self):
        """Iniciar actualización automática"""
        if self.update_task is None or self.update_task.done():
            self.auto_update_enabled = True
            self.update_task = asyncio.create_task(self._auto_update_loop())
    
    def stop_auto_update(self):
        """Detener actualización automática"""
        self.auto_update_enabled = False
        if self.update_task and not self.update_task.done():
            self.update_task.cancel()
    
    async def _auto_update_loop(self):
        """Loop de actualización"""
        while self.auto_update_enabled:
            try:
                await asyncio.sleep(self.update_interval)
                if self.auto_update_enabled:
                    await self.update_monitoring()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.app.log(f"Error en loop de monitorización: {e}")
    
    async def update_monitoring(self):
        """Actualizar toda la información de monitorización"""
        if self.is_updating:
            return
        
        self.is_updating = True
        
        try:
            # Actualizar tiempo
            self.query_one("#monitoring-time", Label).update(
                datetime.now().strftime('%H:%M:%S')
            )
            
            # Obtener datos
            info = DockerUtils.docker_info()
            containers = DockerUtils.get_containers()
            
            # Actualizar información del sistema
            self._update_system_info(info, containers)
            
            # Obtener estadísticas
            all_stats = DockerUtils.get_all_containers_stats()
            
            # Actualizar métricas globales
            await self._update_global_metrics(containers, all_stats)
            
            # Actualizar contenedores individuales
            await self._update_container_cards(containers, all_stats)
            
            # Actualizar tabla top
            self._update_top_table(containers, all_stats)
            
            # Actualizar selector
            self._update_container_selector(containers)
            
            # Simular logs (en producción, leerías logs reales)
            await self._update_logs(containers, all_stats)
            
        except Exception as e:
            self.app.log(f"Error actualizando monitorización: {e}")
        finally:
            self.is_updating = False
    
    def _update_system_info(self, info: Dict, containers: List[Dict]):
        """Actualizar información del sistema"""
        try:
            if info:
                version = info.get('ServerVersion', 'N/A')
                self.query_one("#docker-version-info", Label).update(f"Docker: {version}")
                
                total = info.get('Containers', 0)
                running = info.get('ContainersRunning', 0)
                self.query_one("#containers-info", Label).update(
                    f"Contenedores: {running} / {total}"
                )
                
                self.query_one("#images-info", Label).update(
                    f"Imágenes: {info.get('Images', 0)}"
                )
            
            # Actualizar contador
            running_count = sum(1 for c in containers if c.get('State') == 'running')
            self.query_one("#monitoring-count", Label).update(
                f"Contenedores: {running_count}"
            )
            
            # Actualizar volúmenes y redes
            volumes = DockerUtils.get_volumes()
            networks = DockerUtils.get_networks()
            self.query_one("#volumes-info", Label).update(
                f"Volúmenes: {len(volumes) if volumes else 0}"
            )
            self.query_one("#networks-info", Label).update(
                f"Redes: {len(networks) if networks else 0}"
            )
        except:
            pass
    
    async def _update_global_metrics(self, containers: List[Dict], all_stats: Dict):
        """Actualizar métricas globales y gráficos"""
        try:
            running = [c for c in containers if c.get('State') == 'running']
            
            if not running or not all_stats:
                return
            
            # Calcular promedios
            total_cpu = 0.0
            total_mem = 0.0
            valid_count = 0
            
            for container in running:
                cid = container.get('ID', '')
                if cid in all_stats:
                    stats = all_stats[cid]
                    total_cpu += stats.get('cpu_percent', 0)
                    total_mem += stats.get('mem_percent', 0)
                    valid_count += 1
            
            if valid_count > 0:
                avg_cpu = total_cpu / valid_count
                avg_mem = total_mem / valid_count
                
                # Actualizar barras
                cpu_bar = self.query_one("#global-cpu", LiveMetricBar)
                cpu_bar.value = avg_cpu
                cpu_bar.absolute_value = f"{total_cpu:.1f}% total"
                
                ram_bar = self.query_one("#global-ram", LiveMetricBar)
                ram_bar.value = avg_mem
                ram_bar.absolute_value = f"{total_mem:.1f}% total"
                
                # Añadir a historial
                self.cpu_history.append(avg_cpu)
                self.ram_history.append(avg_mem)
                
                # Actualizar gráficos
                self.query_one("#graph-cpu", MetricGraph).add_data_point(avg_cpu)
                self.query_one("#graph-ram", MetricGraph).add_data_point(avg_mem)
                
                # Red (simulada por ahora)
                net_value = total_cpu * 0.1  # Simulación
                self.net_history.append(net_value)
                self.query_one("#graph-net", MetricGraph).add_data_point(net_value)
                
                net_in_bar = self.query_one("#global-net-in", LiveMetricBar)
                net_in_bar.value = net_value
                net_in_bar.absolute_value = f"{net_value:.2f} MB/s"
                
                net_out_bar = self.query_one("#global-net-out", LiveMetricBar)
                net_out_bar.value = net_value * 0.8
                net_out_bar.absolute_value = f"{net_value * 0.8:.2f} MB/s"
        except Exception as e:
            self.app.log(f"Error en métricas globales: {e}")
    
    async def _update_container_cards(self, containers: List[Dict], all_stats: Dict):
        """Actualizar tarjetas de contenedores"""
        try:
            running = [c for c in containers if c.get('State') == 'running']
            scroll = self.query_one("#containers-metrics", VerticalScroll)
            
            if not running:
                scroll.remove_children()
                await scroll.mount(Label("No hay contenedores activos", classes="empty-message"))
                self.container_cards.clear()
                return
            
            # IDs actuales
            current_ids = {c.get('ID', '') for c in running}
            
            # Eliminar cards de contenedores que ya no existen
            for cid in list(self.container_cards.keys()):
                if cid not in current_ids:
                    try:
                        card = self.container_cards[cid]
                        card.remove()
                        del self.container_cards[cid]
                    except:
                        pass
            
            # Si no hay cards, limpiar y recrear
            if not self.container_cards:
                scroll.remove_children()
            
            # Añadir o actualizar cards
            for container in running:
                cid = container.get('ID', '')
                names = container.get('Names', 'Unknown')
                name = names[0] if isinstance(names, list) and names else names
                
                if cid not in self.container_cards:
                    # Crear nueva card
                    card = ContainerMetricCard(cid, name, classes="container-metric-card")
                    await scroll.mount(card)
                    self.container_cards[cid] = card
                
                # Actualizar métricas
                if cid in all_stats:
                    self.container_cards[cid].update_metrics(all_stats[cid])
        except Exception as e:
            self.app.log(f"Error actualizando cards: {e}")
    
    def _update_top_table(self, containers: List[Dict], all_stats: Dict):
        """Actualizar tabla de top procesos"""
        try:
            table = self.query_one("#top-table", DataTable)
            table.clear()
            
            running = [c for c in containers if c.get('State') == 'running']
            
            # Ordenar por CPU
            container_stats = []
            for container in running:
                cid = container.get('ID', '')
                names = container.get('Names', 'Unknown')
                name = names[0] if isinstance(names, list) and names else names
                
                if cid in all_stats:
                    stats = all_stats[cid]
                    container_stats.append({
                        'name': name[:20],
                        'cpu': stats.get('cpu_percent', 0),
                        'mem': stats.get('mem_percent', 0),
                        'net': stats.get('net_io', 'N/A'),
                        'io': stats.get('block_io', 'N/A')
                    })
            
            # Ordenar por CPU descendente
            container_stats.sort(key=lambda x: x['cpu'], reverse=True)
            
            # Añadir filas (top 10)
            for stat in container_stats[:10]:
                table.add_row(
                    stat['name'],
                    f"{stat['cpu']:.1f}%",
                    f"{stat['mem']:.1f}%",
                    stat['net'],
                    stat['io']
                )
        except Exception as e:
            self.app.log(f"Error en tabla top: {e}")
    
    def _update_container_selector(self, containers: List[Dict]):
        """Actualizar selector de contenedores"""
        try:
            select = self.query_one("#container-select", Select)
            running = [c for c in containers if c.get('State') == 'running']
            
            options = [("Todos los contenedores", "all")]
            for container in running:
                names = container.get('Names', 'Unknown')
                name = names[0] if isinstance(names, list) and names else names
                cid = container.get('ID', '')
                options.append((name[:30], cid))
            
            select.set_options(options)
        except:
            pass
    
    async def _update_logs(self, containers: List[Dict], all_stats: Dict):
        """Actualizar logs (simulados por ahora)"""
        try:
            log_viewer = self.query_one("#log-viewer", LogViewer)
            timestamp = datetime.now().strftime('%H:%M:%S')
            
            # Simular algunos logs basados en actividad
            running = [c for c in containers if c.get('State') == 'running']
            
            if running and all_stats:
                # Log de contenedor con mayor CPU
                max_cpu_container = None
                max_cpu = 0
                
                for container in running:
                    cid = container.get('ID', '')
                    if cid in all_stats:
                        cpu = all_stats[cid].get('cpu_percent', 0)
                        if cpu > max_cpu:
                            max_cpu = cpu
                            max_cpu_container = container
                
                if max_cpu_container and max_cpu > 50:
                    names = max_cpu_container.get('Names', 'Unknown')
                    name = names[0] if isinstance(names, list) and names else names
                    log_viewer.add_log(
                        timestamp,
                        name[:15],
                        f"High CPU usage: {max_cpu:.1f}%",
                        "WARN"
                    )
        except Exception as e:
            self.app.log(f"Error en logs: {e}")
    
    def on_button_pressed(self, event: Button.Pressed):
        """Manejar eventos de botones"""
        button_id = event.button.id
        
        if button_id == "btn-back":
            self.stop_auto_update()
            self.app.action_show_menu()
        
        elif button_id == "btn-toggle-monitoring":
            if self.auto_update_enabled:
                self.stop_auto_update()
                event.button.label = "▶️ Reanudar"
                self.query_one("#monitoring-status", Label).update("⏸️ Pausado")
                self.app.notify("⏸️ Monitorización pausada", severity="warning")
            else:
                self.start_auto_update()
                event.button.label = "⏸ Pausar"
                self.query_one("#monitoring-status", Label).update("🟢 Monitoreando")
                self.app.notify("▶️ Monitorización reanudada", severity="information")
        
        elif button_id == "btn-refresh-monitoring":
            asyncio.create_task(self.update_monitoring())
            self.app.notify("🔄 Actualizando...", severity="information")
        
        elif button_id == "btn-clear-logs":
            try:
                log_viewer = self.query_one("#log-viewer", LogViewer)
                log_viewer.clear_logs()
                self.app.notify("🗑️ Logs limpiados", severity="information")
            except:
                pass