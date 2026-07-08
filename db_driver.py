"""
Модуль-драйвер для работы с базой данных PostgreSQL.

Содержит класс PostgresDriver, реализующий подключение к БД
и универсальные CRUD-методы (Create, Read, Update, Delete).

Использование во внешних проектах:

    from db_driver import PostgresDriver

    db = PostgresDriver()          # параметры берутся из .env
    rows = db.select("SELECT * FROM users WHERE id = %s", (1,))
    db.insert("INSERT INTO users (name, email) VALUES (%s, %s)", ("Иван", "ivan@example.com"))
    db.update("UPDATE users SET name = %s WHERE id = %s", ("Пётр", 1))
    db.delete("DELETE FROM users WHERE id = %s", (1,))
    db.close()
"""

import os
from pathlib import Path
from typing import Any, Sequence

import psycopg2
from psycopg2 import OperationalError
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv


# Загружаем переменные окружения из .env (один раз при импорте модуля)
load_dotenv(Path(__file__).resolve().parent / ".env")


class PostgresDriver:
    """Драйвер подключения к PostgreSQL с набором CRUD-методов."""

    def __init__(
        self,
        host: str | None = None,
        port: str | None = None,
        dbname: str | None = None,
        user: str | None = None,
        password: str | None = None,
        autocommit: bool = False,
    ) -> None:
        """
        Инициализация драйвера.

        Если параметры не переданы — берутся из переменных окружения (.env).
        При ``autocommit=False`` (по умолчанию) каждый метод, изменяющий данные,
        сам выполняет commit. Это позволяет использовать класс без явного
        управления транзакциями в простых сценариях.
        """
        self._dsn = {
            "host": host or os.getenv("DB_HOST", "localhost"),
            "port": port or os.getenv("DB_PORT", "5432"),
            "dbname": dbname or os.getenv("DB_NAME", "testdb"),
            "user": user or os.getenv("DB_USER", "postgres"),
            "password": password or os.getenv("DB_PASSWORD", "postgres"),
        }
        self._autocommit = autocommit
        self._conn = None

    # ------------------------------------------------------------------
    #  Управление соединением
    # ------------------------------------------------------------------
    def connect(self) -> None:
        """Открывает соединение с базой данных."""
        try:
            self._conn = psycopg2.connect(**self._dsn)
            self._conn.autocommit = self._autocommit
        except OperationalError as exc:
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

    # ------------------------------------------------------------------
    #  Внутренний контекстный менеджер для курсора
    # ------------------------------------------------------------------
    def _get_cursor(self, dict_cursor: bool = False):
        conn = self.connection
        return conn.cursor(cursor_factory=RealDictCursor if dict_cursor else None)

    # ------------------------------------------------------------------
    #  CREATE
    # ------------------------------------------------------------------
    def insert(
        self,
        query: str,
        params: Sequence[Any] | None = None,
        returning: bool = False,
    ) -> Any:
        """
        Выполняет INSERT-запрос.

        :param query: SQL-запрос с плейсхолдерами ``%s``.
        :param params: Параметры запроса (кортеж/список).
        :param returning: Если True — возвращает результат ``RETURNING``
                          (первую строку в виде dict, либо None).
        """
        conn = self.connection
        try:
            with conn.cursor(cursor_factory=RealDictCursor if returning else None) as cur:
                cur.execute(query, params)
                if returning:
                    row = cur.fetchone()
                if not self._autocommit:
                    conn.commit()
                return row if returning else None
        except Exception:
            if not self._autocommit:
                conn.rollback()
            raise

    def insert_many(
        self,
        query: str,
        params_seq: Sequence[Sequence[Any]],
    ) -> int:
        """
        Массовая вставка строк (executemany).

        :return: Количество затронутых строк.
        """
        conn = self.connection
        try:
            with conn.cursor() as cur:
                cur.executemany(query, params_seq)
                affected = cur.rowcount
            if not self._autocommit:
                conn.commit()
            return affected
        except Exception:
            if not self._autocommit:
                conn.rollback()
            raise

    # ------------------------------------------------------------------
    #  READ
    # ------------------------------------------------------------------
    def select(
        self,
        query: str,
        params: Sequence[Any] | None = None,
    ) -> list[dict]:
        """
        Выполняет SELECT-запрос и возвращает список строк (dict).
        """
        conn = self.connection
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, params)
                return [dict(row) for row in cur.fetchall()]
        except Exception:
            if not self._autocommit:
                conn.rollback()
            raise

    def select_one(
        self,
        query: str,
        params: Sequence[Any] | None = None,
    ) -> dict | None:
        """
        Выполняет SELECT-запрос и возвращает одну строку (dict) или None.
        """
        conn = self.connection
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, params)
                row = cur.fetchone()
                return dict(row) if row else None
        except Exception:
            if not self._autocommit:
                conn.rollback()
            raise

    # ------------------------------------------------------------------
    #  UPDATE
    # ------------------------------------------------------------------
    def update(
        self,
        query: str,
        params: Sequence[Any] | None = None,
    ) -> int:
        """
        Выполняет UPDATE-запрос.

        :return: Количество обновлённых строк.
        """
        conn = self.connection
        try:
            with conn.cursor() as cur:
                cur.execute(query, params)
                affected = cur.rowcount
            if not self._autocommit:
                conn.commit()
            return affected
        except Exception:
            if not self._autocommit:
                conn.rollback()
            raise

    # ------------------------------------------------------------------
    #  DELETE
    # ------------------------------------------------------------------
    def delete(
        self,
        query: str,
        params: Sequence[Any] | None = None,
    ) -> int:
        """
        Выполняет DELETE-запрос.

        :return: Количество удалённых строк.
        """
        conn = self.connection
        try:
            with conn.cursor() as cur:
                cur.execute(query, params)
                affected = cur.rowcount
            if not self._autocommit:
                conn.commit()
            return affected
        except Exception:
            if not self._autocommit:
                conn.rollback()
            raise

    # ------------------------------------------------------------------
    #  Универсальный execute
    # ------------------------------------------------------------------
    def execute(
        self,
        query: str,
        params: Sequence[Any] | None = None,
    ) -> int:
        """
        Выполняет произвольный SQL-запрос (DDL, и т.д.).

        :return: Количество затронутых строк (если применимо).
        """
        conn = self.connection
        try:
            with conn.cursor() as cur:
                cur.execute(query, params)
                affected = cur.rowcount
            if not self._autocommit:
                conn.commit()
            return affected
        except Exception:
            if not self._autocommit:
                conn.rollback()
            raise

    # ------------------------------------------------------------------
    #  Контекстный менеджер (with PostgresDriver() as db: ...)
    # ------------------------------------------------------------------
    def __enter__(self) -> "PostgresDriver":
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if exc_type is not None and not self._autocommit:
            self.connection.rollback()
        self.close()