from pathlib import Path
from secrets import token_hex

if Path(".env").exists():
    print("Файл .env уже есть. Настройки сохранены.")
else:
    with open(".env", "x", encoding="utf-8") as file:
        file.write("ADMIN_USER=admin\n")
        file.write(f"ADMIN_PASSWORD={token_hex(12)}\n")
        file.write(f"JWT_SECRET={token_hex(32)}\n")
        file.write(f"POSTGRES_PASSWORD={token_hex(16)}\n")
    print("Файл .env создан. Логин и пароль находятся в первых двух строках.")
