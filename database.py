import sqlite3

def init_db():
    conn = sqlite3.connect("billing.db")
    cursor = conn.cursor()

    # 🏪 Shops Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS shops (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        shop_name TEXT NOT NULL,
        shop_code TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        shop_address TEXT,
        gst_number TEXT,
        default_discount REAL NOT NULL DEFAULT 0
    )
    ''')

    # Ensure legacy DBs gain the new columns
    cursor.execute("PRAGMA table_info(shops)")
    columns = [row[1] for row in cursor.fetchall()]
    if "shop_address" not in columns:
        cursor.execute("ALTER TABLE shops ADD COLUMN shop_address TEXT")
    if "gst_number" not in columns:
        cursor.execute("ALTER TABLE shops ADD COLUMN gst_number TEXT")
    if "default_discount" not in columns:
        cursor.execute("ALTER TABLE shops ADD COLUMN default_discount REAL NOT NULL DEFAULT 0")

    # 📦 Products Table (UPDATED VERSION 🔥)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        shop_code TEXT NOT NULL,
        category TEXT NOT NULL,
        brand TEXT NOT NULL,
        size TEXT NOT NULL,
        product_name TEXT NOT NULL,
        price REAL NOT NULL
    )
    ''')

    # 🧾 Bills Table (with bill number, item details, and discount tracking)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS bills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bill_number TEXT,
        shop_code TEXT NOT NULL,
        customer_name TEXT,
        items TEXT,
        original_total REAL,
        discount_percent REAL DEFAULT 0,
        discount_amount REAL DEFAULT 0,
        final_amount REAL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # Add missing bill columns in legacy DBs
    cursor.execute("PRAGMA table_info(bills)")
    existing_columns = [row[1] for row in cursor.fetchall()]
    if "bill_number" not in existing_columns:
        cursor.execute("ALTER TABLE bills ADD COLUMN bill_number TEXT")
    if "items" not in existing_columns:
        cursor.execute("ALTER TABLE bills ADD COLUMN items TEXT")
    if "original_total" not in existing_columns:
        cursor.execute("ALTER TABLE bills ADD COLUMN original_total REAL")
    if "discount_percent" not in existing_columns:
        cursor.execute("ALTER TABLE bills ADD COLUMN discount_percent REAL DEFAULT 0")
    if "discount_amount" not in existing_columns:
        cursor.execute("ALTER TABLE bills ADD COLUMN discount_amount REAL DEFAULT 0")
    if "final_amount" not in existing_columns:
        cursor.execute("ALTER TABLE bills ADD COLUMN final_amount REAL")

    conn.commit()
    conn.close()

    print("✅ Database ready successfully!")

# Run this file directly to create DB
if __name__ == "__main__":
    init_db()