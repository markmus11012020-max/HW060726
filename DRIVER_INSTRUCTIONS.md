# Инструкция по использованию драйвера PostgreSQL `PostgresDriver`

Модуль `db_driver.py` предоставляет класс `PostgresDriver` для удобной работы с базой данных PostgreSQL. Он является обёрткой над библиотекой `psycopg2` и предлагает универсальные методы для выполнения операций Create, Read, Update, Delete (CRUD), а также для выполнения произвольных SQL-запросов.

## 1. Установка и настройка

### 1.1. Зависимости

Для работы драйвера требуются следующие библиотеки, указанные в `requirements.txt`:

*   `psycopg2-binary>=2.9.9`: Python-адаптер для PostgreSQL. Используется `psycopg2-binary` для упрощения установки, так как он поставляется с предкомпилированными бинарниками.
*   `python-dotenv>=1.0.1`: Для загрузки переменных окружения из файла `.env`.

Установка зависимостей осуществляется с помощью `pip`:

```bash
pip install -r requirements.txt
```

**Примечание:** Для production-окружений рекомендуется устанавливать `psycopg2` из исходников (`pip install psycopg2`), предварительно установив системные библиотеки `libpq-dev` / `postgresql-libs`.

### 1.2. Конфигурация через `.env`

Драйвер автоматически считывает параметры подключения к базе данных из файла `.env`, который должен находиться в том же каталоге, что и `db_driver.py`. Ниже представлен минимальный набор необходимых переменных:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=testdb
DB_USER=postgres
DB_PASSWORD=postgres
```

Если какая-либо из этих переменных отсутствует в `.env`, будут использованы значения по умолчанию, указанные выше.

## 2. Быстрый старт

### 2.1. Инициализация драйвера

Для создания экземпляра `PostgresDriver` можно использовать параметры из `.env` (по умолчанию) или передать их явно:

```python
from db_driver import PostgresDriver

# Использование параметров из .env
db = PostgresDriver()

# Явная передача параметров
db_custom = PostgresDriver(
    host="my_db_host",
    port="5433",
    dbname="my_database",
    user="my_user",
    password="my_password",
    autocommit=False # По умолчанию False
)
```

Параметр `autocommit=False` (по умолчанию) означает, что каждый метод, изменяющий данные (insert, update, delete, execute), автоматически выполняет `commit()` после успешного выполнения и `rollback()` при возникновении ошибки. Если `autocommit=True`, вам потребуется вручную управлять транзакциями (`db.connection.commit()` и `db.connection.rollback()`).

### 2.2. Управление соединением

**Рекомендуемый способ (контекстный менеджер):**

Используйте `PostgresDriver` как контекстный менеджер (`with ... as`), чтобы соединение автоматически открывалось и закрывалось, а транзакции корректно обрабатывались при выходе из блока:

```python
from db_driver import PostgresDriver

with PostgresDriver() as db:
    # Ваш код для работы с БД
    users = db.select("SELECT * FROM users")
    for u in users:
        print(u)
