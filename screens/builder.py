"""
Dockerfile Builder - Constructor interactivo COMPLETO
Version con gestion de proyectos por carpeta
"""
from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Label, Input, Select, TextArea, Static, Switch, Collapsible, DirectoryTree, Footer
from textual.screen import Screen, ModalScreen
from textual.binding import Binding
from datetime import datetime
from pathlib import Path
import re
import json
import os
import shutil
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from utils.file_picker import FilePickerModal


# ============================================================================
# PLANTILLAS PREDEFINIDAS 
# ============================================================================
TEMPLATES = {
    "python-flask": {
        "name": "Python Flask + Gunicorn",
        "base_image": "python:3.11-slim",
        "description": "Aplicacion Flask con Gunicorn",
        "workdir": "/app",
        "user": "appuser",
        "ports": "8000",
        "env_vars": "FLASK_APP=app.py\nFLASK_ENV=production\nPYTHONUNBUFFERED=1",
        "system_packages": "gcc curl",
        "run_commands": "pip install --no-cache-dir -r requirements.txt",
        "cmd": "gunicorn --bind 0.0.0.0:8000 --workers 4 app:app",
        "healthcheck": 'curl -f http://localhost:8000/health || exit 1',
        "volume": "/app/data",
    },
    "python-django": {
        "name": "Python Django + Gunicorn",
        "base_image": "python:3.11-slim",
        "description": "Aplicacion Django con Gunicorn",
        "workdir": "/app",
        "user": "django",
        "ports": "8000",
        "env_vars": "DJANGO_SETTINGS_MODULE=config.settings\nPYTHONUNBUFFERED=1",
        "system_packages": "postgresql-client gcc",
        "run_commands": "pip install --no-cache-dir -r requirements.txt",
        "cmd": "gunicorn --bind 0.0.0.0:8000 config.wsgi:application",
        "volume": "/app/staticfiles /app/media",
    },
    "nodejs-express": {
        "name": "Node.js + Express",
        "base_image": "node:20-alpine",
        "description": "Aplicacion Node.js con Express",
        "workdir": "/usr/src/app",
        "user": "node",
        "ports": "3000",
        "env_vars": "NODE_ENV=production\nPORT=3000",
        "system_packages": "",
        "run_commands": "npm ci --only=production",
        "cmd": "node server.js",
        "healthcheck": "wget --no-verbose --tries=1 --spider http://localhost:3000/health || exit 1",
        "volume": "/usr/src/app/logs",
    },
    "golang-api": {
        "name": "Go API Multi-stage",
        "base_image": "golang:1.21-alpine",
        "description": "API Go con build multi-stage",
        "workdir": "/app",
        "user": "appuser",
        "ports": "8080",
        "env_vars": "CGO_ENABLED=0\nGOOS=linux",
        "system_packages": "git ca-certificates",
        "run_commands": "go mod download && go build -o /app/server .",
        "cmd": "./server",
        "healthcheck": "wget --no-verbose --tries=1 --spider http://localhost:8080/health || exit 1",
    },
    "nginx-static": {
        "name": "Nginx Static Files",
        "base_image": "nginx:alpine",
        "description": "Servidor Nginx para archivos estaticos",
        "workdir": "/usr/share/nginx/html",
        "user": "",
        "ports": "80",
        "env_vars": "",
        "system_packages": "",
        "run_commands": "rm -rf /usr/share/nginx/html/*",
        "cmd": "",
        "healthcheck": "wget --no-verbose --tries=1 --spider http://localhost/ || exit 1",
    }
}


# ============================================================================
# TEMPLATES DE ARCHIVOS COMPLEMENTARIOS
# ============================================================================
FILE_TEMPLATES = {
    "python": {
        "requirements.txt": """# Python Dependencies
flask==3.0.0
gunicorn==21.2.0
python-dotenv==1.0.0
requests==2.31.0
""",
        "app.py": """#!/usr/bin/env python3
\"\"\"
Simple Flask Application
\"\"\"
from flask import Flask, jsonify
import os

app = Flask(__name__)

@app.route('/')
def index():
    return jsonify({
        'status': 'ok',
        'message': 'Hello from Flask!',
        'version': '1.0.0'
    })

@app.route('/health')
def health():
    return jsonify({'status': 'healthy'}), 200

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8000))
    app.run(host='0.0.0.0', port=port, debug=False)
""",
        ".env.example": """# Flask Configuration
FLASK_APP=app.py
FLASK_ENV=production
PORT=8000
SECRET_KEY=change-this-secret-key

# Database (if needed)
# DATABASE_URL=postgresql://user:pass@localhost:5432/dbname
""",
        ".dockerignore": """__pycache__/
*.py[cod]
*$py.class
*.so
.Python
venv/
env/
ENV/
.venv
*.egg-info/
dist/
build/
.pytest_cache/
.coverage
htmlcov/
.git/
.gitignore
.env
*.log
"""
    },
    "nodejs": {
        "package.json": """{
  "name": "nodejs-app",
  "version": "1.0.0",
  "description": "Node.js Express Application",
  "main": "server.js",
  "scripts": {
    "start": "node server.js",
    "dev": "nodemon server.js"
  },
  "dependencies": {
    "express": "^4.18.2",
    "dotenv": "^16.3.1",
    "cors": "^2.8.5"
  },
  "engines": {
    "node": ">=18.0.0"
  }
}
""",
        "server.js": """const express = require('express');
const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.json());

app.get('/', (req, res) => {
  res.json({
    status: 'ok',
    message: 'Hello from Express!',
    version: '1.0.0'
  });
});

app.get('/health', (req, res) => {
  res.status(200).json({ status: 'healthy' });
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`Server running on port ${PORT}`);
});
""",
        ".env.example": """# Node.js Configuration
NODE_ENV=production
PORT=3000

# Database (if needed)
# DATABASE_URL=mongodb://localhost:27017/myapp
""",
        ".dockerignore": """node_modules/
npm-debug.log*
yarn-debug.log*
yarn-error.log*
.npm
.env
.git/
.gitignore
*.log
coverage/
.vscode/
.idea/
"""
    },
    "golang": {
        "go.mod": """module myapp

go 1.21

require (
    github.com/gin-gonic/gin v1.9.1
)
""",
        "main.go": """package main

import (
    "net/http"
    "github.com/gin-gonic/gin"
)

func main() {
    r := gin.Default()

    r.GET("/", func(c *gin.Context) {
        c.JSON(http.StatusOK, gin.H{
            "status":  "ok",
            "message": "Hello from Go!",
            "version": "1.0.0",
        })
    })

    r.GET("/health", func(c *gin.Context) {
        c.JSON(http.StatusOK, gin.H{"status": "healthy"})
    })

    r.Run(":8080")
}
""",
        ".dockerignore": """*.exe
*.exe~
*.dll
*.so
*.dylib
*.test
*.out
vendor/
.git/
.gitignore
*.log
"""
    },
    "nginx": {
        "index.html": """<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Welcome</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            margin: 0;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        }
        .container {
            text-align: center;
            color: white;
            padding: 2rem;
        }
        h1 { font-size: 3rem; margin-bottom: 1rem; }
        p { font-size: 1.5rem; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🔧 Welcome!</h1>
        <p>Nginx is running successfully</p>
    </div>
</body>
</html>
""",
        "nginx.conf": """events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    log_format main '$remote_addr - $remote_user [$time_local] "$request" '
                    '$status $body_bytes_sent "$http_referer" '
                    '"$http_user_agent" "$http_x_forwarded_for"';

    access_log /var/log/nginx/access.log main;
    error_log /var/log/nginx/error.log warn;

    sendfile on;
    tcp_nopush on;
    keepalive_timeout 65;
    gzip on;

    server {
        listen 80;
        server_name localhost;
        root /usr/share/nginx/html;
        index index.html;

        location / {
            try_files $uri $uri/ =404;
        }

        location /health {
            access_log off;
            return 200 "healthy\\n";
            add_header Content-Type text/plain;
        }
    }
}
""",
        ".dockerignore": """.git/
.gitignore
*.log
"""
    }
}


