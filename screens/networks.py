# -*- coding: utf-8 -*-
"""
networks.py - Gestión avanzada de redes Docker
Versión optimizada con CSS compartido en modals.tcss
"""
from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer, Grid
from textual.widgets import Button, Label, Input, Select, Static, TextArea, MarkdownViewer, Footer
from textual.screen import Screen, ModalScreen
from textual.reactive import reactive
from textual.binding import Binding
from textual import on
import subprocess
import json
import os
import textwrap
from typing import List, Dict, Optional
from datetime import datetime
from pathlib import Path

from utils import FilePickerModal


class NetworkCard(Static):
    """Widget personalizado para mostrar una red como card"""
    
    def __init__(self, network_data: Dict, **kwargs):
        super().__init__(**kwargs)
        self.network_data = network_data
        self.update_content()
    
    def update_content(self):
        """Actualizar contenido de la card"""
        name = self.network_data.get("Name", "N/A")
        driver = self.network_data.get("Driver", "N/A")
        scope = self.network_data.get("Scope", "local")
        
        # Iconos según driver
        driver_icons = {
            "bridge": "\U0001F6A7",
            "host": "\U0001F3E0",
            "overlay": "\U0001F5FA",
            "macvlan": "\U0001F4BB",
            "null": "\U000026AA"
        }
        icon = driver_icons.get(driver, "\U0001F6E0")
        
        # Estado según nombre
        if name in ["bridge", "host", "none"]:
            status = "\U000026AB"  # Sistema
        else:
            status = "\U0001F7E2"  # Activa
        
        self.update(f"{status} {icon} {name}\n{driver} | {scope}")


# ==================== MODALES OPTIMIZADOS ====================

class IPAMConfigModal(ModalScreen):
    """Modal para configuración avanzada de IPAM"""
    
    CSS = """
    IPAMConfigModal {
        align: center middle;
    }
    """
    
    BINDINGS = [
        Binding("escape", "cancel", "Cancelar"),
        Binding("enter", "create", "Crear"),
    ]
    
    def __init__(self, network_name: str = ""):
        super().__init__()
        self.network_name = network_name
    
    def compose(self) -> ComposeResult:
        with Grid(classes="modal-container"):
            yield Label(f"\U0001F527 Configuración IPAM - {self.network_name or 'Nueva Red'}", classes="modal-title")
            
            with ScrollableContainer(classes="modal-content"):
                with Container(classes="modal-field"):
                    yield Label("Nombre de la red:", classes="modal-label")
                    yield Input(
                        placeholder="mi-red-ipam",
                        value=self.network_name,
                        id="ipam-network-name"
                    )
                
                with Container(classes="modal-field"):
                    yield Label("Driver:", classes="modal-label")
                    yield Select(
                        [
                            ("bridge", "bridge"),
                            ("overlay", "overlay"),
                            ("macvlan", "macvlan")
                        ],
                        prompt="Seleccionar driver...",
                        id="ipam-driver"
                    )
                
                with Container(classes="modal-field"):
                    yield Label("Subred (CIDR):", classes="modal-label")
                    yield Input(
                        placeholder="172.20.0.0/16",
                        id="ipam-subnet"
                    )
                
                with Container(classes="modal-field"):
                    yield Label("Gateway:", classes="modal-label")
                    yield Input(
                        placeholder="172.20.0.1",
                        id="ipam-gateway"
                    )
                
                with Container(classes="modal-field"):
                    yield Label("Rango IP (opcional):", classes="modal-label")
                    yield Input(
                        placeholder="172.20.10.0/24",
                        id="ipam-ip-range"
                    )
                
                with Container(classes="modal-field"):
                    yield Label("Driver IPAM:", classes="modal-label")
                    yield Select(
                        [
                            ("default", "default"),
                            ("null", "null")
                        ],
                        prompt="Seleccionar...",
                        id="ipam-driver-type"
                    )
            
            with Horizontal(classes="modal-buttons"):
                yield Button("\U0000274C Cancelar", id="btn-ipam-cancel", classes="btn-danger")
                yield Button("\U00002705 Crear Red", id="btn-ipam-create", classes="btn-success")
                
        yield Footer()
    
    def action_cancel(self):
        """Acción: Cancelar"""
        self.dismiss(None)
    
    def action_create(self):
        """Acción: Crear red"""
        self.create_ipam_network()
    
    @on(Button.Pressed, "#btn-ipam-cancel")
    def cancel_ipam(self):
        self.dismiss(None)
    
    @on(Button.Pressed, "#btn-ipam-create")
    def create_ipam_network(self):
        """Crear red con configuración IPAM personalizada"""
        name = self.query_one("#ipam-network-name", Input).value.strip()
        driver = self.query_one("#ipam-driver", Select).value or "bridge"
        subnet = self.query_one("#ipam-subnet", Input).value.strip()
        gateway = self.query_one("#ipam-gateway", Input).value.strip()
        ip_range = self.query_one("#ipam-ip-range", Input).value.strip()
        ipam_driver = self.query_one("#ipam-driver-type", Select).value or "default"
        
        if not name or not subnet:
            self.app.notify("\U000026A0 Nombre y subred son obligatorios", severity="error")
            return
        
        config = {
            "name": name,
            "driver": driver,
            "subnet": subnet,
            "gateway": gateway,
            "ip_range": ip_range,
            "ipam_driver": ipam_driver
        }
        
        self.dismiss(config)


class TopologyModal(ModalScreen):
    """Modal para visualizar topología de red"""
    
    CSS = """
    TopologyModal {
        align: center middle;
    }
    """
    
    BINDINGS = [
        Binding("e", "export", "Exportar"),
        Binding("escape", "close", "Cerrar"),
    ]
    
    def __init__(self, networks_data: List[Dict]):
        super().__init__()
        self.networks_data = networks_data
    
    def compose(self) -> ComposeResult:
        with Grid(classes="modal-container modal-container-wide"):
            yield Label("\U0001F4CA Topología de Redes Docker", classes="modal-title")
            
            with ScrollableContainer(classes="modal-content-nopad"):
                yield TextArea(
                    self._generate_topology(),
                    read_only=True,
                    id="topology-view"
                )
            
            with Horizontal(classes="modal-buttons"):
                yield Button("\U0001F4BE Exportar", id="btn-topo-export", classes="btn-primary")
                yield Button("\U0000274C Cerrar", id="btn-topo-close", classes="btn-secondary")

        yield Footer()
    
    def _generate_topology(self) -> str:
        """Generar representación ASCII de la topología"""
        if not self.networks_data:
            return "No hay redes disponibles"
        
        output = []
        output.append("═" * 80)
        output.append("                    TOPOLOGÍA DE REDES DOCKER")
        output.append("═" * 80)
        output.append("")
        
        for network in self.networks_data:
            name = network.get("Name", "Unknown")
            driver = network.get("Driver", "unknown")
            network_id = network.get("ID", "")[:12]
            
            try:
                result = subprocess.run(
                    ["docker", "network", "inspect", name],
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    timeout=5
                )
                
                if result.returncode == 0:
                    details = json.loads(result.stdout)[0]
                    containers = details.get("Containers", {})
                    ipam = details.get("IPAM", {})
                    config = ipam.get("Config", [{}])[0] if ipam.get("Config") else {}
                    subnet = config.get("Subnet", "N/A")
                    gateway = config.get("Gateway", "N/A")
                    
                    output.append(f"┌─ [{driver.upper()}] {name} ({network_id})")
                    output.append(f"│  └─ Subred: {subnet}")
                    output.append(f"│  └─ Gateway: {gateway}")
                    
                    if containers:
                        output.append(f"│  └─ Contenedores ({len(containers)}):")
                        for cont_id, cont_info in containers.items():
                            cont_name = cont_info.get("Name", cont_id[:12])
                            ipv4 = cont_info.get("IPv4Address", "N/A")
                            output.append(f"│     ├─ {cont_name}")
                            output.append(f"│     │  └─ IP: {ipv4}")
                    else:
                        output.append("│  └─ Sin contenedores")
                    
                    output.append("│")
            except:
                output.append(f"┌─ [{driver.upper()}] {name} ({network_id})")
                output.append("│  └─ Error al obtener detalles")
                output.append("│")
        
        output.append("═" * 80)
        return "\n".join(output)

    def action_export(self):
        """Acción: Exportar topología"""
        self.export_topology()
    
    def action_close(self):
        """Acción: Cerrar modal"""
        self.dismiss()

    
    @on(Button.Pressed, "#btn-topo-export")
    def export_topology(self):
        """Exportar topología a archivo"""
        try:
            filename = f"network_topology_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            filepath = Path.home() / filename
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(self.query_one("#topology-view", TextArea).text)
            
            self.app.notify(f"\U00002705 Topología exportada: {filename}", severity="success")
        except Exception as e:
            self.app.notify(f"\U0000274C Error: {str(e)}", severity="error")
    
    @on(Button.Pressed, "#btn-topo-close")
    def close_modal(self):
        self.dismiss()


