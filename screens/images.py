from textual.app import ComposeResult
from textual.containers import Container, Horizontal
from textual.widgets import Button, Label, DataTable, Footer
from textual.screen import Screen
from textual.binding import Binding
from utils import DockerUtils

class ImagesScreen(Screen):
    """Gestión de imágenes"""
    
    # Cargar estilos específicos
    CSS_PATH = "../styles/images.tcss"
    
    # Bindings del teclado
    BINDINGS = [
        Binding("r", "refresh", "Actualizar"),
        Binding("d", "delete_image", "Eliminar"),
        Binding("escape", "back", "Volver"),
    ]
    
    def compose(self) -> ComposeResult:
        with Container(classes="screen-container"):
            yield Label("\U0001F4BF GESTIÓN DE IMÁGENES", classes="screen-title")
            
            with Horizontal(classes="action-bar"):
                yield Button("\u21BB Actualizar", id="btn-refresh", classes="btn-refresh")
                yield Button("\u2327  Eliminar", id="btn-remove", classes="btn-remove")
            
            yield DataTable(id="images-table", classes="data-table")
            
            with Horizontal(classes="footer-bar"):
                yield Button("\u2B05 Volver", id="btn-back", classes="btn-back")
            
            yield Footer()
    
    def on_mount(self):
        self.title = "Docker Manager Pro - Imágenes"
        table = self.query_one("#images-table", DataTable)
        table.add_columns("ID", "Repositorio", "Tag", "Tamaño", "Creado")
        table.cursor_type = "row"  # Permite seleccionar filas
        self.refresh_images()
    
    def refresh_images(self):
        table = self.query_one("#images-table", DataTable)
        table.clear()
        
        images = DockerUtils.get_images()
        for img in images:
            table.add_row(
                img.get('ID', 'N/A')[:12],
                img.get('Repository', 'N/A'),
                img.get('Tag', 'N/A'),
                img.get('Size', 'N/A'),
                img.get('CreatedSince', 'N/A')
            )
    
    def delete_image(self):
        """Eliminar imagen seleccionada"""
        table = self.query_one("#images-table", DataTable)
        
        # Verifica si hay una fila seleccionada
        if table.cursor_row is None or table.cursor_row < 0:
            self.notify("Selecciona una imagen primero", severity="warning")
            return
        
        # Obtiene el ID de la imagen seleccionada
        row_key = table.get_row_at(table.cursor_row)
        image_id = str(row_key[0])  # Primera columna es el ID
        
        try:
            # Primero intenta eliminar normalmente
            DockerUtils.remove_image(image_id)
            self.notify(f"Imagen {image_id} eliminada", severity="success")
            self.refresh_images()
        except Exception as e:
            error_msg = str(e).lower()
            # Si el error es porque está en uso, intenta forzar
            if "is being used" in error_msg or "conflict" in error_msg:
                self.notify(f"Imagen en uso. Intentando forzar eliminación...", severity="warning")
                try:
                    DockerUtils.remove_image(image_id, force=True)
                    self.notify(f"Imagen {image_id} eliminada (forzado)", severity="success")
                    self.refresh_images()
                except Exception as e2:
                    self.notify(f"No se pudo eliminar: {str(e2)}", severity="error")
            else:
                self.notify(f"Error: {str(e)}", severity="error")
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Maneja los clicks en los botones"""
        if event.button.id == "btn-refresh":
            self.action_refresh()
        
        elif event.button.id == "btn-remove":
            self.delete_image()
        
        elif event.button.id == "btn-back":
            self.action_back()
    
    # Acciones del teclado
    def action_refresh(self) -> None:
        """Acción: Actualizar imágenes"""
        self.refresh_images()
        self.notify("Imágenes actualizadas", severity="information")
    
    def action_delete_image(self) -> None:
        """Acción: Eliminar imagen seleccionada"""
        self.delete_image()
    
    def action_back(self) -> None:
        """Acción: Volver al menú"""
        self.app.switch_screen(self.app.SCREENS["menu"]())