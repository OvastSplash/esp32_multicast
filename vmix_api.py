import aiohttp
import logging

logger = logging.getLogger('VMixAPI')

class VMixAPI:
    def __init__(self, ip):
        self.ip = ip
        self.base_url = f'http://{ip}:8088/api/'

    async def execute_command(self, command):
        """Асинхронно выполняет команду vMix API"""
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.base_url}?{command}"
                async with session.get(url) as response:
                    if response.status == 200:
                        logger.info(f"Command executed successfully: {command}")
                        return True
                    else:
                        logger.error(f"Failed to execute command. Status: {response.status}")
                        return False
        except Exception as e:
            logger.error(f"Error executing command: {e}")
            return False 