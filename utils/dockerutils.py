"""
dockerutils.py - Wrapper de compatibilidad (corregido)
Este archivo mantiene compatibilidad con imports antiguos.
Toda la funcionalidad está en utils.py

IMPORTANTE: Usa importación relativa para evitar circular import
"""

# Importación relativa desde el mismo paquete
from .utils import DockerUtils, retry_on_failure, logger

# Exportar para que estén disponibles
__all__ = ['DockerUtils', 'retry_on_failure', 'logger']