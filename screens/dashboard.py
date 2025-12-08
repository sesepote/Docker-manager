from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Label, Static, DataTable, Footer
from textual.screen import Screen
from textual.reactive import reactive
from datetime import datetime
import asyncio
from collections import deque
from typing import Dict, List, Deque

from utils import DockerUtils


class MetricGraph(Static):
    """Widget para gráfico ASCII de métricas"""
    
    def __init__(self, title: str, max_points: int = 60, **kwargs):
        super().__init__(**kwargs)
        self.title = title
        self.max_points = max_points
        self.data_points: Deque[float] = deque(maxlen=max_points)
        self.border_title = title
    
    def add_data_point(self, value: float):
        """Añadir nuevo punto"""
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
        
        max_val = max(self.data_points) if max(self.data_points) > 0 else 1
        normalized = [int((val / max_val) * (height - 1)) for val in self.data_points]
        
        lines = []
        for row in range(height - 1, -1, -1):
            line = ""
            for val in normalized:
                line += "\u2588" if val >= row else " "
            
            if row == height - 1:
                lines.append(f"{max_val:>6.1f}\u2502{line}")
            elif row == 0:
                lines.append(f"{'0':>6}\u2502{line}")
            elif row == height // 2:
                lines.append(f"{max_val/2:>6.1f}\u2502{line}")
            else:
                lines.append(f"{'':>6}\u2502{line}")
        
        if width > 0:
            time_line = "       \u2514" + "\u2500" * width
            lines.append(time_line)
            lines.append(f"        {width}s atras" + " " * (width - 10) + "ahora")
        
        self.update("\n".join(lines))


class ResourceMeter(Static):
    """Widget para mostrar uso de recursos"""
    
    value = reactive(0.0)
    absolute_value = reactive("")
    label_text = reactive("")
    
    def __init__(self, label: str, **kwargs):
        super().__init__(**kwargs)
        self.label_text = label
    
    def compose(self) -> ComposeResult:
        yield Label(self.label_text, classes="meter-label")
        yield Label("0 B", id=f"meter-absolute-{self.id}", classes="meter-absolute-value")
        yield Label("0.0%", id=f"meter-percent-{self.id}", classes="meter-percent-value")
    
    def watch_value(self, new_value: float):
        """Actualiza el porcentaje"""
        try:
            percent_label = self.query_one(f"#meter-percent-{self.id}", Label)
            percent_label.remove_class("meter-critical", "meter-warning", "meter-normal")
            
            if new_value >= 90:
                percent_label.add_class("meter-critical")
            elif new_value >= 70:
                percent_label.add_class("meter-warning")
            else:
                percent_label.add_class("meter-normal")
            
            percent_label.update(f"{new_value:.1f}%")
        except:
            pass
    
    def watch_absolute_value(self, new_absolute: str):
        """Actualiza el valor absoluto"""
        try:
            absolute_label = self.query_one(f"#meter-absolute-{self.id}", Label)
            absolute_label.update(new_absolute if new_absolute else "0 B")
        except:
            pass


