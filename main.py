import subprocess
import sys
import json
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QLineEdit, QLabel, 
                            QGridLayout, QDialog)
from PyQt5.QtCore import QThread, pyqtSignal, QTimer
import asyncio
import websockets
import qasync
from websocket import WebSocketServer
from vmix_api import VMixAPI
import os 
import traceback
import logging
import multiprocessing

# Защита от рекурсивного запуска в PyInstaller
if __name__ == '__main__':
    multiprocessing.freeze_support()

# Настройка логирования
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('vmix_control.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def get_resource_path(relative_path):
    """Получает абсолютный путь к ресурсу, работает для dev и для PyInstaller"""
    try:
        # PyInstaller создает временную папку и хранит путь в _MEIPASS
        base_path = sys._MEIPASS
        logger.debug(f"Running in PyInstaller bundle, base path: {base_path}")
    except Exception:
        base_path = os.path.abspath(".")
        logger.debug(f"Running in normal Python environment, base path: {base_path}")
    full_path = os.path.join(base_path, relative_path)
    logger.debug(f"Resource path for {relative_path}: {full_path}")
    return full_path

def get_config_path(filename):
    """Получает путь к конфигурационному файлу рядом с exe или в рабочей директории"""
    try:
        # Если запущен как exe, ищем рядом с исполняемым файлом
        if getattr(sys, 'frozen', False):
            # Получаем путь к exe файлу
            exe_dir = os.path.dirname(sys.executable)
            config_path = os.path.join(exe_dir, filename)
            logger.debug(f"Running as exe, config path: {config_path}")
        else:
            # Если запущен как скрипт, используем рабочую директорию
            config_path = os.path.join(os.path.abspath("."), filename)
            logger.debug(f"Running as script, config path: {config_path}")
        return config_path
    except Exception as e:
        logger.error(f"Error getting config path: {e}")
        return os.path.join(os.path.abspath("."), filename)

logger.info("Starting application...")

class ButtonConfig:
    def __init__(self):
        print("Initializing ButtonConfig...")
        self.config = {
            'vmix_ip': '127.0.0.1',
            'buttons': {},
            'default_send': 'NoPushButton3'
        }
        self.load_config()

    def load_config(self):
        try:
            config_path = get_config_path('button_config.json')
            with open(config_path, 'r') as f:
                self.config = json.load(f)
                print(f"Configuration loaded successfully from {config_path}")
        except FileNotFoundError:
            print("Config file not found, using default configuration")
            self.save_config()
        except Exception as e:
            print(f"Error loading config: {e}")
            self.save_config()

    def save_config(self):
        try:
            config_path = get_config_path('button_config.json')
            with open(config_path, 'w') as f:
                json.dump(self.config, f, indent=4)
                print(f"Configuration saved successfully to {config_path}")
        except Exception as e:
            print(f"Error saving config: {e}")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        print("Creating main window...")
        self.button_config = ButtonConfig()
        self.init_ui()
        self.multicast_thread = None
        self.websocket_thread = None

    def init_ui(self):
        print("Initializing UI...")
        self.setWindowTitle('vMix Control')
        self.setGeometry(100, 100, 800, 600)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        # IP адрес vMix
        ip_layout = QHBoxLayout()
        ip_label = QLabel('vMix IP:')
        self.ip_input = QLineEdit(self.button_config.config['vmix_ip'])
        self.ip_input.textChanged.connect(self.save_ip)
        ip_layout.addWidget(ip_label)
        ip_layout.addWidget(self.ip_input)
        layout.addLayout(ip_layout)

        # Кнопки
        buttons_layout = QGridLayout()
        self.buttons = {}
        
        # Создаем кнопки из конфигурации
        button_ids = list(self.button_config.config['buttons'].keys())
        rows = (len(button_ids) + 3) // 4  # Распределяем кнопки по 4 в ряд
        
        for i, button_id in enumerate(button_ids):
            row = i // 4
            col = i % 4
            
            button = QPushButton(button_id)  # Используем имя кнопки из конфига
            command = self.button_config.config['buttons'][button_id]
            
            if button_id == self.button_config.config['default_send']:
                tooltip = f"SEND BUTTON\nCommand: {command}" if command else "SEND BUTTON\nClick to set command"
                button.setStyleSheet("background-color: #4CAF50; color: white;")
            else:
                tooltip = f"Command: {command}" if command else "Click to set command"
            
            button.setToolTip(tooltip)
            button.clicked.connect(lambda checked, bid=button_id: self.configure_button(bid))
            self.buttons[button_id] = button
            buttons_layout.addWidget(button, row, col)

        layout.addLayout(buttons_layout)
        print("UI initialized")

    def save_ip(self):
        print(f"[Main] Updating vMix IP to: {self.ip_input.text()}")
        self.button_config.config['vmix_ip'] = self.ip_input.text()
        self.button_config.save_config()
        print("[Main] vMix IP updated successfully")

    def configure_button(self, button_id):
        dialog = CommandDialog(
            self.button_config.config['buttons'].get(button_id, ''),
            self
        )
        if dialog.exec():
            command = dialog.command_input.text()
            self.button_config.config['buttons'][button_id] = command
            tooltip = f"Command: {command}" if command else "Click to set command"
            if button_id == self.button_config.config['default_send']:
                tooltip = f"SEND BUTTON\nCommand: {command}" if command else "SEND BUTTON\nClick to set command"
            self.buttons[button_id].setToolTip(tooltip)
            self.button_config.save_config()
            print(f"[Main] Button {button_id} command updated: {command}")

    async def start_services(self):
        logger.info("Starting services...")
        try:
            # Запускаем сервисы как потоки вместо отдельных процессов
            logger.info("Starting services as threads...")
            
            # Импортируем и запускаем MulticastSender
            from esp32_multicome import main as multicast_main
            self.multicast_thread = QThread()
            self.multicast_thread.run = lambda: multicast_main()
            self.multicast_thread.start()
            logger.info("MulticastSender thread started")
            
            # Импортируем и запускаем WebSocketServer  
            from websocket import WebSocketServer
            websocket_server = WebSocketServer()
            self.websocket_thread = QThread()
            self.websocket_thread.run = lambda: asyncio.run(websocket_server.main())
            self.websocket_thread.start()
            logger.info("WebSocketServer thread started")
            
            logger.info("All services started successfully")
            
        except Exception as e:
            logger.error(f"Error starting services: {e}")
            logger.error(traceback.format_exc())
            raise

    def closeEvent(self, event):
        print("[Main] Closing application...")
        for thread_name, thread in [
            ("MulticastSender", self.multicast_thread),
            ("WebSocketServer", self.websocket_thread)
        ]:
            if thread and thread.isRunning():
                print(f"[Main] Terminating {thread_name} thread...")
                thread.terminate()
                if not thread.wait(3000):  # Ждем 3 секунды
                    print(f"[Main] {thread_name} thread did not terminate, forcing quit...")
                    thread.quit()
                    thread.wait()
                else:
                    print(f"[Main] {thread_name} thread terminated successfully")
        event.accept()

class CommandDialog(QDialog):
    def __init__(self, current_command, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Set Command')
        layout = QVBoxLayout(self)

        self.command_input = QLineEdit(current_command)
        layout.addWidget(QLabel('Enter vMix API Command:'))
        layout.addWidget(self.command_input)

        buttons = QHBoxLayout()
        ok_button = QPushButton('OK')
        ok_button.clicked.connect(self.accept)
        cancel_button = QPushButton('Cancel')
        cancel_button.clicked.connect(self.reject)
        buttons.addWidget(ok_button)
        buttons.addWidget(cancel_button)
        layout.addLayout(buttons)

async def main():
    try:
        logger.info("Initializing QApplication...")
        app = QApplication(sys.argv)
        loop = qasync.QEventLoop(app)
        asyncio.set_event_loop(loop)
        
        logger.info("Creating main window...")
        window = MainWindow()
        window.show()
        
        logger.info("Starting main application loop...")
        
        with loop:
            await window.start_services()
            logger.info("Services started, entering event loop...")
            await loop.run_forever()
    except Exception as e:
        logger.error(f"Fatal error in main: {e}")
        logger.error(traceback.format_exc())
        raise

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        logger.error(traceback.format_exc())
        input("Press Enter to exit...")  # Добавляем паузу перед закрытием
        sys.exit(1) 