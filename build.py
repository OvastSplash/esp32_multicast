import os
import subprocess
import sys
import shutil

def build_exe():
    print("Установка зависимостей...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
    
    print("Сборка exe файла...")
    subprocess.run([sys.executable, "-m", "PyInstaller", "vmix_control.spec", "--clean"])
    
    print("Копирование конфигурационного файла...")
    try:
        # Копируем button_config.json рядом с exe файлом
        dist_config_path = os.path.join("dist", "button_config.json")
        if os.path.exists("button_config.json"):
            shutil.copy2("button_config.json", dist_config_path)
            print(f"Конфигурационный файл скопирован в {dist_config_path}")
        else:
            print("Конфигурационный файл не найден, будет создан при первом запуске")
    except Exception as e:
        print(f"Ошибка при копировании конфигурационного файла: {e}")
    
    print("Сборка завершена!")
    print("Исполняемый файл находится в папке dist/VMixControl.exe")
    print("Конфигурационный файл button_config.json теперь находится рядом с exe файлом")
    print("Теперь вы можете изменять настройки через приложение, и они будут сохраняться!")

if __name__ == "__main__":
    build_exe() 