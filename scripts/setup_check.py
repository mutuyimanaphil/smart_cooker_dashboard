#!/usr/bin/env python3
"""
setup_check.py
Run this once to verify your environment is ready on any OS.
Usage: python setup_check.py
"""

import sys
import subprocess
import platform
import os

OS = platform.system()

REQUIRED_PACKAGES = [
    ("PySide6",  "PySide6>=6.5.0"),
    ("serial",   "pyserial>=3.5"),
]

def header(text):
    print(f"\n{'─' * 50}")
    print(f"  {text}")
    print('─' * 50)

def ok(msg):    print(f"  ✓  {msg}")
def warn(msg):  print(f"  ⚠  {msg}")
def error(msg): print(f"  ✗  {msg}")

def check_python():
    header("Python Version")
    major, minor = sys.version_info[:2]
    if major == 3 and minor >= 10:
        ok(f"Python {major}.{minor} (supported)")
    elif major == 3 and minor >= 8:
        warn(f"Python {major}.{minor} (works but 3.10+ recommended)")
    else:
        error(f"Python {major}.{minor} — upgrade to Python 3.10+")

def check_packages():
    header("Required Packages")
    missing = []
    for import_name, install_name in REQUIRED_PACKAGES:
        try:
            __import__(import_name)
            import importlib.metadata
            version = importlib.metadata.version(import_name.lower().replace("6","").strip())
            ok(f"{import_name} ({version})")
        except Exception:
            error(f"{import_name} — NOT installed")
            missing.append(install_name)

    if missing:
        print(f"\n  Install missing packages with:")
        print(f"    pip install {' '.join(missing)}\n")
    return missing

def check_serial_permissions():
    header("Serial Port Access")
    if OS == "Linux":
        import grp, pwd
        try:
            username = pwd.getpwuid(os.getuid()).pw_name
            groups   = [g.gr_name for g in grp.getgrall() if username in g.gr_mem]
            if "dialout" in groups:
                ok(f"User '{username}' is in the 'dialout' group")
            else:
                error(f"User '{username}' is NOT in the 'dialout' group")
                print(f"\n  Fix (run in terminal, then log out & back in):")
                print(f"    sudo usermod -aG dialout {username}\n")
        except Exception as e:
            warn(f"Could not check groups: {e}")

    elif OS == "Windows":
        ok("Windows: serial access via COM ports (no extra setup needed)")
        ok("Install Arduino drivers if your device is not detected")

    elif OS == "Darwin":
        ok("macOS: serial access via /dev/cu.usbserial-* ports")
        warn("If not detected, install CH340/CP210x drivers from your Arduino vendor")

def check_available_ports():
    header("Available Serial Ports")
    try:
        import serial.tools.list_ports
        ports = list(serial.tools.list_ports.comports())
        if ports:
            for p in ports:
                ok(f"{p.device}  —  {p.description}")
        else:
            warn("No serial ports detected (is your Arduino connected?)")
    except ImportError:
        warn("pyserial not installed — cannot scan ports")

def check_display():
    header("Display / GUI")
    if OS == "Linux":
        display = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
        if display:
            ok(f"Display found: {display}")
        else:
            error("No DISPLAY variable set — GUI may not launch")
            print("  If running over SSH, use: ssh -X user@host")
    else:
        ok("GUI display check not required on this OS")

def suggest_run():
    header("How to Run")
    if OS == "Windows":
        print("  python main.py")
    else:
        print("  python3 main.py")
    print()

if __name__ == "__main__":
    print(f"\n  Smart Cooker Dashboard — Environment Check")
    print(f"  OS: {OS} {platform.release()} | Python {sys.version.split()[0]}")

    check_python()
    missing = check_packages()
    check_serial_permissions()
    check_available_ports()
    check_display()
    suggest_run()

    if missing:
        print("⚠  Fix the issues above before running the dashboard.\n")
    else:
        print("✓  Environment looks good — run: python3 main.py\n")