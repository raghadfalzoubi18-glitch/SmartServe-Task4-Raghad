import sqlite3
import os
from pathlib import Path
from datetime import date, timedelta

DB_NAME = os.getenv("SMARTSERVE_DB", str(Path(__file__).resolve().parent / "smartserve.db"))


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            return super().__exit__(exc_type, exc_val, exc_tb)
        finally:
            self.close()


def get_connection():
    conn = sqlite3.connect(DB_NAME, factory=ClosingConnection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Customers table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL
        )
    """)

    # 2. Services table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price REAL NOT NULL
        )
    """)

    # 3. Orders table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            service_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY(customer_id) REFERENCES customers(id),
            FOREIGN KEY(service_id) REFERENCES services(id)
        )
    """)

    # 4. Appointments table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            service_id INTEGER NOT NULL,
            datetime TEXT NOT NULL,
            status TEXT DEFAULT 'Booked',
            FOREIGN KEY(customer_id) REFERENCES customers(id),
            FOREIGN KEY(service_id) REFERENCES services(id)
        )
    """)

    # 5. Available slots table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_id INTEGER NOT NULL,
            datetime TEXT NOT NULL,
            available INTEGER DEFAULT 1,
            UNIQUE(service_id, datetime),
            FOREIGN KEY(service_id) REFERENCES services(id)
        )
    """)

    # 6. Tickets table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            description TEXT NOT NULL,
            status TEXT DEFAULT 'Open',
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        )
    """)

    # 7. Notifications table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        )
    """)

    # 8. Human handoff table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS handoffs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER,
            reason TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        )
    """)

    # Add 10 customers
    customers = [
        (1, "Ahmad", "0791234567", "ahmad@example.com"),
        (2, "Sara", "0791234568", "sara@example.com"),
        (3, "Omar", "0791234569", "omar@example.com"),
        (4, "Lana", "0791234570", "lana@example.com"),
        (5, "Ali", "0791234571", "ali@example.com"),
        (6, "Noor", "0791234572", "noor@example.com"),
        (7, "Khaled", "0791234573", "khaled@example.com"),
        (8, "Huda", "0791234574", "huda@example.com"),
        (9, "Yousef", "0791234575", "yousef@example.com"),
        (10, "Mariam", "0791234576", "mariam@example.com")
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO customers
        (id, name, phone, email)
        VALUES (?, ?, ?, ?)
    """, customers)

    # Add 5 services
    services = [
        (1, "استشارة تقنية", 25),
        (2, "تصميم موقع إلكتروني", 300),
        (3, "تصميم تطبيق موبايل", 500),
        (4, "تصميم جرافيك", 100),
        (5, "صيانة تقنية", 50)
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO services
        (id, name, price)
        VALUES (?, ?, ?)
    """, services)

    # Add 15 orders
    statuses = ["Pending", "In Progress", "Completed"]

    orders = []

    for i in range(15):
        orders.append((
            1020 + i,
            (i % 10) + 1,
            (i % 5) + 1,
            statuses[i % 3]
        ))

    cursor.executemany("""
        INSERT OR IGNORE INTO orders
        (id, customer_id, service_id, status)
        VALUES (?, ?, ?, ?)
    """, orders)

    # Generate available slots for 7 days
    times = ["10:00", "12:00", "15:00"]

    for i in range(7):
        day = date.today() + timedelta(days=i)

        for service_id in range(1, 6):
            for time in times:

                available = 0 if day.weekday() == 5 else 1

                cursor.execute("""
                    INSERT OR IGNORE INTO slots
                    (service_id, datetime, available)
                    VALUES (?, ?, ?)
                """, (
                    service_id,
                    f"{day.isoformat()}T{time}",
                    available
                ))

    conn.commit()
    conn.close()

    print("Database created successfully!")


if __name__ == "__main__":
    init_db()