class ContainerMetricCard(Static):
    """Tarjeta con métricas de un contenedor"""
    
    def __init__(self, container_id: str, container_name: str, **kwargs):
        super().__init__(**kwargs)
        self.container_id = container_id
        self.container_name = container_name
        self.border_title = f"\U0001F4E6 {container_name[:25]}"
    
    def compose(self) -> ComposeResult:
        yield Label(f"ID: {self.container_id[:12]}", classes="container-id-label")
        yield Label(self.container_name, classes="container-name-label")
        with Horizontal(classes="metric-row-compact"):
            yield Label("CPU: 0%", id=f"cpu-{self.id}", classes="metric-mini")
            yield Label("RAM: 0 MB", id=f"ram-{self.id}", classes="metric-mini")
        with Horizontal(classes="metric-row-compact"):
            yield Label("NET: 0 KB/s", id=f"net-{self.id}", classes="metric-mini")
            yield Label("I/O: 0 KB/s", id=f"io-{self.id}", classes="metric-mini")
    
    def update_metrics(self, stats: Dict):
        """Actualizar métricas"""
        try:
            cpu = stats.get('cpu_percent', 0)
            mem_usage = stats.get('mem_usage', '0 B')
            net = stats.get('net_io', 'N/A')
            io = stats.get('block_io', 'N/A')
            
            # Extraer solo el uso de memoria (antes del /)
            mem_display = mem_usage.split(' / ')[0] if ' / ' in mem_usage else mem_usage
            
            self.query_one(f"#cpu-{self.id}", Label).update(f"CPU: {cpu:.1f}%")
            self.query_one(f"#ram-{self.id}", Label).update(f"RAM: {mem_display}")
            self.query_one(f"#net-{self.id}", Label).update(f"NET: {net}")
            self.query_one(f"#io-{self.id}", Label).update(f"I/O: {io}")
        except:
            pass


class LogViewer(Static):
    """Visor de logs simple"""
    
    def __init__(self, max_lines: int = 20, **kwargs):
        super().__init__(**kwargs)
        self.max_lines = max_lines
        self.log_lines: Deque[str] = deque(maxlen=max_lines)
    
    def add_log(self, timestamp: str, source: str, message: str):
        """Añadir línea de log"""
        # Detección simple de nivel por palabras clave
        msg_lower = message.lower()
        if any(word in msg_lower for word in ['error', 'exception', 'critical', 'fatal']):
            log_line = f"[bold red]{timestamp}[/] [{source[:12]}] {message[:80]}"
        elif any(word in msg_lower for word in ['warn', 'warning']):
            log_line = f"[bold yellow]{timestamp}[/] [{source[:12]}] {message[:80]}"
        else:
            log_line = f"[dim]{timestamp}[/] [{source[:12]}] {message[:80]}"
        
        self.log_lines.append(log_line)
        self.update_display()
    
    def update_display(self):
        """Actualizar visualización"""
        if not self.log_lines:
            self.update("[dim]Esperando logs...[/]")
        else:
            self.update("\n".join(self.log_lines))
    
    def clear_logs(self):
        """Limpiar logs"""
        self.log_lines.clear()
        self.update_display()


