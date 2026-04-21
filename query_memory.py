import sqlite3
import os
import sys

def main(base_folder):
    db_path = os.path.join(base_folder, 'utils', 'logs.db')

    try:
        if not os.path.exists(db_path):
            print(f"❌ logs.db not found at {db_path}")
            return

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Check if 'logs' table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='logs';")
        if not cursor.fetchone():
            print("❌ Table 'logs' does not exist in the database.")
            return

        # Query for sysstatus category
        cursor.execute("SELECT id, key, value FROM logs WHERE category = ?", ('sysstatus',))
        rows = cursor.fetchall()

        if not rows:
            print("⚠ No entries found for category 'sysstatus'.")
        else:
            print(f"✅ Found {len(rows)} entries under 'sysstatus':\n")
            for entry_id, key, value in rows:
                print(f"Entry {entry_id}: {key} → {value}")

    except sqlite3.Error as e:
        print(f"❌ SQLite error: {e}")

    finally:
        if 'conn' in locals():
            conn.close()
            print("🔌 Connection closed.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python query_memory.py <base_folder>")
        sys.exit(1)
    main(sys.argv[1])
