"""
Тестовый файл для проверки подключения к PostgreSQL.

Использование:
    1. Убедитесь, что в файле .env указаны корректные параметры подключения.
    2. Установите зависимости:  pip install -r requirements.txt
    3. Запустите тест:           python test_postgres.py
"""

import os
import sys
from pathlib import Path

import psycopg2
from psycopg2 import OperationalError
from dotenv import load_dotenv


# Загружаем переменные окружения из .env
load_dotenv(Path(__file__).resolve().parent / ".env")

# Параметры подключения (можно переопределить через .env)
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "testdb")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")


def build_dsn() -> str:
    """Формирует строку подключения (DSN) из параметров."""
    return (
        f"host={DB_HOST} port={DB_PORT} dbname={DB_NAME} "
        f"user={DB_USER} password={DB_PASSWORD}"
    )


def test_connection() -> None:
    """Проверяет подключение к PostgreSQL и выводит версию сервера."""
    dsn = build_dsn()
    print(f"Попытка подключения к PostgreSQL:")
    print(f"  host={DB_HOST}  port={DB_PORT}  dbname={DB_NAME}  user={DB_USER}")
    print("-" * 60)

    try:
        # Устанавливаем соединение
        conn = psycopg2.connect(dsn)
        print("✅ Подключение успешно установлено.")

        # Выполняем простой запрос версии сервера
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            version = cur.fetchone()[0]
            print(f"ℹ️  Версия сервера: {version}")

        # Проверяем текущую БД и пользователя
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(), current_user;")
            db_name, user_name = cur.fetchone()
            print(f"ℹ️  Текущая БД: {db_name}  |  Пользователь: {user_name}")

        conn.close()
        print("✅ Соединение закрыто. Тест пройден успешно.")

    except OperationalError as exc:
        print(f"❌ Ошибка подключения к PostgreSQL: {exc}")
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        print(f"❌ Непредвиденная ошибка: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    test_connection()