class DashboardScreen(Screen):
    """Dashboard unificado con streaming en tiempo real"""
    
    CSS_PATH = "../styles/dashboard.tcss"
    
    BINDINGS = [
        ("r", "refresh", "Actualizar"),
        ("p", "toggle_update", "Pausar/Reanudar"),
        ("l", "clear_logs", "Limpiar Logs"),
        ("escape", "go_back", "Volver"),
    ]
    
    is_updating = reactive(False)
    auto_update_enabled = reactive(True)
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.update_task = None
        self.stats_stream_task = None
        self.update_interval = 1
        self.container_cards: Dict[str, ContainerMetricCard] = {}
        
        # Estadísticas actuales (actualizadas por el stream)
        self.current_stats: Dict[str, Dict] = {}
        
        # Historial para gráficos
        self.cpu_history: Deque[float] = deque(maxlen=60)
        self.ram_history: Deque[float] = deque(maxlen=60)
        
        # Contador para logs
        self.log_cycle = 0
        
        # Cache para docker info (actualizar cada 30 segundos)
        self.docker_info_cache = None
        self.docker_info_cycle = 0
    
    def compose(self) -> ComposeResult:
        with VerticalScroll(id="dashboard-scroll"):
            # Header
            yield Label("\U0001F4CA DASHBOARD - MONITOREO EN TIEMPO REAL", classes="screen-title")
            
            # Status Bar
            with Horizontal(classes="status-bar"):
                yield Label("\U0001F504 Streaming activo", id="update-status", classes="status-active")
                yield Label(f"\U000023F0 {datetime.now().strftime('%H:%M:%S')}", id="current-time", classes="status-time")
            
            # TOP SECTION: 3 cards horizontal
            with Horizontal(classes="top-section"):
                # Docker Info Card
                with Container(classes="info-card docker-card"):
                    yield Label("\U0001F40B DOCKER", classes="card-title")
                    yield Label("Version: Cargando...", id="docker-ver", classes="info-line")
                    yield Label("API: Cargando...", id="docker-api", classes="info-line")
                    yield Label("SO: Cargando...", id="docker-os", classes="info-line")
                
                # Container Stats Card
                with Container(classes="info-card stats-card"):
                    yield Label("CONTENEDORES", classes="card-title")
                    with Horizontal(classes="stats-grid"):
                        with Container(classes="stat-mini stat-total"):
                            yield Label("0", id="stat-total", classes="stat-value")
                            yield Label("Total", classes="stat-name")
                        
                        with Container(classes="stat-mini stat-running"):
                            yield Label("0", id="stat-running", classes="stat-value")
                            yield Label("Activos", classes="stat-name")
                        
                        with Container(classes="stat-mini stat-stopped"):
                            yield Label("0", id="stat-stopped", classes="stat-value")
                            yield Label("Detenidos", classes="stat-name")
                        
                        with Container(classes="stat-mini stat-paused"):
                            yield Label("0", id="stat-paused", classes="stat-value")
                            yield Label("Pausados", classes="stat-name")
                
                # Resources Info Card
                with Container(classes="info-card resources-card"):
                    yield Label("\U0001F4E6 RECURSOS", classes="card-title")
                    yield Label("Imagenes: 0", id="images-count", classes="info-line")
                    yield Label("Volumenes: 0", id="volumes-count", classes="info-line")
                    yield Label("Redes: 0", id="networks-count", classes="info-line")
                    
            with Horizontal(classes="dashboard-controls"):
                yield Button("\U000021BB Actualizar", id="btn-refresh", classes="btn-primary")
                yield Button("\U00002016 Pausar", id="btn-toggle-update", classes="btn-multi")
                yield Button("\U00002190 Volver", id="btn-back", classes="btn-back")

            with Horizontal(classes="middle-section"):
                # Meters
                with Container(classes="meters-container"):
                    yield Label("\U0001F4CA USO TOTAL", classes="dash-section-title")
                    yield ResourceMeter("CPU", id="cpu-meter")
                    yield ResourceMeter("RAM", id="mem-meter")
                # Top Table
                with Container(classes="top-container"):
                    yield Label("\U0001F4CA TOP PROCESOS", classes="dash-section-title")
                    yield DataTable(id="top-table", classes="top-table")                    

            
            # MIDDLE SECTION: Meters & Graphs
            with Horizontal(classes="middle-section"):
                # Right: Graphs
                with Container(classes="right-column"):
                    yield Label("\U0001F4C8 TENDENCIAS (60s)", classes="dash-section-title")
                    yield MetricGraph("CPU %", id="graph-cpu")
                    yield MetricGraph("RAM %", id="graph-ram")
                    
            # BOTTOM SECTION: Containers & Activity
            with Horizontal(classes="bottom-section"):
                # Left: Active Containers
                with Container(classes="containers-section"):
                    yield Label("\U0001F4E6 CONTENEDORES ACTIVOS", classes="dash-section-title")
                    with VerticalScroll(classes="containers-scroll", id="active-containers"):
                        yield Label("No hay contenedores activos", classes="empty-message")
                
                # Right: Logs & Top
                with Vertical(classes="activity-section"):
                    # Logs
                    with Container(classes="logs-container"):
                        yield Label("\U0001F4CB LOGS RECIENTES", classes="dash-section-title")
                        yield LogViewer(max_lines=10, id="log-viewer")
                    
                    # Alerts
                    with Container(classes="alerts-container"):
                        yield Label("\U000026A0  ALERTAS", classes="dash-section-title")
                        with VerticalScroll(classes="alerts-scroll", id="alerts-content"):
                            yield Label("\U00002705 Sistema OK", classes="alert-success")
            
            # Controls
            with Horizontal(classes="dashboard-controls"):
                yield Button("\U000021BB Actualizar", id="btn-refresh", classes="btn-primary")
                yield Button("\U00002016 Pausar", id="btn-toggle-update", classes="btn-multi")
                yield Button("\U0001F5D1  Limpiar Logs", id="btn-clear-logs", classes="btn-secondary")
                yield Button("\U00002190 Volver", id="btn-back", classes="btn-back")
                
            yield Footer()
    
    async def on_mount(self):
        """Inicializar"""
        table = self.query_one("#top-table", DataTable)
        table.add_columns("Contenedor", "CPU %", "RAM %", "NET I/O", "DISK I/O")
        
        # VERIFICAR DOCKER PRIMERO
        if not DockerUtils.is_docker_available():
            self.query_one("#update-status", Label).update("\u26A0 Docker no disponible")
            self.app.notify("\u26A0 Docker no está en ejecución. Inicia Docker Desktop.", severity="warning", timeout=10)
            return
        
        # Iniciar streaming de stats
        self.start_stats_stream()
        
        # Primera actualización
        await self.update_dashboard()
        
        # Iniciar loop de actualización de UI
        self.start_auto_update()
    
    def on_unmount(self):
        """Detener al desmontar"""
        self.stop_stats_stream()
        self.stop_auto_update()
    
    def start_stats_stream(self):
        """Iniciar streaming de estáticas en segundo plano"""
        if self.stats_stream_task is None or self.stats_stream_task.done():
            self.stats_stream_task = asyncio.create_task(self._stats_stream_loop())
    
    def stop_stats_stream(self):
        """Detener streaming de estáticas"""
        if self.stats_stream_task and not self.stats_stream_task.done():
            self.stats_stream_task.cancel()
    
    async def _stats_stream_loop(self):
        """Loop que lee del stream de docker stats en tiempo real"""
        while True:
            try:
                if not DockerUtils.is_docker_available():
                    await asyncio.sleep(5)
                    continue
                
                containers = DockerUtils.get_containers()
                running = [c for c in containers if c.get('State') == 'running']
                
                if not running:
                    self.current_stats.clear()
                    await asyncio.sleep(2)
                    continue
                
                for stats_update in DockerUtils.stream_all_containers_stats():
                    if not self.auto_update_enabled:
                        await asyncio.sleep(0.5)
                        continue
                    
                    self.current_stats.update(stats_update)
                    await asyncio.sleep(0.05)
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.app.log(f"Error en stats stream: {e}")
                await asyncio.sleep(2)
    
    def start_auto_update(self):
        """Iniciar actualización de UI"""
        if self.update_task is None or self.update_task.done():
            self.auto_update_enabled = True
            self.update_task = asyncio.create_task(self._auto_update_loop())
    
    def stop_auto_update(self):
        """Detener actualización de UI"""
        self.auto_update_enabled = False
        if self.update_task and not self.update_task.done():
            self.update_task.cancel()
    
    async def _auto_update_loop(self):
        """Loop de actualización de UI"""
        while self.auto_update_enabled:
            try:
                await asyncio.sleep(self.update_interval)
                if self.auto_update_enabled:
                    await self.update_dashboard()
            except asyncio.CancelledError:
                break
            except Exception:
                pass
    
    async def update_dashboard(self):
        """Actualizar dashboard - OPTIMIZADO con streaming"""
        if self.is_updating:
            return
        
        if not DockerUtils.is_docker_available():
            try:
                self.query_one("#update-status", Label).update("\u26A0 Docker no disponible")
                self._clear_metrics()
                await self._clear_containers()
            except:
                pass
            return
        
        self.is_updating = True
        
        try:
            # Actualizar reloj
            try:
                self.query_one("#current-time", Label).update(
                    f"\U000023F0 {datetime.now().strftime('%H:%M:%S')}"
                )
            except:
                pass
            
            # Actualizar info de Docker solo cada 30 segundos (cachear)
            self.docker_info_cycle += 1
            if self.docker_info_cycle >= 30 or self.docker_info_cache is None:
                self.docker_info_cache = DockerUtils.docker_version()
                self.docker_info_cycle = 0
            
            if self.docker_info_cache:
                self._update_docker_info(self.docker_info_cache)
            else:
                # Si no hay cache, mostrar N/A
                self._update_docker_info(None)
            
            # Obtener info de Docker para stats generales (lightweight)
            info = DockerUtils.docker_info()
            
            # Obtener contenedores
            containers = DockerUtils.get_containers()
            running = [c for c in containers if c.get('State') == 'running']
            
            # Actualizar stats generales
            self._update_general_stats(containers)
            
            # Usar las estadísticas del stream
            all_stats = self.current_stats
            
            # Actualizar métricas agregadas
            if all_stats and running:
                self._update_aggregate_metrics(all_stats, running)
            else:
                self._clear_metrics()
            
            # Actualizar gráficos
            # self._update_graphs()  # OPTIMIZADO: se actualiza en _update_aggregate_metrics
            
            # Actualizar tarjetas de contenedores
            await self._update_container_cards(running, all_stats)
            
            # Actualizar tabla top
            self._update_top_table(running, all_stats)
            
            # Logs (cada 5 ciclos)
            self.log_cycle += 1
            if self.log_cycle >= 5:
                self.log_cycle = 0
                await self._update_logs_optimized(running)
            
            # Actualizar alertas
            self._update_alerts(info, running, all_stats)
            
        finally:
            self.is_updating = False
    
    def _update_docker_info(self, version_info: dict):
        """Actualizar información de Docker (mismo formato que menú)"""
        try:
            if not version_info:
                # Si no hay info, mostrar N/A
                self.query_one("#docker-ver", Label).update("Version: N/A")
                self.query_one("#docker-api", Label).update("API: N/A")
                self.query_one("#docker-os", Label).update("SO: N/A")
                return
            
            server = version_info.get('Server', {})
            
            docker_ver = 'N/A'
            api_ver = 'N/A'
            os_arch = 'N/A'
            
            # Versión
            if 'Version' in server:
                docker_ver = server.get('Version', 'N/A')
            elif isinstance(server, dict) and 'Engine' in server:
                engine = server.get('Engine', {})
                docker_ver = engine.get('Version', 'N/A')
            
            # API
            if 'ApiVersion' in server:
                api_ver = server.get('ApiVersion', 'N/A')
            elif isinstance(server, dict) and 'Engine' in server:
                engine = server.get('Engine', {})
                api_ver = engine.get('ApiVersion', 'N/A')
            
            # OS/Arch
            if 'Os' in server and 'Arch' in server:
                os_arch = f"{server.get('Os', 'N/A')}/{server.get('Arch', 'N/A')}"
            elif isinstance(server, dict) and 'Engine' in server:
                engine = server.get('Engine', {})
                if 'Os' in engine and 'Arch' in engine:
                    os_arch = f"{engine.get('Os', 'N/A')}/{engine.get('Arch', 'N/A')}"
            
            self.query_one("#docker-ver", Label).update(f"Version: {docker_ver}")
            self.query_one("#docker-api", Label).update(f"API: {api_ver}")
            self.query_one("#docker-os", Label).update(f"SO: {os_arch}")
        except Exception as e:
            # Log el error pero no crashear
            self.app.log(f"Error actualizando Docker info: {e}")
            self.query_one("#docker-ver", Label).update("Version: Error")
            self.query_one("#docker-api", Label).update("API: Error")
            self.query_one("#docker-os", Label).update("SO: Error")
    
    def _update_general_stats(self, containers: list):
        """Actualizar estadísticas generales"""
        try:
            total = len(containers)
            running = sum(1 for c in containers if c.get('State') == 'running')
            stopped = sum(1 for c in containers if c.get('State') == 'exited')
            paused = sum(1 for c in containers if c.get('State') == 'paused')
            
            self.query_one("#stat-total", Label).update(str(total))
            self.query_one("#stat-running", Label).update(str(running))
            self.query_one("#stat-stopped", Label).update(str(stopped))
            self.query_one("#stat-paused", Label).update(str(paused))
            
            # Contar recursos
            images = DockerUtils.get_images()
            volumes = DockerUtils.get_volumes()
            networks = DockerUtils.get_networks()
            
            self.query_one("#images-count", Label).update(f"Imagenes: {len(images)}")
            self.query_one("#volumes-count", Label).update(f"Volumenes: {len(volumes)}")
            self.query_one("#networks-count", Label).update(f"Redes: {len(networks)}")
        except:
            pass
    
    def _update_aggregate_metrics(self, all_stats: Dict, running: list):
        """Actualizar métricas agregadas (totales, no promedios)"""
        try:
            if not all_stats or not running:
                self._clear_metrics()
                return
            
            total_cpu = 0
            total_mem_percent = 0
            total_mem_bytes = 0
            
            for container in running:
                cid = container.get('ID', '')
                if cid in all_stats:
                    stats = all_stats[cid]
                    total_cpu += stats.get('cpu_percent', 0)
                    total_mem_percent += stats.get('mem_percent', 0)
                    
                    mem_usage_str = stats.get('mem_usage', '0 B')
                    mem_bytes = self._parse_memory_to_bytes(mem_usage_str.split(' / ')[0] if ' / ' in mem_usage_str else mem_usage_str)
                    total_mem_bytes += mem_bytes
            
            # Usar TOTALES directamente, no promedios
            cpu_meter = self.query_one("#cpu-meter", ResourceMeter)
            mem_meter = self.query_one("#mem-meter", ResourceMeter)
            
            cpu_meter.value = total_cpu
            cpu_meter.absolute_value = f"{total_cpu:.2f}%"
            
            mem_meter.value = total_mem_percent
            mem_meter.absolute_value = self._format_bytes(total_mem_bytes)
            
            # Actualizar gráficos directamente (más eficiente)
            graph_cpu = self.query_one("#graph-cpu", MetricGraph)
            graph_ram = self.query_one("#graph-ram", MetricGraph)
            
            graph_cpu.add_data_point(total_cpu)
            graph_ram.add_data_point(total_mem_percent)
            
            # Mantener historial para referencia
            self.cpu_history.append(total_cpu)
            self.ram_history.append(total_mem_percent)
        except:
            pass
    
    def _update_graphs(self):
        """Actualizar gráficos"""
        try:
            graph_cpu = self.query_one("#graph-cpu", MetricGraph)
            graph_ram = self.query_one("#graph-ram", MetricGraph)
            
            if self.cpu_history:
                for val in self.cpu_history:
                    graph_cpu.add_data_point(val)
            
            if self.ram_history:
                for val in self.ram_history:
                    graph_ram.add_data_point(val)
        except:
            pass
    
    async def _update_container_cards(self, running: list, all_stats: Dict):
        """Actualizar tarjetas de contenedores"""
        try:
            scroll = self.query_one("#active-containers", VerticalScroll)
            
            if not running:
                await self._clear_containers()
                return
            
            # Eliminar mensaje "No hay contenedores activos" si existe
            try:
                empty_messages = scroll.query(".empty-message")
                for msg in empty_messages:
                    msg.remove()
            except:
                pass
            
            current_ids = {c.get('ID', '') for c in running}
            to_remove = [cid for cid in self.container_cards.keys() if cid not in current_ids]
            for cid in to_remove:
                card = self.container_cards.pop(cid)
                card.remove()
            
            for container in running:
                cid = container.get('ID', '')
                names = container.get('Names', 'Unknown')
                name = names[0] if isinstance(names, list) and names else names
                
                if cid not in self.container_cards:
                    card = ContainerMetricCard(cid, name, classes="container-card")
                    self.container_cards[cid] = card
                    await scroll.mount(card)
                
                if cid in all_stats:
                    self.container_cards[cid].update_metrics(all_stats[cid])
        except:
            pass
    
    def _update_top_table(self, running: list, all_stats: Dict):
        """Actualizar tabla top"""
        try:
            table = self.query_one("#top-table", DataTable)
            table.clear()
            
            stats_list = []
            for container in running:
                cid = container.get('ID', '')
                names = container.get('Names', 'Unknown')
                name = names[0] if isinstance(names, list) and names else names
                
                if cid in all_stats:
                    stats = all_stats[cid]
                    stats_list.append({
                        'name': name[:20],
                        'cpu': stats.get('cpu_percent', 0),
                        'mem': stats.get('mem_percent', 0),
                        'net': stats.get('net_io', 'N/A'),
                        'io': stats.get('block_io', 'N/A')
                    })
            
            stats_list.sort(key=lambda x: x['cpu'], reverse=True)
            
            for stat in stats_list[:10]:
                table.add_row(
                    stat['name'],
                    f"{stat['cpu']:.1f}%",
                    f"{stat['mem']:.1f}%",
                    stat['net'],
                    stat['io']
                )
        except:
            pass
    
    async def _update_logs_optimized(self, running: list):
        """Actualizar logs"""
        try:
            log_viewer = self.query_one("#log-viewer", LogViewer)
            
            for container in running[:3]:
                cid = container.get('ID', '')
                names = container.get('Names', 'Unknown')
                name = names[0] if isinstance(names, list) and names else names
                
                logs = DockerUtils.get_container_logs_since(cid, seconds=10)
                if logs.strip():
                    lines = logs.strip().split('\n')[-2:]
                    
                    for line in lines:
                        if ' ' in line:
                            parts = line.split(' ', 1)
                            timestamp_str = parts[0]
                            message = parts[1] if len(parts) > 1 else line
                            
                            try:
                                dt = datetime.fromisoformat(timestamp_str.rstrip('Z').split('.')[0])
                                timestamp = dt.strftime('%H:%M:%S')
                            except:
                                timestamp = datetime.now().strftime('%H:%M:%S')
                            
                            log_viewer.add_log(timestamp, name, message)
        except:
            pass
    
    def _update_alerts(self, info: dict, running: list, all_stats: Dict):
        """Actualizar alertas"""
        try:
            alerts_panel = self.query_one("#alerts-content", VerticalScroll)
            alerts_panel.remove_children()
            
            has_alerts = False
            
            stopped = info.get('ContainersStopped', 0) if info else 0
            if stopped > 0:
                alerts_panel.mount(Label(
                    f"\U000026A0  {stopped} contenedor(es) detenido(s)",
                    classes="alert-warning"
                ))
                has_alerts = True
            
            for container in running[:3]:
                cid = container.get('ID', '')
                if cid in all_stats:
                    stats = all_stats[cid]
                    cpu = stats.get('cpu_percent', 0)
                    mem = stats.get('mem_percent', 0)
                    
                    names = container.get('Names', 'Unknown')
                    name = names[0] if isinstance(names, list) and names else names
                    
                    if cpu > 80:
                        alerts_panel.mount(Label(
                            f"\U0001F525 {name[:15]}: CPU {cpu:.1f}%",
                            classes="alert-error"
                        ))
                        has_alerts = True
                    
                    if mem > 80:
                        alerts_panel.mount(Label(
                            f"\U0001F4BE {name[:15]}: RAM {mem:.1f}%",
                            classes="alert-error"
                        ))
                        has_alerts = True
            
            if not has_alerts:
                alerts_panel.mount(Label("\U00002705 Sistema OK", classes="alert-success"))
        except:
            pass
    
    def _clear_metrics(self):
        """Limpiar métricas"""
        try:
            cpu_meter = self.query_one("#cpu-meter", ResourceMeter)
            mem_meter = self.query_one("#mem-meter", ResourceMeter)
            cpu_meter.value = 0.0
            cpu_meter.absolute_value = "0%"
            mem_meter.value = 0.0
            mem_meter.absolute_value = "0 B"
        except:
            pass
    
    async def _clear_containers(self):
        """Limpiar contenedores"""
        try:
            scroll = self.query_one("#active-containers", VerticalScroll)
            for card in list(self.container_cards.values()):
                card.remove()
            self.container_cards.clear()
            scroll.remove_children()
            await scroll.mount(Label("No hay contenedores activos", classes="empty-message"))
        except:
            pass
    
    def _parse_memory_to_bytes(self, mem_str: str) -> int:
        """Convertir memoria a bytes"""
        import re
        mem_str = mem_str.strip().upper()
        match = re.match(r'([\d.]+)\s*([KMGT]I?B?)', mem_str)
        if not match:
            return 0
        
        value = float(match.group(1))
        unit = match.group(2)
        
        multipliers = {
            'B': 1, 'K': 1024, 'KB': 1024, 'KIB': 1024,
            'M': 1024**2, 'MB': 1024**2, 'MIB': 1024**2,
            'G': 1024**3, 'GB': 1024**3, 'GIB': 1024**3,
            'T': 1024**4, 'TB': 1024**4, 'TIB': 1024**4,
        }
        
        return int(value * multipliers.get(unit, 1))
    
    def _format_bytes(self, bytes_value: int) -> str:
        """Formatear bytes"""
        if bytes_value == 0:
            return "0 B"
        
        units = ['B', 'KiB', 'MiB', 'GiB', 'TiB']
        unit_index = 0
        value = float(bytes_value)
        
        while value >= 1024 and unit_index < len(units) - 1:
            value /= 1024
            unit_index += 1
        
        return f"{value:.2f} {units[unit_index]}"
    
    def on_button_pressed(self, event: Button.Pressed):
        """Manejar botones delegando a acciones"""
        button_id = event.button.id
        
        if button_id == "btn-refresh":
            self.action_refresh()
        elif button_id == "btn-toggle-update":
            self.action_toggle_update()
        elif button_id == "btn-clear-logs":
            self.action_clear_logs()
        elif button_id == "btn-back":
            self.action_go_back()
    
    def action_refresh(self) -> None:
        """Accion: Actualizar dashboard"""
        asyncio.create_task(self.update_dashboard())
        self.app.notify("\U0001F504 Actualizando...", severity="information")
    
    def action_toggle_update(self) -> None:
        """Accion: Pausar/Reanudar streaming"""
        try:
            btn = self.query_one("#btn-toggle-update", Button)
            if self.auto_update_enabled:
                self.stop_auto_update()
                btn.label = "\U000025B6 Reanudar"
                self.query_one("#update-status", Label).update("\U00002016 Pausado")
                self.app.notify("\U00002016 Pausado", severity="warning")
            else:
                self.start_auto_update()
                btn.label = "\U00002016 Pausar"
                self.query_one("#update-status", Label).update("\U0001F504 Streaming activo")
                self.app.notify("\U000025B6 Reanudado", severity="information")
        except:
            pass
    
    def action_clear_logs(self) -> None:
        """Accion: Limpiar logs"""
        try:
            log_viewer = self.query_one("#log-viewer", LogViewer)
            log_viewer.clear_logs()
            self.app.notify("\U0001F5D1 Logs limpiados", severity="information")
        except:
            pass
    
    def action_go_back(self) -> None:
        """Accion: Volver al menu principal"""
        self.stop_stats_stream()
        self.stop_auto_update()
        self.app.action_show_menu()