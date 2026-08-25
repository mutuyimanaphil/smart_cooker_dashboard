# init_db.py
"""
Run this once to create the database and all tables.
Safe to run multiple times — uses CREATE TABLE IF NOT EXISTS throughout.

Usage:
    python init_db.py
"""

import sys
import os
import sqlite3

# Add the project root to sys.path so 'core' can be found when running this script directly
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.db import DB_PATH, get_connection



def initialize_database() -> None:
    """Creates the database and tables if they don't exist."""
    print(f"[DB] Initializing database at:\n     {DB_PATH}\n")

    conn: sqlite3.Connection = get_connection()
    cursor = conn.cursor()

    cursor.executescript('''
        CREATE TABLE IF NOT EXISTS sensor_data (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            sensor_name TEXT    NOT NULL,
            value       REAL    NOT NULL,
            unit        TEXT,
            timestamp   DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS device_status (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            device_name TEXT    NOT NULL,
            status      TEXT    NOT NULL,
            timestamp   DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS system_log (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            event     TEXT    NOT NULL,
            severity  TEXT    DEFAULT 'INFO',
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS user_commands (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            command   TEXT NOT NULL,
            response  TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS relay_control (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            relay_name TEXT NOT NULL,
            action     TEXT NOT NULL,
            timestamp  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS heater_sensor (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            temperature REAL    NOT NULL,
            voltage     REAL,
            timestamp   DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    ''')

    

    conn.commit()
    conn.close()
    print("[DB] All tables are ready!")


if __name__ == "__main__":
    initialize_database()