# ============================================================================
# MODAL: GENERADOR DE ARCHIVOS COMPLEMENTARIOS
# ============================================================================
class FileGeneratorModal(ModalScreen):
    """Modal para generar archivos complementarios segun la imagen base"""
    
    def __init__(self, base_image: str):
        super().__init__()
        self.base_image = base_image
        self.file_type = self._detect_file_type(base_image)
        self.switches = {}  # Diccionario para guardar referencias
    
    def _detect_file_type(self, base_image: str) -> str:
        """Detectar tipo de archivos segun imagen base"""
        base_image_lower = base_image.lower()
        if 'python' in base_image_lower:
            return 'python'
        elif 'node' in base_image_lower:
            return 'nodejs'
        elif 'golang' in base_image_lower or 'go:' in base_image_lower:
            return 'golang'
        elif 'nginx' in base_image_lower:
            return 'nginx'
        return 'generic'
    
    def compose(self) -> ComposeResult:
        with Container(classes="modal-container"):
            yield Label(f"🔧 🔨 Generar Archivos - {self.file_type.upper()}", classes="modal-title")
            
            with VerticalScroll(classes="modal-content"):
                if self.file_type in FILE_TEMPLATES:
                    templates = FILE_TEMPLATES[self.file_type]
                    yield Label(f"Selecciona los archivos a generar ({len(templates)} disponibles):", classes="info-label")
                    
                    # Mostrar todos los archivos disponibles
                    for idx, filename in enumerate(templates.keys()):
                        with Horizontal(classes="file-check-row"):
                            switch_id = f"switch-file-{idx}"
                            switch = Switch(value=True, id=switch_id)
                            self.switches[switch_id] = filename
                            yield switch
                            yield Label(f"  {filename}", classes="file-label")
                else:
                    yield Label("⚠ No hay plantillas para esta imagen base", classes="alert-warning")
                    yield Label("Solo se creara .dockerignore generico", classes="info-label")
        
        # Botones fuera del VerticalScroll
        with Horizontal(classes="button-group modal-buttons"):
            yield Button("❌ Cancelar", id="cancel-generate", classes="btn-secondary")
            yield Button("✅ Generar", id="confirm-generate", classes="btn-primary")
    
    def on_button_pressed(self, event: Button.Pressed):
        """Manejar clicks en botones"""
        try:
            button_id = event.button.id
            self.app.log(f"[FileGeneratorModal] Boton presionado: {button_id}")
            
            if button_id == "cancel-generate":
                self.app.log("[FileGeneratorModal] Usuario cancelo")
                self.dismiss(None)
                
            elif button_id == "confirm-generate":
                self.app.log("[FileGeneratorModal] Confirmando generacion...")
                selected_files = []
                
                if self.file_type in FILE_TEMPLATES:
                    templates = FILE_TEMPLATES[self.file_type]
                    available_files = list(templates.keys())
                    self.app.log(f"[FileGeneratorModal] Archivos disponibles: {available_files}")
                    
                    # Buscar todos los switches usando query
                    all_switches = self.query(Switch)
                    self.app.log(f"[FileGeneratorModal] Encontrados {len(all_switches)} switches")
                    
                    for i, switch in enumerate(all_switches):
                        if i < len(available_files):
                            filename = available_files[i]
                            if switch.value:
                                selected_files.append(filename)
                                self.app.log(f"[FileGeneratorModal] ✅ {filename} - SELECCIONADO")
                        else:
                            break  # Evitar índice fuera de rango
                    
                    # Si no encontramos switches por query, intentar por ID
                    if not selected_files and available_files:
                        self.app.log("[FileGeneratorModal] Intentando por IDs...")
                        for idx, filename in enumerate(available_files):
                            switch_id = f"switch-file-{idx}"
                            try:
                                switch = self.query_one(f"#{switch_id}", Switch)
                                if switch.value:
                                    selected_files.append(filename)
                                    self.app.log(f"[FileGeneratorModal] ✅ {filename} - SELECCIONADO (por ID)")
                            except:
                                continue
                
                self.app.log(f"[FileGeneratorModal] Archivos seleccionados finales: {selected_files}")
                self.dismiss(selected_files)
                
        except Exception as e:
            self.app.log(f"[FileGeneratorModal] ERROR: {e}")
            import traceback
            self.app.log(traceback.format_exc())
            self.dismiss(None)


