## RMA Test Report Automation

A powerful and fully automated web-based tool built with FastAPI, Jinja2, SQLite, and Docker, designed to:

Automatically extract, parse, and visualize router logs from USB ZIP files.

Display real-time system, network, and device diagnostics.

Generate RMA test reports without manual intervention.

🚀 Features

✅ Auto ZIP Extraction from USB on startup

🧠 Smart Parsing of sysinfo.txt, sysstatus.txt, sysconf.txt, and others

📟 Product Type Detection and insertion into database

🌐 Network Interfaces Mapping

📊 Memory, Chip & Device Summary parsing

🧪 Auto-generated system health and interface analysis

📦 Dockerized for easy deployment

💖 Export PDF from dashboard with a single click

💻 Tech Stack

Layer

Stack

Backend

FastAPI

Frontend

Jinja2 + Bootstrap

DB

SQLite3

Parser

Python Scripts (Regex/JSON)

Container

Docker + Docker Compose


🧑‍💻 How to Run

pre-requsite for linux env:
    sudo apt install sqlite3
    sudo apt install python3
    sudo apt install docker

🔸 1. Clone the Repo

git clone https://github.com/cgvenkateshraju-iot/RMA-TEST-REPORT-AUTOMATION.git
cd RMA-TEST-REPORT-AUTOMATION

🔸 2. Start with Docker

sudo docker-compose up

The app will be live at: http://localhost 8151

⚠️ Make sure a ZIP file with router logs is inserted via USB before running the app.

📷 Screenshots (Add Later)

Screenshots of dashboard, reports, and file upload success will go here.

🧪 Sample ZIP Log Format

Place your log ZIP file under:

/media/<your-username>/USB_DRIVE/*.zip

The ZIP must contain:

sysinfo.txt
sysstatus.txt
sysconf.txt
label_info.txt

📌 Important Scripts

product_type.py - Extracts product type from sysinfo.txt

log_server.py -  API script

chip_status_parser.py - Parses chip components

extract_interfaces.py - Classifies eth and wifi interfaces

## Service scripts

sudo systemctl status rma-frontend.service
sudo systemctl status rma_manager.service



nmcli device status 
