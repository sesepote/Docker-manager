from textual.app import ComposeResult
from textual.containers import Container, Horizontal
from textual.widgets import Button, Label, Static, Footer
from textual.screen import Screen
from textual.binding import Binding
from datetime import datetime
from utils import DockerUtils

class SystemInfoPanel(Static):
    """Panel de información del sistema Docker"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.border_title = "\U0001F433 Sistema Docker"
    
    def compose(self) -> ComposeResult:
        yield Label("Version: Cargando...", id="sys-docker-ver", classes="sys-info-line")
        yield Label("API: Cargando...", id="sys-docker-api", classes="sys-info-line")
        yield Label("SO: Cargando...", id="sys-docker-os", classes="sys-info-line")
    
    def update_info(self):
        """Actualizar información del sistema"""
        version_info = DockerUtils.docker_version()
        if version_info:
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
            
            self.query_one("#sys-docker-ver", Label).update(f"Version: {docker_ver}")
            self.query_one("#sys-docker-api", Label).update(f"API: {api_ver}")
            self.query_one("#sys-docker-os", Label).update(f"SO: {os_arch}")
        else:
            self.query_one("#sys-docker-ver", Label).update("Version: N/A")
            self.query_one("#sys-docker-api", Label).update("API: N/A")
            self.query_one("#sys-docker-os", Label).update("SO: N/A")

class MainMenuScreen(Screen):
    """Menú principal con estadísticas y panel de sistema"""
    
    CSS_PATH = "../styles/menu.tcss"
    
    BINDINGS = [
        Binding("f1", "show_dashboard", "Dashboard"),
        Binding("f2", "show_containers", "Contenedores"),
        Binding("f3", "show_images", "Imagenes"),
        Binding("f4", "show_builder", "Constructor"),
        Binding("f5", "show_stacks", "Stacks"),
        Binding("f6", "show_networks", "Redes"),
        Binding("f7", "show_volumes", "Volumenes"),
        Binding("f8", "show_security", "Seguridad"),
    ]
    
    def compose(self) -> ComposeResult:
        with Container(classes="main-container"):
            # Estadísticas rápidas
            with Horizontal(classes="stats-bar"):
                yield Label("\U0001F4CA Cargando...", id="stat-containers", classes="stat-item")
                yield Label("\U0001F4BF Cargando...", id="stat-images", classes="stat-item")
                yield Label("\U000026A1 Cargando...", id="stat-status", classes="stat-item")
            
            # Grid de 3x3 para botones y panel
            with Container(classes="buttons-grid"):
                # Fila 1 - 3 botones
                yield Button("\U0001F4CA \n\nDashboard", id="btn-dashboard", classes="menu-btn")
                yield Button("\U0001F4E6 \n\nContenedores", id="btn-containers", classes="menu-btn")
                yield Button("\U0001F4BF \n\nImágenes", id="btn-images", classes="menu-btn")
                
                # Fila 2 - 2 botones + panel central
                yield Button("\U0001F527 \n\nConstructor", id="btn-builder", classes="menu-btn")
                yield SystemInfoPanel(id="system-panel")
                yield Button("\U0001F680 \n\nStacks", id="btn-stacks", classes="menu-btn")
                
                # Fila 3 - 3 botones
                yield Button("\U0001F310 \n\nRedes", id="btn-networks", classes="menu-btn")
                yield Button("\U0001F4BE \n\nVolúmenes", id="btn-volumes", classes="menu-btn")
                yield Button("\U0001F6E1 \n\nSeguridad", id="btn-security", classes="menu-btn")
            
            # Footer con reloj
            yield Label(
                f"\U0001F550 Hora actual: {datetime.now().strftime('%H:%M:%S')}",
                id="clock-label",
                classes="status-bar"
            )
            
            yield Footer()
    
    def on_mount(self):
        """Actualiza estadísticas al montar"""
        self.update_all()
        # Actualizar cada 3 segundos para detectar cambios en Docker
        self.set_interval(3, self.update_all)
        # Actualizar reloj cada segundo
        self.set_interval(1, self.update_clock)
    
    def update_all(self):
        """Actualizar estadísticas y panel de sistema"""
        self.update_stats()
        # Actualizar panel de sistema
        try:
            system_panel = self.query_one("#system-panel", SystemInfoPanel)
            system_panel.update_info()
        except:
            pass 
    
    def update_stats(self):
        """Actualiza las estadísticas"""
        containers = DockerUtils.get_containers()
        images = DockerUtils.get_images()
        info = DockerUtils.docker_info()
        
        running = sum(1 for c in containers if c.get('State') == 'running')
        total_containers = len(containers)
        total_images = len(images)
        
        self.query_one("#stat-containers", Label).update(
            f"\U0001F4E6 Contenedores: {running}/{total_containers}"
        )
        self.query_one("#stat-images", Label).update(
            f"\U0001F4BF Imagenes: {total_images}"
        )
        
        status = "\U00002705 Docker OK" if info else "\U0000274C Docker no disponible"
        self.query_one("#stat-status", Label).update(status)
        
    def update_clock(self):
        """Actualiza la hora en tiempo real"""
        clock = self.query_one("#clock-label", Label)
        clock.update(f"\U0001F550 Ultima actualizacion: {datetime.now().strftime('%H:%M:%S')}")