class DiagnosticModal(ModalScreen):
    """Modal para diagnóstico de red"""
    
    CSS = """
    DiagnosticModal {
        align: center middle;
    }
    
    .diagnostic-controls {
        width: 100%;
        height: auto;
        padding: 1 2;
        overflow-y: auto;
    }
    """
    
    BINDINGS = [
        Binding("p", "ping", "Ping"),
        Binding("t", "trace", "Traceroute"),
        Binding("d", "dns", "DNS"),
        Binding("o", "ports", "Puertos"),
        Binding("l", "clear", "Limpiar"),
        Binding("escape", "close", "Cerrar"),
    ]
    
    def __init__(self, networks_data: List[Dict], containers_list: List[tuple]):
        super().__init__()
        self.networks_data = networks_data
        self.containers_list = containers_list
    
    def compose(self) -> ComposeResult:
        with Grid(classes="modal-container modal-container-wide"):
            yield Label("\U0001F52C Diagnóstico de Red", classes="modal-title")
            
            with Container(classes="diagnostic-controls"):
                yield Label("Seleccionar contenedor:", classes="modal-label")
                yield Select(
                    self.containers_list if self.containers_list else [("", "Sin contenedores")],
                    prompt="Seleccionar...",
                    id="diag-container",
                    classes="select-diag"
                )
                
                yield Label("Host/IP destino:", classes="modal-label")
                yield Input(
                    placeholder="ejemplo: google.com o 8.8.8.8",
                    id="diag-target"
                )
                
                with Grid(classes="modal-tools-grid"):
                    yield Button("\U0001F4E1 Ping", id="btn-diag-ping", classes="btn-primary")
                    yield Button("\U0001F5FA  Traceroute", id="btn-diag-trace", classes="btn-primary")
                    yield Button("\U0001F50C DNS", id="btn-diag-dns", classes="btn-primary")
                    yield Button("\U0001F4CA Puertos", id="btn-diag-ports", classes="btn-primary")
            
            with ScrollableContainer(classes="modal-output"):
                yield TextArea(
                    "Resultados del diagnóstico aparecerán aquí...",
                    read_only=True,
                    id="diag-output"
                )
            
            with Horizontal(classes="modal-buttons"):
                yield Button("\U0001F5D1  Limpiar", id="btn-diag-clear", classes="btn-warning")
                yield Button("\U0000274C Cerrar", id="btn-diag-close", classes="btn-secondary")
        
        yield Footer()
        
    @on(Button.Pressed, "#btn-diag-ping")
    def run_ping(self):
        """Ejecutar ping desde contenedor"""
        container = self.query_one("#diag-container", Select).value
        target = self.query_one("#diag-target", Input).value.strip()
        
        if not container or not target:
            self.app.notify("\U000026A0 Selecciona contenedor y destino", severity="warning")
            return
        
        self._run_diagnostic_command(container, f"ping -c 4 {target}", "PING")
    
    @on(Button.Pressed, "#btn-diag-trace")
    def run_traceroute(self):
        """Ejecutar traceroute desde contenedor"""
        container = self.query_one("#diag-container", Select).value
        target = self.query_one("#diag-target", Input).value.strip()
        
        if not container or not target:
            self.app.notify("\U000026A0 Selecciona contenedor y destino", severity="warning")
            return
        
        self._run_diagnostic_command(container, f"traceroute {target} || tracepath {target}", "TRACEROUTE")
    
    @on(Button.Pressed, "#btn-diag-dns")
    def run_dns_lookup(self):
        """Ejecutar DNS lookup desde contenedor"""
        container = self.query_one("#diag-container", Select).value
        target = self.query_one("#diag-target", Input).value.strip()
        
        if not container or not target:
            self.app.notify("\U000026A0 Selecciona contenedor y destino", severity="warning")
            return
        
        self._run_diagnostic_command(container, f"nslookup {target} || host {target}", "DNS LOOKUP")
    
    @on(Button.Pressed, "#btn-diag-ports")
    def show_ports(self):
        """Mostrar puertos en uso del contenedor"""
        container = self.query_one("#diag-container", Select).value
        
        if not container:
            self.app.notify("\U000026A0 Selecciona un contenedor", severity="warning")
            return
        
        self._run_diagnostic_command(container, "netstat -tulpn || ss -tulpn", "PUERTOS EN USO")
    
    def _run_diagnostic_command(self, container: str, command: str, title: str):
        """Ejecutar comando de diagnóstico en contenedor"""
        output_area = self.query_one("#diag-output", TextArea)
        
        try:
            output_area.load_text(f"Ejecutando {title}...\n")
            
            result = subprocess.run(
                ["docker", "exec", container, "sh", "-c", command],
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=30
            )
            
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            output_text = f"─── {title} ───\n"
            output_text += f"Contenedor: {container}\n"
            output_text += f"Comando: {command}\n"
            output_text += f"Fecha: {timestamp}\n"
            output_text += "─" * 80 + "\n\n"
            
            if result.returncode == 0:
                output_text += result.stdout
            else:
                output_text += f"Error:\n{result.stderr}"

            output_text += "\n\n" + ("─" * 80) + "\n\n"
            
            current = output_area.text
            if "Resultados del diagnóstico" in current:
                output_area.load_text(output_text)
            else:
                output_area.load_text(current + output_text)
            
            self.app.notify(f"\u2705 {title} completado", severity="success")

        except subprocess.TimeoutExpired:
            output_area.load_text(output_area.text + f"\n\U000026A0 Timeout ejecutando {title}\n")
            self.app.notify(f"\U000026A0 Timeout en {title}", severity="warning")
        except Exception as e:
            output_area.load_text(output_area.text + f"\n\U0000274C Error: {str(e)}\n")
            self.app.notify(f"\U0000274C Error: {str(e)}", severity="error")

    def action_ping(self):
        """Acción: Ejecutar ping"""
        self.run_ping()
    
    def action_trace(self):
        """Acción: Ejecutar traceroute"""
        self.run_traceroute()
    
    def action_dns(self):
        """Acción: DNS lookup"""
        self.run_dns_lookup()
    
    def action_ports(self):
        """Acción: Mostrar puertos"""
        self.show_ports()
    
    def action_clear(self):
        """Acción: Limpiar salida"""
        self.clear_output()
    
    def action_close(self):
        """Acción: Cerrar modal"""
        self.dismiss()
    
    @on(Button.Pressed, "#btn-diag-clear")
    def clear_output(self):
        self.query_one("#diag-output", TextArea).load_text("Resultados del diagnóstico aparecerán aquí...")
    
    @on(Button.Pressed, "#btn-diag-close")
    def close_modal(self):
        self.dismiss()


