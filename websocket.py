import asyncio
import websockets
import json
import logging
from vmix_api import VMixAPI
import sys
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('WebSocket')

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

class WebSocketServer:
    def __init__(self):
        logger.info("Initializing server...")
        self.port = 85
        self.vmix_api = None
        self.button_config = self.load_config()
        self.last_button = None  # Последняя полученная кнопка
        self.stored_command = None  # Сохраненная команда
        logger.info("Server initialized on port %d", self.port)

    def load_config(self):
        try:
            config_path = get_config_path('button_config.json')
            with open(config_path, 'r') as f:
                config = json.load(f)
                logger.info(f"Configuration loaded from {config_path}")
                return config
        except Exception as e:
            logger.error("Error loading configuration: %s", e)
            return {'vmix_ip': '127.0.0.1', 'buttons': {}, 'default_send': '15'}

    async def handle_client(self, websocket):
        try:
            async for message in websocket:
                try:
                    button_id = message
                    self.button_config = self.load_config()
                    default_button = self.button_config['default_send']

                    # Если пришла та же кнопка что и раньше - игнорируем
                    if button_id == self.last_button:
                        continue

                    # Обновляем последнюю кнопку
                    self.last_button = button_id

                    # Если пришла кнопка по умолчанию и у нас есть сохраненная команда
                    if button_id == default_button and self.stored_command:
                        try:
                            # Отправляем команду
                            vmix = VMixAPI(self.button_config.get('vmix_ip', '127.0.0.1'))
                            await vmix.execute_command(self.stored_command)
                            logger.info("Command executed: %s", self.stored_command)
                            # Очищаем сохраненную команду
                            self.stored_command = None
                        except Exception as e:
                            logger.error("Error executing command: %s", e)
                    
                    # Если пришла любая другая кнопка - сохраняем её команду
                    elif button_id in self.button_config['buttons']:
                        self.stored_command = self.button_config['buttons'][button_id]
                        logger.info("Command stored: %s", self.stored_command)

                except Exception as e:
                    logger.error("Error processing message: %s", e)
        except websockets.exceptions.ConnectionClosed:
            logger.info("Client disconnected")
        except Exception as e:
            logger.error("Error in client handler: %s", e)

    async def main(self):
        try:
            async with websockets.serve(self.handle_client, "0.0.0.0", self.port):
                logger.info("WebSocket server is running on port %d", self.port)
                await asyncio.Future()  # run forever
        except Exception as e:
            logger.error("Server error: %s", e)

if __name__ == "__main__":
    try:
        server = WebSocketServer()
        asyncio.run(server.main())
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.error("Fatal error: %s", e)