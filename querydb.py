import sqlite3
import json
import os
import sys

def main(base_folder):
    db_path = os.path.join(base_folder, 'utils', 'logs.db')
    output_path = os.path.join(base_folder, 'sysinfo_summary.json')

    try:
        if not os.path.exists(db_path):
            print(f"❌ logs.db not found at {db_path}")
            return

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        print(f"✅ Connected to database: {db_path}")

        cursor.execute("SELECT key, value FROM logs WHERE category = 'sysinfo';")
        rows = cursor.fetchall()

        sysinfo = {}
        product_type = None

        for key, value in rows:
            key = key.strip() if key else ''
            value = value.strip() if value else ''

            if key == '' and value.startswith('Calix'):
                product_type = value
                sysinfo['Product Type'] = product_type
                print(f"✅ Detected Product Type: {product_type}")

            if key:
                sysinfo[key] = value

        with open(output_path, 'w') as json_file:
            json.dump(sysinfo, json_file, indent=4)
            print(f"✅ Saved {output_path}")

        print("\n📋 Final sysinfo dictionary for frontend:")
        for k, v in sysinfo.items():
            print(f"{k}: {v}")

    except sqlite3.Error as e:
        print(f"❌ SQLite error: {e}")

    finally:
        if 'conn' in locals():
            conn.close()
            print("🔌 Connection closed.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python querydb.py <base_folder>")
        sys.exit(1)
    main(sys.argv[1])