class ExportNetworksModal(ModalScreen):
    """Modal para exportar configuración de redes"""
    
    CSS = """
    ExportNetworksModal {
        align: center middle;
    }
    
    .export-info {
        width: 100%;
        height: auto;
        padding: 1 2;
    }
    """
    
    BINDINGS = [
        Binding("enter", "export", "Exportar"),
        Binding("escape", "cancel", "Cancelar"),
    ]

    def __init__(self, networks_data: List[Dict]):
        super().__init__()
        self.networks_data = networks_data
        self.export_data = self._prepare_export_data()
    
    def compose(self) -> ComposeResult:
        with Grid(classes="modal-container modal-container-compact"):
            yield Label("\U0001F4BE Exportar Configuración de Redes", classes="modal-title")
            
            with Container(classes="export-info"):
                yield Label(f"Redes a exportar: {len(self.networks_data)}", classes="modal-label")
                
                yield Label("Nombre del archivo:", classes="modal-label")
                yield Input(
                    placeholder="networks_config.json",
                    value=f"networks_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    id="export-filename"
                )
                
                yield Label("Vista previa:", classes="modal-label")
            
            with ScrollableContainer(classes="modal-preview"):
                yield TextArea(
                    json.dumps(self.export_data, indent=2, ensure_ascii=False),
                    read_only=True,
                    id="export-preview-text"
                )
            
            with Horizontal(classes="modal-buttons"):
                yield Button("\U0000274C Cancelar", id="btn-export-cancel", classes="btn-danger")
                yield Button("\U0001F4BE Exportar", id="btn-export-confirm", classes="btn-success")
    
        yield Footer()
        
    def _prepare_export_data(self) -> Dict:
        """Preparar datos para exportación"""
        export_config = {
            "export_date": datetime.now().isoformat(),
            "export_version": "1.0",
            "networks": []
        }
        
        for network in self.networks_data:
            name = network.get("Name", "")
            
            try:
                result = subprocess.run(
                    ["docker", "network", "inspect", name],
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    timeout=5
                )
                
                if result.returncode == 0:
                    details = json.loads(result.stdout)[0]
                    
                    network_config = {
                        "name": details.get("Name"),
                        "driver": details.get("Driver"),
                        "scope": details.get("Scope"),
                        "internal": details.get("Internal", False),
                        "attachable": details.get("Attachable", False),
                        "ingress": details.get("Ingress", False),
                        "ipam": {
                            "driver": details.get("IPAM", {}).get("Driver", "default"),
                            "config": details.get("IPAM", {}).get("Config", [])
                        },
                        "options": details.get("Options", {}),
                        "labels": details.get("Labels", {})
                    }
                    
                    export_config["networks"].append(network_config)
            except:
                continue
        
        return export_config
        
    def action_export(self):
        """Acción: Exportar"""
        self.confirm_export()
    
    def action_cancel(self):
        """Acción: Cancelar"""
        self.dismiss(None)
    
    @on(Button.Pressed, "#btn-export-cancel")
    def cancel_export(self):
        self.dismiss(None)
    
    @on(Button.Pressed, "#btn-export-confirm")
    def confirm_export(self):
        """Exportar configuración usando FilePickerModal"""
        filename = self.query_one("#export-filename", Input).value.strip()
        
        if not filename:
            self.app.notify("\U000026A0 El nombre del archivo es obligatorio", severity="error")
            return
        
        if not filename.endswith('.json'):
            filename += '.json'
        
        def handle_save(result):
            if result and result.get("action") == "save":
                filepath = result["path"]
                try:
                    with open(filepath, 'w', encoding='utf-8') as f:
                        json.dump(self.export_data, f, indent=2, ensure_ascii=False)
                    
                    self.app.notify(f"\U00002705 Configuración exportada: {Path(filepath).name}", severity="success")
                    self.dismiss(str(filepath))
                except Exception as e:
                    self.app.notify(f"\U0000274C Error: {str(e)}", severity="error")
        
        self.app.push_screen(
            FilePickerModal(
                mode="save",
                title="\U0001F4BE Guardar Configuración de Redes",
                default_name=filename,
                filters=[".json"]
            ),
            handle_save
        )


