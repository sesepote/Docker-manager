from textual.app import ComposeResult
from textual.containers import Container, Horizontal
from textual.widgets import Button, Label, DataTable, Footer
from textual.screen import Screen
from textual.timer import Timer
from utils import DockerUtils

class ContainersScreen(Screen):
    """Gestion de contenedores"""
    
    CSS_PATH = "../styles/containers.tcss"

    BINDINGS = [
        ("r", "refresh_table", "Actualizar"),
        ("s", "start_container", "Iniciar"),
        ("p", "pause_container", "Pausar"),
        ("d", "stop_container", "Detener"),
        ("escape", "go_back", "Volver"),
    ]

    def compose(self) -> ComposeResult:
        with Container(classes="screen-container"):
            yield Label("\U0001F4E6 GESTION DE CONTENEDORES", classes="screen-title")
            
            with Horizontal(classes="action-bar"):
                yield Button("\u21BB Actualizar", id="btn-refresh", classes="btn-refresh")
                yield Button("\u25B6 Iniciar", id="btn-start", classes="btn-multi")
                yield Button("\u2016 Pausar", id="btn-pause", classes="btn-multi")
                yield Button("\u25FC Detener", id="btn-stop", classes="btn-stop")
            
            with Container(classes="table-container"):
                yield DataTable(id="containers-table", classes="data-table")
            
            yield Button("\u2190 Volver", id="btn-back", classes="btn-back con-back")
            
            yield Footer()

    def on_mount(self):
        """Se ejecuta al montar la pantalla"""
        self.table = self.query_one("#containers-table", DataTable)
        self.table.add_columns("ID", "Nombre", "Estado", "Imagen", "Puertos")
        self.refresh_containers()
        self.timer: Timer = self.set_interval(5.0, self.refresh_containers)

    def refresh_containers(self):
        """Actualizar la tabla con contenedores"""
        self.table.clear()
        containers = DockerUtils.get_containers()
        for c in containers:
            self.table.add_row(
                c.get("ID", "N/A")[:12],
                c.get("Names", "N/A"),
                c.get("State", "N/A"),
                c.get("Image", "N/A"),
                c.get("Ports", "N/A"),
            )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Manejar botones delegando a acciones"""
        button_id = event.button.id
        
        if button_id == "btn-refresh":
            self.action_refresh_table()
        elif button_id == "btn-start":
            self.action_start_container()
        elif button_id == "btn-pause":
            self.action_pause_container()
        elif button_id == "btn-stop":
            self.action_stop_container()
        elif button_id == "btn-back":
            self.action_go_back()

    def action_refresh_table(self) -> None:
        """Accion: Actualizar tabla"""
        self.refresh_containers()

    def action_start_container(self) -> None:
        """Accion: Iniciar contenedor seleccionado"""
        selected_row = self.table.cursor_row
        if selected_row is not None:
            container_id = self.table.get_row_at(selected_row)[0]
            DockerUtils.start_container(container_id)
            self.refresh_containers()
            self.app.notify("\U0001F7E2 Contenedor iniciado", severity="information")

    def action_pause_container(self) -> None:
        """Accion: Pausar contenedor seleccionado"""
        selected_row = self.table.cursor_row
        if selected_row is not None:
            container_id = self.table.get_row_at(selected_row)[0]
            DockerUtils.pause_container(container_id)
            self.refresh_containers()
            self.app.notify("\U000023F8 Contenedor pausado", severity="warning")

    def action_stop_container(self) -> None:
        """Accion: Detener contenedor seleccionado"""
        selected_row = self.table.cursor_row
        if selected_row is not None:
            container_id = self.table.get_row_at(selected_row)[0]
            DockerUtils.stop_container(container_id)
            self.refresh_containers()
            self.app.notify("\U0001F534 Contenedor detenido", severity="error")

    def action_go_back(self) -> None:
        """Accion: Volver al menu"""
        self.app.action_show_menu()