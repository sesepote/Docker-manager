#!/usr/bin/env python3
"""
Docker Manager
"""

from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Static, Button, Label
from textual.screen import Screen
from textual.binding import Binding

from utils import DockerUtils

from screens.menu import MainMenuScreen
from screens.dashboard import DashboardScreen
from screens.containers import ContainersScreen
from screens.images import ImagesScreen
from screens.builder import DockerfileBuilderScreen
from screens.stacks import StacksScreen
from screens.networks import NetworksScreen
from screens.volumes import VolumesScreen
from screens.security import SecurityScreen


class DockerManager(App):
    """Docker Manager"""
    
    CSS_PATH = "styles/styles.tcss"
    
    TITLE = "Docker Manager"
    SUB_TITLE = "Menu Principal"
    
    BINDINGS = [
        Binding("f12", "quit", "Salir"),
    ]
    
    SCREENS = {
        "menu": MainMenuScreen,
        "dashboard": DashboardScreen,
        "containers": ContainersScreen,
        "images": ImagesScreen,
        "builder": DockerfileBuilderScreen,
        "stacks": StacksScreen,
        "networks": NetworksScreen,
        "volumes": VolumesScreen,
        "security": SecurityScreen,
    }
    
    def __init__(self):
        super().__init__()
    
    def on_mount(self):
        self.push_screen(MainMenuScreen())
    
    def on_button_pressed(self, event: Button.Pressed):
        button_id = event.button.id
        
        screen_map = {
            "btn-dashboard": "dashboard",
            "btn-containers": "containers",
            "btn-images": "images",
            "btn-builder": "builder",
            "btn-stacks": "stacks",
            "btn-networks": "networks",
            "btn-volumes": "volumes",
            "btn-security": "security",
            "btn-back": "menu",
            "btn-refresh": "refresh",
        }
        
        if button_id in screen_map:
            if button_id == "btn-refresh":
                self.refresh_current_screen()
            else:
                self.show_screen(screen_map[button_id])
    
    def show_screen(self, screen_name: str):
        if screen_name in self.SCREENS:
            self.pop_screen()
            self.push_screen(self.SCREENS[screen_name]())
            self.sub_title = screen_name.capitalize()
    
    def refresh_current_screen(self):
        current = self.screen
        if hasattr(current, 'refresh_containers'):
            current.refresh_containers()
        elif hasattr(current, 'refresh_images'):
            current.refresh_images()
        elif hasattr(current, 'update_dashboard'):
            current.update_dashboard()
    
    def action_show_menu(self): self.show_screen("menu")
    def action_show_dashboard(self): self.show_screen("dashboard")
    def action_show_containers(self): self.show_screen("containers")
    def action_show_images(self): self.show_screen("images")
    def action_show_builder(self): self.show_screen("builder")
    def action_show_stacks(self): self.show_screen("stacks")
    def action_show_networks(self): self.show_screen("networks")
    def action_show_volumes(self): self.show_screen("volumes")


if __name__ == "__main__":
    app = DockerManager()
    app.run()