class ImportNetworksModal(ModalScreen):
    """Modal para importar configuración de redes"""
    
    CSS = """
    ImportNetworksModal {
        align: center middle;
    }
    
    .import-status {
        width: 100%;
        height: 100%;
        border: solid $primary;
        background: $surface;
        margin-bottom: 1;
        padding: 1;
        overflow-y: auto;
    }
    """
    
    BINDINGS = [
        Binding("enter", "import_file", "Importar"),
        Binding("escape", "cancel", "Cancelar"),
    ]
    
    def __init__(self):
        super().__init__()
        self.selected_file = None
        self.config_data = None
    
    def compose(self) -> ComposeResult:
        with Grid(classes="modal-container"):
            yield Label("\U0001F4C2 Importar Configuración de Redes", classes="modal-title")
            
            with ScrollableContainer(classes="modal-content"):
                yield Label("Seleccionar archivo de configuración:", classes="modal-label")
                
                yield Button("\U0001F50D Buscar archivo JSON", id="btn-import-browse", classes="btn-primary")
                
                yield Label("Estado de importación:", classes="modal-label imp-label")
                
                with ScrollableContainer(classes="import-status"):
                    yield TextArea(
                        "Esperando archivo...",
                        read_only=True,
                        id="import-status-text"
                    )
            
            with Horizontal(classes="modal-buttons"):
                yield Button("\U0000274C Cancelar", id="btn-import-cancel", classes="btn-danger")
                yield Button("\U00002705 Importar", id="btn-import-confirm", classes="btn-success")
    
        yield Footer()
        
    def action_import_file(self):
        """Acción: Importar archivo"""
        self.start_import()
    
    def action_cancel(self):
        """Acción: Cancelar"""
        self.dismiss(None)
        
    @on(Button.Pressed, "#btn-import-browse")
    def browse_file(self):
        """Navegar para seleccionar archivo usando FilePickerModal"""
        def handle_open(result):
            if result and result.get("action") == "open":
                self.selected_file = result["path"]
                self.validate_file(result["path"], result["content"])
        
        self.app.push_screen(
            FilePickerModal(
                mode="open",
                title="\U0001F4C2 Abrir Configuración de Redes",
                filters=[".json"]
            ),
            handle_open
        )
    
    def validate_file(self, filepath: str, content: str):
        """Validar archivo de configuración"""
        status_text = self.query_one("#import-status-text", TextArea)
        
        try:
            config = json.loads(content)
            
            if "networks" not in config:
                status_text.load_text("\U0000274C Error: Formato de archivo inválido\nFalta la clave 'networks'")
                self.app.notify("\U0000274C Formato inválido", severity="error")
                return
            
            self.config_data = config
            networks = config["networks"]
            status = f"\U00002705 Archivo válido: {Path(filepath).name}\n\n"
            status += f"Redes encontradas: {len(networks)}\n"
            status += f"Versión: {config.get('export_version', 'N/A')}\n"
            status += f"Fecha: {config.get('export_date', 'N/A')}\n\n"
            status += "Redes a importar:\n"
            
            for net in networks:
                status += f"  • {net.get('name')} ({net.get('driver')})\n"
            
            status_text.load_text(status)
            self.app.notify("\U00002705 Archivo validado correctamente", severity="success")
            
        except json.JSONDecodeError:
            status_text.load_text("\U0000274C Error: El archivo no es un JSON válido")
            self.app.notify("\U0000274C JSON inválido", severity="error")
        except Exception as e:
            status_text.load_text(f"\U0000274C Error: {str(e)}")
            self.app.notify(f"\U0000274C Error: {str(e)}", severity="error")
    
    @on(Button.Pressed, "#btn-import-cancel")
    def cancel_import(self):
        self.dismiss(None)
    
    @on(Button.Pressed, "#btn-import-confirm")
    def confirm_import(self):
        """Importar redes desde archivo"""
        if not self.config_data:
            self.app.notify("\U000026A0 Primero selecciona y valida un archivo", severity="warning")
            return
        
        status_text = self.query_one("#import-status-text", TextArea)
        
        try:
            networks = self.config_data.get("networks", [])
            status = "Iniciando importación...\n\n"
            status_text.load_text(status)
            
            success_count = 0
            error_count = 0
            
            for net in networks:
                name = net.get("name")
                driver = net.get("driver", "bridge")
                
                status += f"Creando red '{name}'...\n"
                status_text.load_text(status)
                
                cmd = ["docker", "network", "create", "--driver", driver]
                
                ipam_config = net.get("ipam", {}).get("config", [])
                if ipam_config:
                    for config_item in ipam_config:
                        if "Subnet" in config_item:
                            cmd.extend(["--subnet", config_item["Subnet"]])
                        if "Gateway" in config_item:
                            cmd.extend(["--gateway", config_item["Gateway"]])
                        if "IPRange" in config_item:
                            cmd.extend(["--ip-range", config_item["IPRange"]])
                
                options = net.get("options", {})
                for key, value in options.items():
                    cmd.extend(["--opt", f"{key}={value}"])
                
                labels = net.get("labels", {})
                for key, value in labels.items():
                    cmd.extend(["--label", f"{key}={value}"])
                
                if net.get("internal"):
                    cmd.append("--internal")
                if net.get("attachable"):
                    cmd.append("--attachable")
                
                cmd.append(name)
                
                try:
                    result = subprocess.run(
                        cmd,
                        capture_output=True,
                        text=True,
                        encoding='utf-8',
                        timeout=15
                    )
                    
                    if result.returncode == 0:
                        status += f"  \U00002705 Red '{name}' creada exitosamente\n"
                        success_count += 1
                    else:
                        error_msg = result.stderr.strip()
                        if "already exists" in error_msg:
                            status += f"  \U000026A0 Red '{name}' ya existe\n"
                        else:
                            status += f"  \U0000274C Error: {error_msg}\n"
                        error_count += 1
                    
                    status_text.load_text(status)
                    
                except Exception as e:
                    status += f"  \U0000274C Error: {str(e)}\n"
                    status_text.load_text(status)
                    error_count += 1
            
            status += f"\n{'─' * 60}\n"
            status += "Importación completada\n"
            status += f"  • Exitosas: {success_count}\n"
            status += f"  • Errores: {error_count}\n"
            status_text.load_text(status)
            
            self.app.notify(
                f"\U00002705 Importación completada: {success_count} exitosas, {error_count} errores",
                severity="success" if error_count == 0 else "warning"
            )
            
        except Exception as e:
            status_text.load_text(f"\U0000274C Error fatal: {str(e)}")
            self.app.notify(f"\U0000274C Error: {str(e)}", severity="error")


