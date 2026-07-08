"""
Модуль postgres_driver.py — класс PostgresDriver для работы с таблицами
users и orders в PostgreSQL.

Содержит методы:
    - create_tables()       — создание таблиц users и orders
    - add_user(name, age)   — добавление пользователя
    - add_order(user_id, amount) — добавление заказа
    - get_user_totals()     — агрегирующий запрос (сумма заказов по пользователям)

Используются параметризованные запросы (%s) и транзакции (with conn:).
"""

import os
from pathlib import Path

import psycopg2
from psycopg2 import Error as Psycopg2Error
from dotenv import load_dotenv


# Загружаем переменные окружения из .env один раз при импорте модуля
load_dotenv(Path(__file__).resolve().parent / ".env")


class PostgresDriver:
    """Драйвер для работы с PostgreSQL: таблицы users и orders."""

    def __init__(self, dsn: dict[str, str] | None = None) -> None:
        """
        Инициализация драйвера.

        :param dsn: Словарь параметров подключения. Если None — берутся из .env.
        """
        self._dsn = dsn or {
            "host": os.getenv("DB_HOST", "localhost"),
            "port": os.getenv("DB_PORT", "5432"),
            "dbname": os.getenv("DB_NAME", "testdb"),
            "user": os.getenv("DB_USER", "postgres"),
            "password": os.getenv("DB_PASSWORD", "postgres"),
        }
        self._conn = None

    # ------------------------------------------------------------------
    #  Управление соединением
    # ------------------------------------------------------------------
    def connect(self) -> None:
        """Открывает соединение с базой данных."""
        try:
            self._conn = psycopg2.connect(**self._dsn)
        except Psycopg2Error as exc:
            raise RuntimeError(f"Не удалось подключиться к PostgreSQL: {exc}") from exc

    def close(self) -> None:
        """Закрывает соединение с базой данных."""
        if self._conn is not None and not self._conn.closed:
            self._conn.close()

    @property
    def connection(self):
        """Возвращает текущее соединение, при необходимости открывая его."""
        if self._conn is None or self._conn.closed:
            self.connect()
        return self._conn

    def __enter__(self) -> "PostgresDriver":
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        # При ошибке — откатываем транзакцию
        if exc_type is not None and self._conn is not None:
            try:
                self._conn.rollback()
            except Psycopg2Error:
                pass
        # Гарантированно закрываем соединение
        self.close()

    # ------------------------------------------------------------------
    #  DDL — создание таблиц
    # ------------------------------------------------------------------
    def create_tables(self) -> None:
        """
        Создаёт таблицы users и orders (если они не существуют).

        Используется транзакция (with conn:) — обе таблицы создаются
        атомарно: либо обе, ни одна.
        """
        conn = self.connection
        try:
            with conn:  # транзакция: commit при успехе, rollback при ошибке
                with conn.cursor() as cur:
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS users (
                            id   SERIAL PRIMARY KEY,
                            name TEXT NOT NULL,
                            age  INT CHECK (age >= 0)
                        )
                    """)
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS orders (
                            id         SERIAL PRIMARY KEY,
                            user_id    INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            amount     NUMERIC(10,2) NOT NULL,
                            created_at TIMESTAMP DEFAULT NOW()
                        )
                    """)
        except Psycopg2Error:
            raise

    # ------------------------------------------------------------------
    #  CREATE — добавление пользователей и заказов
    # ------------------------------------------------------------------
    def add_user(self, name: str, age: int) -> int | None:
        """
        Добавляет пользователя в таблицу users.

        :param name: Имя пользователя.
        :param age:  Возраст (должен быть >= 0).
        :return: id созданного пользователя или None.
        """
        conn = self.connection
        try:
            with conn:  # транзакция
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO users (name, age) VALUES (%s, %s) RETURNING id",
                        (name, age),
                    )
                    row = cur.fetchone()
                    return row[0] if row else None
        except Psycopg2Error:
            raise

    def add_order(self, user_id: int, amount: float) -> int | None:
        """
        Добавляет заказ для указанного пользователя.

        :param user_id: id пользователя (должен существовать в users).
        :param amount:  Сумма заказа.
        :return: id созданного заказа или None.
        """
        conn = self.connection
        try:
            with conn:  # транзакция
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO orders (user_id, amount) VALUES (%s, %s) RETURNING id",
                        (user_id, amount),
                    )
                    row = cur.fetchone()
                    return row[0] if row else None
        except Psycopg2Error:
            raise

    # ------------------------------------------------------------------
    #  READ — агрегирующий запрос
    # ------------------------------------------------------------------
    def get_user_totals(self) -> list[tuple[str, float]]:
        """
        Возвращает сумму заказов по каждому пользователю.

        Используется LEFT JOIN, чтобы показать ВСЕХ пользователей,
        даже тех, у кого нет заказов (сумма = 0.00).
        Результат отсортирован по сумме по убыванию.

        :return: Список кортежей (name, total_amount).
        """
        conn = self.connection
        try:
            with conn:  # транзакция (только чтение)
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT u.name,
                               COALESCE(SUM(o.amount), 0) AS total_amount
                        FROM users u
                        LEFT JOIN orders o ON o.user_id = u.id
                        GROUP BY u.id, u.name
                        ORDER BY total_amount DESC
                    """)
                    return cur.fetchall()
        except Psycopg2Error:
            raise