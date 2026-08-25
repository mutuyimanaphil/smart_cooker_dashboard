Smart Cooker Dashboard

A smart electric cooker control and monitoring system developed as a **Made in Rwanda** engineering project. It combines embedded control, temperature monitoring, heater control and a desktop dashboard.
 Features

* Real-time temperature monitoring
* Closed-loop temperature control
* Adjustable heater power
* Multiple cooking modes
* SSR heater control
* Load-cell weight measurement
* Over-temperature protection
* Emergency stop and fault handling
* PySide6 desktop dashboard
* SQLite data storage
* System event logging

System Overview

```text
Sensors
   ↓
Arduino UNO
   ↓
Control Logic
   ↓
SSR → Heating Element
   ↓
PySide6 Dashboard
   ↓
SQLite Database
```

Hardware

| Component                | Purpose                 |

| Arduino UNO / ATmega328P | Main controller         |
| MAX6675 + Thermocouple   | Temperature measurement |
| HX711 + Load Cell        | Weight measurement      |
| SSR-40DA                 | Heater control          |
| Nichrome Wire            | Heating element         |
| 240 V AC                 | Power supply            |

Safety:The prototype involves mains voltage and high temperatures. Proper electrical isolation, fusing, earthing and thermal protection are required before operating the physical cooker.

Software

* C/C++ — embedded firmware
* Python / PySide6 — desktop dashboard
* SQLite — local database
* Git / GitHub— version control
* Linux / Ubuntu— development environment

## Project Structure

```text
smart_cooker_dashboard/
├── dashboard/
│   ├── core/
│   ├── main_dashboard.py
│   ├── sensor_window.py
│   ├── relay_window.py
│   ├── device_window.py
│   ├── log_window.py
│   └── settings_window.py
│
├── firmware/
├── README.md
└── ...
```

Getting Started

Clone the repository:

```bash
git clone https://github.com/mutuyimanaphil/smart_cooker_dashboard.git
cd smart_cooker_dashboard
```

Create a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

Run the dashboard:

```bash
python3 dashboard/main.py
```

Development Status

* [x] Temperature monitoring
* [x] Load-cell integration
* [x] SSR heater control
* [x] Cooking modes
* [x] Safety controls
* [x] PySide6 dashboard
* [x] SQLite database
* [x] GitHub repository structure
* [ ] Custom PCB
* [ ] Final enclosure
* [ ] Advanced control algorithms
* [ ] Product testing
 Future Development

* Improved temperature control
* Energy monitoring
* Cooking programmes
* Historical data and graphs
* Remote monitoring
* IoT connectivity
* Custom PCB and enclosure

## Author

**MUTUYIMANA Philbert**
Embedded Systems & Software Developer
Rwanda

Interests: Embedded Systems · Automation · IoT · Control Systems · Software Engineering