class DocsModal(ModalScreen):
    """Modal con documentación de Docker Networking"""
    
    CSS = """
        DocsModal {
            align: center middle;
        }
        
        DocsModal MarkdownViewer {
            width: 100%;
            height: 100%;
            overflow: auto;
        }
        
        DocsModal MarkdownTableOfContents {
            width: 30%;
            max-width: 30%;
            overflow: auto;
        }
        """
    
    BINDINGS = [
        Binding("w", "open_web", "Abrir web"),
        Binding("escape", "close", "Cerrar"),
    ]
    
    def compose(self) -> ComposeResult:
        with Grid(classes="modal-container modal-container-wide"):
            yield Label("\U0001F4D6 Documentación de Docker Networking", classes="modal-title")
            
            markdown_viewer = MarkdownViewer(
                self._get_documentation(),
                show_table_of_contents=True
            )
            markdown_viewer.code_indent_guides = False
            yield markdown_viewer
            
            with Horizontal(classes="modal-buttons"):
                yield Button("\U0001F310 Abrir en Navegador", id="btn-docs-web", classes="btn-primary")
                yield Button("\U0000274C Cerrar", id="btn-docs-close", classes="btn-secondary")
    
        yield Footer()
        
    def _get_documentation(self) -> str:
        """Documentación completa de Docker Networking en formato Markdown"""
        return textwrap.dedent("""
# DOCKER NETWORKING - GUÍA COMPLETA

## 1. TIPOS DE DRIVERS DE RED

### BRIDGE
Red privada por defecto. Los contenedores pueden comunicarse entre sí y con el host.

**Uso:** Aplicaciones en un solo host

**Comando:**
```bash
docker network create --driver bridge mi-red
```

---

### HOST
El contenedor comparte la pila de red del host. Sin aislamiento de red.

**Uso:** Máximo rendimiento, sin aislamiento

**Comando:**
```bash
docker run --network host imagen
```

---

### OVERLAY
Red distribuida entre múltiples hosts Docker. Requiere Docker Swarm o Kubernetes.

**Uso:** Aplicaciones distribuidas en cluster

**Comando:**
```bash
docker network create --driver overlay cluster-red
```

---

### MACVLAN
Asigna dirección MAC al contenedor (aparece como dispositivo físico en la red).

**Uso:** Aplicaciones legacy que esperan conexión directa

**Comando:**
```bash
docker network create -d macvlan --subnet=192.168.1.0/24 red
```

---

### NONE
Sin red. Contenedor completamente aislado.

**Uso:** Seguridad máxima, procesamiento offline

**Comando:**
```bash
docker run --network none imagen
```

---

## 2. CONFIGURACIÓN IPAM (IP ADDRESS MANAGEMENT)

IPAM controla cómo se asignan direcciones IP a los contenedores.

### Ejemplo de configuración personalizada:
```bash
docker network create \\
  --driver bridge \\
  --subnet 172.25.0.0/16 \\
  --gateway 172.25.0.1 \\
  --ip-range 172.25.5.0/24 \\
  mi-red-personalizada
```

### Parámetros:
- **--subnet**: Rango de IPs disponibles (notación CIDR)
- **--gateway**: Puerta de enlace de la red
- **--ip-range**: Subconjunto de IPs asignables a contenedores
- **--aux-address**: IPs reservadas (no asignables)

---

## 3. COMANDOS ESENCIALES

### Listar redes:
```bash
docker network ls
```

### Inspeccionar red:
```bash
docker network inspect nombre-red
```

### Crear red:
```bash
docker network create [opciones] nombre-red
```

### Eliminar red:
```bash
docker network rm nombre-red
```

### Conectar contenedor a red:
```bash
docker network connect [--alias alias] red contenedor
```

### Desconectar contenedor de red:
```bash
docker network disconnect red contenedor
```

---

## 4. MEJORES PRÁCTICAS

1. **Redes personalizadas**: Usa redes bridge personalizadas en lugar de la red bridge por defecto
2. **Resolución DNS**: Las redes personalizadas tienen DNS automático por nombre de contenedor
3. **Segmentación**: Separa servicios en diferentes redes para mayor seguridad
4. **Overlay para producción**: Usa overlay networks en entornos distribuidos
5. **Limpieza**: Elimina redes no utilizadas con `docker network prune`

---

## 5. TROUBLESHOOTING

### Problema: Contenedores no se comunican
**Solución:** Verifica que están en la misma red con `docker network inspect`

### Problema: Conflicto de subredes
**Solución:** Usa rangos IP privados no utilizados (172.x.x.x o 192.168.x.x)

### Problema: DNS no funciona
**Solución:** Usa redes personalizadas, no la red bridge por defecto

---

## 6. RECURSOS ADICIONALES

- [Documentación oficial Docker](https://docs.docker.com/network/)
- [Docker Network Drivers](https://docs.docker.com/network/drivers/)
- [Best Practices](https://docs.docker.com/develop/dev-best-practices/)
""").strip()
    
    def action_open_web(self):
        """Acción: Abrir en navegador"""
        self.open_in_browser()
    
    def action_close(self):
        """Acción: Cerrar modal"""
        self.dismiss()
    
    @on(Button.Pressed, "#btn-docs-web")
    def open_web_docs(self):
        """Abrir documentación oficial en navegador"""
        import webbrowser
        try:
            webbrowser.open("https://docs.docker.com/network/")
            self.app.notify("\U0001F310 Abriendo documentación en navegador", severity="success")
        except:
            self.app.notify("\U000026A0 No se pudo abrir el navegador", severity="warning")
    
    @on(Button.Pressed, "#btn-docs-close")
    def close_modal(self):
        self.dismiss()


# ==================== PANTALLA PRINCIPAL DE REDES ====================

