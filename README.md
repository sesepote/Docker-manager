# 🐳 Docker Manager

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Textual](https://img.shields.io/badge/Textual-0.64.0-purple.svg)](https://textual.textualize.io/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey.svg)](https://github.com)

Una aplicación TUI (Terminal User Interface) moderna y completa para gestionar Docker desde la terminal con una interfaz elegante y eficiente.

![Docker Manager](https://img.shields.io/badge/Status-Active-success.svg)

---

## ✨ Características Principales

### 📊 Dashboard en Tiempo Real
- **Monitoreo streaming**: CPU, RAM, RED e I/O actualizados en tiempo real
- **Gráficos ASCII**: Tendencias visuales de uso de recursos
- **Métricas agregadas**: Estadísticas globales del sistema
- **Logs en vivo**: Visualización de logs recientes de contenedores

### 📦 Gestión de Contenedores
- Listado completo con estado, imagen y puertos
- Operaciones: Iniciar, pausar, detener, eliminar
- Actualización automática cada 5 segundos
- Soporte para todos los contenedores o solo activos

### 💿 Gestión de Imágenes
- Visualización de imágenes locales
- Eliminación de imágenes (con forzado si están en uso)
- Información detallada: ID, repositorio, tag, tamaño

### 🔧 Constructor de Dockerfiles
- **Interfaz visual** para crear Dockerfiles sin escribir código
- **Plantillas predefinidas**: Python Flask/Django, Node.js, Go, Nginx
- **Multi-stage builds** con un clic
- **Validación avanzada** con recomendaciones de seguridad
- **Generación automática** de archivos complementarios (requirements.txt, package.json, etc.)
- **Gestión de proyectos** por carpetas
- **Ejecución directa**: construye la imagen desde la interfaz

### 🚀 Gestión de Stacks
- **Stacks predefinidos**: LAMP, LEMP, WordPress, Nextcloud
- **Despliegue con un clic**
- **Import/Export** de configuraciones JSON
- **Generación automática** de docker-compose.yml
- **Logs en tiempo real** de servicios
- **Editor JSON integrado**

### 🌐 Gestión de Redes
- **CRUD completo**: Crear, listar, conectar, desconectar, eliminar
- **Configuración IPAM** avanzada (subredes, gateways, rangos IP)
- **Visualización de topología** en ASCII art
- **Herramientas de diagnóstico**: ping, traceroute, DNS lookup desde contenedores
- **Import/Export** de configuraciones de red
- **Documentación integrada** de Docker Networking

### 💾 Gestión de Volúmenes
- **CRUD completo** de volúmenes
- **Soporte para múltiples drivers**: local, NFS, tmpfs, Azure, AWS
- **Backup real** de volúmenes a archivos .tar.gz
- **Inspección detallada** con información de uso
- **Estadísticas globales**: total, espacio usado, por driver

### 🛡️ Centro de Seguridad
- **Escaneo de vulnerabilidades** con Trivy (CVE database)
- **Auditoría de contenedores**: privilegios, usuario root, capabilities
- **Compliance CIS Docker Benchmark** (8+ verificaciones)
- **Análisis de redes** y configuraciones
- **CVEs recientes** desde NIST NVD
- **Generación de reportes** de seguridad completos

---

## 🚀 Instalación

### Requisitos Previos
- **Python 3.10 o superior**
- **Docker** instalado y en ejecución
- **pip** (gestor de paquetes de Python)

### Instalación Rápida

```bash
# Clonar el repositorio
git clone https://github.com/tu-usuario/docker-manager-pro.git
cd docker-manager-pro

# Crear entorno virtual (recomendado)
python -m venv venv

# Activar entorno virtual
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# Instalar dependencias
pip install textual==0.64.0

# Ejecutar la aplicación
python main.py
```

### Instalación de Herramientas Opcionales

Para aprovechar todas las funcionalidades, instala estas herramientas:

#### Trivy (Escaneo de Vulnerabilidades)
```bash
# Linux (Debian/Ubuntu)
sudo apt-get install -y trivy

# macOS (Homebrew)
brew install trivy

# Windows
# Descargar desde: https://github.com/aquasecurity/trivy/releases
```

---

## 📖 Uso

### Ejecución
```bash
python main.py
```

### Navegación

#### Teclado
- **F1-F8**: Acceso directo a secciones
- **Tab**: Navegar entre elementos
- **Enter**: Seleccionar/Activar
- **Escape**: Volver/Cancelar
- **F12**: Salir de la aplicación

#### Atajos por Módulo

**Contenedores** (`containers.py`)
- `r`: Actualizar lista
- `s`: Iniciar contenedor
- `p`: Pausar contenedor
- `d`: Detener contenedor

**Imágenes** (`images.py`)
- `r`: Actualizar lista
- `d`: Eliminar imagen

**Constructor** (`builder.py`)
- `G`: Generar Dockerfile
- `S`: Guardar proyecto
- `V`: Validar
- `E`: Ejecutar build
- `F`: Generar archivos complementarios

**Redes** (`networks.py`)
- `r`: Actualizar
- `n`: Nueva red
- `d`: Eliminar red
- `i`: Configuración IPAM
- `t`: Ver topología
- `g`: Diagnóstico de red

**Volúmenes** (`volumes.py`)
- `r`: Actualizar
- `n`: Nuevo volumen
- `d`: Eliminar volumen
- `b`: Backup
- `i`: Inspeccionar

**Seguridad** (`security.py`)
- `s`: Escanear todo
- `v`: Escanear vulnerabilidades
- `a`: Auditoría
- `c`: Verificar compliance
- `g`: Generar reporte

---

## 🎯 Casos de Uso

### 1. Monitoreo en Tiempo Real
```
Inicio → Dashboard (F2)
- Visualiza CPU, RAM, RED, I/O en tiempo real
- Gráficos de tendencias
- Alertas automáticas
```

### 2. Crear y Desplegar una Aplicación Python
```
Inicio → Constructor (F5)
1. Selecciona plantilla "Python Flask"
2. Personaliza configuración
3. Genera Dockerfile
4. Genera archivos complementarios (requirements.txt, app.py)
5. Ejecuta build
6. Ve al módulo de Contenedores para iniciar
```

### 3. Desplegar Stack WordPress
```
Inicio → Stacks (F6)
1. Click en tarjeta "WordPress"
2. El stack se despliega automáticamente
3. Accede a http://localhost:8083
```

### 4. Backup de Volúmenes
```
Inicio → Volúmenes (F8)
1. Selecciona volumen de datos
2. Presiona 'b' para backup
3. El backup se guarda en ./docker_exports/
```

### 5. Auditoría de Seguridad
```
Inicio → Seguridad (F9)
1. Presiona 's' para escaneo completo
2. Revisa vulnerabilidades, compliance y auditoría
3. Presiona 'g' para generar reporte
```

---

## 🛠️ Tecnologías

- **[Textual](https://textual.textualize.io/)**: Framework TUI moderno para Python
- **[Docker CLI](https://docs.docker.com/engine/reference/commandline/cli/)**: Interacción con Docker Engine
- **[Trivy](https://github.com/aquasecurity/trivy)**: Escáner de vulnerabilidades (opcional)
- **Python 3.10+**: Lenguaje base

---

## 📦 Dependencias

```txt
textual==0.64.0
```

Todas las demás dependencias son parte de la biblioteca estándar de Python.

---

## 🔧 Configuración Avanzada

### Crear Stacks Personalizados

1. Crea un archivo JSON en `stacks/`:

```json
{
  "name": "Mi Stack",
  "description": "Stack personalizado",
  "services": ["servicio1", "servicio2"],
  "icon": "🚀",
  "ports": ["8000:80"],
  "database": false
}
```

2. Reinicia la aplicación

---

## 📝 Licencia

Este proyecto está bajo la licencia MIT. Ver archivo `LICENSE` para más detalles.

---

## 🔗 Enlaces Útiles

- [Documentación de Docker](https://docs.docker.com/)
- [Documentación de Textual](https://textual.textualize.io/)
- [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker)
- [NIST National Vulnerability Database](https://nvd.nist.gov/)

---

**⭐ Si te ha resultado útil, considera darle una estrella al repositorio**
