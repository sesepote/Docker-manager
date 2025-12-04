"""
Módulo de Seguridad - Docker Manager Pro
Reescrito desde cero para máxima eficiencia
"""
from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Grid, VerticalScroll
from textual.widgets import Button, Label, Static, DataTable, LoadingIndicator, ProgressBar, RichLog, Footer
from textual.screen import Screen
from textual.reactive import reactive
from textual.binding import Binding
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from pathlib import Path
import asyncio
import json
import re
import subprocess
import platform
import urllib.request

from utils.dockerutils import DockerUtils


# ==================== HELPERS ====================

class TrivyHelper:
    """Gestión centralizada de Trivy"""
    
    @staticmethod
    def is_installed() -> bool:
        """Verifica si Trivy está instalado y accesible"""
        try:
            result = subprocess.run(
                ["trivy", "--version"], 
                capture_output=True, 
                timeout=5,
                text=True
            )
            return result.returncode == 0
        except FileNotFoundError:
            return False
        except Exception:
            return False
    
    @staticmethod
    def get_version() -> Optional[str]:
        """Obtiene la versión de Trivy instalada"""
        try:
            result = subprocess.run(
                ["trivy", "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                # Extraer versión (ej: "Version: 0.48.0")
                match = re.search(r'Version:\s*(\d+\.\d+\.\d+)', result.stdout)
                if match:
                    return match.group(1)
            return None
        except:
            return None
    
    @staticmethod
    def scan_image(image: str) -> Optional[Dict]:
        try:
            result = subprocess.run(
                ["trivy", "image", "--format", "json", "--quiet", image],
                capture_output=True, text=True, timeout=60
            )
            return json.loads(result.stdout) if result.returncode == 0 and result.stdout else None
        except:
            return None
    
    @staticmethod
    def update_db() -> Tuple[bool, str]:
        """Actualiza la base de datos de Trivy con feedback detallado"""
        try:
            result = subprocess.run(
                ["trivy", "image", "--download-db-only"],
                capture_output=True,
                text=True,
                timeout=120
            )
            if result.returncode == 0:
                return True, "Base de datos actualizada correctamente"
            else:
                error_msg = result.stderr if result.stderr else "Error desconocido"
                return False, f"Error: {error_msg[:200]}"
        except subprocess.TimeoutExpired:
            return False, "Timeout: La descarga tardó demasiado"
        except Exception as e:
            return False, f"Error: {str(e)}"
    
    @staticmethod
    def install() -> Tuple[bool, str]:
        """Instala Trivy según el sistema operativo con feedback detallado"""
        system = platform.system().lower()
        
        try:
            if system == "linux":
                # Instalar en Linux usando apt
                result = subprocess.run(
                    ["sudo", "apt-get", "install", "-y", "trivy"],
                    capture_output=True,
                    text=True,
                    timeout=120
                )
                if result.returncode == 0:
                    return True, "Trivy instalado correctamente en Linux"
                else:
                    return False, f"Error en instalación: {result.stderr[:200]}"
                    
            elif system == "darwin":
                # Instalar en macOS usando Homebrew
                result = subprocess.run(
                    ["brew", "install", "trivy"],
                    capture_output=True,
                    text=True,
                    timeout=120
                )
                if result.returncode == 0:
                    return True, "Trivy instalado correctamente en macOS"
                else:
                    return False, f"Error en instalación: {result.stderr[:200]}"
                    
            elif system == "windows":
                return False, "Windows requiere instalación manual desde GitHub"
                
            else:
                return False, f"Sistema operativo no soportado: {system}"
                
        except FileNotFoundError as e:
            if system == "linux":
                return False, "apt-get no encontrado. ¿Es una distribución basada en Debian/Ubuntu?"
            elif system == "darwin":
                return False, "Homebrew no encontrado. Instale desde https://brew.sh"
            else:
                return False, f"Comando no encontrado: {str(e)}"
                
        except subprocess.TimeoutExpired:
            return False, "Timeout: La instalación tardó demasiado"
            
        except Exception as e:
            return False, f"Error inesperado: {str(e)}"
    
    @staticmethod
    def get_install_instructions() -> str:
        """Obtiene instrucciones de instalación según el sistema operativo"""
        system = platform.system().lower()
        
        if system == "linux":
            return """Linux (Debian/Ubuntu):
1. sudo apt-get update
2. sudo apt-get install -y wget apt-transport-https gnupg lsb-release
3. wget -qO - https://aquasecurity.github.io/trivy-repo/deb/public.key | sudo apt-key add -
4. echo deb https://aquasecurity.github.io/trivy-repo/deb $(lsb_release -sc) main | sudo tee -a /etc/apt/sources.list.d/trivy.list
5. sudo apt-get update
6. sudo apt-get install -y trivy"""
        
        elif system == "darwin":
            return """macOS (Homebrew):
1. brew install trivy

macOS (Manual):
1. Descargar desde: https://github.com/aquasecurity/trivy/releases
2. Extraer y mover a /usr/local/bin/"""
        
        elif system == "windows":
            return """Windows:
1. Descargar desde: https://github.com/aquasecurity/trivy/releases
2. Descargar el archivo trivy_X.X.X_Windows-64bit.zip
3. Extraer y agregar al PATH del sistema
4. Alternativamente, usar WSL2 con Docker Desktop"""
        
        else:
            return f"Sistema {system} no reconocido. Visite: https://aquasecurity.github.io/trivy/"


class CVEHelper:
    """Consultas a NIST CVE Database - Base oficial actualizada"""
    BASE_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
    API_KEY = None  # Opcional: Agregar API key para mayor límite de requests
    
    @staticmethod
    def get_recent(keyword: str, days: int = 7) -> List[Dict]:
        """
        Obtiene CVEs recientes desde la base de datos oficial de NIST
        Base de datos actualizada diariamente
        """
        try:
            start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%dT00:00:00.000")
            end = datetime.now().strftime("%Y-%m-%dT23:59:59.999")
            
            # Construir URL con parámetros
            url = f"{CVEHelper.BASE_URL}?keywordSearch={keyword}&pubStartDate={start}&pubEndDate={end}"
            
            # Crear request con headers apropiados
            req = urllib.request.Request(url)
            req.add_header('User-Agent', 'DockerManagerPro/2.0')
            
            if CVEHelper.API_KEY:
                req.add_header('apiKey', CVEHelper.API_KEY)
            
            # Realizar request con timeout
            with urllib.request.urlopen(req, timeout=15) as response:
                data = json.loads(response.read().decode())
                
                # Procesar vulnerabilidades
                vulnerabilities = []
                for v in data.get("vulnerabilities", [])[:15]:  # Aumentado a 15
                    cve_data = v.get("cve", {})
                    
                    # Extraer información relevante
                    cve_id = cve_data.get("id", "Unknown")
                    descriptions = cve_data.get("descriptions", [{}])
                    description = descriptions[0].get("value", "No description") if descriptions else "No description"
                    published = cve_data.get("published", "Unknown")
                    
                    # Extraer severidad si está disponible
                    metrics = cve_data.get("metrics", {})
                    severity = "Unknown"
                    score = 0.0
                    
                    # Intentar obtener CVSS v3.1, v3.0, o v2.0 en ese orden
                    for metric_version in ["cvssMetricV31", "cvssMetricV30", "cvssMetricV2"]:
                        if metric_version in metrics and metrics[metric_version]:
                            cvss_data = metrics[metric_version][0].get("cvssData", {})
                            severity = cvss_data.get("baseSeverity", severity)
                            score = cvss_data.get("baseScore", score)
                            break
                    
                    vulnerabilities.append({
                        "id": cve_id,
                        "description": description[:250],  # Limitar longitud
                        "published": published,
                        "severity": severity,
                        "score": score
                    })
                
                return vulnerabilities
                
        except urllib.error.HTTPError as e:
            # Error HTTP específico
            print(f"HTTP Error {e.code}: {e.reason}")
            return []
        except urllib.error.URLError as e:
            # Error de conexión
            print(f"Connection Error: {e.reason}")
            return []
        except Exception as e:
            # Otros errores
            print(f"Error fetching CVEs: {str(e)}")
            return []


class DockerInspector:
    """Inspector de Docker unificado con verificaciones de seguridad"""
    
    @staticmethod
    def inspect(resource_type: str, resource_id: str) -> Optional[Dict]:
        try:
            cmd = ["docker", resource_type, "inspect", resource_id] if resource_type != "container" else ["docker", "inspect", resource_id]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            return json.loads(result.stdout)[0] if result.returncode == 0 and result.stdout else None
        except:
            return None


# ==================== WIDGET REUTILIZABLE ====================

class SecurityMetric(Static):
    """Métrica de seguridad con colores"""
    
    def __init__(self, title: str, value: str = "0", status: str = "normal", **kwargs):
        super().__init__(**kwargs)
        self.border_title = title
        self.update_metric(value, status)
    
    def update_metric(self, value: str, status: str = "normal"):
        colors = {"good": "green", "warning": "yellow", "critical": "red", "normal": "white"}
        self.update(f"[{colors.get(status, 'white')}]{value}[/]")


# ==================== PANELES ====================

class VulnerabilityPanel(Container):
    """Panel de escaneo de vulnerabilidades"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cache = {}
        self.trivy_available = TrivyHelper.is_installed()
    
    def compose(self) -> ComposeResult:
        with Container(classes="security-panel"):
            yield Label("\U0001F50D VULNERABILIDADES", classes="sec-panel-title")
            
            # Estado de Trivy con versión
            trivy_version = TrivyHelper.get_version() if self.trivy_available else None
            if trivy_version:
                status = f"\u2705 Trivy v{trivy_version} instalado"
            else:
                status = "\u26A0  Trivy no disponible"
            yield Label(status, id="trivy-status")
            
            with Horizontal(classes="controls"):
                yield Button("\U0001F4CA Escanear", id="scan-images", classes="btn-primary")
                yield Button("\U0001F504 Actualizar DB", id="update-db", classes="btn-secondary")
                yield Button("\U0001F4BE Instalar Trivy", id="install-trivy", classes="btn-success")
            
            table = DataTable(id="vuln-table", classes="data-table")
            table.cursor_type = "row"
            table.zebra_stripes = True
            yield table
            
            yield RichLog(id="vuln-log", classes="log")
    
    def on_mount(self):
        table = self.query_one("#vuln-table", DataTable)
        table.add_columns("Imagen", "\U0001F6A8 Críticas", "\u26A0  Altas", "Medias", "Bajas", "Estado")
    
    def log(self, msg: str, level: str = "info"):
        """Log mejorado con timestamp y formato consistente"""
        log = self.query_one("#vuln-log", RichLog)
        styles = {
            "error": "bold red",
            "warning": "bold yellow",
            "success": "bold green",
            "info": "cyan"
        }
        timestamp = datetime.now().strftime("%H:%M:%S")
        log.write(f"[dim]{timestamp}[/] [{styles[level]}]{msg}[/]")
    
    async def scan_image(self, image: str) -> Dict:
        if image in self.cache:
            self.log(f"\u2713 Caché: {image}", "info")
            return self.cache[image]
        
        result = {"image": image, "critical": 0, "high": 0, "medium": 0, "low": 0, "cves": []}
        
        if self.trivy_available:
            self.log(f"\U0001F50E Escaneando {image} con Trivy...", "info")
            data = TrivyHelper.scan_image(image)
            if data:
                for item in data.get("Results", []):
                    for vuln in item.get("Vulnerabilities", []):
                        sev = vuln.get("Severity", "").upper()
                        if sev == "CRITICAL":
                            result["critical"] += 1
                        elif sev == "HIGH":
                            result["high"] += 1
                        elif sev == "MEDIUM":
                            result["medium"] += 1
                        elif sev == "LOW":
                            result["low"] += 1
                
                total = result["critical"] + result["high"] + result["medium"] + result["low"]
                self.log(f"\u2713 {image}: {total} vulnerabilidades encontradas", "success")
                self.cache[image] = result
                return result
            else:
                self.log(f"\u26A0  No se pudo escanear {image} con Trivy", "warning")
        else:
            self.log("\u26A0  Trivy no disponible, intentando Docker Scout...", "warning")
        
        # Fallback: Docker Scout
        try:
            proc = subprocess.run(["docker", "scout", "quickview", image], 
                                capture_output=True, text=True, timeout=15)
            
            if proc.returncode == 0:
                output = proc.stdout
                critical = len(re.findall(r'C\s+\d+', output))
                high = len(re.findall(r'H\s+\d+', output))
                medium = len(re.findall(r'M\s+\d+', output))
                low = len(re.findall(r'L\s+\d+', output))
                
                result.update({"critical": critical, "high": high, "medium": medium, "low": low})
                self.log(f"\u2713 {image}: Escaneado con Docker Scout", "success")
                self.cache[image] = result
                return result
            else:
                self.log(f"\u274C Error: No se pudo escanear {image}", "error")
        except:
            self.log(f"\u274C Error: Falló Docker Scout para {image}", "error")
        
        return result
    
    def update_table(self, results: List[Dict]):
        table = self.query_one("#vuln-table", DataTable)
        table.clear()
        for r in results:
            status = "\U0001F6A8" if r["critical"] > 0 else "\u2705" if r["critical"] + r["high"] == 0 else "\u26A0 "
            table.add_row(r["image"], str(r["critical"]), str(r["high"]), 
                         str(r["medium"]), str(r["low"]), status)


class CVEPanel(Container):
    """Panel de CVEs recientes con base de datos NIST oficial"""
    
    def compose(self) -> ComposeResult:
        with Container(classes="security-panel"):
            yield Label("\U0001F4CB CVEs RECIENTES (NIST)", classes="sec-panel-title")
            
            yield Label("Base de datos: National Vulnerability Database (NVD)", id="cve-source")
            
            with Horizontal(classes="controls"):
                yield Button("\U0001F433 Docker", id="cve-docker", classes="btn-primary")
                yield Button("\u2638 Kubernetes", id="cve-k8s", classes="btn-secondary")
            
            table = DataTable(id="cve-table", classes="data-table")
            table.cursor_type = "row"
            table.zebra_stripes = True
            yield table
    
    def on_mount(self):
        table = self.query_one("#cve-table", DataTable)
        table.add_columns("CVE ID", "Severidad", "Score", "Publicado", "Descripción")
    
    def update_table(self, cves: List[Dict]):
        table = self.query_one("#cve-table", DataTable)
        table.clear()
        
        for cve in cves:
            # Formatear fecha
            date_str = cve.get("published", "Unknown")
            try:
                date = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                date = date.strftime("%Y-%m-%d")
            except:
                date = date_str[:10] if len(date_str) >= 10 else date_str
            
            # Obtener severidad y score
            severity = cve.get("severity", "Unknown")
            score = cve.get("score", 0.0)
            
            # Color según severidad
            severity_display = severity
            if severity in ["CRITICAL", "HIGH"]:
                severity_display = f"[red]{severity}[/]"
            elif severity == "MEDIUM":
                severity_display = f"[yellow]{severity}[/]"
            else:
                severity_display = f"[green]{severity}[/]"
            
            table.add_row(
                cve["id"],
                severity_display,
                f"{score:.1f}" if score > 0 else "N/A",
                date,
                cve["description"][:80] + "..." if len(cve["description"]) > 80 else cve["description"]
            )


class AuditorPanel(Container):
    """Panel de auditoría de contenedores con verificaciones de seguridad actualizadas"""
    
    def compose(self) -> ComposeResult:
        with Container(classes="security-panel"):
            yield Label("\U0001F50E AUDITORÍA DE CONTENEDORES", classes="sec-panel-title")
            
            with Horizontal(classes="controls"):
                yield Button("\U0001F4CB Auditar", id="audit-containers", classes="btn-primary")
            
            table = DataTable(id="audit-table", classes="data-table")
            table.cursor_type = "row"
            table.zebra_stripes = True
            yield table
    
    def on_mount(self):
        table = self.query_one("#audit-table", DataTable)
        table.add_columns("Contenedor", "Privileged", "Root", "Caps", "Readonly", "Score")
    
    def audit_container(self, container_id: str) -> Dict:
        result = {"id": container_id[:12], "privileged": "\u274C", "root": "\u274C", 
                 "caps": 0, "readonly": "\u274C", "score": 50}
        
        data = DockerInspector.inspect("container", container_id)
        if not data:
            return result
        
        hc = data.get("HostConfig", {})
        config = data.get("Config", {})
        
        # Checks de seguridad actualizados
        checks = {
            "privileged": not hc.get("Privileged", False),
            "root": config.get("User", "") != "",
            "readonly": hc.get("ReadonlyRootfs", False),
            "no_new_privs": hc.get("SecurityOpt", []) and "no-new-privileges" in str(hc.get("SecurityOpt")),
        }
        
        # Capabilities
        caps = hc.get("CapAdd", []) or []
        result["caps"] = len(caps)
        
        # Calcular score mejorado
        score = 0
        if checks["privileged"]:
            score += 30
            result["privileged"] = "\u2705"
        
        if checks["root"]:
            score += 25
            result["root"] = "\u2705"
        
        if checks["readonly"]:
            score += 20
            result["readonly"] = "\u2705"
        
        if checks["no_new_privs"]:
            score += 15
        
        if result["caps"] == 0:
            score += 10
        
        result["score"] = min(score, 100)
        return result
    
    def update_table(self, results: List[Dict]):
        table = self.query_one("#audit-table", DataTable)
        table.clear()
        for r in results:
            table.add_row(r["id"], r["privileged"], r["root"], 
                         str(r["caps"]), r["readonly"], f"{r['score']}/100")


class DockerfilePanel(Container):
    """Panel de análisis de Dockerfiles"""
    
    def compose(self) -> ComposeResult:
        with Container(classes="security-panel"):
            yield Label("\U0001F4C4 ANÁLISIS DE DOCKERFILES", classes="sec-panel-title")
            
            with Horizontal(classes="controls"):
                yield Button("\U0001F50D Analizar", id="analyze-dockerfiles", classes="btn-primary")
            
            yield Static("Análisis de mejores prácticas en Dockerfiles", id="dockerfile-result", classes="result")


class NetworkPanel(Container):
    """Panel de análisis de redes con verificaciones de seguridad actualizadas"""
    
    def compose(self) -> ComposeResult:
        with Container(classes="security-panel"):
            yield Label("\U0001F310 ANÁLISIS DE REDES", classes="sec-panel-title")
            
            with Horizontal(classes="controls"):
                yield Button("\U0001F4E1 Analizar", id="analyze-networks", classes="btn-primary")
            
            table = DataTable(id="network-table", classes="data-table")
            table.cursor_type = "row"
            table.zebra_stripes = True
            yield table
    
    def on_mount(self):
        table = self.query_one("#network-table", DataTable)
        table.add_columns("Red", "Driver", "Scope", "Contenedores", "Estado")
    
    def analyze_networks(self) -> List[Dict]:
        """Análisis actualizado de redes Docker"""
        networks = []
        try:
            result = subprocess.run(
                ["docker", "network", "ls", "--format", "{{json .}}"],
                capture_output=True, text=True, timeout=10
            )
            
            if result.returncode == 0:
                for line in result.stdout.strip().split('\n'):
                    if line:
                        try:
                            net = json.loads(line)
                            # Inspeccionar red para obtener más detalles
                            inspect_result = subprocess.run(
                                ["docker", "network", "inspect", net["ID"]],
                                capture_output=True, text=True, timeout=5
                            )
                            
                            if inspect_result.returncode == 0:
                                inspect_data = json.loads(inspect_result.stdout)[0]
                                containers = len(inspect_data.get("Containers", {}))
                                
                                # Estado de seguridad
                                status = "\u2705"
                                if net["Driver"] == "host":
                                    status = "\u26A0 "  # Host network menos seguro
                                elif net["Driver"] == "none":
                                    status = "\u2705"  # Ninguna red es seguro
                                
                                networks.append({
                                    "name": net["Name"],
                                    "driver": net["Driver"],
                                    "scope": net["Scope"],
                                    "containers": containers,
                                    "status": status
                                })
                        except:
                            continue
        except:
            pass
        
        return networks
    
    def update_table(self, results: List[Dict]):
        table = self.query_one("#network-table", DataTable)
        table.clear()
        for r in results:
            table.add_row(r["name"], r["driver"], r["scope"], 
                         str(r["containers"]), r["status"])


class CompliancePanel(Container):
    """Panel de compliance CIS con visualización mejorada"""
    
    def compose(self) -> ComposeResult:
        with Container(classes="security-panel cis"):
            yield Label("\U0001F4CB COMPLIANCE CIS", classes="sec-panel-title")
            
            with Horizontal(classes="controls"):
                yield Button("\U0001F50D Verificar", id="check-compliance", classes="btn-primary")
            
            # Grid de métricas con títulos descriptivos
            with Grid(classes="compliance-grid"):
                yield Static("Total\n0/8", id="comp-total", classes="metric")
                yield Static("Pasadas\n\u2705 0", id="comp-pass", classes="metric")
                yield Static("Falladas\n\u274C 0", id="comp-fail", classes="metric")
                yield Static("Score\n0%", id="comp-score", classes="metric")
            
            # Tabla de resultados
            table = DataTable(id="compliance-table", classes="data-table")
            table.cursor_type = "row"
            table.zebra_stripes = True
            yield table
            
            # Log de detalles
            yield RichLog(id="compliance-log", classes="log")
    
    def on_mount(self):
        table = self.query_one("#compliance-table", DataTable)
        table.add_columns("Verificación", "Estado", "Severidad")
    
    def check(self) -> Tuple[int, int, List[Tuple[str, str]]]:
        """Verificaciones de compliance actualizadas según CIS Docker Benchmark"""
        passed = 0
        total = 8
        issues = []
        
        log = self.query_one("#compliance-log", RichLog)
        log.clear()
        log.write("[bold cyan]Iniciando verificación de compliance CIS...[/]")
        
        # 1. Docker version
        log.write("\n[yellow]1. Verificando versión de Docker...[/]")
        info = DockerUtils.docker_info()
        if info and any(info.get("ServerVersion", "").startswith(v) for v in ["20.", "21.", "22.", "23.", "24.", "25.", "26."]):
            passed += 1
            log.write("[green]\u2705 Versión de Docker actualizada[/]")
        else:
            issues.append(("Docker desactualizado o no detectado", "Medium"))
            log.write("[red]\u274C Docker desactualizado o no detectado[/]")
        
        containers = DockerUtils.get_containers(all_containers=True)
        
        # 2. Contenedores privilegiados
        log.write("\n[yellow]2. Verificando contenedores privilegiados...[/]")
        priv = 0
        for c in containers[:10]:
            try:
                result = subprocess.run(["docker", "inspect", c.get("ID", ""), "--format", "{{.HostConfig.Privileged}}"],
                                      capture_output=True, text=True, timeout=2)
                if result.stdout.strip() == "true":
                    priv += 1
            except:
                pass
        if priv == 0:
            passed += 1
            log.write("[green]\u2705 No hay contenedores privilegiados[/]")
        else:
            issues.append((f"{priv} contenedores privilegiados", "High"))
            log.write(f"[red]\u274C Encontrados {priv} contenedores privilegiados[/]")
        
        # 3. Logging driver
        log.write("\n[yellow]3. Verificando logging driver...[/]")
        try:
            result = subprocess.run(["docker", "info", "--format", "{{.LoggingDriver}}"],
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0 and result.stdout.strip() != "none":
                passed += 1
                log.write(f"[green]\u2705 Logging driver configurado: {result.stdout.strip()}[/]")
            else:
                issues.append(("Logging driver no configurado", "Medium"))
                log.write("[red]\u274C Logging driver no configurado[/]")
        except:
            issues.append(("Error verificando logging driver", "Medium"))
            log.write("[red]\u274C Error verificando logging driver[/]")
        
        # 4. Namespaces del host
        log.write("\n[yellow]4. Verificando namespaces compartidos...[/]")
        host_ns = 0
        for c in containers[:10]:
            try:
                result = subprocess.run(["docker", "inspect", c.get("ID", ""), "--format", 
                                       "{{.HostConfig.PidMode}}{{.HostConfig.NetworkMode}}"],
                                      capture_output=True, text=True, timeout=2)
                if "host" in result.stdout:
                    host_ns += 1
            except:
                pass
        if host_ns == 0:
            passed += 1
            log.write("[green]\u2705 No hay contenedores compartiendo namespaces[/]")
        else:
            issues.append((f"{host_ns} contenedores comparten namespaces del host", "High"))
            log.write(f"[red]\u274C {host_ns} contenedores comparten namespaces del host[/]")
        
        # 5. Tags de imágenes
        log.write("\n[yellow]5. Verificando tags de imágenes...[/]")
        images = DockerUtils.get_images()
        latest = sum(1 for i in images if i.get("Tag", "") in ["latest", "<none>"])
        if latest == 0:
            passed += 1
            log.write("[green]\u2705 No hay imágenes con tag :latest[/]")
        else:
            issues.append((f"{latest} imágenes con tag :latest o sin tag", "Low"))
            log.write(f"[yellow]\u26A0  {latest} imágenes con tag :latest o sin tag[/]")
        
        # 6. Límites de recursos
        log.write("\n[yellow]6. Verificando límites de recursos...[/]")
        unlim = 0
        for c in containers[:10]:
            try:
                result = subprocess.run(["docker", "inspect", c.get("ID", ""), "--format", "{{.HostConfig.Memory}}"],
                                      capture_output=True, text=True, timeout=2)
                if result.stdout.strip() == "0":
                    unlim += 1
            except:
                pass
        if unlim < len(containers) // 2:
            passed += 1
            log.write("[green]\u2705 La mayoría de contenedores tienen límites de memoria[/]")
        else:
            issues.append((f"{unlim} contenedores sin límites de memoria", "Medium"))
            log.write(f"[yellow]\u26A0  {unlim} contenedores sin límites de memoria[/]")
        
        # 7. Content Trust
        log.write("\n[yellow]7. Verificando Docker Content Trust...[/]")
        import os
        if os.environ.get("DOCKER_CONTENT_TRUST") == "1":
            passed += 1
            log.write("[green]\u2705 Docker Content Trust habilitado[/]")
        else:
            issues.append(("Content Trust deshabilitado", "Low"))
            log.write("[yellow]\u26A0  Docker Content Trust deshabilitado[/]")
        
        # 8. Health checks
        log.write("\n[yellow]8. Verificando health checks...[/]")
        no_health = 0
        for c in containers[:10]:
            try:
                result = subprocess.run(["docker", "inspect", c.get("ID", ""), "--format", "{{.State.Health.Status}}"],
                                      capture_output=True, text=True, timeout=2)
                if not result.stdout.strip():
                    no_health += 1
            except:
                pass
        if no_health < len(containers) // 2:
            passed += 1
            log.write("[green]\u2705 La mayoría de contenedores tienen health checks[/]")
        else:
            issues.append((f"{no_health} contenedores sin health checks", "Low"))
            log.write(f"[yellow]\u26A0  {no_health} contenedores sin health checks[/]")
        
        log.write(f"\n[bold cyan]Verificación completada: {passed}/{total} checks pasados[/]")
        
        return passed, total, issues
    
    def update_display(self, passed: int, total: int, issues: List[Tuple[str, str]]):
        """Actualiza la visualización de métricas y tabla"""
        # Actualizar métricas con formato mejorado
        self.query_one("#comp-total", Static).update(f"Total\n{passed}/{total}")
        self.query_one("#comp-pass", Static).update(f"Pasadas\n\u2705 {passed}")
        self.query_one("#comp-fail", Static).update(f"Falladas\n\u274C {total - passed}")
        
        # Score con indicador visual
        score = (passed / total * 100) if total > 0 else 0
        icon = "\u2705" if score >= 80 else "\u26A0 " if score >= 60 else "\U0001F6A8"
        self.query_one("#comp-score", Static).update(f"Score\n{icon} {score:.0f}%")
        
        # Actualizar tabla
        table = self.query_one("#compliance-table", DataTable)
        table.clear()
        for issue, sev in issues:
            # Color según severidad
            status_icon = "\u274C"
            if sev == "High":
                sev_display = f"[red]{sev}[/]"
            elif sev == "Medium":
                sev_display = f"[yellow]{sev}[/]"
            else:
                sev_display = f"[cyan]{sev}[/]"
            
            table.add_row(issue, status_icon, sev_display)


# ==================== GENERADOR DE REPORTES ====================

class ReportGenerator:
    @staticmethod
    def generate(vuln_results, audit_results, compliance_data, cve_data, network_data) -> str:
        report = ["=" * 80, "REPORTE DE SEGURIDAD - DOCKER MANAGER PRO", "=" * 80,
                 f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ""]
        
        # Resumen
        total_vulns = sum(r["critical"] + r["high"] + r["medium"] for r in vuln_results)
        critical_vulns = sum(r["critical"] for r in vuln_results)
        avg_audit = sum(r["score"] for r in audit_results) / len(audit_results) if audit_results else 0
        
        report.extend([
            "RESUMEN EJECUTIVO", "=" * 80,
            f"Imágenes escaneadas: {len(vuln_results)}",
            f"Vulnerabilidades totales: {total_vulns} (\U0001F6A8 {critical_vulns} críticas)",
            f"Contenedores auditados: {len(audit_results)}",
            f"Score promedio de auditoría: {avg_audit:.1f}/100"
        ])
        
        if compliance_data:
            passed, total, _ = compliance_data
            report.append(f"Compliance CIS: {passed}/{total} verificaciones ({(passed/total*100):.0f}%)")
        
        report.append("")
        
        # Vulnerabilidades
        if vuln_results:
            report.extend(["\nVULNERABILIDADES POR IMAGEN", "=" * 80])
            for v in vuln_results:
                report.append(f"\n{v['image']}:")
                report.append(f"  \U0001F6A8 Críticas: {v['critical']}")
                report.append(f"  \u26A0  Altas: {v['high']}")
                report.append(f"  \U0001F7E1 Medias: {v['medium']}")
                report.append(f"  \U0001F7E2 Bajas: {v['low']}")
        
        # Auditoría
        if audit_results:
            report.extend(["\nAUDITORÍA DE CONTENEDORES", "=" * 80])
            for a in audit_results:
                report.append(f"\nContenedor {a['id']}:")
                report.append(f"  Score: {a['score']}/100")
                report.append(f"  Privilegiado: {a['privileged']}")
                report.append(f"  Usuario root: {a['root']}")
                report.append(f"  Capabilities: {a['caps']}")
                report.append(f"  Readonly: {a['readonly']}")
        
        # Compliance
        if compliance_data:
            passed, total, issues = compliance_data
            report.extend(["\nCOMPLIANCE CIS DOCKER BENCHMARK", "=" * 80, 
                          f"Verificaciones pasadas: {passed}/{total} ({(passed/total*100):.0f}%)"])
            if issues:
                report.append("\nProblemas encontrados:")
                for issue, sev in issues:
                    report.append(f"  [{sev}] {issue}")
        
        # CVEs
        if cve_data:
            report.extend(["\nCVEs RECIENTES (NIST NVD)", "=" * 80])
            for cve in cve_data[:10]:
                severity = cve.get("severity", "Unknown")
                score = cve.get("score", 0)
                report.append(f"\n{cve['id']} - {severity} (Score: {score})")
                report.append(f"  {cve['description'][:150]}...")
        
        # Redes
        if network_data:
            report.extend(["\nANÁLISIS DE REDES", "=" * 80])
            for net in network_data:
                report.append(f"\n{net['name']}:")
                report.append(f"  Driver: {net['driver']}")
                report.append(f"  Scope: {net['scope']}")
                report.append(f"  Contenedores: {net['containers']}")
                report.append(f"  Estado: {net['status']}")
        
        report.extend(["", "=" * 80, "FIN DEL REPORTE", "=" * 80])
        return "\n".join(report)


# ==================== PANTALLA PRINCIPAL ====================

class SecurityScreen(Screen):
    CSS_PATH = "../styles/security.tcss"
    
    BINDINGS = [
        Binding("r", "refresh", "Actualizar"),
        Binding("s", "scan_all", "Escanear todo"),
        Binding("v", "scan_vulns", "Escanear vulnerabilidades"),
        Binding("a", "audit", "Auditoría"),
        Binding("n", "analyze_networks", "Analizar redes"),
        Binding("c", "check_compliance", "Compliance"),
        Binding("g", "generate_report", "Generar reporte"),
        Binding("u", "update_db", "Actualizar BD Trivy"),
        Binding("escape", "back", "Volver"),
    ]
    
    is_scanning = reactive(False)
    last_scan = reactive("")
    
    # Datos
    vuln_results = []
    audit_results = []
    compliance_data = ()
    cve_data = []
    network_data = []
    
    def compose(self) -> ComposeResult:
        with VerticalScroll(classes="screen-container"):
            yield Label("\U0001F6E1  CENTRO DE SEGURIDAD", classes="screen-title")
            
            # Métricas
            with Container(classes="status-panel"):
                with Grid(classes="status-grid"):
                    yield SecurityMetric("Estado", "Verificando...", id="status")
                    yield SecurityMetric("Vulnerabilidades", "0", id="vulns")
                    yield SecurityMetric("Contenedores", "0", id="containers")
                    yield SecurityMetric("Última Check", "Nunca", id="last-check")
            
            # Controles
            with Horizontal(classes="main-controls"):
                yield Button("\U0001F50D Escanear Todo", id="scan-all", classes="btn-primary")
                yield Button("\U0001F4CA Generar Reporte", id="gen-report", classes="btn-success")
                yield Button("\U0001F504 Actualizar", id="refresh", classes="btn-secondary")
                yield Button("\u2B05 Volver", id="btn-back", classes="btn-back")
            
            # Loading
            with Container(id="loading", classes="hidden"):
                yield LoadingIndicator()
                yield Label("Escaneando...")
                yield ProgressBar(id="progress", total=100)
            
            # Paneles en Grid
            with Grid(classes="panels-grid"):
                yield VulnerabilityPanel(id="vuln-panel")
                yield CVEPanel(id="cve-panel")
                yield AuditorPanel(id="audit-panel")
                yield DockerfilePanel(id="dockerfile-panel")
                yield NetworkPanel(id="network-panel")
                yield CompliancePanel(id="compliance-panel")
                
            with Horizontal(classes="main-controls"):
                yield Button("\U0001F50D Escanear Todo", id="scan-all", classes="btn-primary")
                yield Button("\U0001F4CA Generar Reporte", id="gen-report", classes="btn-success")
                yield Button("\U0001F504 Actualizar", id="refresh", classes="btn-secondary")
                yield Button("\u2B05 Volver", id="btn-back", classes="btn-back")
                
        yield Footer()
    
    async def on_mount(self):
        if not DockerUtils.is_docker_available():
            self.query_one("#status", SecurityMetric).update_metric("Docker no disponible", "critical")
            return
        
        self.set_timer(60, self.auto_update)
        await self.update_metrics()
        await self.load_cves()
    
    async def update_metrics(self):
        containers = DockerUtils.get_containers(all_containers=True)
        running = [c for c in containers if c.get("State") == "running"]
        self.query_one("#containers", SecurityMetric).update_metric(f"{len(running)}/{len(containers)}", "normal")
        if self.last_scan:
            self.query_one("#last-check", SecurityMetric).update_metric(self.last_scan, "normal")
    
    async def load_cves(self):
        cves = CVEHelper.get_recent("docker", 7)
        if cves:
            self.query_one("#cve-panel", CVEPanel).update_table(cves)
            self.cve_data = cves
    
    async def scan_all(self):
        if self.is_scanning:
            return
        
        self.is_scanning = True
        self.query_one("#loading").remove_class("hidden")
        progress = self.query_one("#progress", ProgressBar)
        
        try:
            self.last_scan = datetime.now().strftime("%H:%M:%S")
            
            # Vulnerabilidades
            progress.update(progress=20)
            await self.scan_vulns()
            
            # Auditoría
            progress.update(progress=40)
            await self.audit()
            
            # Redes
            progress.update(progress=60)
            await self.analyze_nets()
            
            # Compliance
            progress.update(progress=80)
            await self.check_comp()
            
            # CVEs
            progress.update(progress=95)
            await self.load_cves()
            
            progress.update(progress=100)
            self.query_one("#status", SecurityMetric).update_metric("Completado", "good")
        finally:
            self.is_scanning = False
            self.query_one("#loading").add_class("hidden")
    
    async def scan_vulns(self):
        images = DockerUtils.get_images()
        panel = self.query_one("#vuln-panel", VulnerabilityPanel)
        results = []
        
        for img in images[:5]:
            name = f"{img.get('Repository', '?')}:{img.get('Tag', '?')}"
            result = await panel.scan_image(name)
            results.append(result)
        
        panel.update_table(results)
        total = sum(r["critical"] + r["high"] + r["medium"] for r in results)
        status = "critical" if total > 10 else "warning" if total > 5 else "good"
        self.query_one("#vulns", SecurityMetric).update_metric(str(total), status)
        self.vuln_results = results
    
    async def audit(self):
        containers = DockerUtils.get_containers(all_containers=True)
        panel = self.query_one("#audit-panel", AuditorPanel)
        results = [panel.audit_container(c.get("ID", "")) for c in containers[:10]]
        panel.update_table(results)
        self.audit_results = results
    
    async def analyze_nets(self):
        panel = self.query_one("#network-panel", NetworkPanel)
        results = panel.analyze_networks()
        panel.update_table(results)
        self.network_data = results
    
    async def check_comp(self):
        panel = self.query_one("#compliance-panel", CompliancePanel)
        passed, total, issues = panel.check()
        panel.update_display(passed, total, issues)
        self.compliance_data = (passed, total, issues)
    
    async def generate_report(self):
        if not self.vuln_results:
            await self.scan_all()
        
        content = ReportGenerator.generate(
            self.vuln_results, self.audit_results,
            self.compliance_data, self.cve_data, self.network_data
        )
        
        Path("security_report.txt").write_text(content, encoding="utf-8")
        self.notify("Reporte guardado en security_report.txt", severity="information")
    
    def auto_update(self):
        if not self.is_scanning:
            asyncio.create_task(self.update_metrics())
    
    async def on_button_pressed(self, event: Button.Pressed):
        handlers = {
            "btn-back": lambda: self.app.action_show_menu(),
            "scan-all": self.scan_all,
            "gen-report": self.generate_report,
            "refresh": self.update_metrics,
            "scan-images": self.scan_vulns,
            "audit-containers": self.audit,
            "analyze-networks": self.analyze_nets,
            "check-compliance": self.check_comp,
            "cve-docker": lambda: asyncio.create_task(self.load_cves()),
            "cve-k8s": lambda: asyncio.create_task(self._load_k8s()),
            "update-db": lambda: asyncio.create_task(self._update_db()),
            "install-trivy": lambda: asyncio.create_task(self._install_trivy()),
        }
        
        handler = handlers.get(event.button.id)
        if handler:
            if asyncio.iscoroutinefunction(handler):
                await handler()
            else:
                handler()
    
    async def _load_k8s(self):
        cves = CVEHelper.get_recent("kubernetes", 7)
        if cves:
            self.query_one("#cve-panel", CVEPanel).update_table(cves)
            self.cve_data = cves
    
    async def _update_db(self):
        panel = self.query_one("#vuln-panel", VulnerabilityPanel)
        panel.log("Actualizando base de datos de Trivy...", "info")
        
        success, message = TrivyHelper.update_db()
        if success:
            panel.log(f"\u2705 {message}", "success")
        else:
            panel.log(f"\u274C {message}", "error")
    
    async def _install_trivy(self):
        panel = self.query_one("#vuln-panel", VulnerabilityPanel)
        panel.log("Instalando Trivy...", "info")
        
        # Mostrar instrucciones primero
        instructions = TrivyHelper.get_install_instructions()
        panel.log(f"\nInstrucciones de instalación:", "info")
        for line in instructions.split('\n'):
            if line.strip():
                panel.log(line, "info")
        
        # Intentar instalación automática
        panel.log("\nIntentando instalación automática...", "info")
        success, message = TrivyHelper.install()
        
        if success:
            panel.log(f"\n\u2705 {message}", "success")
            panel.trivy_available = True
            trivy_version = TrivyHelper.get_version()
            status = f"\u2705 Trivy v{trivy_version} instalado" if trivy_version else "\u2705 Trivy instalado"
            self.query_one("#trivy-status", Label).update(status)
        else:
            panel.log(f"\n\u274C {message}", "error")
            panel.log("\nPor favor, instala Trivy manualmente siguiendo las instrucciones anteriores.", "warning")
            
    # ========== ACTION HANDLERS PARA BINDINGS ==========
    
    def action_refresh(self):
        """Actualizar métricas"""
        asyncio.create_task(self.update_metrics())
        self.notify("🔄 Actualizando métricas...", severity="information")
    
    def action_scan_all(self):
        """Escanear todo el sistema"""
        asyncio.create_task(self.scan_all())
        self.notify("🔍 Iniciando escaneo completo...", severity="information")
    
    def action_scan_vulns(self):
        """Escanear vulnerabilidades"""
        asyncio.create_task(self.scan_vulns())
        self.notify("🔍 Escaneando vulnerabilidades...", severity="information")
    
    def action_audit(self):
        """Ejecutar auditoría"""
        asyncio.create_task(self.audit())
        self.notify("🔎 Ejecutando auditoría...", severity="information")
    
    def action_analyze_networks(self):
        """Analizar redes"""
        asyncio.create_task(self.analyze_nets())
        self.notify("🌐 Analizando redes...", severity="information")
    
    def action_check_compliance(self):
        """Verificar compliance"""
        asyncio.create_task(self.check_comp())
        self.notify("✅ Verificando compliance...", severity="information")
    
    def action_generate_report(self):
        """Generar reporte de seguridad"""
        asyncio.create_task(self.generate_report())
        self.notify("📊 Generando reporte...", severity="information")
    
    def action_update_db(self):
        """Actualizar base de datos Trivy"""
        asyncio.create_task(self._update_db())
    
    def action_back(self):
        """Volver al menú principal"""
        self.app.action_show_menu()