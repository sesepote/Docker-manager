"""
Docker Manager - Utilidades optimizadas para Docker
GestiÃ³n eficiente de Docker con streaming en tiempo real
"""
import subprocess
import json
import logging
import re
from typing import List, Dict, Optional, Tuple, Generator
from functools import wraps, lru_cache
import time

# Configurar logging
logging.basicConfig(level=logging.WARNING, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def retry_on_failure(max_retries: int = 2, delay: float = 0.5):
    """Decorador para reintentar operaciones fallidas"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1:
                        logger.error(f"{func.__name__} fallÃ³ despuÃ©s de {max_retries} intentos: {e}")
                        raise
                    logger.warning(f"{func.__name__} intento {attempt + 1} fallÃ³, reintentando...")
                    time.sleep(delay)
            return None
        return wrapper
    return decorator


class DockerUtils:
    """Clase optimizada para interactuar con Docker CLI"""
    
    # Timeouts diferenciados segÃºn operaciÃ³n
    TIMEOUT_SHORT = 5
    TIMEOUT_MEDIUM = 10
    TIMEOUT_LONG = 30
    
    # Cache para verificaciÃ³n de Docker
    _docker_available_cache = None
    _cache_time = 0
    _cache_duration = 30  # Segundos
    
    @staticmethod
    def _run_command(args: List[str], timeout: int = TIMEOUT_MEDIUM, 
                     check: bool = False) -> Optional[subprocess.CompletedProcess]:
        """
        Ejecuta comando Docker de forma segura y eficiente
        
        Args:
            args: Lista de argumentos del comando docker
            timeout: Timeout en segundos
            check: Si True, lanza excepciÃ³n en error
            
        Returns:
            CompletedProcess si exitoso, None si falla
        """
        try:
            result = subprocess.run(
                ["docker"] + args,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=timeout,
                check=check
            )
            
            if not check and result.returncode != 0:
                logger.debug(f"Comando fallÃ³: docker {' '.join(args)}")
                return None
                
            return result
            
        except subprocess.TimeoutExpired:
            logger.error(f"Timeout ({timeout}s): docker {' '.join(args)}")
            return None
        except FileNotFoundError:
            logger.error("Docker no estÃ¡ instalado o no estÃ¡ en PATH")
            return None
        except Exception as e:
            logger.error(f"Error ejecutando comando: {e}")
            return None
    
    @staticmethod
    def _parse_json_lines(output: str) -> List[Dict]:
        """Parsea lÃ­neas JSON de forma robusta"""
        if not output or not output.strip():
            return []
            
        items = []
        for line in output.strip().split('\n'):
            if line := line.strip():
                try:
                    items.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return items
    
    @staticmethod
    @lru_cache(maxsize=1)
    def check_docker() -> Tuple[bool, str]:
        """
        Verifica si Docker estÃ¡ instalado y en ejecuciÃ³n (con cache)
        
        Returns:
            Tupla (disponible, mensaje)
        """
        result = DockerUtils._run_command(["--version"], timeout=DockerUtils.TIMEOUT_SHORT)
        if result and result.returncode == 0:
            return True, result.stdout.strip()
        
        result = DockerUtils._run_command(["version"], timeout=DockerUtils.TIMEOUT_SHORT)
        if result:
            return False, "Docker instalado pero no estÃ¡ corriendo"
        return False, "Docker no estÃ¡ instalado"
    
    @staticmethod
    def is_docker_available() -> bool:
        """Verifica disponibilidad de Docker con cache temporal"""
        current_time = time.time()
        if (DockerUtils._docker_available_cache is not None and 
            current_time - DockerUtils._cache_time < DockerUtils._cache_duration):
            return DockerUtils._docker_available_cache
        
        available = DockerUtils.check_docker()[0]
        DockerUtils._docker_available_cache = available
        DockerUtils._cache_time = current_time
        return available
    
    @staticmethod
    def docker_info() -> Optional[Dict]:
        """Obtiene informaciÃ³n general de Docker"""
        result = DockerUtils._run_command(
            ["info", "--format", "{{json .}}"],
            timeout=DockerUtils.TIMEOUT_SHORT
        )
        
        if result and result.stdout.strip():
            try:
                return json.loads(result.stdout)
            except json.JSONDecodeError as e:
                logger.error(f"Error parseando docker info: {e}")
        return None
    
    
    @staticmethod
    def docker_version() -> Optional[Dict]:
        """Obtiene informaciÃ³n de versiÃ³n de Docker (incluye API version y OS)"""
        result = DockerUtils._run_command(
            ["version", "--format", "{{json .}}"],
            timeout=DockerUtils.TIMEOUT_SHORT
        )
        
        if result and result.stdout.strip():
            try:
                return json.loads(result.stdout)
            except json.JSONDecodeError as e:
                logger.error(f"Error parseando docker version: {e}")
        return None

    @staticmethod
    def get_containers(all_containers: bool = True) -> List[Dict]:
        """Obtiene lista de contenedores"""
        args = ["ps", "--format", "{{json .}}", "--no-trunc"]
        if all_containers:
            args.append("-a")
            
        result = DockerUtils._run_command(args, timeout=DockerUtils.TIMEOUT_MEDIUM)
        return DockerUtils._parse_json_lines(result.stdout) if result else []
    
    @staticmethod
    def get_images() -> List[Dict]:
        """Obtiene lista de imÃ¡genes"""
        result = DockerUtils._run_command(
            ["images", "--format", "{{json .}}", "--no-trunc"],
            timeout=DockerUtils.TIMEOUT_MEDIUM
        )
        return DockerUtils._parse_json_lines(result.stdout) if result else []
    
    @staticmethod
    def get_volumes() -> List[Dict]:
        """Obtiene lista de volÃºmenes"""
        result = DockerUtils._run_command(
            ["volume", "ls", "--format", "{{json .}}"],
            timeout=DockerUtils.TIMEOUT_MEDIUM
        )
        return DockerUtils._parse_json_lines(result.stdout) if result else []
    
    @staticmethod
    def get_networks() -> List[Dict]:
        """Obtiene lista de redes"""
        result = DockerUtils._run_command(
            ["network", "ls", "--format", "{{json .}}"],
            timeout=DockerUtils.TIMEOUT_MEDIUM
        )
        return DockerUtils._parse_json_lines(result.stdout) if result else []
    
    @staticmethod
    def stream_all_containers_stats() -> Generator[Dict[str, Dict], None, None]:
        """
        Stream continuo de estadÃ­sticas en tiempo real
        
        Yields:
            Dict[str, Dict]: Diccionario con container_id como clave y stats como valor
            
        Uso:
            for stats in DockerUtils.stream_all_containers_stats():
                print(stats)
                # stats se actualiza automÃ¡ticamente
        """
        process = None
        try:
            # Verificar que Docker estÃ© disponible antes de iniciar
            if not DockerUtils.is_docker_available():
                logger.warning("Docker no estÃ¡ disponible")
                return
            
            # Iniciar proceso para streaming continuo
            process = subprocess.Popen(
                ["docker", "stats", "--no-trunc", "--format",
                 "{{.ID}}|{{.Name}}|{{.CPUPerc}}|{{.MemPerc}}|{{.MemUsage}}|{{.NetIO}}|{{.BlockIO}}|{{.PIDs}}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace',
                bufsize=1  # Line buffered
            )
            
            # Leer lÃ­neas continuamente
            for line in iter(process.stdout.readline, ''):
                if not line.strip():
                    continue
                
                # Parsear lÃ­nea
                stats_dict = DockerUtils._parse_stats_line(line)
                if stats_dict:
                    yield stats_dict
                    
        except FileNotFoundError:
            logger.error("Docker no estÃ¡ instalado o no estÃ¡ en PATH")
        except Exception as e:
            logger.error(f"Error en stream: {e}")
        finally:
            if process:
                try:
                    process.terminate()
                    process.wait(timeout=2)
                except:
                    try:
                        process.kill()
                    except:
                        pass
    
    @staticmethod
    def _parse_stats_line(line: str) -> Dict[str, Dict]:
        """
        Parsea una lÃ­nea del output de docker stats
        
        Formato: ID|Name|CPU%|MEM%|MemUsage|NetIO|BlockIO|PIDs
        """
        parts = line.strip().split('|')
        if len(parts) < 4:
            return {}
        
        try:
            container_id = parts[0].strip()
            container_name = parts[1].strip() if len(parts) > 1 else 'Unknown'
            
            # Parsear CPU (viene como "0.50%")
            cpu_str = parts[2].strip() if len(parts) > 2 else '0%'
            cpu_percent = float(cpu_str.replace('%', '').strip())
            
            # Parsear MEM% (viene como "1.16%")
            mem_str = parts[3].strip() if len(parts) > 3 else '0%'
            mem_percent = float(mem_str.replace('%', '').strip())
            
            # Resto de campos
            mem_usage = parts[4].strip() if len(parts) > 4 else 'N/A'
            net_io = parts[5].strip() if len(parts) > 5 else 'N/A'
            block_io = parts[6].strip() if len(parts) > 6 else 'N/A'
            pids = parts[7].strip() if len(parts) > 7 else 'N/A'
            
            return {
                container_id: {
                    'name': container_name,
                    'cpu_percent': cpu_percent,
                    'mem_percent': mem_percent,
                    'mem_usage': mem_usage,
                    'net_io': net_io,
                    'block_io': block_io,
                    'pids': pids
                }
            }
            
        except (ValueError, IndexError) as e:
            logger.debug(f"Error parseando lÃ­nea: {e}")
            return {}
    
    @staticmethod
    @retry_on_failure(max_retries=2, delay=1)
    def start_container(container_id: str) -> Tuple[bool, str]:
        """Inicia un contenedor"""
        result = DockerUtils._run_command(
            ["start", container_id],
            timeout=DockerUtils.TIMEOUT_LONG
        )
        
        if result and result.returncode == 0:
            logger.info(f"Contenedor {container_id} iniciado")
            return True, f"Contenedor {container_id} iniciado"
        return False, f"Error al iniciar contenedor {container_id}"
    
    @staticmethod
    @retry_on_failure(max_retries=2, delay=1)
    def stop_container(container_id: str, timeout_seconds: int = 10) -> Tuple[bool, str]:
        """Detiene un contenedor"""
        result = DockerUtils._run_command(
            ["stop", "-t", str(timeout_seconds), container_id],
            timeout=DockerUtils.TIMEOUT_LONG + timeout_seconds
        )
        
        if result and result.returncode == 0:
            logger.info(f"Contenedor {container_id} detenido")
            return True, f"Contenedor {container_id} detenido"
        return False, f"Error al detener contenedor {container_id}"
    
    @staticmethod
    def pause_container(container_id: str) -> Tuple[bool, str]:
        """Pausa un contenedor"""
        result = DockerUtils._run_command(
            ["pause", container_id],
            timeout=DockerUtils.TIMEOUT_SHORT
        )
        
        if result and result.returncode == 0:
            return True, f"Contenedor {container_id} pausado"
        return False, f"Error al pausar contenedor {container_id}"
    
    @staticmethod
    def unpause_container(container_id: str) -> Tuple[bool, str]:
        """Reanuda un contenedor pausado"""
        result = DockerUtils._run_command(
            ["unpause", container_id],
            timeout=DockerUtils.TIMEOUT_SHORT
        )
        
        if result and result.returncode == 0:
            return True, f"Contenedor {container_id} reanudado"
        return False, f"Error al reanudar contenedor {container_id}"
    
    @staticmethod
    def restart_container(container_id: str, timeout_seconds: int = 10) -> Tuple[bool, str]:
        """Reinicia un contenedor"""
        result = DockerUtils._run_command(
            ["restart", "-t", str(timeout_seconds), container_id],
            timeout=DockerUtils.TIMEOUT_LONG + timeout_seconds
        )
        
        if result and result.returncode == 0:
            return True, f"Contenedor {container_id} reiniciado"
        return False, f"Error al reiniciar contenedor {container_id}"
    
    @staticmethod
    def remove_container(container_id: str, force: bool = False) -> Tuple[bool, str]:
        """Elimina un contenedor"""
        args = ["rm"]
        if force:
            args.append("-f")
        args.append(container_id)
        
        result = DockerUtils._run_command(args, timeout=DockerUtils.TIMEOUT_MEDIUM)
        
        if result and result.returncode == 0:
            return True, f"Contenedor {container_id} eliminado"
        
        error = result.stderr if result else "Error desconocido"
        return False, f"Error: {error}"
    
    @staticmethod
    def remove_image(image_id: str, force: bool = False) -> Tuple[bool, str]:
        """Elimina una imagen"""
        args = ["rmi"]
        if force:
            args.append("-f")
        args.append(image_id)
        
        result = DockerUtils._run_command(args, timeout=DockerUtils.TIMEOUT_MEDIUM)
        
        if result and result.returncode == 0:
            return True, f"Imagen {image_id} eliminada"
        
        error = result.stderr if result else "Error desconocido"
        return False, f"Error: {error}"
    
    @staticmethod
    def get_container_logs(container_id: str, lines: int = 100) -> str:
        """Obtiene los logs de un contenedor"""
        result = DockerUtils._run_command(
            ["logs", "--tail", str(lines), container_id],
            timeout=DockerUtils.TIMEOUT_MEDIUM
        )
        
        if result:
            return result.stdout + result.stderr
        return f"Error al obtener logs del contenedor {container_id}"
    
    @staticmethod
    def get_container_logs_since(container_id: str, seconds: int = 10) -> str:
        """Obtiene logs recientes de un contenedor (Ãºltimos N segundos)"""
        result = DockerUtils._run_command(
            ["logs", "--since", f"{seconds}s", "--timestamps", container_id],
            timeout=DockerUtils.TIMEOUT_SHORT
        )
        
        if result and result.stdout:
            return result.stdout
        return ""
    
    @staticmethod
    def inspect_container(container_id: str) -> Optional[Dict]:
        """Inspecciona un contenedor y devuelve informaciÃ³n detallada"""
        result = DockerUtils._run_command(
            ["inspect", container_id],
            timeout=DockerUtils.TIMEOUT_MEDIUM
        )
        
        if result and result.stdout.strip():
            try:
                data = json.loads(result.stdout)
                return data[0] if data else None
            except (json.JSONDecodeError, IndexError):
                pass
        return None
    
    @staticmethod
    def pull_image(image_name: str) -> Tuple[bool, str]:
        """Descarga una imagen de Docker Hub"""
        result = DockerUtils._run_command(
            ["pull", image_name],
            timeout=DockerUtils.TIMEOUT_LONG * 3  # Pull puede tardar
        )
        
        if result and result.returncode == 0:
            return True, result.stdout
        
        error = result.stderr if result else "Error al descargar imagen"
        return False, error
    
    @staticmethod
    def build_image(dockerfile_path: str, tag: str, context: str = '.') -> Tuple[bool, str]:
        """Construye una imagen desde un Dockerfile"""
        result = DockerUtils._run_command(
            ["build", "-t", tag, "-f", dockerfile_path, context],
            timeout=DockerUtils.TIMEOUT_LONG * 3  # Build puede tardar
        )
        
        if result and result.returncode == 0:
            return True, result.stdout
        
        error = result.stderr if result else "Error al construir imagen"
        return False, error
    
    @staticmethod
    def prune_system() -> Tuple[bool, str]:
        """Limpia recursos no utilizados de Docker"""
        result = DockerUtils._run_command(
            ["system", "prune", "-f"],
            timeout=DockerUtils.TIMEOUT_LONG
        )
        
        if result and result.returncode == 0:
            return True, result.stdout
        
        error = result.stderr if result else "Error al limpiar sistema"
        return False, error
    
    # ========== FUNCIONES DE VOLÚMENES ==========
    
    @staticmethod
    def create_volume(name: str, driver: str = "local", labels: str = "") -> bool:
        """
        Crear un nuevo volumen Docker
        
        Args:
            name: Nombre del volumen
            driver: Driver del volumen (local, nfs, etc.)
            labels: Labels en formato key=value,key2=value2
        
        Returns:
            True si se creó exitosamente, False en caso contrario
        """
        try:
            args = ["volume", "create", name, "--driver", driver]
            
            # Añadir labels si se proporcionan
            if labels:
                for label in labels.split(","):
                    label = label.strip()
                    if label:
                        args.extend(["--label", label])
            
            result = DockerUtils._run_command(args, timeout=DockerUtils.TIMEOUT_MEDIUM)
            return result is not None and result.returncode == 0
        
        except Exception as e:
            logger.error(f"Error al crear volumen: {e}")
            return False
    
    @staticmethod
    def remove_volume(name: str, force: bool = False) -> bool:
        """
        Eliminar un volumen Docker
        
        Args:
            name: Nombre del volumen
            force: Si True, fuerza la eliminación
        
        Returns:
            True si se eliminó exitosamente, False en caso contrario
        """
        try:
            args = ["volume", "rm", name]
            if force:
                args.append("-f")
            
            result = DockerUtils._run_command(args, timeout=DockerUtils.TIMEOUT_MEDIUM)
            return result is not None and result.returncode == 0
        
        except Exception as e:
            logger.error(f"Error al eliminar volumen: {e}")
            return False
    
    @staticmethod
    def inspect_volume(name: str) -> Optional[Dict]:
        """
        Inspeccionar un volumen Docker
        
        Args:
            name: Nombre del volumen
        
        Returns:
            Diccionario con información del volumen o None si falla
        """
        try:
            result = DockerUtils._run_command(
                ["volume", "inspect", name],
                timeout=DockerUtils.TIMEOUT_SHORT
            )
            
            if result and result.returncode == 0 and result.stdout:
                volumes = json.loads(result.stdout)
                return volumes[0] if volumes else None
            
            return None
        
        except Exception as e:
            logger.error(f"Error al inspeccionar volumen: {e}")
            return None
    
    @staticmethod
    def prune_volumes() -> Tuple[bool, str]:
        """
        Eliminar volúmenes no utilizados
        
        Returns:
            Tupla (éxito: bool, mensaje: str)
        """
        try:
            result = DockerUtils._run_command(
                ["volume", "prune", "-f"],
                timeout=DockerUtils.TIMEOUT_LONG
            )
            
            if result and result.returncode == 0:
                return True, result.stdout
            
            error = result.stderr if result else "Error al limpiar volúmenes"
            return False, error
        
        except Exception as e:
            logger.error(f"Error al limpiar volúmenes: {e}")
            return False, str(e)
    
    @staticmethod
    def get_volume_size(name: str) -> Optional[str]:
        """
        Obtener el tamaño de un volumen (aproximado)
        
        Args:
            name: Nombre del volumen
        
        Returns:
            String con el tamaño o None si no se puede determinar
        """
        try:
            # Inspeccionar volumen para obtener mountpoint
            volume_info = DockerUtils.inspect_volume(name)
            if not volume_info or 'Mountpoint' not in volume_info:
                return None
            
            mountpoint = volume_info['Mountpoint']
            
            # Usar du para obtener el tamaño (requiere permisos)
            result = subprocess.run(
                ["du", "-sh", mountpoint],
                capture_output=True,
                text=True,
                timeout=DockerUtils.TIMEOUT_MEDIUM
            )
            
            if result.returncode == 0 and result.stdout:
                # El output es algo como "2.1G    /path/to/volume"
                size = result.stdout.split()[0]
                return size
            
            return None
        
        except Exception as e:
            logger.debug(f"No se pudo obtener tamaño del volumen: {e}")
            return None
    
    @staticmethod
    def list_volume_containers(volume_name: str) -> List[str]:
        """
        Listar contenedores que usan un volumen específico
        
        Args:
            volume_name: Nombre del volumen
        
        Returns:
            Lista de nombres de contenedores
        """
        try:
            # Obtener todos los contenedores con sus montajes
            result = DockerUtils._run_command(
                ["ps", "-a", "--format", "{{json .}}"],
                timeout=DockerUtils.TIMEOUT_MEDIUM
            )
            
            if not result or result.returncode != 0:
                return []
            
            containers_using_volume = []
            containers = DockerUtils._parse_json_lines(result.stdout)
            
            for container in containers:
                # Inspeccionar cada contenedor para ver sus volúmenes
                inspect_result = DockerUtils._run_command(
                    ["inspect", container.get("ID", "")],
                    timeout=DockerUtils.TIMEOUT_SHORT
                )
                
                if inspect_result and inspect_result.stdout:
                    try:
                        container_info = json.loads(inspect_result.stdout)[0]
                        mounts = container_info.get("Mounts", [])
                        
                        for mount in mounts:
                            if mount.get("Type") == "volume" and mount.get("Name") == volume_name:
                                containers_using_volume.append(container.get("Names", "Unknown"))
                                break
                    except:
                        continue
            
            return containers_using_volume
        
        except Exception as e:
            logger.error(f"Error al listar contenedores del volumen: {e}")
            return []
            
    @staticmethod
    def backup_volume(volume_name: str, backup_path: str = None) -> Tuple[bool, str]:
        """
        Crear backup real de un volumen Docker
        
        Args:
            volume_name: Nombre del volumen a respaldar
            backup_path: Ruta donde guardar el backup (opcional)
            
        Returns:
            Tupla (éxito, mensaje_o_ruta)
        """
        try:
            import os
            from datetime import datetime
            
            # Si no se especifica path, usar directorio actual
            if backup_path is None:
                backup_path = os.getcwd()
            
            # Crear directorio de backups si no existe
            os.makedirs(backup_path, exist_ok=True)
            
            # Nombre del archivo de backup
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"{volume_name}_backup_{timestamp}.tar.gz"
            backup_filepath = os.path.join(backup_path, backup_filename)
            
            # Verificar que el volumen existe
            volume_info = DockerUtils.inspect_volume(volume_name)
            if not volume_info:
                return False, f"El volumen '{volume_name}' no existe"
            
            # Crear comando Docker para backup
            command = [
                "docker", "run", "--rm",
                "-v", f"{volume_name}:/source:ro",  # Montar volumen como solo lectura
                "-v", f"{backup_path}:/backup",
                "alpine",
                "tar", "czf", f"/backup/{backup_filename}", "-C", "/source", "."
            ]
            
            # Ejecutar el comando
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=300  # 5 minutos timeout
            )
            
            if result.returncode == 0:
                # Verificar que el archivo se creó
                if os.path.exists(backup_filepath):
                    file_size = os.path.getsize(backup_filepath)
                    return True, backup_filepath
                else:
                    return False, "Backup completado pero archivo no encontrado"
            else:
                error_msg = result.stderr.strip() if result.stderr else "Error desconocido"
                return False, f"Error en docker: {error_msg}"
                
        except subprocess.TimeoutExpired:
            return False, "Timeout: el backup tardó demasiado (más de 5 minutos)"
        except Exception as e:
            return False, f"Error inesperado: {str(e)}"