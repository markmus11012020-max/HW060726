from db_driver import PostgresDriver


def setup_database(db: PostgresDriver):
    """
    Создаёт таблицы users и orders с заданной схемой.

    Чтобы избежать конфликтов со старой версией таблицы users
    (с колонками email/active), сначала удаляем существующие таблицы.
    Порядок удаления важен из-за внешнего ключа: сначала orders, затем users.
    """
    print("\n--- Настройка базы данных ---")

    # Удаляем старые таблицы (если существуют) для чистого старта
    db.execute("DROP TABLE IF EXISTS orders")
    db.execute("DROP TABLE IF EXISTS users")
    print("Существующие таблицы удалены (если были).")

    # Создаём таблицу users
    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id   SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            age  INT CHECK (age >= 0)
        )
    """)
    print("Таблица 'users' создана.")

    # Создаём таблицу orders с внешним ключом на users
    db.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id         SERIAL PRIMARY KEY,
            user_id    INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            amount     NUMERIC(10,2) NOT NULL,
            created_at TIMESTAMP DEFAULT NOW()
        )
    """)
    print("Таблица 'orders' создана.")


def main():
    print("--- Запуск демонстрации PostgresDriver ---")

    try:
        with PostgresDriver() as db:
            setup_database(db)

            # --- INSERT: Добавление пользователей ---
            print("\n--- Добавление пользователей ---")
            users_to_add = [
                ("Alice", 30),
                ("Bob", 25),
                ("Charlie", 40),
            ]
            for name, age in users_to_add:
                new_user = db.insert(
                    "INSERT INTO users (name, age) VALUES (%s, %s) RETURNING id, name, age",
                    (name, age),
                    returning=True,
                )
                print(f"Добавлен пользователь: {new_user}")

            # --- READ: Все пользователи ---
            print("\n--- Все пользователи ---")
            all_users = db.select("SELECT id, name, age FROM users ORDER BY id")
            for user in all_users:
                print(user)

            # --- INSERT: Добавление заказов для пользователей ---
            print("\n--- Добавление заказов ---")
            orders_to_add = [
                (1, 1500.00),  # заказ для Alice (id=1)
                (1, 299.99),   # ещё один заказ для Alice
                (2, 75.50),    # заказ для Bob (id=2)
                (3, 5000.00),  # заказ для Charlie (id=3)
            ]
            for user_id, amount in orders_to_add:
                new_order = db.insert(
                    "INSERT INTO orders (user_id, amount) VALUES (%s, %s) RETURNING id, user_id, amount, created_at",
                    (user_id, amount),
                    returning=True,
                )
                print(f"Добавлен заказ: {new_order}")

            # --- READ: Все заказы с именем пользователя ---
            print("\n--- Все заказы (с именем пользователя) ---")
            all_orders = db.select("""
                SELECT o.id, u.name AS user_name, o.amount, o.created_at
                FROM orders o
                JOIN users u ON o.user_id = u.id
                ORDER BY o.id
            """)
            for order in all_orders:
                print(order)

            # --- READ: Сумма заказов каждого пользователя ---
            print("\n--- Сумма заказов по пользователям ---")
            totals = db.select("""
                SELECT u.name, COUNT(o.id) AS orders_count, SUM(o.amount) AS total_amount
                FROM users u
                LEFT JOIN orders o ON o.user_id = u.id
                GROUP BY u.id, u.name
                ORDER BY u.id
            """)
            for row in totals:
                print(row)

            # --- DELETE: Демонстрация ON DELETE CASCADE ---
            print("\n--- Удаление пользователя Alice (id=1) — проверка ON DELETE CASCADE ---")
            deleted_rows = db.delete("DELETE FROM users WHERE id = %s", (1,))
            print(f"Удалено пользователей: {deleted_rows}")

            # Проверяем, что заказы Alice тоже удалены (каскадно)
            print("\n--- Заказы после удаления Alice (должны быть удалены каскадно) ---")
            remaining_orders = db.select("""
                SELECT o.id, u.name AS user_name, o.amount
                FROM orders o
                JOIN users u ON o.user_id = u.id
                ORDER BY o.id
            """)
            for order in remaining_orders:
                print(order)
            print(f"Осталось заказов всего: {len(remaining_orders)}")

            # --- READ: Оставшиеся пользователи ---
            print("\n--- Оставшиеся пользователи ---")
            remaining_users = db.select("SELECT id, name, age FROM users ORDER BY id")
            for user in remaining_users:
                print(user)

    except Exception as e:
        print(f"\nПроизошла ошибка в демонстрационном проекте: {e}")

    print("\n--- Демонстрация PostgresDriver завершена ---")


if __name__ == "__main__":
    main()