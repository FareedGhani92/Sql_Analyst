"""Create a realistic sample e-commerce SQLite database.  Run: python -m app.seed_db"""
import os
import random
import sqlite3
from datetime import date, timedelta

from app.config import DB_PATH

COUNTRIES = ["Pakistan", "United States", "United Kingdom", "UAE", "Canada", "Germany", "Saudi Arabia"]
FIRST = ["Ali", "Sara", "Omar", "Ayesha", "John", "Emma", "Ahmed", "Fatima", "Liam", "Zara", "Noah", "Hina"]
LAST = ["Khan", "Smith", "Ahmed", "Brown", "Malik", "Wilson", "Raza", "Taylor", "Sheikh", "Clark"]
PRODUCTS = {
    "Electronics": [("Wireless Earbuds", 59), ("Smart Watch", 199), ("4K Monitor", 329), ("Power Bank", 35), ("Bluetooth Speaker", 79)],
    "Computers": [("Mechanical Keyboard", 99), ("Gaming Mouse", 49), ("Laptop Stand", 39), ("USB-C Hub", 45), ("External SSD 1TB", 119)],
    "Home": [("Air Fryer", 129), ("Coffee Maker", 89), ("Robot Vacuum", 279), ("LED Desk Lamp", 29)],
    "Fashion": [("Leather Wallet", 39), ("Running Shoes", 110), ("Backpack", 65), ("Sunglasses", 55)],
    "Books": [("Python Crash Course", 35), ("Designing Data-Intensive Apps", 45), ("Atomic Habits", 18)],
}
STATUSES = ["delivered"] * 8 + ["shipped", "cancelled", "returned"]


def seed(path=DB_PATH, n_customers=250, n_orders=2000, seed_value=42):
    random.seed(seed_value)
    # Build in a private temp file, then swap it in, so a half-built or locked file is never used.
    final_path, path = path, f"{path}.building-{os.getpid()}"
    if os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)
    cur = con.cursor()
    cur.executescript("""
        DROP TABLE IF EXISTS order_items; DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS products;   DROP TABLE IF EXISTS customers;
        CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, email TEXT, country TEXT, signup_date DATE);
        CREATE TABLE products  (id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL);
        CREATE TABLE orders    (id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id),
                                order_date DATE, status TEXT);
        CREATE TABLE order_items (id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(id),
                                  product_id INTEGER REFERENCES products(id), quantity INTEGER, unit_price REAL);
    """)
    start = date(2025, 1, 1)
    for i in range(1, n_customers + 1):
        name = f"{random.choice(FIRST)} {random.choice(LAST)}"
        cur.execute("INSERT INTO customers VALUES (?,?,?,?,?)", (
            i, name, f"{name.lower().replace(' ', '.')}{i}@example.com",
            random.choice(COUNTRIES), (start + timedelta(days=random.randint(0, 600))).isoformat()))
    pid = 0
    product_rows = []
    for cat, items in PRODUCTS.items():
        for name, price in items:
            pid += 1
            product_rows.append((pid, name, cat, price))
    cur.executemany("INSERT INTO products VALUES (?,?,?,?)", product_rows)

    item_id = 0
    for oid in range(1, n_orders + 1):
        # Business is growing: order dates skew towards recent months
        d = start + timedelta(days=int(random.triangular(0, 700, 640)))
        cur.execute("INSERT INTO orders VALUES (?,?,?,?)",
                    (oid, random.randint(1, n_customers), d.isoformat(), random.choice(STATUSES)))
        for _ in range(random.choices([1, 2, 3], [0.6, 0.3, 0.1])[0]):
            item_id += 1
            p = random.choice(product_rows)
            discount = random.choice([1, 1, 1, 0.9, 0.8])
            cur.execute("INSERT INTO order_items VALUES (?,?,?,?,?)",
                        (item_id, oid, p[0], random.randint(1, 3), round(p[3] * discount, 2)))
    con.commit()
    con.close()
    os.replace(path, final_path)
    path = final_path
    print(f"Created {path}: {n_customers} customers, {len(product_rows)} products, {n_orders} orders")


if __name__ == "__main__":
    seed()
