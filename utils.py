import sqlite3
import re
import json
import os
import sys

SUPPORTED_FILES = [
    ("sysinfo.txt", "sysinfo"),
    ("sysconf.txt", "sysconf"),
    ("sysstatus.txt", "sysstatus"),
    ("confcheck.txt", "confcheck")
]

def parse_and_insert(file_path, category, cursor):
    with open(file_path, 'r') as file:
        for line in file:
            line = line.strip()
            if line:
                parts = re.split(r'[:=]', line, maxsplit=1)
                if len(parts) == 2:
                    key, value = parts[0].strip(), parts[1].strip()
                    cursor.execute(
                        'INSERT INTO logs (category, key, value) VALUES (?, ?, ?)',
                        (category, key, value)
                    )

def main(input_folder, output_folder):
    utils_path = os.path.join(output_folder, 'utils')
    os.makedirs(utils_path, exist_ok=True)
    db_path = os.path.join(utils_path, 'logs.db')

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT,
        key TEXT,
        value TEXT
    )
    ''')

    for filename, category in SUPPORTED_FILES:
        full_path = os.path.join(input_folder, filename)
        if os.path.exists(full_path):
            print(f"📥 Parsing {filename} as category '{category}'")
            parse_and_insert(full_path, category, cursor)
        else:
            print(f"⚠️ Skipping missing file: {filename}")

    conn.commit()
    conn.close()
    print(f"✅ Logs extracted and stored in {db_path}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python utils.py <input_folder> <output_folder>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