class NetworksScreen(Screen):
    """Pantalla mejorada para gestión de redes Docker"""
    
    CSS_PATH = "../styles/networks.tcss"
    
    # Bindings del teclado
    BINDINGS = [
            Binding("r", "refresh", "Actualizar"),
            Binding("n", "new_network", "Nueva red"),
            Binding("d", "delete_network", "Eliminar"),
            Binding("i", "show_ipam", "IPAM"),
            Binding("t", "show_topology", "Topología"),
            Binding("c", "connect_container", "Conectar"),
            Binding("x", "disconnect_container", "Desconectar"),
            Binding("e", "export_config", "Exportar"),
            Binding("m", "import_config", "Importar"),
            Binding("g", "show_diagnostic", "Diagnóstico"),
            Binding("h", "show_docs", "Ayuda/Docs"),
            Binding("escape", "back", "Volver"),
        ]

    
    # Estados reactivos
    selected_network = reactive("")
    networks_data = reactive([])
    containers_list = reactive([])
    
    def compose(self) -> ComposeResult:
        """Composición de la interfaz"""
        with Container(classes="screen-container"):
            # Título principal
            yield Label("\U0001F310 GESTIÓN DE REDES DOCKER", classes="screen-title")
            
            # Panel superior - Métricas globales
            with Container(classes="metrics-panel"):
                with Horizontal(classes="metrics-row"):
                    yield Label("", id="metric-total", classes="metric-item")
                    yield Label("", id="metric-active", classes="metric-item")
                    yield Label("", id="metric-containers", classes="metric-item")
                with Horizontal(classes="metrics-row"):
                    yield Label("", id="metric-bridge", classes="metric-item")
                    yield Label("", id="metric-host", classes="metric-item")
                    yield Label("", id="metric-overlay", classes="metric-item")
                    yield Label("", id="metric-macvlan", classes="metric-item")
            
            # Panel central - Lista y Detalles
            with Horizontal(classes="main-panel"):
                # Izquierda - Lista de redes
                with Vertical(classes="networks-list-section"):
                    yield Label("REDES DISPONIBLES", classes="panel-title")
                    
                    # Buscador
                    with Horizontal(classes="search-bar"):
                        yield Input(
                            placeholder="Buscar red...",
                            id="search-input",
                            classes="search-input"
                        )
                        yield Button("\U0001F50D", id="btn-search", classes="btn-secondary")
                    
                    # Container scrollable para las cards
                    with ScrollableContainer(id="networks-container", classes="networks-list"):
                        yield Label("Cargando redes...", classes="empty-message")
                    
                    # Botones de acción de lista
                    with Horizontal(classes="list-actions"):
                        yield Button("\U0001F504 Actualizar", id="btn-refresh", classes="btn-refresh")
                        yield Button("\U00002795 Nueva", id="btn-new", classes="btn-success")
                        yield Button("\U0001F5D1 Eliminar", id="btn-remove", classes="btn-danger")
                
                # Derecha - Detalles de red
                with Vertical(classes="network-details-section"):
                    yield Label("INFORMACIÓN DETALLADA", classes="panel-title")
                    
                    with ScrollableContainer(classes="details-content"):
                        with Container(id="details-container"):
                            yield Label(
                                "Selecciona una red para ver sus detalles",
                                classes="empty-message"
                            )
                    
                    # Acciones sobre la red seleccionada
                    with Horizontal(classes="detail-actions"):
                        yield Button("\U0001F4CB Ver Logs", id="btn-logs", classes="btn-secondary")
                        yield Button("\U00002699 Inspeccionar", id="btn-inspect", classes="btn-secondary")
            
            # Panel inferior - Acciones rápidas
            with Container(classes="actions-panel"):
                with Horizontal(classes="actions-top-row"):
                    # Crear red
                    with Vertical(classes="create-network-section"):
                        yield Label("CREAR RED", classes="section-title")
                        
                        yield Label("Nombre:", classes="field-label")
                        yield Input(
                            placeholder="mi-red-personalizada",
                            id="input-name",
                            classes="config-input"
                        )
                        
                        yield Label("Driver:", classes="field-label")
                        yield Select(
                            [
                                ("bridge", "bridge"),
                                ("host", "host"),
                                ("overlay", "overlay"),
                                ("macvlan", "macvlan")
                            ],
                            prompt="Seleccionar...",
                            id="select-driver",
                            classes="config-select"
                        )
                        
                        with Horizontal(classes="button-group"):
                            yield Button("Limpiar", id="btn-clear-create", classes="btn-back")
                            yield Button("Crear", id="btn-create", classes="btn-multi")
                    
                    # Conectar/Desconectar
                    with Vertical(classes="connect-section"):
                        yield Label("CONECTAR/DESCONECTAR", classes="section-title")
                        
                        yield Label("Contenedor:", classes="field-label")
                        yield Select(
                            [],
                            prompt="Seleccionar contenedor...",
                            id="select-container",
                            classes="config-select"
                        )
                        
                        yield Label("Red destino:", classes="field-label")
                        yield Select(
                            [],
                            prompt="Seleccionar red...",
                            id="select-network",
                            classes="config-select"
                        )
                        
                        yield Label("Alias (opcional):", classes="field-label")
                        yield Input(
                            placeholder="alias-contenedor",
                            id="input-alias",
                            classes="config-input"
                        )
                        
                        with Horizontal(classes="button-group"):
                            yield Button("Conectar", id="btn-connect", classes="btn-multi")
                            yield Button("Desconectar", id="btn-disconnect", classes="btn-back")
                
                # Herramientas avanzadas (ancho completo)
                with Container(classes="advanced-section"):
                    yield Label("HERRAMIENTAS AVANZADAS", classes="section-title")
                    with Horizontal(classes="advanced-tools"):
                        yield Button("\U0001F527 Config IPAM", id="btn-ipam", classes="btn-secondary")
                        yield Button("\U0001F4CA Topología", id="btn-topology", classes="btn-secondary")
                        yield Button("\U0001F52C Diagnóstico", id="btn-diagnostic", classes="btn-secondary")
                        yield Button("\U0001F4BE Exportar", id="btn-export", classes="btn-secondary")
                        yield Button("\U0001F4C2 Importar", id="btn-import", classes="btn-secondary")
                        yield Button("\U0001F4D6 Docs", id="btn-docs", classes="btn-secondary")
            
            # Botón volver
            with Horizontal(classes="bottom-bar"):
                yield Button("\U00002190 Volver al Menú", id="btn-back", classes="btn-back")
            
        yield Footer()
    
    def on_mount(self) -> None:
        """Configuración inicial al montar la pantalla"""
        self.title = "Docker Manager - Redes"
        self.load_networks()
        self.load_containers()
        try:
            networks_container = self.query_one("#networks-container", ScrollableContainer)
            networks_container.focus()
        except:
            pass
    
    # ========== MÉTODOS DE CARGA DE DATOS ==========
    
    def load_networks(self) -> None:
        """Cargar lista de redes desde Docker"""
        try:
            result = subprocess.run(
                ["docker", "network", "ls", "--format", "{{json .}}"],
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=10
            )
            
            if result.returncode == 0:
                networks = []
                for line in result.stdout.strip().split('\n'):
                    if line.strip():
                        try:
                            networks.append(json.loads(line))
                        except json.JSONDecodeError:
                            continue
                
                self.networks_data = networks
                self.update_networks_list()
                self.update_metrics()
                self.update_networks_select()
            else:
                self.notify("Error al cargar redes", severity="error")
                self.update_metrics_error()
                
        except FileNotFoundError:
            self.notify("Docker no está disponible", severity="error")
            self.update_metrics_error()
        except Exception as e:
            self.notify(f"Error: {str(e)}", severity="error")
            self.update_metrics_error()
    
    def load_containers(self) -> None:
        """Cargar lista de contenedores para selectores"""
        try:
            result = subprocess.run(
                ["docker", "ps", "-a", "--format", "{{.ID}}|{{.Names}}"],
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=10
            )
            
            if result.returncode == 0:
                containers = []
                for line in result.stdout.strip().split('\n'):
                    if line.strip():
                        parts = line.split('|')
                        if len(parts) == 2:
                            containers.append((parts[0], parts[1]))
                
                self.containers_list = containers
                self.update_containers_select()
            
        except Exception as e:
            self.notify(f"Error cargando contenedores: {str(e)}", severity="warning")
    
    def get_network_details(self, network_name: str) -> Optional[Dict]:
        """Obtener detalles completos de una red"""
        try:
            result = subprocess.run(
                ["docker", "network", "inspect", network_name],
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=10
            )
            
            if result.returncode == 0:
                data = json.loads(result.stdout)
                return data[0] if data else None
            return None
            
        except Exception as e:
            self.notify(f"Error obteniendo detalles: {str(e)}", severity="error")
            return None
    
    # ========== MÉTODOS DE ACTUALIZACIÓN DE UI ==========
    
    def update_networks_list(self) -> None:
        """Actualizar lista visual de redes"""
        container = self.query_one("#networks-container", ScrollableContainer)
        container.remove_children()
        
        if not self.networks_data:
            container.mount(Label("No hay redes disponibles", classes="empty-message"))
            return
        
        # Filtrar según búsqueda
        search_value = self.query_one("#search-input", Input).value.lower()
        filtered = [
            n for n in self.networks_data
            if search_value in n.get("Name", "").lower()
        ]
        
        for network in filtered:
            card = NetworkCard(network, classes="network-card")
            card.can_focus = True
            container.mount(card)
    
    def update_metrics(self) -> None:
        """Actualizar panel de métricas globales"""
        total = len(self.networks_data)
        
        # Contar por tipo
        bridge_count = sum(1 for n in self.networks_data if n.get("Driver") == "bridge")
        host_count = sum(1 for n in self.networks_data if n.get("Driver") == "host")
        overlay_count = sum(1 for n in self.networks_data if n.get("Driver") == "overlay")
        macvlan_count = sum(1 for n in self.networks_data if n.get("Driver") == "macvlan")
        
        # Contar redes en uso (con contenedores)
        in_use_count = sum(1 for n in self.networks_data 
            if self._network_has_containers(n.get("ID", "")))
        
        # Contar contenedores totales
        containers_count = len(self.containers_list)
        
        # Actualizar labels
        self.query_one("#metric-total", Label).update(f"\U0001F4CA Total: {total}")
        self.query_one("#metric-active", Label).update(f"\U0001F7E2 Activas: {total}")
        self.query_one("#metric-containers", Label).update(f"\U0001F517 Contenedores: -")
        self.query_one("#metric-bridge", Label).update(f"\U0001F6A7 Bridge: {bridge_count}")
        self.query_one("#metric-host", Label).update(f"\U0001F3E0 Host: {host_count}")
        self.query_one("#metric-overlay", Label).update(f"\U0001F5FA  Overlay: {overlay_count}")
        self.query_one("#metric-macvlan", Label).update(f"\U0001F4BB Macvlan: {macvlan_count}")
        
    def _network_has_containers(self, network_id: str) -> bool:
        """Verificar si una red tiene contenedores conectados"""
        if not network_id:
            return False
        
        try:
            result = subprocess.run(
                ["docker", "network", "inspect", network_id],
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=5
            )
            
            if result.returncode == 0:
                data = json.loads(result.stdout)
                if data and len(data) > 0:
                    containers = data[0].get("Containers", {})
                    return len(containers) > 0
        except:
            pass
        
        return False
        
    def update_metrics_error(self) -> None:
        """Actualizar panel de métricas cuando Docker no está disponible"""
        error_icon = "\U0000274C"
        
        # Actualizar todos los labels con el icono de error
        self.query_one("#metric-total", Label).update(f"\U0001F4CA Total: {error_icon}")
        self.query_one("#metric-active", Label).update(f"\U0001F7E2 En Uso: {error_icon}")
        self.query_one("#metric-containers", Label).update(f"\U0001F517 Contenedores: {error_icon}")
        self.query_one("#metric-bridge", Label).update(f"\U0001F6A7 Bridge: {error_icon}")
        self.query_one("#metric-host", Label).update(f"\U0001F3E0 Host: {error_icon}")
        self.query_one("#metric-overlay", Label).update(f"\U0001F5FA  Overlay: {error_icon}")
        self.query_one("#metric-macvlan", Label).update(f"\U0001F4BB Macvlan: {error_icon}")
    
    def update_network_details(self, network_name: str) -> None:
        """Actualizar panel de detalles de red"""
        details = self.get_network_details(network_name)
        
        details_container = self.query_one("#details-container", Container)
        details_container.remove_children()
        
        if not details:
            details_container.mount(
                Label("No se pudieron cargar los detalles", classes="empty-message")
            )
            return
        
        # Información básica
        name = details.get("Name", "N/A")
        network_id = details.get("Id", "N/A")[:12]
        driver = details.get("Driver", "N/A")
        scope = details.get("Scope", "N/A")
        internal = "Sí" if details.get("Internal", False) else "No"
        
        # IPAM
        ipam = details.get("IPAM", {})
        config = ipam.get("Config", [{}])[0] if ipam.get("Config") else {}
        subnet = config.get("Subnet", "N/A")
        gateway = config.get("Gateway", "N/A")
        ip_range = config.get("IPRange", "Auto")
        
        # Contenedores
        containers = details.get("Containers", {})
        container_count = len(containers)
        
        # Construir texto de detalles
        info_text = f"""
        \U0001F310 {name}
        {"─" * 40}

        \U0001F4CC ID: {network_id}
        \U0001F6E0 Driver: {driver}
        \U0001F4E1 Scope: {scope}
        \U0001F527 Internal: {internal}

        \U0001F4CA CONFIGURACIÓN IP:
        ├─ Subnet: {subnet}
        ├─ Gateway: {gateway}
        └─ Rango IP: {ip_range}

        \U0001F517 CONTENEDORES ({container_count}):
        """
        
        details_container.mount(Label(info_text.strip(), classes="details-text"))
        
        # Listar contenedores
        if containers:
            for cont_id, cont_info in containers.items():
                cont_name = cont_info.get("Name", cont_id[:12])
                cont_ipv4 = cont_info.get("IPv4Address", "N/A")
                
                cont_label = Label(
                    f"  \U0001F7E2 {cont_name}\n     {cont_ipv4}",
                    classes="container-item"
                )
                details_container.mount(cont_label)
        else:
            details_container.mount(
                Label("  Sin contenedores conectados", classes="empty-message")
            )
    
    def update_containers_select(self) -> None:
        """Actualizar selector de contenedores"""
        select = self.query_one("#select-container", Select)
        select.set_options(self.containers_list)
    
    def update_networks_select(self) -> None:
        """Actualizar selector de redes"""
        select = self.query_one("#select-network", Select)
        options = [(n["ID"], n["Name"]) for n in self.networks_data]
        select.set_options(options)
    
    # ========== EVENTOS DE INTERACCIÓN ==========
    
    def on_click(self, event) -> None:
        """Manejar clic en widgets"""
        if not isinstance(event.widget, NetworkCard):
            return
        
        card = event.widget
        network_name = card.network_data.get("Name", "")
        
        if network_name:
            self.selected_network = network_name
            
            # Resaltar card seleccionada
            for c in self.query(NetworkCard):
                c.remove_class("selected")
            card.add_class("selected")
            
            # Actualizar detalles
            self.update_network_details(network_name)
    
    @on(Input.Changed, "#search-input")
    def on_search_changed(self, event: Input.Changed) -> None:
        """Filtrar redes al escribir en búsqueda"""
        self.update_networks_list()
    
    @on(Button.Pressed)
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Manejar todos los eventos de botones"""
        button_id = event.button.id
        
        # Navegación
        if button_id == "btn-back":
            self.app.action_show_menu()
        
        # Lista de redes
        elif button_id == "btn-refresh":
            self.notify("\U0001F504 Actualizando redes...", timeout=2)
            self.load_networks()
            self.load_containers()
        
        elif button_id == "btn-new":
            self.query_one("#input-name", Input).value = ""
            self.query_one("#input-name", Input).focus()
        
        elif button_id == "btn-remove":
            self.remove_network()
        
        # Crear red
        elif button_id == "btn-clear-create":
            self.clear_create_form()
        
        elif button_id == "btn-create":
            self.create_network()
        
        # Conectar/Desconectar
        elif button_id == "btn-connect":
            self.connect_container()
        
        elif button_id == "btn-disconnect":
            self.disconnect_container()
        
        # Detalles
        elif button_id == "btn-logs":
            self.notify("Función de logs en desarrollo", timeout=2)
        
        elif button_id == "btn-inspect":
            if self.selected_network:
                self.show_inspect_modal()
        
        # ========== HERRAMIENTAS AVANZADAS ==========
        elif button_id == "btn-ipam":
            self.show_ipam_config()
        
        elif button_id == "btn-topology":
            self.show_topology()
        
        elif button_id == "btn-diagnostic":
            self.show_diagnostic()
        
        elif button_id == "btn-export":
            self.export_networks()
        
        elif button_id == "btn-import":
            self.import_networks()
        
        elif button_id == "btn-docs":
            self.show_docs()
        
        # Búsqueda
        elif button_id == "btn-search":
            self.update_networks_list()
    
    # ========== OPERACIONES DOCKER ==========
    
    def create_network(self) -> None:
        """Crear nueva red Docker"""
        name = self.query_one("#input-name", Input).value.strip()
        driver = self.query_one("#select-driver", Select).value or "bridge"
        
        if not name:
            self.notify("\U000026A0 El nombre es obligatorio", severity="error")
            return
        
        # Validar nombre
        if not name.replace("-", "").replace("_", "").isalnum():
            self.notify("\U000026A0 Nombre inválido (solo letras, números, - y _)", severity="error")
            return
        
        try:
            result = subprocess.run(
                ["docker", "network", "create", "--driver", driver, name],
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=15
            )
            
            if result.returncode == 0:
                self.notify(f"\U00002705 Red '{name}' creada exitosamente", severity="success")
                self.clear_create_form()
                self.load_networks()
            else:
                error = result.stderr.strip()
                self.notify(f"\U0000274C Error: {error}", severity="error")
        
        except Exception as e:
            self.notify(f"\U0000274C Error: {str(e)}", severity="error")
    
    def remove_network(self) -> None:
        """Eliminar red seleccionada"""
        if not self.selected_network:
            self.notify("\U000026A0 Selecciona una red primero", severity="warning")
            return
        
        # Proteger redes del sistema
        if self.selected_network in ["bridge", "host", "none"]:
            self.notify("\U0001F6AB No se pueden eliminar redes del sistema", severity="error")
            return
        
        try:
            result = subprocess.run(
                ["docker", "network", "rm", self.selected_network],
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=15
            )
            
            if result.returncode == 0:
                self.notify(f"\U00002705 Red '{self.selected_network}' eliminada", severity="success")
                self.selected_network = ""
                self.load_networks()
                
                # Limpiar detalles
                details = self.query_one("#details-container", Container)
                details.remove_children()
                details.mount(Label("Selecciona una red", classes="empty-message"))
            else:
                error = result.stderr.strip()
                self.notify(f"\U0000274C Error: {error}", severity="error")
        
        except Exception as e:
            self.notify(f"\U0000274C Error: {str(e)}", severity="error")
    
    def connect_container(self) -> None:
        """Conectar contenedor a red"""
        container_id = self.query_one("#select-container", Select).value
        network_id = self.query_one("#select-network", Select).value
        alias = self.query_one("#input-alias", Input).value.strip()
        
        if not container_id or not network_id:
            self.notify("\U000026A0 Selecciona contenedor y red", severity="warning")
            return
        
        try:
            cmd = ["docker", "network", "connect"]
            if alias:
                cmd.extend(["--alias", alias])
            cmd.extend([network_id, container_id])
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=15
            )
            
            if result.returncode == 0:
                self.notify("\U00002705 Contenedor conectado exitosamente", severity="success")
                self.load_networks()
            else:
                error = result.stderr.strip()
                self.notify(f"\U0000274C Error: {error}", severity="error")
        
        except Exception as e:
            self.notify(f"\U0000274C Error: {str(e)}", severity="error")
    
    def disconnect_container(self) -> None:
        """Desconectar contenedor de red"""
        container_id = self.query_one("#select-container", Select).value
        network_id = self.query_one("#select-network", Select).value
        
        if not container_id or not network_id:
            self.notify("\U000026A0 Selecciona contenedor y red", severity="warning")
            return
        
        try:
            result = subprocess.run(
                ["docker", "network", "disconnect", network_id, container_id],
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=15
            )
            
            if result.returncode == 0:
                self.notify("\U00002705 Contenedor desconectado exitosamente", severity="success")
                self.load_networks()
            else:
                error = result.stderr.strip()
                self.notify(f"\U0000274C Error: {error}", severity="error")
        
        except Exception as e:
            self.notify(f"\U0000274C Error: {str(e)}", severity="error")
    
    # ========== HERRAMIENTAS AVANZADAS - IMPLEMENTACIÓN ==========
    
    def show_ipam_config(self) -> None:
        """Mostrar modal de configuración IPAM"""
        def handle_ipam_result(config):
            if config:
                self._create_ipam_network(config)
        
        self.app.push_screen(IPAMConfigModal(self.selected_network), handle_ipam_result)
    
    def _create_ipam_network(self, config: Dict) -> None:
        """Crear red con configuración IPAM personalizada"""
        try:
            cmd = [
                "docker", "network", "create",
                "--driver", config["driver"],
                "--subnet", config["subnet"]
            ]
            
            if config["gateway"]:
                cmd.extend(["--gateway", config["gateway"]])
            
            if config["ip_range"]:
                cmd.extend(["--ip-range", config["ip_range"]])
            
            if config["ipam_driver"] != "default":
                cmd.extend(["--ipam-driver", config["ipam_driver"]])
            
            cmd.append(config["name"])
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=15
            )
            
            if result.returncode == 0:
                self.notify(f"\U00002705 Red '{config['name']}' creada con IPAM personalizado", severity="success")
                self.load_networks()
            else:
                error = result.stderr.strip()
                self.notify(f"\U0000274C Error: {error}", severity="error")
        
        except Exception as e:
            self.notify(f"\U0000274C Error: {str(e)}", severity="error")
    
    def show_topology(self) -> None:
        """Mostrar modal con topología de red"""
        self.app.push_screen(TopologyModal(self.networks_data))
    
    def show_diagnostic(self) -> None:
        """Mostrar modal de diagnóstico de red"""
        self.app.push_screen(DiagnosticModal(self.networks_data, self.containers_list))
    
    def export_networks(self) -> None:
        """Mostrar modal para exportar configuración"""
        def handle_export_result(filepath):
            if filepath:
                self.notify(f"\U00002705 Configuración guardada", severity="success")
        
        self.app.push_screen(ExportNetworksModal(self.networks_data), handle_export_result)
    
    def import_networks(self) -> None:
        """Mostrar modal para importar configuración"""
        def handle_import_complete(result):
            self.load_networks()
        
        self.app.push_screen(ImportNetworksModal(), handle_import_complete)
    
    def show_docs(self) -> None:
        """Mostrar modal con documentación"""
        self.app.push_screen(DocsModal())
    
    # ========== UTILIDADES ==========
    
    def clear_create_form(self) -> None:
        """Limpiar formulario de creación"""
        self.query_one("#input-name", Input).value = ""
        self.query_one("#select-driver", Select).clear()
        self.notify("\U0001F5D1 Formulario limpiado", timeout=2)
    

    # ========== ACTION HANDLERS PARA BINDINGS ==========
    
    def action_refresh(self) -> None:
        """Acción: Actualizar lista de redes"""
        self.load_networks()
        self.notify("\U0001F504 Actualizando redes...", timeout=2)
    
    def action_new_network(self) -> None:
        """Acción: Crear nueva red"""
        # Enfocar el input de nombre
        name_input = self.query_one("#input-name", Input)
        name_input.focus()
        self.notify("\U00002795 Completa el formulario para crear una red", timeout=2)
    
    def action_delete_network(self) -> None:
        """Acción: Eliminar red seleccionada"""
        self.remove_network()
    
    def action_show_ipam(self) -> None:
        """Acción: Mostrar configuración IPAM"""
        self.show_ipam_config()
    
    def action_show_topology(self) -> None:
        """Acción: Mostrar topología de redes"""
        self.show_topology()
    
    def action_connect_container(self) -> None:
        """Acción: Conectar contenedor"""
        self.connect_container()
    
    def action_disconnect_container(self) -> None:
        """Acción: Desconectar contenedor"""
        self.disconnect_container()
    
    def action_export_config(self) -> None:
        """Acción: Exportar configuración"""
        self.export_networks()
    
    def action_import_config(self) -> None:
        """Acción: Importar configuración"""
        self.import_networks()
    
    def action_show_diagnostic(self) -> None:
        """Acción: Mostrar diagnóstico"""
        self.show_diagnostic()
    
    def action_show_docs(self) -> None:
        """Acción: Mostrar documentación"""
        self.show_docs()
    
    def action_back(self) -> None:
        """Acción: Volver al menú principal"""
        self.app.action_show_menu()

    def show_inspect_modal(self) -> None:
        """Mostrar modal con inspect completo"""
        if not self.selected_network:
            return
        
        details = self.get_network_details(self.selected_network)
        if details:
            json_str = json.dumps(details, indent=2, ensure_ascii=False)
            self.notify(f"Inspect guardado (función modal en desarrollo)", timeout=3)