from pathlib import Path
from secrets import token_urlsafe

import bcrypt


def main() -> None:
    target = Path(".env")
    password = token_urlsafe(24)
    database_password = token_urlsafe(24)
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    with target.open("x", encoding="utf-8") as environment:
        environment.write(
            f"SECRET_KEY={token_urlsafe(48)}\n"
            f"ADMIN_PASSWORD_HASH='{password_hash}'\n"
            f"POSTGRES_PASSWORD={database_password}\n"
            f"DATABASE_URL=postgresql+psycopg://checks:{database_password}@db:5432/checks\n"
            "ADMIN_USERNAME=evaluador\nTOKEN_MINUTES=15\nAPI_PORT=18742\n"
        )
    print(f"Usuario evaluador. Guardá esta contraseña de demostración: {password}")


if __name__ == "__main__":
    main()
