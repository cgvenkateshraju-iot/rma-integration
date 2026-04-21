# insert_sysinfo_to_db.py
import sqlite3
import json
import os
import sys
from datetime import datetime

def get_path(filename):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)

def main(input_folder, output_folder, zip_id):
    db_path = get_path('utils/logs.db')
    json_path = os.path.join(output_folder, 'sysinfo_summary.json')

    if not os.path.exists(json_path):
        print(f"❌ JSON file not found: {json_path}")
        return

    try:
        with open(json_path, 'r') as f:
            sysinfo_data = json.load(f)

        device_model = sysinfo_data.get('Product Type', 'Unknown')
        timestamp = datetime.now().isoformat()
        status = 'Processed'

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        print(f"✅ Connected to database: {db_path}")

        cursor.execute("""
            INSERT INTO logs (zip_id, device_model, timestamp, status)
            VALUES (?, ?, ?, ?)
        """, (zip_id, device_model, timestamp, status))

        conn.commit()
        print(f"✅ Inserted log for ZIP ID: {zip_id}")

    except sqlite3.Error as e:
        print(f"❌ SQLite error: {e}")

    finally:
        if 'conn' in locals():
            conn.close()
            print("🔌 Connection closed.")

if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python insert_sysinfo_to_db.py <input_folder> <output_folder> <zip_id>")
        sys.exit(1)

    main(sys.argv[1], sys.argv[2], sys.argv[3])
