"""
Docker Stack Manager - Versión Completa
Estilos centralizados en stacks.tcss
Carga automática de stacks desde carpeta /stacks
"""

from textual.app import ComposeResult
from textual.screen import Screen, ModalScreen
from textual.containers import Container, Horizontal, Grid, VerticalScroll, Center
from textual.widgets import Static, Button, DataTable, Label, TextArea, Footer
from textual.binding import Binding
import subprocess
import json
import asyncio
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import re


class LogsModal(ModalScreen):
    """Modal para mostrar logs de un stack"""
    
    CSS_PATH = "../styles/stacks.tcss"
    
    def __init__(self, stack_name: str, compose_file: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)
        self.stack_name = stack_name
        self.compose_file = compose_file
        self.logs_file = None
    
    def compose(self) -> ComposeResult:
        with Container(id="logs-modal-container"):
            yield Label(f"\U0001F4C4 Logs de {self.stack_name}", id="logs-modal-title")
            with VerticalScroll(id="logs-scroll"):
                yield TextArea(id="logs-content", language="txt", read_only=True)
            with Horizontal(id="logs-modal-buttons"):
                yield Button("\u2715 Cerrar", id="close-logs", variant="error")
                yield Button("\U0001F504 Actualizar", id="refresh-logs", variant="primary")
    
    async def on_mount(self) -> None:
        await self.load_logs()
    
    async def load_logs(self) -> None:
        logs_widget = self.query_one("#logs-content", TextArea)
        logs_widget.load_text("\U0001F504 Cargando logs...\n")
        
        try:
            cmd = ["docker", "compose"]
            cmd.extend(["-f", str(self.compose_file)] if self.compose_file else ["-p", self.stack_name])
            cmd.extend(["logs", "--tail=100"])
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if stdout:
                log_content = stdout.decode('utf-8', errors='replace')
            elif stderr:
                log_content = f"Error:\n{stderr.decode('utf-8', errors='replace')}"
            else:
                log_content = "No hay logs disponibles"
            
            logs_widget.load_text(log_content)
            await self._save_logs(log_content)
                
        except Exception as e:
            logs_widget.load_text(f"\u274C Error al cargar logs:\n{str(e)}")
    
    async def _save_logs(self, content: str) -> None:
        """Guarda los logs en un archivo"""
        try:
            logs_dir = Path("logs")
            logs_dir.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.logs_file = logs_dir / f"{self.stack_name}_{timestamp}.txt"
            
            with open(self.logs_file, 'w', encoding='utf-8') as f:
                f.write(f"=== LOGS DE {self.stack_name} ===\n")
                f.write(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("=" * 50 + "\n\n")
                f.write(content)
        except Exception as e:
            self.app.log(f"\u274C Error al guardar logs: {str(e)}")
    
    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "close-logs":
            if self.logs_file and self.logs_file.exists():
                self.app.notify(f"\U0001F4BE Logs guardados: {self.logs_file.name}", severity="success")
            self.dismiss()
        elif event.button.id == "refresh-logs":
            await self.load_logs()


class JsonEditorModal(ModalScreen):
    """Modal para editar JSON de un stack"""
    
    CSS_PATH = "../styles/stacks.tcss"
    
    def __init__(self, stack_key: str, stack_info: dict, **kwargs):
        super().__init__(**kwargs)
        self.stack_key = stack_key
        self.stack_info = stack_info
    
    def compose(self) -> ComposeResult:
        with Container(id="json-editor-container"):
            yield Label(f"\U0001F4DD Editar Stack: {self.stack_info.get('name', self.stack_key)}", id="json-editor-title")
            yield TextArea(id="json-editor-textarea", language="json")
            with Horizontal(id="json-editor-buttons"):
                yield Button("\u2715 Cancelar", id="cancel-edit", variant="error")
                yield Button("\u2705 Guardar", id="save-edit", variant="success")
    
    async def on_mount(self) -> None:
        textarea = self.query_one("#json-editor-textarea", TextArea)
        textarea.load_text(json.dumps(self.stack_info, indent=2, ensure_ascii=False))
    
    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel-edit":
            self.dismiss(None)
        elif event.button.id == "save-edit":
            await self._save_json()
    
    async def _save_json(self) -> None:
        """Guarda el JSON editado"""
        try:
            textarea = self.query_one("#json-editor-textarea", TextArea)
            stack_data = json.loads(textarea.text)
            
            json_file = Path("stacks") / f"{self.stack_key.lower()}.json"
            json_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(stack_data, f, indent=2, ensure_ascii=False)
            
            self.app.notify(f"\u2705 JSON guardado: {json_file.name}", severity="success")
            self.dismiss(stack_data)
            
        except json.JSONDecodeError as e:
            self.app.notify(f"\u274C JSON inválido: {str(e)}", severity="error")
        except Exception as e:
            self.app.notify(f"\u274C Error al guardar: {str(e)}", severity="error")


class EditButton(Button):
    """Botón de editar que cambia el icono en hover"""
    
    def __init__(self, stack_key: str, **kwargs):
        super().__init__("\u270F", id=f"edit-{stack_key}", classes="stack-edit-button", **kwargs)
        self.stack_key = stack_key
    
    def on_mouse_enter(self, event) -> None:
        self.label = "\U0001F4DD"  # Bloc de notas
    
    def on_mouse_leave(self, event) -> None:
        self.label = "\u270F"  # Lápiz


class ClickableContent(Container):
    """Contenedor clickeable que emite evento de despliegue"""
    
    def __init__(self, stack_key: str, **kwargs):
        super().__init__(**kwargs)
        self.stack_key = stack_key
        self.can_focus = True
    
    def on_click(self, event) -> None:
        event.stop()
        self.post_message(Button.Pressed(Button(id=f"deploy-{self.stack_key}")))
    
    def key_enter(self) -> None:
        self.post_message(Button.Pressed(Button(id=f"deploy-{self.stack_key}")))


class StackCard(Container):
    """Tarjeta de stack con botón de editar"""
    
    def __init__(self, stack_key: str, stack_info: dict, **kwargs):
        super().__init__(**kwargs)
        self.stack_key = stack_key
        self.stack_info = stack_info
    
    def compose(self) -> ComposeResult:
        with Horizontal(classes="stack-header"):
            yield EditButton(stack_key=self.stack_key)
        
        with ClickableContent(stack_key=self.stack_key, classes="stack-content-clickeable"):
            yield Static(self.stack_info.get('icon', '\U0001F4E6'), classes="stack-icon")
            yield Static(self.stack_info.get('name', 'Sin nombre'), classes="stack-name")
            yield Static(self.stack_info.get('description', ''), classes="stack-description")
            services = self.stack_info.get('services', [])
            yield Static(', '.join(services[:3]) if services else 'Sin servicios', classes="stack-services")


class StacksScreen(Screen):
    """Pantalla principal del gestor de stacks"""
    
    CSS_PATH = "../styles/stacks.tcss"
    
    BINDINGS = [
        Binding("r", "refresh_stacks", "Actualizar", show=True),
        Binding("i", "import_stack", "Importar", show=True),
        Binding("e", "export_stack", "Exportar", show=True),
        Binding("g", "generate_json", "Generar JSON", show=True),
        Binding("s", "start_stack", "Iniciar", show=True),
        Binding("t", "stop_stack", "Detener", show=True),
        Binding("d", "remove_stack", "Eliminar", show=True),
        Binding("l", "view_logs", "Logs", show=True),
        Binding("escape", "back_to_menu", "Volver", show=True),
    ]
    
    # Stacks predefinidos - puertos alternativos para evitar conflictos
    DEFAULT_STACKS = {
        "LAMP": {
            "name": "LAMP Stack",
            "description": "Apache + PHP 8.1 + MySQL 8.0 + phpMyAdmin (puertos 8080, 8081)",
            "services": ["Apache 2.4", "PHP 8.1", "MySQL 8.0", "phpMyAdmin"],
            "icon": "\U0001F525",
            "ports": ["8080:80", "3307:3306", "8081:80"],
            "service_ports": {
                "apache": ["8080:80"],
                "mysql": ["3307:3306"],
                "phpmyadmin": ["8081:80"]
            },
            "database": True
        },
        "LEMP": {
            "name": "LEMP Stack",
            "description": "Nginx + PHP-FPM + MySQL 8.0 + Redis (puertos 8082, 6380)",
            "services": ["Nginx 1.24", "PHP-FPM 8.1", "MySQL 8.0", "Redis 7"],
            "icon": "\u26A1",
            "ports": ["8082:80", "3308:3306", "6380:6379"],
            "service_ports": {
                "nginx": ["8082:80"],
                "mysql": ["3308:3306"],
                "redis": ["6380:6379"]
            },
            "database": True
        },
        "WORDPRESS": {
            "name": "WordPress",
            "description": "WordPress 6.0 + MySQL + phpMyAdmin (puertos 8083, 8084)",
            "services": ["WordPress 6.0", "MySQL 8.0", "phpMyAdmin"],
            "icon": "\U0001F4DD",
            "ports": ["8083:80", "3309:3306", "8084:80"],
            "service_ports": {
                "wordpress": ["8083:80"],
                "mysql": ["3309:3306"],
                "phpmyadmin": ["8084:80"]
            },
            "database": True,
            "wordpress": True
        },
        "NEXTCLOUD": {
            "name": "Nextcloud",
            "description": "Nextcloud 25 + PostgreSQL + Redis (puertos 8085, 5433)",
            "services": ["Nextcloud 25", "PostgreSQL 15", "Redis 7"],
            "icon": "\u2601",
            "ports": ["8085:80", "5433:5432", "6381:6379"],
            "service_ports": {
                "nextcloud": ["8085:80"],
                "postgres": ["5433:5432"],
                "redis": ["6381:6379"]
            },
            "database": True,
            "nextcloud": True
        }
    }
    
    # Mapeo de servicios a imágenes Docker
    IMAGE_MAP = {
        'apache': 'httpd:2.4',
        'nginx': 'nginx:latest',
        'mysql': 'mysql:8.0',
        'postgres': 'postgres:15',
        'redis': 'redis:7',
        'php': 'php:8.1-fpm',
        'wordpress': 'wordpress:latest',
        'nextcloud': 'nextcloud:latest',
        'mongo': 'mongo:7',
        'phpmyadmin': 'phpmyadmin:latest',
    }
    
    # Mapeo de servicios a rutas de volúmenes
    VOLUME_PATHS = {
        'mysql': '/var/lib/mysql',
        'postgres': '/var/lib/postgresql/data',
        'redis': '/data',
        'wordpress': '/var/www/html',
        'nextcloud': '/var/www/html',
    }
    
    def __init__(self):
        super().__init__()
        self.stacks = dict(self.DEFAULT_STACKS)
        self.load_custom_stacks()
    
    def load_custom_stacks(self) -> None:
        """Carga stacks desde archivos JSON en la carpeta stacks"""
        self.stacks = dict(self.DEFAULT_STACKS)
        stacks_dir = Path("stacks")
        
        try:
            stacks_dir.mkdir(parents=True, exist_ok=True)
            
            for json_file in stacks_dir.glob("*.json"):
                try:
                    with open(json_file, 'r', encoding='utf-8') as f:
                        stack_data = json.load(f)
                        
                    if self._validate_stack(stack_data):
                        self.stacks[json_file.stem.upper()] = stack_data
                        self.app.log(f"\u2705 Stack cargado: {stack_data['name']}")
                    else:
                        self.app.log(f"\u26A0 Estructura inválida en {json_file.name}")
                        
                except json.JSONDecodeError as e:
                    self.app.log(f"\u274C Error JSON en {json_file.name}: {e}")
                except Exception as e:
                    self.app.log(f"\u274C Error al cargar {json_file.name}: {e}")
                    
        except Exception as e:
            self.app.log(f"\u274C Error al buscar stacks: {e}")
    
    def _validate_stack(self, stack_data: dict) -> bool:
        """Valida estructura del stack"""
        return all(field in stack_data for field in ['name', 'description', 'services', 'icon', 'ports'])
    
    def compose(self) -> ComposeResult:
        yield Static("\U0001F680 Docker Stack Manager", classes="main-title")
        
        with VerticalScroll(classes="stacks-container"):
            with Grid(classes="stacks-grid", id="stacks-grid"):
                for stack_key, stack_info in self.stacks.items():
                    yield StackCard(
                        stack_key=stack_key,
                        stack_info=stack_info,
                        id=f"stack-{stack_key.lower()}",
                        classes="stack-card-button"
                    )
        
        with Container(classes="control-panel"):
            yield Static("Control de Stacks Desplegados", classes="control-title")
            with Horizontal(classes="button-row"):
                yield Button("\U0001F4E5 Importar", id="import-stack", variant="primary")
                yield Button("\U0001F4E4 Exportar", id="export-stack", variant="primary")
                yield Button("\u2699  Generar JSON", id="generate-json", variant="default")
                yield Button("\u21BB Actualizar", id="refresh-stacks", variant="default")
            with Horizontal(classes="button-row"):
                yield Button("\u25B6 Iniciar", variant="success", id="start-stack")
                yield Button("\u23F9  Detener", variant="warning", id="stop-stack")
                yield Button("\u2715 Eliminar", variant="error", id="remove-stack")
                yield Button("\U0001F4C4 Logs", variant="default", id="logs-stack")
        
        with Container(classes="deployed-section"):
            yield Static("Stacks Desplegados", classes="control-title")
            yield DataTable(id="stacks-table")
        
        with Center():
            yield Button("\u2190 Volver al Menú", id="btn-back", classes="btn-back")
            
        yield Footer()
    
    def on_mount(self) -> None:
        table = self.query_one("#stacks-table", DataTable)
        table.cursor_type = "row"
        table.zebra_stripes = True
        table.add_columns("Stack", "Estado", "Servicios", "Puertos", "Creado")
        self.refresh_stacks_table()
    
    def refresh_stacks_table(self) -> None:
        """Actualiza la tabla con los stacks desplegados"""
        table = self.query_one("#stacks-table", DataTable)
        table.clear()
        
        deployed_stacks = self._get_deployed_stacks()
        
        if not deployed_stacks:
            table.add_row("\u2014", "No hay stacks desplegados", "\u2014", "\u2014", "\u2014")
            return
        
        for stack in deployed_stacks:
            status_icon = "\u2705" if stack['status'] == 'running' else "\U0001F534"
            table.add_row(
                stack['name'],
                f"{status_icon} {stack['status']}",
                str(stack['services']),
                stack['ports'],
                stack['created']
            )
    
    def _get_deployed_stacks(self) -> List[Dict]:
        """Obtiene la lista de stacks desplegados"""
        try:
            result = subprocess.run(
                ["docker", "compose", "ls", "--format", "json", "--all"],
                capture_output=True, text=True, timeout=10,
                encoding='utf-8', errors='ignore'
            )
            
            if result.returncode != 0 or not result.stdout.strip():
                return []
            
            # Parsear salida JSON
            try:
                projects = json.loads(result.stdout.strip())
            except json.JSONDecodeError:
                projects = []
                for line in result.stdout.strip().split('\n'):
                    if line.strip():
                        try:
                            projects.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
            
            return [self._build_stack_info(p) for p in projects]
            
        except (subprocess.TimeoutExpired, Exception) as e:
            self.app.log(f"\u274C Error al obtener stacks: {e}")
            return []
    
    def _build_stack_info(self, project: Dict) -> Dict:
        """Construye información de un stack"""
        name = project.get('Name', 'N/A')
        status = project.get('Status', 'unknown')
        config_files = project.get('ConfigFiles', '')
        
        is_running = 'running' in status.lower()
        ports = "N/A"
        created = "N/A"
        
        if config_files:
            compose_file = Path(config_files.split(',')[0].strip())
            if compose_file.exists():
                ports = self._extract_ports(compose_file)
                try:
                    created = datetime.fromtimestamp(
                        compose_file.stat().st_mtime
                    ).strftime("%Y-%m-%d %H:%M")
                except OSError:
                    pass
        
        return {
            'name': name,
            'status': 'running' if is_running else 'stopped',
            'services': self._count_services(name),
            'ports': ports,
            'created': created,
            'config': config_files
        }
    
    def _count_services(self, project_name: str) -> int:
        """Cuenta servicios de un proyecto"""
        try:
            result = subprocess.run(
                ["docker", "ps", "-a", "--filter", f"label=com.docker.compose.project={project_name}", "--format", "{{.ID}}"],
                capture_output=True, text=True, timeout=5, encoding='utf-8', errors='ignore'
            )
            if result.returncode == 0 and result.stdout.strip():
                return len([c for c in result.stdout.strip().split('\n') if c.strip()])
            return 0
        except Exception:
            return 0
    
    def _extract_ports(self, compose_file: Path) -> str:
        """Extrae puertos del docker-compose.yml"""
        try:
            with open(compose_file, 'r', encoding='utf-8') as f:
                ports = re.findall(r'["\']?(\d+:\d+)["\']?', f.read())
                return ", ".join(ports[:3]) if ports else "N/A"
        except Exception:
            return "N/A"
    
    # ==================== HANDLERS DE BOTONES ====================
    
    async def on_button_pressed(self, event: Button.Pressed) -> None:
        """Maneja eventos de botones"""
        button_id = event.button.id
        if not button_id:
            return
        
        # Deploy de stacks
        if button_id.startswith("deploy-"):
            await self.deploy_stack(button_id.replace("deploy-", "").upper())
            return
        
        # Editar JSON
        if button_id.startswith("edit-"):
            self._edit_stack_json(button_id.replace("edit-", "").upper())
            return
        
        # Mapeo de acciones
        actions = {
            "import-stack": self.import_stack,
            "export-stack": self.export_stack,
            "refresh-stacks": self._refresh_all,
            "remove-stack": self.remove_stack,
            "start-stack": self.start_stack,
            "stop-stack": self.stop_stack,
            "logs-stack": self.view_logs,
            "generate-json": lambda: self.generate_missing_json(),
            "btn-back": lambda: self.app.action_show_menu(),
        }
        
        if button_id in actions:
            result = actions[button_id]()
            if asyncio.iscoroutine(result):
                await result
    
    # ==================== ACTIONS PARA BINDINGS ====================
    
    async def action_refresh_stacks(self) -> None:
        await self._refresh_all()
    
    async def action_import_stack(self) -> None:
        await self.import_stack()
    
    async def action_export_stack(self) -> None:
        await self.export_stack()
    
    def action_generate_json(self) -> None:
        self.generate_missing_json()
    
    async def action_start_stack(self) -> None:
        await self.start_stack()
    
    async def action_stop_stack(self) -> None:
        await self.stop_stack()
    
    async def action_remove_stack(self) -> None:
        await self.remove_stack()
    
    async def action_view_logs(self) -> None:
        await self.view_logs()
    
    def action_back_to_menu(self) -> None:
        self.app.action_show_menu()
    
    # ==================== OPERACIONES DE STACK ====================
    
    async def _refresh_all(self) -> None:
        """Refresca stacks y UI"""
        self.load_custom_stacks()
        await self._refresh_ui()
        self.refresh_stacks_table()
        self.notify("\u2713 Lista actualizada")
    
    async def _refresh_ui(self) -> None:
        """Recarga la UI con los stacks actualizados"""
        try:
            container = self.query_one(".stacks-container", VerticalScroll)
            old_grid = self.query_one("#stacks-grid", Grid)
            await old_grid.remove()
            
            new_grid = Grid(classes="stacks-grid", id="stacks-grid")
            await container.mount(new_grid)
            
            for stack_key, stack_info in self.stacks.items():
                await new_grid.mount(StackCard(
                    stack_key=stack_key,
                    stack_info=stack_info,
                    id=f"stack-{stack_key.lower()}",
                    classes="stack-card-button"
                ))
        except Exception as e:
            self.app.log(f"Error al refrescar UI: {e}")
    
    def _edit_stack_json(self, stack_key: str) -> None:
        """Abre el editor JSON del stack"""
        if stack_key not in self.stacks:
            self.notify(f"\u274C Stack {stack_key} no encontrado", severity="error")
            return
        
        def on_result(result):
            if result:
                self.load_custom_stacks()
                asyncio.create_task(self._refresh_ui())
        
        self.app.push_screen(
            JsonEditorModal(stack_key=stack_key, stack_info=self.stacks[stack_key]),
            on_result
        )
    
    def _get_selected_stack(self) -> Tuple[Optional[str], Optional[Path]]:
        """Obtiene el stack seleccionado en la tabla"""
        table = self.query_one("#stacks-table", DataTable)
        
        if table.cursor_row < 0:
            return None, None
        
        stack_name = str(table.get_row_at(table.cursor_row)[0])
        
        if stack_name == "\u2014":
            return None, None
        
        # Buscar archivo docker-compose.yml
        compose_file = Path("deployed_stacks") / stack_name / "docker-compose.yml"
        if compose_file.exists():
            return stack_name, compose_file
        
        # Buscar en info de Docker
        for stack in self._get_deployed_stacks():
            if stack['name'] == stack_name and stack['config']:
                config_path = Path(stack['config'].split(',')[0].strip())
                if config_path.exists():
                    return stack_name, config_path
        
        return stack_name, None
    
    async def _run_compose_cmd(self, command: str, stack_name: str, compose_file: Optional[Path]) -> bool:
        """Ejecuta comando docker compose"""
        try:
            cmd = ["docker", "compose"]
            cmd.extend(["-f", str(compose_file)] if compose_file and compose_file.exists() else ["-p", stack_name])
            cmd.append(command)
            
            if command == "down":
                cmd.append("-v")
            
            result = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            await result.communicate()
            return result.returncode == 0
        except Exception:
            return False
    
    async def deploy_stack(self, stack_key: str) -> None:
        """Despliega un stack"""
        if stack_key not in self.stacks:
            self.notify(f"\u274C Stack {stack_key} no encontrado", severity="error")
            return
        
        stack_info = self.stacks[stack_key]
        self.notify(f"\U0001F680 Desplegando {stack_info['name']}...")
        
        try:
            stack_dir = Path("deployed_stacks") / stack_key.lower()
            stack_dir.mkdir(parents=True, exist_ok=True)
            
            compose_file = stack_dir / "docker-compose.yml"
            with open(compose_file, 'w', encoding='utf-8') as f:
                f.write(self._generate_compose(stack_info))
            
            result = await asyncio.create_subprocess_exec(
                "docker", "compose", "-f", str(compose_file), "up", "-d",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await result.communicate()
            
            if result.returncode == 0:
                self.notify(f"\u2705 {stack_info['name']} desplegado correctamente", severity="success")
                await asyncio.sleep(1)
                self.refresh_stacks_table()
            else:
                self.notify("\u274C Error al desplegar", severity="error")
                self.app.log(f"\u274C Error: {stderr.decode('utf-8', errors='ignore')}")
        
        except Exception as e:
            self.notify(f"\u274C Error: {str(e)}", severity="error")
    
    async def remove_stack(self) -> None:
        """Elimina un stack"""
        stack_name, compose_file = self._get_selected_stack()
        
        if not stack_name:
            self.notify("\u26A0 Selecciona un stack primero", severity="warning")
            return
        
        self.notify(f"\U0001F5D1 Eliminando stack: {stack_name}")
        
        if await self._run_compose_cmd("down", stack_name, compose_file):
            if compose_file:
                shutil.rmtree(compose_file.parent, ignore_errors=True)
            self.notify(f"\u2705 Stack {stack_name} eliminado", severity="success")
            await asyncio.sleep(1)
            self.refresh_stacks_table()
        else:
            self.notify("\u26A0 Error al eliminar stack", severity="warning")
    
    async def start_stack(self) -> None:
        """Inicia un stack"""
        stack_name, compose_file = self._get_selected_stack()
        
        if not stack_name:
            self.notify("\u26A0 Selecciona un stack primero", severity="warning")
            return
        
        self.notify(f"\u25B6 Iniciando stack: {stack_name}")
        
        if await self._run_compose_cmd("start", stack_name, compose_file):
            self.notify(f"\u2705 Stack {stack_name} iniciado", severity="success")
            await asyncio.sleep(1)
            self.refresh_stacks_table()
        else:
            self.notify("\u26A0 Error al iniciar stack", severity="warning")
    
    async def stop_stack(self) -> None:
        """Detiene un stack"""
        stack_name, compose_file = self._get_selected_stack()
        
        if not stack_name:
            self.notify("\u26A0 Selecciona un stack primero", severity="warning")
            return
        
        self.notify(f"\u23F9 Deteniendo stack: {stack_name}")
        
        if await self._run_compose_cmd("stop", stack_name, compose_file):
            self.notify(f"\u2705 Stack {stack_name} detenido", severity="success")
            await asyncio.sleep(1)
            self.refresh_stacks_table()
        else:
            self.notify("\u26A0 Error al detener stack", severity="warning")
    
    async def view_logs(self) -> None:
        """Muestra logs del stack"""
        stack_name, compose_file = self._get_selected_stack()
        
        if not stack_name:
            self.notify("\u26A0 Selecciona un stack primero", severity="warning")
            return
        
        await self.app.push_screen(LogsModal(
            stack_name=stack_name,
            compose_file=str(compose_file) if compose_file and compose_file.exists() else None
        ))
    
    # ==================== IMPORT/EXPORT ====================
    
    async def import_stack(self) -> None:
        """Importa un stack desde archivo JSON"""
        try:
            from file_picker import FilePicker
            
            result = await self.app.push_screen_wait(
                FilePicker(title="Seleccionar archivo JSON del stack", file_types=[".json"])
            )
            
            if not result:
                return
            
            source_file = Path(result)
            if not source_file.exists():
                self.notify("\u274C Archivo no encontrado", severity="error")
                return
            
            dest_file = Path("stacks") / source_file.name
            shutil.copy2(source_file, dest_file)
            
            self.notify(f"\u2705 Stack importado: {source_file.stem}", severity="success")
            self.load_custom_stacks()
            await self._refresh_ui()
        
        except ImportError:
            self.notify("\u274C FilePicker no disponible", severity="error")
        except Exception as e:
            self.notify(f"\u274C Error al importar: {str(e)}", severity="error")
    
    async def export_stack(self) -> None:
        """Exporta un stack seleccionado"""
        table = self.query_one("#stacks-table", DataTable)
        
        if table.cursor_row < 0:
            self.notify("\u26A0 Selecciona un stack de la tabla", severity="warning")
            return
        
        stack_name = str(table.get_row_at(table.cursor_row)[0])
        if stack_name == "\u2014":
            self.notify("\u26A0 No hay stacks para exportar", severity="warning")
            return
        
        stack_key = next((k for k in self.stacks if k.lower() == stack_name.lower()), None)
        if not stack_key:
            self.notify("\u274C Stack no encontrado", severity="error")
            return
        
        try:
            from file_picker import FilePicker
            
            result = await self.app.push_screen_wait(
                FilePicker(title="Seleccionar carpeta destino", directory_only=True)
            )
            
            if not result:
                return
            
            source_file = Path("stacks") / f"{stack_key.lower()}.json"
            if not source_file.exists():
                self.notify("\u274C Archivo JSON no encontrado", severity="error")
                return
            
            dest_file = Path(result) / f"{stack_key.lower()}.json"
            shutil.copy2(source_file, dest_file)
            self.notify(f"\u2705 Stack exportado a {dest_file}", severity="success")
        
        except ImportError:
            self.notify("\u274C FilePicker no disponible", severity="error")
        except Exception as e:
            self.notify(f"\u274C Error al exportar: {str(e)}", severity="error")
    
    def generate_missing_json(self) -> None:
        """Genera JSON para archivos YML sin JSON correspondiente"""
        generated_count = 0
        stacks_dir = Path("stacks")
        stacks_dir.mkdir(parents=True, exist_ok=True)
        deployed_dir = Path("deployed_stacks")
        
        predefined_names = {k.lower() for k in self.DEFAULT_STACKS}
        
        # Buscar en stacks/
        for yml_file in list(stacks_dir.glob("*.yml")) + list(stacks_dir.glob("*.yaml")):
            if yml_file.stem.lower() in predefined_names:
                continue
            
            json_file = yml_file.with_suffix('.json')
            if not json_file.exists():
                if stack_info := self._parse_yml(yml_file):
                    try:
                        with open(json_file, 'w', encoding='utf-8') as f:
                            json.dump(stack_info, f, indent=4, ensure_ascii=False)
                        generated_count += 1
                    except Exception as e:
                        self.app.log(f"\u274C Error: {e}")
        
        # Buscar en deployed_stacks/
        if deployed_dir.exists():
            for stack_folder in deployed_dir.iterdir():
                if stack_folder.is_dir() and stack_folder.name.lower() not in predefined_names:
                    for yml_file in stack_folder.glob("docker-compose*.yml"):
                        json_file = stacks_dir / f"{stack_folder.name}.json"
                        if not json_file.exists():
                            if stack_info := self._parse_yml(yml_file):
                                try:
                                    with open(json_file, 'w', encoding='utf-8') as f:
                                        json.dump(stack_info, f, indent=4, ensure_ascii=False)
                                    generated_count += 1
                                except Exception as e:
                                    self.app.log(f"\u274C Error: {e}")
        
        if generated_count > 0:
            self.notify(f"\u2705 {generated_count} JSON(s) generado(s)", severity="success")
            self.load_custom_stacks()
        else:
            self.notify("\u2139 No hay archivos YML sin JSON", severity="information")
    
    def _parse_yml(self, yml_file: Path) -> Optional[dict]:
        """Parsea un archivo YML y extrae información"""
        try:
            with open(yml_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            services = [s for s in re.findall(r'^  ([a-zA-Z0-9_-]+):\s*$', content, re.MULTILINE)
                       if s not in ['version', 'services', 'volumes', 'networks']]
            ports = re.findall(r'["\']?(\d+:\d+)["\']?', content)
            
            stack_name = yml_file.stem.replace('docker-compose', '').replace('-', ' ').replace('_', ' ').strip()
            if not stack_name:
                stack_name = yml_file.parent.name if yml_file.parent.name != 'stacks' else yml_file.stem
            
            return {
                "name": stack_name.title() or "Custom Stack",
                "description": f"Stack importado desde {yml_file.name}",
                "services": services[:4] if services else ["custom"],
                "icon": "\U0001F4E6",
                "ports": ports[:4] if ports else ["80:80"],
                "database": any(db in s.lower() for s in services for db in ['mysql', 'postgres', 'mongo'])
            }
        except Exception as e:
            self.app.log(f"\u274C Error al parsear {yml_file.name}: {e}")
            return None
    
    # ==================== GENERACIÓN DE DOCKER-COMPOSE ====================
    
    def _generate_compose(self, stack_info: dict) -> str:
        """Genera docker-compose.yml para el stack"""
        services = stack_info.get('services', [])
        service_ports = stack_info.get('service_ports', {})
        is_wordpress = stack_info.get('wordpress', False)
        is_nextcloud = stack_info.get('nextcloud', False)
        
        # Encontrar servicio de base de datos
        db_service = None
        for svc in services[:4]:
            svc_name = self._sanitize_name(svc)
            if 'mysql' in svc_name or 'postgres' in svc_name:
                db_service = svc_name
                break
        
        compose = "version: '3.8'\n\nservices:\n"
        
        for service in services[:4]:
            service_name = self._sanitize_name(service)
            service_lower = service.lower()
            
            compose += f"\n  {service_name}:\n"
            compose += f"    image: {self._get_image(service_lower)}\n"
            compose += f"    container_name: {service_name}\n"
            compose += "    restart: unless-stopped\n"
            
            # Puertos
            if ports := self._get_service_ports(service_lower, service_ports):
                compose += "    ports:\n"
                for port in ports:
                    compose += f'      - "{port}"\n'
            
            # Dependencias
            if db_service and service_name != db_service:
                if any(x in service_lower for x in ['wordpress', 'nextcloud', 'phpmyadmin']):
                    compose += f"    depends_on:\n      - {db_service}\n"
            
            # Variables de entorno
            if env_vars := self._get_env_vars(service_lower, db_service, is_wordpress, is_nextcloud):
                compose += "    environment:\n"
                for key, value in env_vars.items():
                    compose += f"      {key}: {value}\n"
            
            # Volúmenes
            if volume_path := self._get_volume_path(service_lower):
                compose += f"    volumes:\n      - {service_name}_data:{volume_path}\n"
            
            compose += "    networks:\n      - stack_network\n"
        
        # Sección volumes
        compose += "\nvolumes:\n"
        for service in services[:4]:
            service_lower = service.lower()
            if any(x in service_lower for x in ['mysql', 'postgres', 'redis', 'wordpress', 'nextcloud']):
                compose += f"  {self._sanitize_name(service)}_data:\n"
        
        # Sección networks
        compose += "\nnetworks:\n  stack_network:\n    driver: bridge\n"
        
        return compose
    
    def _sanitize_name(self, service: str) -> str:
        """Sanitiza nombre de servicio"""
        return service.lower().replace(" ", "_").replace(".", "_").replace("-", "_")
    
    def _get_image(self, service_lower: str) -> str:
        """Obtiene imagen Docker"""
        for key, image in self.IMAGE_MAP.items():
            if key in service_lower:
                return image
        return 'alpine:latest'
    
    def _get_service_ports(self, service_lower: str, service_ports: dict) -> List[str]:
        """Obtiene puertos del servicio"""
        for key, ports in service_ports.items():
            if key in service_lower:
                return ports
        return []
    
    def _get_volume_path(self, service_lower: str) -> Optional[str]:
        """Obtiene ruta de volumen"""
        for key, path in self.VOLUME_PATHS.items():
            if key in service_lower:
                return path
        return None
    
    def _get_env_vars(self, service_lower: str, db_service: Optional[str], 
                      is_wordpress: bool, is_nextcloud: bool) -> Dict[str, str]:
        """Obtiene variables de entorno"""
        if 'mysql' in service_lower:
            return {
                'MYSQL_ROOT_PASSWORD': 'rootpassword',
                'MYSQL_DATABASE': 'app_db',
                'MYSQL_USER': 'app_user',
                'MYSQL_PASSWORD': 'app_password'
            }
        elif 'postgres' in service_lower:
            return {
                'POSTGRES_PASSWORD': 'postgres_password',
                'POSTGRES_DB': 'nextcloud' if is_nextcloud else 'app_db',
                'POSTGRES_USER': 'app_user'
            }
        elif 'wordpress' in service_lower and db_service:
            return {
                'WORDPRESS_DB_HOST': f'{db_service}:3306',
                'WORDPRESS_DB_USER': 'app_user',
                'WORDPRESS_DB_PASSWORD': 'app_password',
                'WORDPRESS_DB_NAME': 'app_db'
            }
        elif 'nextcloud' in service_lower and db_service:
            return {
                'POSTGRES_HOST': db_service,
                'POSTGRES_DB': 'nextcloud',
                'POSTGRES_USER': 'app_user',
                'POSTGRES_PASSWORD': 'postgres_password',
                'NEXTCLOUD_ADMIN_USER': 'admin',
                'NEXTCLOUD_ADMIN_PASSWORD': 'admin_password'
            }
        elif 'phpmyadmin' in service_lower and db_service:
            return {
                'PMA_HOST': db_service,
                'PMA_USER': 'root',
                'PMA_PASSWORD': 'rootpassword'
            }
        return {}