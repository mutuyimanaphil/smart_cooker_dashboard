import sqlite3
import os
import sys

# Add project root to sys.path to import from core
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.db import DB_PATH

if not os.path.exists(DB_PATH):
    print(f"Error: Database file not found at {DB_PATH}")
else:
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # --- INSERT SAMPLE DATA ---
        print("Inserting sample data...")
        cursor.execute("INSERT INTO sensor_data (sensor_name, value, unit) VALUES (?, ?, ?)", ("Temperature", 23.5, "°C"))
        cursor.execute("INSERT INTO sensor_data (sensor_name, value, unit) VALUES (?, ?, ?)", ("Voltage", 12.2, "V"))
        cursor.execute("INSERT INTO system_log (event, severity) VALUES (?, ?)", ("Test Script Run", "INFO"))
        cursor.execute("INSERT INTO device_status (device_name, status) VALUES (?, ?)", ("Main System", "TESTING"))
        conn.commit()
        print("Sample data committed.\n")
        
        # 1. Check if tables exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        
        if not tables:
            print("The database is empty (no tables found).")
        else:
            print(f"Tables found: {tables}")
            
            # 2. Check content of each table
            for table in tables:
                table_name = table[0]
                print(f"\n--- Checking table: {table_name} ---")
                cursor.execute(f"SELECT * FROM {table_name}")
                rows = cursor.fetchall()
                
                if rows:
                    print(f"Found {len(rows)} row(s):")
                    for row in rows:
                        print(row)
                else:
                    print("Table exists but is EMPTY.")
                    
        conn.close()
    except sqlite3.Error as e:
        print(f"SQLite error: {e}")
