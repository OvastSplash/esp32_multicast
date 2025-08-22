import socket
import struct
import json
import time
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('MulticastSender')

# Используем правильный multicast адрес (224.1.1.1 - 239.255.255.255)
MULTICAST_IP = "224.1.1.1"
MULTICAST_PORT = 3333
TTL = 2

message_data = {
    "Server": "Multiscore"
}

def main():
    logger.info(f"Starting multicast sender to {MULTICAST_IP}:{MULTICAST_PORT}")
    
    # Создаем UDP сокет для отправки
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    
    try:
        # Настраиваем multicast TTL
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, TTL)
        
        # Разрешаем повторное использование адреса
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        # Настраиваем интерфейс для multicast (используем любой доступный)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton('0.0.0.0'))
        
        logger.info("Multicast sender configured successfully")
        
        while True:
            message = json.dumps(message_data)
            message_bytes = message.encode('utf-8')
            
            try:
                sock.sendto(message_bytes, (MULTICAST_IP, MULTICAST_PORT))
                logger.debug(f"Sent multicast message: {message}")
            except Exception as e:
                logger.error(f"Error sending multicast: {e}")
                
            time.sleep(1)
            
    except KeyboardInterrupt:
        logger.info("Stopping multicast sender")
    except Exception as e:
        logger.error(f"Multicast sender error: {e}")
    finally:
        sock.close()
        logger.info("Multicast sender stopped")

if __name__ == "__main__":
    main()