# ============================================================================
# PANTALLA PRINCIPAL: DOCKERFILE BUILDER
# ============================================================================
class DockerfileBuilderScreen(Screen):
    """Constructor interactivo de Dockerfiles - CON GESTIÓN DE PROYECTOS"""
    
    CSS_PATH = "../styles/builder.tcss"
    
    BINDINGS = [
        ("ctrl+g", "generate_dockerfile", "Generar"),
        ("ctrl+e", "execute_dockerfile", "Ejecutar"), 
        ("ctrl+s", "save_dockerfile", "Guardar Proyecto"),
        ("ctrl+t", "save_template", "Guardar Plantilla"),
        ("ctrl+i", "import_dockerfile", "Importar"),
        ("ctrl+v", "validate_dockerfile", "Validar"),
        ("ctrl+f", "generate_files", "Archivos"),
        ("c", "clear_form", "Limpiar"),
        ("escape", "app.action_show_menu", "Volver"),
    ]

    def compose(self) -> ComposeResult:
        """Construye la interfaz completa"""
        with Container(classes="builder-container"):
            yield Label("🔧 CONSTRUCTOR DE DOCKERFILES", classes="screen-title")
            
            with Horizontal(classes="builder-layout"):
                # ============================================================
                # PANEL IZQUIERDO: CONFIGURACIÓN
                # ============================================================
                with VerticalScroll(classes="config-panel", can_focus=False):
                    yield Label("⚙️ Configuración", classes="panel-title")
                    
                    # Plantillas
                    with Container(classes="config-section"):
                        yield Label("Plantilla:", classes="section-title")
                        yield Select(
                            [("Ninguna", "none")] + [(v["name"], k) for k, v in TEMPLATES.items()],
                            id="select-template",
                            prompt="Seleccionar plantilla..."
                        )
                        
                        with Horizontal(classes="action-buttons-compact"):
                            yield Button("📥 Cargar", id="btn-load-template", classes="btn-small")
                            yield Button("💾 Guardar", id="btn-save-template", classes="btn-small")
                            yield Button("📤 Importar", id="btn-import", classes="btn-small")
                    
                    # Opciones generales
                    with Container(classes="config-section"):
                        yield Label("Base:", classes="section-title")
                        yield Label("Nombre imagen:", classes="field-label")
                        yield Input(placeholder="mi-aplicacion", value="mi-app", id="input-image-name")
                        yield Label("* Imagen Base:", classes="field-label field-required")
                        yield Input(
                            value="python:3.11-slim",
                            placeholder="Ej: python:3.11-slim, node:20-alpine...",
                            id="input-base-image",
                            suggester=None
                        )
                        yield Label("Imagenes comunes: python:3.11-slim, node:20-alpine, golang:1.21-alpine, nginx:alpine", 
                                  classes="info-label")

                        with Horizontal(classes="switch-container"):
                            yield Label("Multi-stage Build:", classes="field-label-inline")
                            yield Switch(id="switch-multistage", value=False)
                    
                    # Metadatos
                    with Container(classes="config-section"):
                        yield Label("Metadatos:", classes="section-title")
                        yield Label("Autor:", classes="field-label")
                        yield Input(placeholder="Tu nombre <email@example.com>", id="input-author")
                        
                        yield Label("Descripción:", classes="field-label")
                        yield Input(placeholder="Descripción del proyecto", id="input-description")
                        
                        yield Label("Versión:", classes="field-label")
                        yield Input(placeholder="1.0.0", id="input-version")
                    
                    # Configuración del Contenedor
                    with Container(classes="config-section"):
                        yield Label("Configuración del Contenedor", classes="section-title")
                        yield Label("* Directorio de trabajo:", classes="field-label field-required")
                        yield Input(value="/app", id="input-workdir")
                        
                        yield Label("Puertos expuestos:", classes="field-label")
                        yield Input(placeholder="8000, 3000, 80", id="input-ports")
                    
                    # Usuario y Seguridad
                    with Container(classes="config-section section-security"):
                        yield Label("Usuario y Seguridad", classes="section-title")
                        yield Label("Usuario (no root):", classes="field-label")
                        yield Input(placeholder="appuser (vacio = root)", id="input-user")
                    
                    # Variables de Entorno
                    with Container(classes="config-section"):
                        yield Label("Variables de Entorno (ENV)", classes="section-title")
                        yield TextArea(
                            text="NODE_ENV=production\nDEBUG=false",
                            id="input-env-vars",
                            classes="config-textarea"
                        )
                    
                    # Argumentos de Build
                    with Container(classes="config-section"):
                        yield Label("Argumentos de Build (ARG)", classes="section-title")
                        yield Label("Ej: VERSIÓN=1.0.0 o BUILD_DATE", classes="info-label")
                        yield TextArea(
                            text="",
                            placeholder="VERSIÓN=1.0.0\nBUILD_DATE",
                            id="input-build-args",
                            classes="config-textarea"
                        )
                    
                    # Dependencias del Sistema
                    with Container(classes="config-section"):
                        yield Label("Dependencias del Sistema", classes="section-title")
                        yield Label("Paquetes del sistema:", classes="field-label")
                        yield Input(placeholder="curl git wget gcc", id="input-system-packages")
                    
                    # Comandos de Build
                    with Container(classes="config-section"):
                        yield Label("Comandos de Instalación (RUN)", classes="section-title")
                        yield TextArea(
                            text="",
                            placeholder="pip install --no-cache-dir -r requirements.txt",
                            id="input-run-commands",
                            classes="config-textarea"
                        )
                    
                    # Volúmenes
                    with Container(classes="config-section"):
                        yield Label("Volúmenes (VOLUME)", classes="section-title")
                        yield Label("Ej: /app/data /var/log", classes="info-label")
                        yield Input(placeholder="/app/data /var/log", id="input-volumes")
                    
                    # Healthcheck
                    with Container(classes="config-section"):
                        yield Label("Health Check (HEALTHCHECK)", classes="section-title")
                        yield Label("Comando (sin CMD):", classes="field-label")
                        yield Input(
                            placeholder="curl -f http://localhost/ || exit 1",
                            id="input-healthcheck-cmd"
                        )
                        with Horizontal(classes="healthcheck-options"):
                            yield Label("Intervalo (s):", classes="field-label-inline")
                            yield Input(value="30", id="input-healthcheck-interval", classes="input-small")
                            yield Label("Timeout (s):", classes="field-label-inline")
                            yield Input(value="3", id="input-healthcheck-timeout", classes="input-small")
                        with Horizontal(classes="healthcheck-options"):
                            yield Label("Reintentos:", classes="field-label-inline")
                            yield Input(value="3", id="input-healthcheck-retries", classes="input-small")
                    
                    # Comando de Ejecución
                    with Container(classes="config-section"):
                        yield Label("Comando de Ejecución", classes="section-title")
                        
                        yield Label("🔧 CMD (comando por defecto):", classes="field-label field-required")
                        yield Input(placeholder="python app.py", id="input-cmd")
                        
                        yield Label("ENTRYPOINT (punto de entrada fijo):", classes="field-label")
                        yield Input(placeholder="docker-entrypoint.sh", id="input-entrypoint")
                        
                        yield Label("🔧 CMD se pasa como argumentos a ENTRYPOINT", classes="info-label")
                    
                    # Opciones Avanzadas
                    with Collapsible(title="Opciones Avanzadas", collapsed=True):
                        yield Label("SHELL (cambiar shell):", classes="field-label")
                        yield Input(placeholder='/bin/bash -c', id="input-shell")
                        
                        yield Label("STOPSIGNAL (señal de parada):", classes="field-label")
                        yield Input(placeholder="SIGTERM", id="input-stopsignal")
                        
                        yield Label("ONBUILD (triggers):", classes="field-label")
                        yield TextArea(
                            text="",
                            placeholder="RUN echo 'Building derived image'",
                            id="input-onbuild",
                            classes="config-textarea"
                        )
                
                # ============================================================
                # PANEL DERECHO: PREVIEW Y ACCIONES
                # ============================================================
                with Vertical(classes="preview-panel"):
                    yield Label("Vista Previa del Dockerfile", classes="panel-title")
                    
                    with VerticalScroll(classes="preview-container"):
                        yield TextArea(
                            text=self._get_initial_dockerfile(),
                            id="dockerfile-preview",
                            language="dockerfile",
                            read_only=False
                        )
                    
                    # Estadísticas
                    with Horizontal(classes="stats-container"):
                        yield Label("Líneas: 0", id="stat-lines")
                        yield Label("Comandos: 0", id="stat-commands")
                        yield Label("Capas: 0", id="stat-layers")
                    
                    # Botones de acción principales
                    with Horizontal(classes="button-group"):
                        yield Button("⚡ Generar", id="btn-generate", classes="btn-secondary")
                        yield Button("🔍 Validar", id="btn-validate", classes="btn-secondary")
                        yield Button("💾 Guardar", id="btn-save", classes="btn-secondary")
                    
                    # Botones de acción secundarios
                    with Horizontal(classes="button-group"):
                        yield Button("📄 Archivos", id="btn-generate-files", classes="btn-secondary")
                        yield Button("\u25B6 Ejecutar", id="btn-execute", classes="btn-secondary")
                        yield Button("\U0001F9F9 Limpiar", id="btn-clear", classes="btn-secondary")
                    
                    with Horizontal(classes="centrar"):
                        yield Button("← Volver", id="btn-back", classes="btn-back")
                    
                    yield Footer()
                        
    def on_mount(self):
        """Inicializar al montar la pantalla"""
        self.update_stats()
        self.custom_templates = self._load_custom_templates()

    # ========================================================================
    # GESTIÓN DE PROYECTOS POR CARPETA
    # ========================================================================
    def _get_project_path(self, project_name: str = None) -> Path:
        """Obtener ruta absoluta a la carpeta del proyecto"""
        if project_name is None:
            project_name = self._get_image_name()
        
        # Obtener directorio raíz (donde esta builder.py)
        current_file = Path(__file__).resolve()
        screens_dir = current_file.parent
        root_dir = screens_dir.parent  # Subir un nivel desde screens/
        
        # Crear carpeta 'projects' en la raíz
        projects_dir = root_dir / "projects"
        projects_dir.mkdir(exist_ok=True)
        
        # Ruta completa del proyecto
        project_path = projects_dir / project_name
        return project_path

    def _auto_generate_project_files(self, project_path: Path, dockerfile_content: str):
        """Generar automaticamente archivos necesarios para el proyecto"""
        try:
            # Detectar tipo de proyecto basado en la imagen base del Dockerfile
            project_type = "python"  # default
            
            if "python" in dockerfile_content.lower():
                project_type = "python"
            elif "node" in dockerfile_content.lower():
                project_type = "nodejs"
            elif "golang" in dockerfile_content.lower() or "go:" in dockerfile_content.lower():
                project_type = "golang"
            
            self.app.log(f"ℹ Tipo de proyecto detectado: {project_type}")
            
            # Crear directorio si no existe
            project_path.mkdir(parents=True, exist_ok=True)
            
            # Obtener plantillas para este tipo de proyecto
            if project_type in FILE_TEMPLATES:
                templates = FILE_TEMPLATES[project_type]
                generated_files = []
                
                for filename, content in templates.items():
                    file_path = project_path / filename
                    
                    # No sobrescribir archivos existentes
                    if not file_path.exists():
                        with open(file_path, 'w', encoding='utf-8') as f:
                            f.write(content)
                        generated_files.append(filename)
                        self.app.log(f"✅ Generado: {filename}")
                
                if generated_files:
                    self.app.notify(f"✅ Archivos generados: {', '.join(generated_files)}", severity="success")
                    return True
                else:
                    self.app.log("ℹ Todos los archivos ya existen")
                    return True
            else:
                self.app.log(f"⚠ No hay plantillas para tipo: {project_type}")
                return False
                
        except Exception as e:
            self.app.notify(f"❌ Error generando archivos: {str(e)}", severity="error")
            import traceback
            self.app.log(traceback.format_exc())
            return False

    def _get_image_name(self) -> str:
        """Obtener nombre de imagen valido para carpeta"""
        image_name = self.query_one("#input-image-name", Input).value.strip()
        
        if not image_name:
            return "mi-app"
        
        # 📁 Validar nombre para carpeta
        valid_name = re.sub(r'[^a-z0-9.-]', '-', image_name.lower())
        valid_name = re.sub(r'-+', '-', valid_name).strip('-')
        
        if not valid_name:
            return "mi-app"
        
        return valid_name

    def list_existing_projects(self):
        """Listar proyectos existentes en la carpeta projects/"""
        projects_dir = self._get_project_path().parent  # Carpeta projects/
        
        if projects_dir.exists():
            projects = [d.name for d in projects_dir.iterdir() if d.is_dir()]
            if projects:
                self.app.log(f"🔧 Proyectos existentes: {', '.join(projects)}")
                return projects
        
        return []

    # ========================================================================
    # EVENTOS DE BOTONES
    # ========================================================================
    def on_button_pressed(self, event: Button.Pressed):
        """Manejar eventos de botones"""
        button_id = event.button.id
        
        actions = {
            "btn-load-template": self.load_selected_template,
            "btn-save-template": self.save_custom_template,
            "btn-import": self.import_dockerfile,
            "btn-generate": self.generate_dockerfile,
            "btn-validate": self.validate_dockerfile_advanced,
            "btn-save": self.save_dockerfile,
            "btn-execute": self.execute_dockerfile,
            "btn-generate-files": self.generate_complementary_files,
            "btn-clear": self.clear_form,
            "btn-back": lambda: self.app.action_show_menu(),
        }
        
        if button_id in actions:
            try:
                actions[button_id]()
            except Exception as e:
                self.app.notify(f"❌ Error: {str(e)}", severity="error")
                self.app.log(f"Error en {button_id}: {e}")

    # ========================================================================
    # GENERACIÓN DE ARCHIVOS COMPLEMENTARIOS (CON GESTIÓN DE PROYECTOS)
    # ========================================================================
    def generate_complementary_files(self):
        """Generar archivos complementarios en la carpeta del proyecto - CON MÁS LOGS"""
        try:
            base_image = self.query_one("#input-base-image", Input).value.strip() or "python:3.11-slim"
            project_name = self._get_image_name()
            project_path = self._get_project_path(project_name)
            
            self.app.log(f"🔧 [GENERAR] Iniciando generacion en: {project_path}")
            
            def handle_selection(selected_files):
                if selected_files is None:
                    self.app.log("[GENERAR] Usuario cancelo")
                    return
                
                if not selected_files:
                    self.app.notify("⚠ No se seleccionaron archivos", severity="warning")
                    return
                
                # Crear carpeta del proyecto
                project_path.mkdir(parents=True, exist_ok=True)
                self.app.log(f"🔧 [GENERAR] Carpeta del proyecto creada/verificada: {project_path}")
                
                file_type = self._detect_file_type(base_image)
                created_count = 0
                created_files = []
                
                if file_type in FILE_TEMPLATES:
                    templates = FILE_TEMPLATES[file_type]
                    
                    for filename in selected_files:
                        if filename in templates:
                            content = templates[filename]
                            file_path = project_path / filename
                            
                            try:
                                # Crear subdirectorios si es necesario
                                file_path.parent.mkdir(parents=True, exist_ok=True)
                                
                                with open(file_path, "w", encoding="utf-8") as f:
                                    f.write(content)
                                
                                if file_path.exists():
                                    created_count += 1
                                    created_files.append(filename)
                                    self.app.log(f"✅ [GENERAR] Creado: {file_path}")
                                    # Verificar contenido
                                    file_size = file_path.stat().st_size
                                    self.app.log(f"🔧 [GENERAR] Tamaño de {filename}: {file_size} bytes")
                                else:
                                    self.app.log(f"❌ [GENERAR] Fallo: {file_path}")
                                    
                            except Exception as e:
                                self.app.log(f"❌ [GENERAR] Error en {filename}: {e}")
                
                # Listar todos los archivos en el proyecto despues de la generacion
                all_files = list(project_path.iterdir())
                self.app.log(f"🔧 [GENERAR] Archivos en proyecto despues de generacion: {[f.name for f in all_files]}")
                
                if created_count > 0:
                    # Tambien generar Dockerfile si existe en el preview
                    dockerfile_content = self.query_one("#dockerfile-preview", TextArea).text
                    if dockerfile_content and len(dockerfile_content) > 50:
                        dockerfile_path = project_path / "Dockerfile"
                        with open(dockerfile_path, "w", encoding="utf-8") as f:
                            f.write(dockerfile_content)
                        created_count += 1
                        created_files.append("Dockerfile")
                        self.app.log(f"✅ [GENERAR] Dockerfile guardado: {dockerfile_path}")
                    
                    msg = f"✅ {created_count} archivo(s) creado(s) en:\n{project_path}"
                    self.app.notify(msg, severity="success", timeout=8)
                    self.app.log(f"🔧 [GENERAR] Resumen - Archivos creados: {', '.join(created_files)}")
                else:
                    self.app.notify("❌ No se pudieron crear los archivos", severity="error")
            
            self.app.push_screen(FileGeneratorModal(base_image), handle_selection)
            
        except Exception as e:
            self.app.notify(f"❌ Error: {str(e)}", severity="error")
            import traceback
            self.app.log(traceback.format_exc())
        
    def _detect_file_type(self, base_image: str) -> str:
        """Detectar tipo de archivos segun imagen base"""
        base_image_lower = base_image.lower()
        if 'python' in base_image_lower:
            return 'python'
        elif 'node' in base_image_lower:
            return 'nodejs'
        elif 'golang' in base_image_lower or 'go:' in base_image_lower:
            return 'golang'
        elif 'nginx' in base_image_lower:
            return 'nginx'
        return 'generic'
    
    def _create_generic_dockerignore(self):
        """Crear .dockerignore generico"""
        content = """.git/
.gitignore
*.log
*.tmp
.env
.vscode/
.idea/
"""
        try:
            project_name = self._get_image_name()
            project_path = self._get_project_path(project_name)
            dockerignore_path = project_path / ".dockerignore"
            
            with open(dockerignore_path, "w", encoding="utf-8") as f:
                f.write(content)
            self.app.notify("✅ .dockerignore generico creado", severity="success")
        except Exception as e:
            self.app.notify(f"❌ Error: {str(e)}", severity="error")

    # ========================================================================
    # PLANTILLAS
    # ========================================================================
    def load_selected_template(self):
        """Cargar plantilla seleccionada del dropdown"""
        template_key = self.query_one("#select-template", Select).value
        
        if not template_key or template_key == "none":
            self.app.notify("⚠ Selecciona una plantilla primero", severity="warning")
            return
        
        # Buscar en plantillas predefinidas y personalizadas
        template = TEMPLATES.get(template_key) or self.custom_templates.get(template_key)
        
        if not template:
            self.app.notify("❌ Plantilla no encontrada", severity="error")
            return
        
        self._apply_template(template)
        self.app.notify(f"✅ Plantilla '{template.get('name')}' cargada", severity="success")
        self.generate_dockerfile()

    def _apply_template(self, template: dict):
        """Aplicar valores de plantilla al formulario"""
        self.query_one("#input-base-image", Input).value = template.get("base_image", "python:3.11-slim")
        self.query_one("#input-description", Input).value = template.get("description", "")
        self.query_one("#input-workdir", Input).value = template.get("workdir", "/app")
        self.query_one("#input-user", Input).value = template.get("user", "")
        self.query_one("#input-ports", Input).value = template.get("ports", "")
        self.query_one("#input-env-vars", TextArea).text = template.get("env_vars", "")
        self.query_one("#input-system-packages", Input).value = template.get("system_packages", "")
        self.query_one("#input-run-commands", TextArea).text = template.get("run_commands", "")
        self.query_one("#input-cmd", Input).value = template.get("cmd", "")
        self.query_one("#input-healthcheck-cmd", Input).value = template.get("healthcheck", "")
        self.query_one("#input-volumes", Input).value = template.get("volume", "")

    def save_custom_template(self):
        """Guardar configuracion actual como plantilla personalizada"""
        config = self._get_form_values()
        
        # Pedir nombre de la plantilla
        template_name = self.query_one("#input-description", Input).value.strip()
        if not template_name:
            self.app.notify("❌ Agrega una descripcion para nombrar la plantilla", severity="error")
            return
        
        # Crear clave unica
        template_key = f"custom-{template_name.lower().replace(' ', '-')}"
        
        # 💾 Guardar plantilla
        template_data = {
            "name": template_name,
            "base_image": config['base_image'],
            "description": config['description'],
            "workdir": config['workdir'],
            "user": config['user'],
            "ports": config['ports'],
            "env_vars": config['env_vars'],
            "system_packages": config['system_packages'],
            "run_commands": config['run_commands'],
            "cmd": config['cmd'],
            "healthcheck": config['healthcheck_cmd'],
            "volume": config['volumes']
        }
        
        self.custom_templates[template_key] = template_data
        self._save_custom_templates()
        
        # Actualizar select de plantillas
        self._update_templates_select()
        
        self.app.notify(f"✅ Plantilla '{template_name}' guardada", severity="success")

    def _load_custom_templates(self) -> dict:
        """Cargar plantillas personalizadas desde archivo JSON"""
        template_file = Path("custom_templates.json")
        if template_file.exists():
            try:
                with open(template_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return {}

    def _save_custom_templates(self):
        """Guardar plantillas personalizadas en archivo JSON"""
        try:
            with open("custom_templates.json", 'w', encoding='utf-8') as f:
                json.dump(self.custom_templates, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.app.notify(f"❌ Error guardando plantillas: {str(e)}", severity="error")

    def _update_templates_select(self):
        """Actualizar dropdown de plantillas con las personalizadas"""
        select = self.query_one("#select-template", Select)
        options = [("Ninguna", "none")]
        
        # Plantillas predefinidas
        options.extend([(v["name"], k) for k, v in TEMPLATES.items()])
        
        # Plantillas personalizadas
        if self.custom_templates:
            options.append(("--- Personalizadas ---", "separator"))
            options.extend([(v["name"], k) for k, v in self.custom_templates.items()])
        
        select.set_options(options)

    # ========================================================================
    # IMPORTAR/EXPORTAR DOCKERFILE
    # ========================================================================
    def import_dockerfile(self):
        """Importar Dockerfile existente usando modal unificado"""
        def handle_import(result):
            if result is None:
                return
            
            try:
                content = result["content"]
                path = result["path"]
                
                # Parsear Dockerfile
                config = self._parse_dockerfile(content)
                
                # Aplicar configuracion
                self._apply_parsed_config(config)
                
                # Mostrar en preview
                self.query_one("#dockerfile-preview", TextArea).text = content
                self.update_stats()
                
                self.app.notify(f"✅ Dockerfile importado desde: {path}", severity="success")
                
            except Exception as e:
                self.app.notify(f"❌ Error importando Dockerfile: {str(e)}", severity="error")
        
        # Abrir modal unificado en modo "open"
        self.app.push_screen(
            FilePickerModal(
                mode="open",
                title="🔧 Importar Dockerfile",
                default_path="./",
                filters=[".dockerfile", "Dockerfile", ".txt"]
            ),
            handle_import
        )

    def _parse_dockerfile(self, content: str) -> dict:
        """Parsear Dockerfile y extraer configuracion"""
        config = {
            'base_image': '',
            'author': '',
            'description': '',
            'version': '',
            'workdir': '',
            'user': '',
            'ports': '',
            'env_vars': '',
            'build_args': '',
            'system_packages': '',
            'run_commands': '',
            'cmd': '',
            'entrypoint': '',
            'volumes': '',
            'healthcheck_cmd': '',
            'healthcheck_interval': '30',
            'healthcheck_timeout': '3',
            'healthcheck_retries': '3',
            'shell': '',
            'stopsignal': '',
            'onbuild': ''
        }
        
        lines = content.split('\n')
        env_vars_list = []
        build_args_list = []
        run_commands_list = []
        ports_list = []
        volumes_list = []
        onbuild_list = []
        
        for line in lines:
            line = line.strip()
            
            # FROM
            if line.startswith('FROM '):
                parts = line.split()
                if len(parts) >= 2:
                    config['base_image'] = parts[1]
            
            # LABEL
            elif line.startswith('LABEL '):
                if 'maintainer=' in line:
                    config['author'] = line.split('maintainer=')[1].strip('"\'')
                elif 'description=' in line:
                    config['description'] = line.split('description=')[1].strip('"\'')
                elif 'version=' in line:
                    config['version'] = line.split('version=')[1].strip('"\'')
            
            # ARG
            elif line.startswith('ARG '):
                arg_line = line.split('ARG ')[1].strip()
                build_args_list.append(arg_line)
            
            # WORKDIR
            elif line.startswith('WORKDIR '):
                config['workdir'] = line.split('WORKDIR ')[1].strip()
            
            # USER
            elif line.startswith('USER '):
                config['user'] = line.split('USER ')[1].strip()
            
            # ENV
            elif line.startswith('ENV '):
                env_line = line.split('ENV ')[1].strip()
                env_vars_list.append(env_line)
            
            # EXPOSE
            elif line.startswith('EXPOSE '):
                ports = line.split('EXPOSE ')[1].strip()
                ports_list.append(ports)
            
            # VOLUME
            elif line.startswith('VOLUME '):
                vol = line.split('VOLUME ')[1].strip().strip('[]"\'')
                volumes_list.append(vol)
            
            # RUN
            elif line.startswith('RUN '):
                cmd = line.split('RUN ')[1].strip()
                run_commands_list.append(cmd)
            
            # CMD
            elif line.startswith('CMD '):
                cmd_part = line.split('CMD ')[1].strip()
                if cmd_part.startswith('['):
                    try:
                        cmd_array = json.loads(cmd_part)
                        config['cmd'] = ' '.join(cmd_array)
                    except:
                        config['cmd'] = cmd_part
                else:
                    config['cmd'] = cmd_part
            
            # ENTRYPOINT
            elif line.startswith('ENTRYPOINT '):
                entry_part = line.split('ENTRYPOINT ')[1].strip()
                if entry_part.startswith('['):
                    try:
                        entry_array = json.loads(entry_part)
                        config['entrypoint'] = ' '.join(entry_array)
                    except:
                        config['entrypoint'] = entry_part
                else:
                    config['entrypoint'] = entry_part
            
            # HEALTHCHECK
            elif line.startswith('HEALTHCHECK '):
                # Parsear healthcheck
                if '--interval=' in line:
                    interval = re.search(r'--interval=(\d+)s', line)
                    if interval:
                        config['healthcheck_interval'] = interval.group(1)
                if '--timeout=' in line:
                    timeout = re.search(r'--timeout=(\d+)s', line)
                    if timeout:
                        config['healthcheck_timeout'] = timeout.group(1)
                if '--retries=' in line:
                    retries = re.search(r'--retries=(\d+)', line)
                    if retries:
                        config['healthcheck_retries'] = retries.group(1)
                if 'CMD' in line:
                    cmd_match = re.search(r'CMD\s+(.+)$', line)
                    if cmd_match:
                        config['healthcheck_cmd'] = cmd_match.group(1)
            
            # SHELL
            elif line.startswith('SHELL '):
                config['shell'] = line.split('SHELL ')[1].strip()
            
            # STOPSIGNAL
            elif line.startswith('STOPSIGNAL '):
                config['stopsignal'] = line.split('STOPSIGNAL ')[1].strip()
            
            # ONBUILD
            elif line.startswith('ONBUILD '):
                onbuild_cmd = line.split('ONBUILD ')[1].strip()
                onbuild_list.append(onbuild_cmd)
        
        # Consolidar
        config['env_vars'] = '\n'.join(env_vars_list)
        config['build_args'] = '\n'.join(build_args_list)
        config['ports'] = ', '.join(ports_list)
        config['volumes'] = ' '.join(volumes_list)
        config['run_commands'] = '\n'.join(run_commands_list)
        config['onbuild'] = '\n'.join(onbuild_list)
        
        return config

    def _apply_parsed_config(self, config: dict):
        """Aplicar configuracion parseada al formulario"""
        if config['base_image']:
            self.query_one("#input-base-image", Input).value = config['base_image']
        
        self.query_one("#input-author", Input).value = config['author']
        self.query_one("#input-description", Input).value = config['description']
        self.query_one("#input-version", Input).value = config['version']
        self.query_one("#input-workdir", Input).value = config['workdir']
        self.query_one("#input-user", Input).value = config['user']
        self.query_one("#input-ports", Input).value = config['ports']
        self.query_one("#input-env-vars", TextArea).text = config['env_vars']
        self.query_one("#input-build-args", TextArea).text = config['build_args']
        self.query_one("#input-run-commands", TextArea).text = config['run_commands']
        self.query_one("#input-cmd", Input).value = config['cmd']
        self.query_one("#input-entrypoint", Input).value = config['entrypoint']
        self.query_one("#input-volumes", Input).value = config['volumes']
        self.query_one("#input-healthcheck-cmd", Input).value = config['healthcheck_cmd']
        self.query_one("#input-healthcheck-interval", Input).value = config['healthcheck_interval']
        self.query_one("#input-healthcheck-timeout", Input).value = config['healthcheck_timeout']
        self.query_one("#input-healthcheck-retries", Input).value = config['healthcheck_retries']
        self.query_one("#input-shell", Input).value = config['shell']
        self.query_one("#input-stopsignal", Input).value = config['stopsignal']
        self.query_one("#input-onbuild", TextArea).text = config['onbuild']

    # ========================================================================
    # GENERACIÓN DE DOCKERFILE - CON GESTIÓN DE PROYECTOS
    # ========================================================================
    def generate_dockerfile(self):
        """Generar Dockerfile y preparar carpeta del proyecto"""
        try:
            config = self._get_form_values()
            
            # 📁 Validar campos obligatorios
            if not config['base_image']:
                self.app.notify("❌ Imagen base es obligatoria", severity="error")
                return
            
            if not config['cmd'] and not config['entrypoint']:
                self.app.notify("❌ CMD o ENTRYPOINT es obligatorio", severity="error")
                return
            
            # Crear carpeta del proyecto
            project_name = self._get_image_name()
            project_path = self._get_project_path(project_name)
            
            # Crear directorio si no existe
            project_path.mkdir(parents=True, exist_ok=True)
            
            # 🔨 Generar Dockerfile
            if config['is_multistage']:
                dockerfile = self._build_multistage(config)
            else:
                dockerfile = self._build_simple(config)
            
            self.query_one("#dockerfile-preview", TextArea).text = dockerfile
            self.update_stats()
            
            self.app.notify(f"✅ Dockerfile generado para proyecto: {project_name}", severity="information")
            
        except Exception as e:
            self.app.notify(f"❌ Error: {str(e)}", severity="error")

    def _get_form_values(self) -> dict:
        """Obtener valores actuales del formulario"""
        return {
            'is_multistage': self.query_one("#switch-multistage", Switch).value,
            'base_image': self.query_one("#input-base-image", Input).value.strip() or "python:3.11-slim",
            'author': self.query_one("#input-author", Input).value,
            'description': self.query_one("#input-description", Input).value,
            'version': self.query_one("#input-version", Input).value,
            'workdir': self.query_one("#input-workdir", Input).value,
            'user': self.query_one("#input-user", Input).value,
            'ports': self.query_one("#input-ports", Input).value,
            'env_vars': self.query_one("#input-env-vars", TextArea).text,
            'build_args': self.query_one("#input-build-args", TextArea).text,
            'system_packages': self.query_one("#input-system-packages", Input).value,
            'run_commands': self.query_one("#input-run-commands", TextArea).text,
            'cmd': self.query_one("#input-cmd", Input).value,
            'entrypoint': self.query_one("#input-entrypoint", Input).value,
            'volumes': self.query_one("#input-volumes", Input).value,
            'healthcheck_cmd': self.query_one("#input-healthcheck-cmd", Input).value,
            'healthcheck_interval': self.query_one("#input-healthcheck-interval", Input).value,
            'healthcheck_timeout': self.query_one("#input-healthcheck-timeout", Input).value,
            'healthcheck_retries': self.query_one("#input-healthcheck-retries", Input).value,
            'shell': self.query_one("#input-shell", Input).value,
            'stopsignal': self.query_one("#input-stopsignal", Input).value,
            'onbuild': self.query_one("#input-onbuild", TextArea).text,
            'image_name': self.query_one("#input-image-name", Input).value,
        }

    def _build_simple(self, config: dict) -> str:
        """Construir Dockerfile simple"""
        sections = [
            self._header(config),
            self._shell(config['shell']),
            self._build_args(config['build_args']),
            f"FROM {config['base_image']}\n\n",
            self._labels(config),
            self._stopsignal(config['stopsignal']),
            self._env_vars(config['env_vars']),
            f"WORKDIR {config['workdir']}\n\n" if config['workdir'] else "",
            self._system_packages(config['system_packages'], config['base_image']),
            self._run_commands(config['run_commands']),
            "COPY . .\n\n",
            f"USER {config['user']}\n\n" if config['user'] else "",
            self._volumes(config['volumes']),
            self._ports(config['ports']),
            self._healthcheck(config),
            self._entrypoint(config['entrypoint']),
            self._cmd(config['cmd']),
            self._onbuild(config['onbuild']),
        ]
        return ''.join(s for s in sections if s)

    def _build_multistage(self, config: dict) -> str:
        """Construir Dockerfile multi-stage"""
        sections = [
            self._header(config),
            self._shell(config['shell']),
            self._build_args(config['build_args']),
            "# ============================================\n",
            "# STAGE 1: Builder\n",
            "# ============================================\n",
            f"FROM {config['base_image']} AS builder\n\n",
            f"WORKDIR {config['workdir']}\n\n" if config['workdir'] else "",
            self._system_packages(config['system_packages'], config['base_image']),
            self._run_commands(config['run_commands']),
            "COPY . .\n\n",
            "\n# ============================================\n",
            "# STAGE 2: Runtime\n",
            "# ============================================\n",
            f"FROM {self._get_runtime_image(config['base_image'])}\n\n",
            self._labels(config),
            self._stopsignal(config['stopsignal']),
            self._env_vars(config['env_vars']),
            f"WORKDIR {config['workdir']}\n\n" if config['workdir'] else "",
            f"COPY --from=builder {config['workdir']} {config['workdir']}\n\n",
            f"USER {config['user']}\n\n" if config['user'] else "",
            self._volumes(config['volumes']),
            self._ports(config['ports']),
            self._healthcheck(config),
            self._entrypoint(config['entrypoint']),
            self._cmd(config['cmd']),
            self._onbuild(config['onbuild']),
        ]
        return ''.join(s for s in sections if s)

    def _header(self, config: dict) -> str:
        """Construir header del Dockerfile"""
        lines = [
            "# ============================================\n",
            "# Dockerfile generado por Docker Manager Pro\n",
            f"# {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n",
            "# ============================================\n"
        ]
        if config['author']:
            lines.append(f"# Autor: {config['author']}\n")
        if config['description']:
            lines.append(f"# {config['description']}\n")
        if config['version']:
            lines.append(f"# Version: {config['version']}\n")
        lines.append("# ============================================\n\n")
        return ''.join(lines)

    def _labels(self, config: dict) -> str:
        """Construir seccion LABEL"""
        if not any([config['author'], config['description'], config['version']]):
            return ""
        
        lines = []
        if config['author']:
            lines.append(f'LABEL maintainer="{config["author"]}"\n')
        if config['description']:
            lines.append(f'LABEL description="{config["description"]}"\n')
        if config['version']:
            lines.append(f'LABEL version="{config["version"]}"\n')
        lines.append("\n")
        return ''.join(lines)

    def _build_args(self, build_args: str) -> str:
        """Construir seccion ARG"""
        if not build_args.strip():
            return ""
        
        lines = ["# Build Arguments\n"]
        for line in build_args.strip().split('\n'):
            if line := line.strip():
                lines.append(f"ARG {line}\n")
        lines.append("\n")
        return ''.join(lines)

    def _env_vars(self, env_vars: str) -> str:
        """Construir seccion ENV"""
        if not env_vars.strip():
            return ""
        
        lines = ["# Environment Variables\n"]
        for line in env_vars.strip().split('\n'):
            if line := line.strip():
                if '=' in line:
                    lines.append(f"ENV {line}\n")
        if len(lines) > 1:
            lines.append("\n")
        return ''.join(lines)

    def _system_packages(self, packages: str, base_image: str) -> str:
        """Construir instalación de paquetes del sistema"""
        if not packages.strip():
            return ""
        
        pkg_list = packages.split()
        lines = ["# Install System Packages\n"]
        
        if 'alpine' in base_image.lower():
            lines.append("RUN apk add --no-cache " + " ".join(pkg_list) + "\n\n")
        else:
            lines.append("RUN apt-get update && apt-get install -y --no-install-recommends \\\n")
            lines.append("    " + " ".join(pkg_list) + " \\\n")
            lines.append("    && rm -rf /var/lib/apt/lists/*\n\n")
        
        return ''.join(lines)

    def _run_commands(self, commands: str) -> str:
        """Construir comandos RUN"""
        if not commands.strip():
            return ""
        
        cmd_lines = [c.strip() for c in commands.strip().split('\n') if c.strip()]
        if not cmd_lines:
            return ""
        
        lines = ["# Application Setup\n"]
        if len(cmd_lines) > 1:
            lines.append("RUN " + " && \\\n    ".join(cmd_lines) + "\n\n")
        else:
            lines.append(f"RUN {cmd_lines[0]}\n\n")
        return ''.join(lines)

    def _volumes(self, volumes: str) -> str:
        """Construir seccion VOLUME"""
        if not volumes.strip():
            return ""
        
        lines = ["# Volumes\n"]
        for vol in volumes.strip().split():
            vol = vol.strip()
            if vol:
                lines.append(f'VOLUME ["{vol}"]\n')
        if len(lines) > 1:
            lines.append("\n")
        return ''.join(lines)

    def _ports(self, ports: str) -> str:
        """Construir seccion EXPOSE"""
        if not ports.strip():
            return ""
        
        lines = ["# Exposed Ports\n"]
        for port in ports.strip().split(','):
            port = port.strip()
            if port:
                lines.append(f"EXPOSE {port}\n")
        if len(lines) > 1:
            lines.append("\n")
        return ''.join(lines)

    def _healthcheck(self, config: dict) -> str:
        """Construir seccion HEALTHCHECK"""
        cmd = config.get('healthcheck_cmd', '').strip()
        if not cmd:
            return ""
        
        interval = config.get('healthcheck_interval', '30')
        timeout = config.get('healthcheck_timeout', '3')
        retries = config.get('healthcheck_retries', '3')
        
        lines = ["# Health Check\n"]
        lines.append(f"HEALTHCHECK --interval={interval}s --timeout={timeout}s --retries={retries} \\\n")
        lines.append(f"  CMD {cmd}\n\n")
        return ''.join(lines)

    def _entrypoint(self, entrypoint: str) -> str:
        """Construir seccion ENTRYPOINT"""
        if not entrypoint.strip():
            return ""
        
        parts = entrypoint.strip().split()
        if len(parts) > 1:
            entry_json = '["' + '", "'.join(parts) + '"]'
        else:
            entry_json = f'["{parts[0]}"]'
        return f'ENTRYPOINT {entry_json}\n\n'

    def _cmd(self, cmd: str) -> str:
        """Construir seccion CMD"""
        if not cmd.strip():
            return ""
        
        parts = cmd.strip().split()
        if len(parts) > 1:
            cmd_json = '["' + '", "'.join(parts) + '"]'
        else:
            cmd_json = f'["{parts[0]}"]'
        return f'CMD {cmd_json}\n'

    def _shell(self, shell: str) -> str:
        """Construir seccion SHELL"""
        if not shell.strip():
            return ""
        
        parts = shell.strip().split()
        shell_json = '["' + '", "'.join(parts) + '"]'
        return f'SHELL {shell_json}\n\n'

    def _stopsignal(self, signal: str) -> str:
        """Construir seccion STOPSIGNAL"""
        if not signal.strip():
            return ""
        return f"STOPSIGNAL {signal.strip()}\n\n"

    def _onbuild(self, onbuild: str) -> str:
        """Construir seccion ONBUILD"""
        if not onbuild.strip():
            return ""
        
        lines = ["\n# On Build Triggers\n"]
        for cmd in onbuild.strip().split('\n'):
            if cmd := cmd.strip():
                lines.append(f"ONBUILD {cmd}\n")
        return ''.join(lines)

    def _get_runtime_image(self, base_image: str) -> str:
        """Determinar imagen runtime para multi-stage"""
        if 'golang' in base_image.lower():
            return "alpine:latest"
        return base_image

    def _get_initial_dockerfile(self) -> str:
        """Dockerfile inicial de ejemplo"""
        return ("# ============================================\n"
               "# Dockerfile generado por Docker Manager Pro\n"
               "# ============================================\n"
               "# Configura los campos y presiona 'Generar'\n\n"
               "FROM python:3.11-slim\n\n"
               "WORKDIR /app\n\n"
               "COPY . .\n\n"
               'CMD ["python", "app.py"]')

    # ========================================================================
    # VALIDACIONES AVANZADAS
    # ========================================================================
    def validate_dockerfile_advanced(self):
        """Validar Dockerfile con verificaciones COMPLETAS y recomendaciones detalladas"""
        content = self.query_one("#dockerfile-preview", TextArea).text
        config = self._get_form_values()
        
        errors = []
        warnings = []
        passed = []
        recommendations = []
        
        # ===== VALIDACIONES OBLIGATORIAS =====
        
        # 1. FROM
        if "FROM" in content:
            passed.append("FROM presente")
            # Verificar multi-stage
            if content.count("FROM") > 1:
                passed.append("Multi-stage build detectado")
            # Verificar tag específico
            if ":latest" in content or "FROM " in content and ":" not in content.split("FROM")[1].split()[0]:
                warnings.append("Usando :latest o sin tag específico")
                recommendations.append("Usa tags específicos (ej: python:3.11.5-slim) para builds reproducibles")
        else:
            errors.append("FALTA FROM (OBLIGATORIO)")
            recommendations.append("Añade FROM con una imagen base (ej: FROM python:3.11-slim)")
        
        # 2. WORKDIR
        if config['workdir']:
            passed.append(f"WORKDIR: {config['workdir']}")
        else:
            warnings.append("WORKDIR no definido")
            recommendations.append("Define WORKDIR para organizar archivos (ej: WORKDIR /app)")
        
        # 3. CMD/ENTRYPOINT
        if "CMD" in content or "ENTRYPOINT" in content:
            passed.append("CMD/ENTRYPOINT presente")
            # Verificar formato exec vs shell
            if 'CMD [' in content or 'ENTRYPOINT [' in content:
                passed.append("Usando formato exec (recomendado)")
            elif 'CMD ' in content or 'ENTRYPOINT ' in content:
                warnings.append("Usando formato shell para CMD/ENTRYPOINT")
                recommendations.append("Prefiere formato exec: CMD [\"comando\", \"arg1\"] en lugar de CMD comando arg1")
        else:
            errors.append("FALTA CMD o ENTRYPOINT (OBLIGATORIO)")
            recommendations.append("Añade CMD o ENTRYPOINT para específicar como ejecutar el contenedor")
        
        # 4. Usuario no root
        if config['user']:
            passed.append(f"Usuario no-root: {config['user']}")
        else:
            warnings.append("Ejecutando como root (RIESGO DE SEGURIDAD)")
            recommendations.append("Crea un usuario no-root: RUN useradd -m appuser && USER appuser")
        
        # 5. Healthcheck
        if config['healthcheck_cmd']:
            passed.append("HEALTHCHECK configurado")
        else:
            warnings.append("Sin health check")
            recommendations.append("Añade HEALTHCHECK para monitoreo: HEALTHCHECK CMD curl -f http://localhost/health || exit 1")
        
        # 6. Puertos
        if config['ports']:
            passed.append(f"Puertos expuestos: {config['ports']}")
        else:
            warnings.append("Sin puertos expuestos")
            recommendations.append("Define EXPOSE si tu app escucha en algun puerto")
        
        # 7. Limpieza de cache
        if "apt-get update" in content:
            if "rm -rf /var/lib/apt/lists" in content:
                passed.append("apt-get limpia cache correctamente")
            else:
                warnings.append("apt-get sin limpieza de cache")
                recommendations.append("Limpia cache de apt: && rm -rf /var/lib/apt/lists/* al final del RUN")
        
        if "apk add" in content:
            if "--no-cache" in content:
                passed.append("apk usa --no-cache")
            else:
                warnings.append("apk sin --no-cache")
                recommendations.append("Usa apk add --no-cache para no crear cache")
        
        # 8. Layers optimization
        run_count = content.count("\nRUN ")
        if run_count > 5:
            warnings.append(f"Muchos layers RUN ({run_count})")
            recommendations.append(f"Combina comandos RUN con && para reducir layers: RUN cmd1 && cmd2 && cmd3")
        elif run_count > 0:
            passed.append(f"Layers RUN optimizados ({run_count})")
        
        # 9. .dockerignore
        project_name = self._get_image_name()
        project_path = self._get_project_path(project_name)
        dockerignore_path = project_path / ".dockerignore"
        if dockerignore_path.exists():
            passed.append(".dockerignore presente")
        else:
            warnings.append("Sin .dockerignore")
            recommendations.append("Crea .dockerignore para excluir archivos innecesarios (node_modules, .git, etc)")
        
        # 10. Metadata
        if "LABEL" in content:
            passed.append("Metadata con LABEL")
        else:
            warnings.append("Sin metadata LABEL")
            recommendations.append("Añade LABELs con info del proyecto: LABEL maintainer=\"email\" version=\"1.0\"")
        
        # 11. Seguridad adicional
        if "--no-install-recommends" in content:
            passed.append("apt-get usa --no-install-recommends")
        elif "apt-get install" in content:
            recommendations.append("Usa --no-install-recommends con apt-get para reducir tamaño")
        
        # 12. Copiar archivos
        copy_count = content.count("COPY")
        if copy_count > 0:
            passed.append(f"COPY presente ({copy_count} veces)")
            if copy_count > 3:
                recommendations.append("Considera consolidar COPYs similares para optimizar cache")
        
        # Construir mensaje mejorado
        total = len(errors) + len(warnings) + len(passed)
        
        message_lines = ["🔧 ANÁLISIS DOCKERFILE: {total} verificaciones"]
        
        if errors:
            message_lines.append(f"\n❌ ERRORES CRÍTICOS ({len(errors)}):")
            for e in errors:
                message_lines.append(f"  * {e}")
        
        if warnings:
            message_lines.append(f"\n⚠ ADVERTENCIAS ({len(warnings)}):")
            for w in warnings[:8]:
                message_lines.append(f"  * {w}")
            if len(warnings) > 8:
                message_lines.append(f"  ... y {len(warnings) - 8} mas")
        
        if passed:
            message_lines.append(f"\n✅ CORRECTO ({len(passed)}):")
            for p in passed[:6]:
                message_lines.append(f"  * {p}")
            if len(passed) > 6:
                message_lines.append(f"  ... y {len(passed) - 6} mas")
        
        if recommendations:
            message_lines.append(f"\n💡 RECOMENDACIONES ({len(recommendations)}):")
            for r in recommendations[:5]:
                message_lines.append(f"  * {r}")
            if len(recommendations) > 5:
                message_lines.append(f"  ... y {len(recommendations) - 5} mas")
        
        message = '\n'.join(message_lines)
        
        # Determinar severidad
        if errors:
            severity = "error"
        elif warnings:
            severity = "warning"
        else:
            severity = "information"
        
        # Calcular score
        score = (len(passed) / max(total, 1)) * 100
        message_lines.insert(1, f"\n📊 Score de calidad: {score:.0f}%")
        message = '\n'.join(message_lines)
        
        # Mostrar notificacion larga
        self.app.notify(message, severity=severity, timeout=15)

    # ========================================================================
    # EJECUTAR DOCKERFILE (CON GESTIÓN DE PROYECTOS)
    # ========================================================================
    def execute_dockerfile(self):
        """Ejecutar Dockerfile desde la carpeta del proyecto - VERSIÓN CORREGIDA"""
        content = self.query_one("#dockerfile-preview", TextArea).text
        
        if len(content) < 50:
            self.app.notify("❌ Genera un Dockerfile valido primero", severity="error")
            return
        
        try:
            project_name = self._get_image_name()
            project_path = self._get_project_path(project_name)
            
            self.app.log(f"🔧 [\u25B6 EJECUTAR] Carpeta del proyecto: {project_path}")
            
            # Verificar que existe la carpeta del proyecto
            if not project_path.exists():
                self.app.notify(f"ℹ Carpeta no existe. Creando proyecto: {project_name}", severity="information")
                # Crear carpeta y generar archivos
                self._auto_generate_project_files(project_path, content)
            
            # Guardar Dockerfile en la carpeta del proyecto (por si acaso)
            dockerfile_path = project_path / "Dockerfile"
            with open(dockerfile_path, "w", encoding="utf-8") as f:
                f.write(content)
            
            self.app.notify(f"✅ Dockerfile guardado en: {project_path}", severity="success")
            
            # Usar rutas absolutas del proyecto
            required_files = self._analyze_dockerfile_requirements(content)
            missing_files = []
            
            self.app.log(f"🔧 [\u25B6 EJECUTAR] Archivos requeridos: {required_files}")
            self.app.log(f"🔧 [\u25B6 EJECUTAR] Archivos en {project_path}: {list(project_path.iterdir())}")
            
            for file in required_files:
                # Usar la ruta del proyecto
                file_path = project_path / file
                
                # Verificar si existe el archivo
                if file_path.exists():
                    self.app.log(f"✅ [\u25B6 EJECUTAR] {file} encontrado en: {file_path}")
                else:
                    self.app.log(f"❌ [\u25B6 EJECUTAR] {file} NO encontrado en: {file_path}")
                    missing_files.append(file)
            
            if missing_files:
                self.app.notify(f"⚠ Archivos faltantes detectados: {', '.join(missing_files)}", severity="warning")
                self.app.notify(f"ℹ Generando archivos automaticamente...", severity="information")
                
                # Auto-generar archivos faltantes
                if self._auto_generate_project_files(project_path, content):
                    # Verificar nuevamente si ahora existen todos los archivos
                    still_missing = []
                    for file in missing_files:
                        if not (project_path / file).exists():
                            still_missing.append(file)
                    
                    if still_missing:
                        self.app.notify(f"❌ No se pudieron generar: {', '.join(still_missing)}", severity="error")
                        self.app.notify(f"ℹ Crea estos archivos manualmente en {project_path}", severity="information")
                        return
                else:
                    return
            
            # Cambiar al directorio del proyecto para ejecutar 🐳 docker build
            original_dir = os.getcwd()
            os.chdir(project_path)
            
            self.app.log(f"🔧 [\u25B6 EJECUTAR] Cambiado a: {os.getcwd()}")
            self.app.log(f"🔧 [\u25B6 EJECUTAR] Archivos en directorio actual: {os.listdir('.')}")
            
            # \u25B6 EJECUTAR 🐳 docker build
            image_name = f"{project_name}:latest"
            self.app.notify(f"🔧 🏗️ Construyendo imagen: {image_name}...", severity="information")
            
            import subprocess
            result = subprocess.run(
                ["docker", "build", "-t", image_name, "."],
                capture_output=True,
                text=True,
                timeout=180
            )
            
            # Volver al directorio original
            os.chdir(original_dir)
            
            if result.returncode == 0:
                self.app.notify(f"✅ Imagen '{image_name}' construida!", severity="success")
                
                # Mostrar info de la imagen
                images_result = subprocess.run(
                    ["docker", "images", image_name, "--format", "table {{.Repository}}\t{{.Tag}}\t{{.Size}}"],
                    capture_output=True,
                    text=True
                )
                if images_result.stdout:
                    self.app.log(f"🔧 {images_result.stdout}")
            else:
                self._analyze_build_error(result.stderr, result.stdout)
                
        except subprocess.TimeoutExpired:
            self.app.notify("⏱️ Timeout - Build muy lento", severity="warning")
        except Exception as e:
            self.app.notify(f"❌ Error: {str(e)}", severity="error")
            # Asegurarse de volver al directorio original
            if 'original_dir' in locals():
                os.chdir(original_dir)
            import traceback
            self.app.log(traceback.format_exc())
        
    def _analyze_dockerfile_requirements(self, dockerfile_content: str) -> list:
        """Analizar Dockerfile y detectar archivos requeridos - VERSIÓN MEJORADA"""
        required_files = []
        
        lines = dockerfile_content.split('\n')
        for line in lines:
            line = line.strip()
            
            # Detectar COPY/ADD
            if line.startswith('COPY ') or line.startswith('ADD '):
                parts = line.split()
                if len(parts) >= 3:
                    src = parts[1].strip('"\'')
                    # Solo incluir archivos específicos, no directorios completos
                    if src in ['.', './', '.\\']:
                        continue
                    
                    if '.' in src and not src.startswith('--') and not src.endswith('/'):
                        # Limpiar la ruta (puede tener ./ al inicio)
                        clean_src = src.replace('./', '').replace('.\\', '')
                        if clean_src and clean_src not in ['.', '..'] and '.' in clean_src:  # Asegurar que tiene extensión valida
                            required_files.append(clean_src)
            
            # Detectar archivos específicos en RUN
            elif line.startswith('RUN '):
                run_content = line[4:].strip()
                
                # Buscar patrones comunes de instalación
                patterns = [
                    (r'requirements\.txt', 'requirements.txt'),
                    (r'package\.json', 'package.json'),
                    (r'go\.mod', 'go.mod'),
                    (r'app\.py', 'app.py'),
                    (r'server\.js', 'server.js'),
                    (r'main\.go', 'main.go'),
                    (r'pip install.*-r\s+(\S+)', None),  # Capturar el nombre del archivo
                    (r'npm install.*-r\s+(\S+)', None),  # Capturar el nombre del archivo
                ]
                
                for pattern, default_file in patterns:
                    matches = re.findall(pattern, run_content)
                    if matches:
                        if default_file:
                            required_files.append(default_file)
                        else:
                            # Para patrones que capturan el nombre del archivo
                            for match in matches:
                                if isinstance(match, tuple):
                                    match = match[0]  # Tomar el primer grupo capturado
                                required_files.append(match)
        
        # Filtrar y limpiar la lista
        cleaned_files = []
        for file in set(required_files):
            # Excluir URLs y comandos
            if file not in ['.', './', '..'] and not any(excluded in file for excluded in ['http://', 'https://', '&&', '|', '>', '<', ';']):
                cleaned_files.append(file)
        
        self.app.log(f"🔧 [ANÁLISIS] 📁 Archivos requeridos detectados: {cleaned_files}")
        return cleaned_files
    
    def _analyze_build_error(self, stderr: str, stdout: str):
        """Análisis detallado de errores de build"""
        error_output = stderr if stderr else stdout
        
        if "No such file or directory" in error_output:
            match = re.search(r"No such file or directory: '([^']*)'", error_output)
            if match:
                missing_file = match.group(1)
                self.app.notify(f"⚠ Archivo no encontrado: {missing_file}", severity="error")
            else:
                self.app.notify("⚠ Archivos faltantes en el contexto", severity="error")
                
        elif "COPY failed" in error_output:
            self.app.notify("⚠ Error en COPY - archivo no existe", severity="error")
            
        else:
            error_lines = error_output.split('\n')
            for line in error_lines:
                line = line.strip()
                if line and ('error' in line.lower() or 'ERROR' in line):
                    short_error = line[:100] + "..." if len(line) > 100 else line
                    self.app.notify(f"⚠ {short_error}", severity="error")
                    break

    # ========================================================================
    # GUARDAR DOCKERFILE (CON GESTIÓN DE PROYECTOS)
    # ========================================================================
    def save_dockerfile(self):
        """Guardar proyecto completo en archivo ZIP"""
        dockerfile_content = self.query_one("#dockerfile-preview", TextArea).text
        
        if len(dockerfile_content) < 50:
            self.app.notify("❌ Genera un Dockerfile valido primero", severity="error")
            return
        
        try:
            import zipfile
            import tempfile
            
            project_name = self._get_image_name()
            project_path = self._get_project_path(project_name)
            
            self.app.notify(f"ℹ Generando proyecto completo: {project_name}", severity="information")
            
            # 🔨 Generar todos los archivos del proyecto
            self._auto_generate_project_files(project_path, dockerfile_content)
            
            # 💾 Guardar Dockerfile
            dockerfile_path = project_path / "Dockerfile"
            with open(dockerfile_path, "w", encoding="utf-8") as f:
                f.write(dockerfile_content)
            
            # Crear archivo ZIP
            zip_filename = f"{project_name}.zip"
            zip_path = project_path.parent / zip_filename
            
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # Añadir todos los archivos del proyecto al ZIP
                for file_path in project_path.rglob('*'):
                    if file_path.is_file():
                        # Ruta relativa dentro del ZIP
                        arcname = file_path.relative_to(project_path.parent)
                        zipf.write(file_path, arcname)
                        self.app.log(f"+ Añadido al ZIP: {arcname}")
            
            # Mostrar informacion del ZIP
            zip_size = zip_path.stat().st_size / 1024  # KB
            file_count = len(list(project_path.rglob('*')))
            
            self.app.notify(f"✅ 💾 Proyecto guardado: {zip_path}", severity="success")
            self.app.notify(f"ℹ Archivos: {file_count} | Tamaño: {zip_size:.1f} KB", severity="information")
            self.app.log(f"✅ ZIP creado exitosamente: {zip_path}")
            
        except Exception as e:
            self.app.notify(f"❌ Error guardando proyecto: {str(e)}", severity="error")
            import traceback
            self.app.log(traceback.format_exc())

    # ========================================================================
    # UTILIDADES
    # ========================================================================
    def update_stats(self):
        """Actualizar estadísticas del Dockerfile"""
        content = self.query_one("#dockerfile-preview", TextArea).text
        
        lines = len(content.split('\n'))
        commands = sum(1 for line in content.split('\n') 
                      if line.strip() and not line.strip().startswith('#')
                      and any(line.strip().startswith(cmd) 
                             for cmd in ['FROM', 'RUN', 'COPY', 'ADD', 'EXPOSE', 
                                        'CMD', 'ENV', 'WORKDIR', 'USER', 'LABEL',
                                        'ARG', 'VOLUME', 'HEALTHCHECK', 'ENTRYPOINT']))
        layers = content.count('\nRUN ') + content.count('\nCOPY ') + content.count('\nADD ')
        
        self.query_one("#stat-lines", Label).update(f"Líneas: {lines}")
        self.query_one("#stat-commands", Label).update(f"Comandos: {commands}")
        self.query_one("#stat-layers", Label).update(f"Capas: {layers}")

    def clear_form(self):
        """ Limpiar formulario"""
        self.query_one("#select-template", Select).value = "none"
        self.query_one("#switch-multistage", Switch).value = False
        self.query_one("#input-base-image", Input).value = "python:3.11-slim"
        self.query_one("#input-author", Input).value = ""
        self.query_one("#input-description", Input).value = ""
        self.query_one("#input-version", Input).value = ""
        self.query_one("#input-workdir", Input).value = "/app"
        self.query_one("#input-user", Input).value = ""
        self.query_one("#input-ports", Input).value = ""
        self.query_one("#input-env-vars", TextArea).text = "NODE_ENV=production\nDEBUG=false"
        self.query_one("#input-build-args", TextArea).text = ""
        self.query_one("#input-system-packages", Input).value = ""
        self.query_one("#input-run-commands", TextArea).text = ""
        self.query_one("#input-cmd", Input).value = ""
        self.query_one("#input-entrypoint", Input).value = ""
        self.query_one("#input-volumes", Input).value = ""
        self.query_one("#input-healthcheck-cmd", Input).value = ""
        self.query_one("#input-healthcheck-interval", Input).value = "30"
        self.query_one("#input-healthcheck-timeout", Input).value = "3"
        self.query_one("#input-healthcheck-retries", Input).value = "3"
        self.query_one("#input-shell", Input).value = ""
        self.query_one("#input-stopsignal", Input).value = ""
        self.query_one("#input-onbuild", TextArea).text = ""
        self.query_one("#input-image-name", Input).value = "mi-app"
        
        self.query_one("#dockerfile-preview", TextArea).text = self._get_initial_dockerfile()
        self.update_stats()
        self.app.notify("\U0001F9F9 Formulario limpiado", severity="information")

    # ========================================================================
    # ACCIONES DE TECLADO
    # ========================================================================
    def action_generate_dockerfile(self):
        self.generate_dockerfile()

    def action_save_dockerfile(self):
        self.save_dockerfile()

    def action_import_dockerfile(self):
        self.import_dockerfile()

    def action_validate_dockerfile(self):
        self.validate_dockerfile_advanced()
        
    def action_execute_dockerfile(self):
        self.execute_dockerfile()
    
    def action_generate_files(self):
        self.generate_complementary_files()
    
    def action_save_template(self):
        """Acción: Guardar plantilla personalizada"""
        self.save_custom_template()
    
    def action_clear_form(self):
        """Acción: Limpiar formulario"""
        self.clear_form()