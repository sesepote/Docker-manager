"""
File Picker Modal - Componente unificado para abrir/guardar archivos
Modal pequeño y flotante que puede usarse en toda la aplicación
"""
from textual.app import ComposeResult
from textual.containers import Container, Horizontal, VerticalScroll
from textual.widgets import Button, Label, Input, DirectoryTree
from textual.screen import ModalScreen
from pathlib import Path


class FilePickerModal(ModalScreen):
    """
    Modal unificado para seleccionar archivos (abrir o guardar)
    
    Parámetros:
    - mode: "open" para abrir/importar, "save" para guardar/exportar
    - title: Título del modal (ej: "Importar Dockerfile")
    - default_name: Nombre por defecto para modo save
    - default_path: Ruta inicial (por defecto: directorio actual)
    - filters: Lista de extensiones permitidas (ej: [".py", ".txt"])
    """
    
    CSS = """
    FilePickerModal {
        align: center middle;
    }
    
    FilePickerModal > Container {
        width: 70;
        height: 40;
        background: $panel;
        border: heavy $primary;
    }
    
    .filepicker-title {
        width: 100%;
        height: 3;
        background: $primary;
        color: $text;
        text-align: center;
        content-align: center middle;
        text-style: bold;
    }
    
    .filepicker-content {
        width: 100%;
        height: auto;
        padding: 1 2;
    }
    
    .filepicker-label {
        width: 100%;
        color: $text;
        margin-bottom: 1;
    }
    
    .filepicker-input {
        width: 100%;
        margin-bottom: 1;
    }
    
    .filepicker-tree-container {
        width: 100%;
        height: 20;
        border: solid $primary;
        margin-bottom: 1;
    }
    
    .filepicker-tree {
        width: 100%;
        height: 100%;
    }
    
    .filepicker-buttons {
        width: 100%;
        height: auto;
        align: center middle;
        padding: 1 2 2 2;
        background: $surface;
    }
    
    .filepicker-buttons Button {
        margin: 0 1;
        min-width: 15;
    }
    """
    
    def __init__(
        self,
        mode: str = "open",
        title: str = None,
        default_name: str = "",
        default_path: str = "./",
        filters: list = None
    ):
        super().__init__()
        self.mode = mode  # "open" o "save"
        self.default_name = default_name
        self.default_path = default_path
        self.filters = filters or []
        
        # Títulos por defecto según modo
        if title is None:
            self.title = "📁 Abrir Archivo" if mode == "open" else "💾 Guardar Archivo"
        else:
            self.title = title
        
        self.selected_file = None
    
    def compose(self) -> ComposeResult:
        with Container():
            yield Label(self.title, classes="filepicker-title")
            
            with VerticalScroll(classes="filepicker-content"):
                # Label descriptivo
                if self.mode == "open":
                    yield Label("Selecciona un archivo para abrir:", classes="filepicker-label")
                else:
                    yield Label("Escribe el nombre del archivo:", classes="filepicker-label")
                
                # Input para ruta/nombre
                yield Input(
                    value=self.default_name,
                    placeholder="Ruta del archivo o nombre",
                    id="file-path-input",
                    classes="filepicker-input"
                )
                
                # DirectoryTree compacto
                with Container(classes="filepicker-tree-container"):
                    yield DirectoryTree(self.default_path, id="directory-tree", classes="filepicker-tree")
            
            # Botones
            with Horizontal(classes="filepicker-buttons"):
                yield Button("✗ Cancelar", id="btn-cancel", classes="btn-secondary")
                
                # Texto del botón según modo
                confirm_text = "✓ Abrir" if self.mode == "open" else "✓ Guardar"
                yield Button(confirm_text, id="btn-confirm", variant="primary")
    
    def on_mount(self):
        """Enfocar el input al montar"""
        self.query_one("#file-path-input", Input).focus()
    
    def on_directory_tree_file_selected(self, event: DirectoryTree.FileSelected):
        """Cuando se selecciona un archivo en el árbol"""
        file_path = str(event.path)
        
        # Filtrar por extensiones si están definidas
        if self.filters:
            if not any(file_path.endswith(ext) for ext in self.filters):
                return
        
        # En modo "open", poner ruta completa
        # En modo "save", poner solo el nombre
        if self.mode == "open":
            self.query_one("#file-path-input", Input).value = file_path
        else:
            self.query_one("#file-path-input", Input).value = event.path.name
        
        self.selected_file = file_path
    
    def on_directory_tree_directory_selected(self, event: DirectoryTree.DirectorySelected):
        """Cuando se selecciona un directorio"""
        # En modo save, solo actualizar el contexto
        if self.mode == "save":
            current_name = self.query_one("#file-path-input", Input).value
            if current_name and not "/" in current_name and not "\\" in current_name:
                # Si solo es un nombre, mantenerlo
                pass
    
    def on_input_submitted(self, event: Input.Submitted):
        """Enter en el input confirma la acción"""
        if event.input.id == "file-path-input":
            self.confirm_action()
    
    def on_button_pressed(self, event: Button.Pressed):
        """Manejo de botones"""
        if event.button.id == "btn-cancel":
            self.dismiss(None)
        elif event.button.id == "btn-confirm":
            self.confirm_action()
    
    def confirm_action(self):
        """Confirmar la acción (abrir o guardar)"""
        file_path_str = self.query_one("#file-path-input", Input).value.strip()
        
        if not file_path_str:
            self.app.notify("⚠ Debes especificar un archivo", severity="warning")
            return
        
        file_path = Path(file_path_str)
        
        if self.mode == "open":
            # Modo ABRIR: verificar que el archivo existe
            if not file_path.exists():
                # Intentar buscar archivo común
                possible_paths = [
                    file_path,
                    Path("Dockerfile"),
                    Path("./Dockerfile"),
                    Path(file_path_str) / "Dockerfile" if Path(file_path_str).is_dir() else None
                ]
                
                found = False
                for p in possible_paths:
                    if p and p.exists() and p.is_file():
                        file_path = p
                        found = True
                        break
                
                if not found:
                    self.app.notify(f"✗ Archivo no encontrado: {file_path_str}", severity="error")
                    return
            
            if not file_path.is_file():
                self.app.notify(f"✗ No es un archivo válido: {file_path_str}", severity="error")
                return
            
            # Filtrar por extensiones
            if self.filters and not any(str(file_path).endswith(ext) for ext in self.filters):
                extensions = ", ".join(self.filters)
                self.app.notify(f"⚠ Solo se permiten: {extensions}", severity="warning")
                return
            
            # Leer archivo
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Devolver resultado
                self.dismiss({
                    "action": "open",
                    "path": str(file_path),
                    "content": content
                })
                
            except Exception as e:
                self.app.notify(f"✗ Error leyendo archivo: {str(e)}", severity="error")
                return
        
        else:
            # Modo GUARDAR: preparar ruta de destino
            
            # Si es solo nombre, usar directorio seleccionado en tree
            if not "/" in file_path_str and not "\\" in file_path_str:
                try:
                    tree_path = self.query_one("#directory-tree", DirectoryTree).path
                    file_path = Path(tree_path) / file_path_str
                except:
                    file_path = Path(file_path_str)
            
            # Verificar si ya existe (advertir)
            if file_path.exists():
                # En una implementación más completa, aquí se podría pedir confirmación
                pass
            
            # Crear directorio si no existe
            try:
                if not file_path.parent.exists():
                    file_path.parent.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                self.app.notify(f"✗ Error creando directorio: {str(e)}", severity="error")
                return
            
            # Devolver ruta para guardar
            self.dismiss({
                "action": "save",
                "path": str(file_path)
            })
    
    def on_key(self, event):
        """Capturar Escape para cerrar"""
        if event.key == "escape":
            self.dismiss(None)
            event.prevent_default()