# Соединение db будет автоматически закрыто здесь
```

При возникновении исключения внутри `with`-блока драйвер автоматически выполнит `rollback` (если `autocommit=False`) и закроет соединение.

**Ручное управление соединением:**

```python
db = PostgresDriver()
db.connect() # Явно открываем соединение
# ... Ваш код ...
db.close()   # Явно закрываем соединение
```

## 3. API — справочник методов

### 3.1. CREATE — вставка данных

*   `insert(query: str, params: Sequence[Any] | None = None, returning: bool = False) -> dict | None`
    Выполняет `INSERT`-запрос. Если `returning=True`, возвращает первую строку результата `RETURNING` в виде словаря.

    ```python
    # Простая вставка
    db.insert(
        "INSERT INTO users (name, email) VALUES (%s, %s)",
        ("Иван", "ivan@example.com"),
    )

    # Вставка с возвратом созданной строки
    new_user = db.insert(
        "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id, name",
        ("Анна", "anna@example.com"),
        returning=True,
    )
    print(new_user)  # {"id": 10, "name": "Анна"}
    ```

*   `insert_many(query: str, params_seq: Sequence[Sequence[Any]]) -> int`
    Выполняет массовую вставку данных с помощью `executemany`. Возвращает количество затронутых строк.

    ```python
    users_to_add = [
        ("Пётр", "petr@example.com"),
        ("Ольга", "olga@example.com"),
    ]
    affected_rows = db.insert_many(
        "INSERT INTO users (name, email) VALUES (%s, %s)",
        users_to_add,
    )
    print(f"Вставлено {affected_rows} строк.")
    ```

### 3.2. READ — выборка данных

*   `select(query: str, params: Sequence[Any] | None = None) -> list[dict]`
    Выполняет `SELECT`-запрос и возвращает список всех найденных строк в виде словарей.

    ```python
    active_users = db.select("SELECT id, name, email FROM users WHERE active = %s", (True,))
    for user in active_users:
        print(f"ID: {user['id']}, Имя: {user['name']}, Email: {user['email']}")
    ```

*   `select_one(query: str, params: Sequence[Any] | None = None) -> dict | None`
    Выполняет `SELECT`-запрос и возвращает одну строку в виде словаря или `None`, если ничего не найдено.

    ```python
    user_by_id = db.select_one("SELECT * FROM users WHERE id = %s", (1,))
    if user_by_id:
        print(f"Найден пользователь: {user_by_id['name']}")
    else:
        print("Пользователь не найден.")
    ```

### 3.3. UPDATE — обновление данных

*   `update(query: str, params: Sequence[Any] | None = None) -> int`
    Выполняет `UPDATE`-запрос. Возвращает количество обновлённых строк.

    ```python
    updated_rows = db.update(
        "UPDATE users SET email = %s WHERE id = %s",
        ("new_email@example.com", 1),
    )
    print(f"Обновлено {updated_rows} строк.")
    ```

### 3.4. DELETE — удаление данных

*   `delete(query: str, params: Sequence[Any] | None = None) -> int`
    Выполняет `DELETE`-запрос. Возвращает количество удалённых строк.

    ```python
    deleted_rows = db.delete("DELETE FROM users WHERE id = %s", (1,))
    print(f"Удалено {deleted_rows} строк.")
    ```

### 3.5. Универсальный `execute`

*   `execute(query: str, params: Sequence[Any] | None = None) -> int`
    Выполняет произвольные SQL-команды, такие как DDL (`CREATE TABLE`, `ALTER TABLE`), создание индексов и т.д. Возвращает количество затронутых строк (если применимо).

    ```python
    db.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id   SERIAL PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            price NUMERIC(10, 2) DEFAULT 0
        )
    """)
    print("Таблица 'products' проверена/создана.")
    ```

## 4. Обработка ошибок

Все CRUD-методы драйвера перехватывают исключения и выполняют `rollback()` (если `autocommit=False`), после чего повторно пробрасывают исключение. Это позволяет обрабатывать ошибки на уровне приложения.

```python
from db_driver import PostgresDriver
from psycopg2 import DatabaseError, OperationalError

try:
    with PostgresDriver() as db:
        # Пример некорректного запроса для демонстрации ошибки
        db.insert("INSERT INTO non_existent_table (name) VALUES (%s)", ("Тест",))
except OperationalError as e:
    print(f"Ошибка подключения к БД: {e}")
except DatabaseError as e:
    print(f"Ошибка базы данных (SQL): {e}")
except Exception as e:
    print(f"Произошла непредвиденная ошибка: {e}")
```

## 5. Параметризованные запросы и безопасность

**Крайне важно всегда использовать параметризованные запросы** (передавать пользовательские данные через параметр `params` в методы драйвера), а не формировать SQL-строки вручную. Драйвер использует плейсхолдеры `psycopg2` (`%s`), что надёжно предотвращает SQL-инъекции.

```python
user_input_email = "admin@example.com' OR '1'='1"; --"

# ✅ Правильно и безопасно
users_safe = db.select("SELECT * FROM users WHERE email = %s", (user_input_email,))

# ❌ Опасно — уязвимо для SQL-инъекций!
# users_unsafe = db.select(f"SELECT * FROM users WHERE email = '{user_input_email}'")
```

## 6. Использование во внешнем проекте

Для использования `PostgresDriver` в вашем проекте:

1.  Скопируйте файл `db_driver.py` в каталог вашего проекта.
2.  Убедитесь, что в том же каталоге или выше по иерархии (в корне проекта) находится файл `.env` с параметрами подключения, либо передавайте их явно в конструктор `PostgresDriver`.
3.  Установите необходимые зависимости (`psycopg2-binary` и `python-dotenv`).

```python
# my_project/main.py
from db_driver import PostgresDriver

# Использование драйвера в вашем приложении
with PostgresDriver() as db:
    all_products = db.select("SELECT * FROM products ORDER BY price DESC")
    for product in all_products:
        print(f"Product: {product['name']}, Price: {product['price']}")
```
