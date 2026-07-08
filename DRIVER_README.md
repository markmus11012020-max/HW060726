# Драйвер PostgreSQL — `PostgresDriver`

Модуль `db_driver.py` предоставляет класс `PostgresDriver` — обёртку над
`psycopg2` с универсальными CRUD-методами для работы с PostgreSQL.
Подходит для использования во внешних проектах как готовый «драйвер» БД.

---

## 1. Установка

### 1.1. Зависимости

В файле `requirements.txt` указаны:

```text
psycopg2-binary>=2.9.9
python-dotenv>=1.0.1
```

Установка:

```bash
pip install -r requirements.txt
```

> **Примечание:** `psycopg2-binary` поставляется с предкомпилированными
> бинарниками. Для production-окружений рекомендуется собирать `psycopg2`
> из исходников (`pip install psycopg2`), установив системные библиотеки
> `libpq-dev` / `postgresql-libs`.

### 1.2. Конфигурация через `.env`

Драйвер автоматически читает параметры подключения из файла `.env`,
расположённого рядом с модулем. Минимальный набор переменных:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=testdb
DB_USER=postgres
DB_PASSWORD=postgres
```

Если какая-то переменная отсутствует — используется значение по умолчанию
(указаны выше).

---

## 2. Быстрый старт

```python
from db_driver import PostgresDriver

# Вариант 1: ручное управление соединением
db = PostgresDriver()
rows = db.select("SELECT * FROM users")
db.close()

# Вариант 2: контекстный менеджер (рекомендуется)
with PostgresDriver() as db:
    rows = db.select("SELECT * FROM users WHERE active = %s", (True,))
```

---

## 3. API — справочник методов

### 3.1. Создание экземпляра

```python
PostgresDriver(
    host=None,       # строка — переопределить DB_HOST
    port=None,       # строка — переопределить DB_PORT
    dbname=None,     # строка — переопределить DB_NAME
    user=None,       # строка — переопределить DB_USER
    password=None,   # строка — переопределить DB_PASSWORD
    autocommit=False # bool — режим автокоммита
)
```

| Параметр | Тип | По умолчанию | Описание |
|----------|-----|--------------|----------|
| `host` | `str \| None` | из `.env` | Хост сервера PostgreSQL |
| `port` | `str \| None` | из `.env` | Порт |
| `dbname` | `str \| None` | из `.env` | Имя базы данных |
| `user` | `str \| None` | из `.env` | Имя пользователя |
| `password` | `str \| None` | из `.env` | Пароль |
| `autocommit` | `bool` | `False` | Если `True` — каждый запрос коммитится автоматически |

> Если `autocommit=False` (по умолчанию), каждый CRUD-метод сам выполняет
> `commit()` после успешного выполнения и `rollback()` при ошибке.

---

### 3.2. Управление соединением

| Метод / свойство | Описание |
|------------------|----------|
| `connect()` | Явно открывает соединение |
| `close()` | Закрывает соединение |
| `connection` (свойство) | Возвращает активное соединение; если закрыто — открывает новое |
| `__enter__` / `__exit__` | Поддержка `with PostgresDriver() as db: ...` |

---

### 3.3. CREATE — вставка данных

#### `insert(query, params=None, returning=False)`

Выполняет `INSERT`-запрос.

```python
# Простая вставка
db.insert(
    "INSERT INTO users (name, email) VALUES (%s, %s)",
    ("Иван", "ivan@example.com"),
)

# Вставка с возвратом созданной строки
new_row = db.insert(
    "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING *",
    ("Анна", "anna@example.com"),
    returning=True,
)
print(new_row)  # {'id': 10, 'name': 'Анна', 'email': 'anna@example.com'}
```

| Параметр | Тип | Описание |
|----------|-----|----------|
| `query` | `str` | SQL-запрос с плейсхолдерами `%s` |
| `params` | `Sequence \| None` | Параметры запроса |
| `returning` | `bool` | Если `True` — возвращает dict из `RETURNING` |

**Возвращает:** `dict | None`

---

#### `insert_many(query, params_seq)`

Массовая вставка через `executemany`.

```python
affected = db.insert_many(
    "INSERT INTO users (name, email) VALUES (%s, %s)",
    [
        ("Иван", "ivan@example.com"),
        ("Анна", "anna@example.com"),
        ("Пётр", "petr@example.com"),
    ],
)
print(f"Вставлено строк: {affected}")
```

| Параметр | Тип | Описание |
|----------|-----|----------|
| `query` | `str` | SQL-запрос с плейсхолдерами `%s` |
| `params_seq` | `Sequence[Sequence]` | Последовательность наборов параметров |

**Возвращает:** `int` — количество затронутых строк.

---

### 3.4. READ — выборка данных

#### `select(query, params=None)`

Возвращает **все** строки результата в виде списка словарей.

```python
rows = db.select("SELECT id, name FROM users WHERE active = %s ORDER BY id", (True,))
for row in rows:
    print(row["id"], row["name"])
```

**Возвращает:** `list[dict]`

---

#### `select_one(query, params=None)`

Возвращает **одну** строку или `None`.

```python
user = db.select_one("SELECT * FROM users WHERE id = %s", (42,))
if user:
    print(user["name"])
```

**Возвращает:** `dict | None`

---

### 3.5. UPDATE — обновление данных

#### `update(query, params=None)`

```python
affected = db.update(
    "UPDATE users SET name = %s WHERE id = %s",
    ("Новое имя", 42),
)
print(f"Обновлено строк: {affected}")
```

**Возвращает:** `int` — количество обновлённых строк.

---

### 3.6. DELETE — удаление данных

#### `delete(query, params=None)`

```python
affected = db.delete("DELETE FROM users WHERE id = %s", (42,))
print(f"Удалено строк: {affected}")
```

**Возвращает:** `int` — количество удалённых строк.

---

### 3.7. Универсальный `execute`

#### `execute(query, params=None)`

Для произвольных SQL-команд: DDL (`CREATE TABLE`, `ALTER`), индексов и т.д.

```python
db.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id   SERIAL PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        price NUMERIC(10, 2) DEFAULT 0
    )
""")
```

**Возвращает:** `int` — количество затронутых строк (если применимо).

---

## 4. Обработка ошибок

Все CRUD-методы перехватывают исключения и выполняют `rollback()`
(если `autocommit=False`), после чего **повторно пробрасывают** исключение.

```python
from db_driver import PostgresDriver
from psycopg2 import DatabaseError

try:
    with PostgresDriver() as db:
        db.insert("INSERT INTO users (name) VALUES (%s)", ("Тест",))
except DatabaseError as e:
    print(f"Ошибка БД: {e}")
except RuntimeError as e:
    print(f"Ошибка подключения: {e}")
```

---

## 5. Параметризованные запросы и безопасность

**Всегда** передавайте пользовательские данные через `params`, а не
формируйте строку SQL вручную. Драйвер использует плейсхолдеры `psycopg2`
(`%s`), что исключает SQL-инъекции.

```python
# ✅ Правильно
db.select("SELECT * FROM users WHERE email = %s", (user_input,))

# ❌ Опасно — SQL-инъекция!
db.select(f"SELECT * FROM users WHERE email = '{user_input}'")
```

---

## 6. Режимы транзакций

### 6.1. Автоматический коммит (по умолчанию)

```python
db = PostgresDriver()  # autocommit=False
db.insert("INSERT INTO logs (msg) VALUES (%s)", ("Запуск",))
# commit выполнен автоматически внутри insert()
```

### 6.2. Ручное управление транзакцией

```python
db = PostgresDriver(autocommit=True)
db.connect()
try:
    db.execute("INSERT INTO accounts ...")
    db.execute("UPDATE accounts SET balance = balance - 100 WHERE id = 1")
    db.execute("UPDATE accounts SET balance = balance + 100 WHERE id = 2")
    db.connection.commit()  # фиксируем всю транзакцию
except Exception:
    db.connection.rollback()
finally:
    db.close()
```

---

## 7. Контекстный менеджер (рекомендуемый способ)

```python
from db_driver import PostgresDriver

with PostgresDriver() as db:
    users = db.select("SELECT * FROM users")
    for u in users:
        print(u)
# Соединение закрыто автоматически при выходе из блока
```

При возникновении исключения внутри `with`-блока драйвер автоматически
выполнит `rollback` и закроет соединение.

---

## 8. Использование во внешнем проекте

1. Скопируйте файл `db_driver.py` в ваш проект (или добавьте как пакет).
2. Убедитесь, что рядом лежит файл `.env` с параметрами подключения
   (или передайте параметры явно в конструктор).
3. Установите зависимости: `pip install psycopg2-binary python-dotenv`.

```python
# your_project/app.py
from db_driver import PostgresDriver

with PostgresDriver() as db:
    products = db.select("SELECT * FROM products WHERE price < %s", (1000,))
```

---

## 9. Сводная таблица методов

| Метод | Операция | Возвращает |
|-------|----------|------------|
| `insert()` | INSERT | `dict \| None` |
| `insert_many()` | массовый INSERT | `int` |
| `select()` | SELECT (все строки) | `list[dict]` |
| `select_one()` | SELECT (одна строка) | `dict \| None` |
| `update()` | UPDATE | `int` |
| `delete()` | DELETE | `int` |
| `execute()` | произвольный SQL | `int` |
| `connect()` | открытие соединения | `None` |
| `close()` | закрытие соединения | `None` |