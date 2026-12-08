# Deployment Guide - Super Trader Engine v1.0

**Für:** Production Deployment auf Servern, VPS, Cloud Plattformen

---

## 🎯 Deployment Optionen

| Option | Anforderungen | Kosten | Uptime | Setup |
|--------|---------------|--------|--------|-------|
| **Lokaler PC** | 24/7 PC | €0 | 99% | Einfach |
| **VPS (DigitalOcean)** | Cloud Account | €5-10/mo | 99.9% | Mittel |
| **AWS EC2** | AWS Account | €5-50/mo | 99.99% | Komplex |
| **Docker** | Docker Runtime | €0 | 99.9% | Mittel |
| **Raspberry Pi** | Hardware $40 | €0 | 95% | Mittel |

---

## Option 1: Lokaler PC (Windows/Mac/Linux)

### Setup (5 Min)

```bash
# 1. Projekt klonen/kopieren
cd C:\Super_Trader_Engine  # oder ~/Super_Trader_Engine

# 2. Dependencies installieren
pip install -r requirements.txt

# 3. Konfigurieren
# .env Datei erstellen mit Credentials

# 4. Starten
python cli.py start
```

### Um PC zu schließen & Engine läuft weiter:

**Windows (mit Service-Wrapper):**
```bash
python engine_service.py --mode restart --max-restarts 999
```

**macOS/Linux (mit nohup):**
```bash
nohup python cli.py start > trader_engine.log 2>&1 &
```

---

## Option 2: VPS Deployment (DigitalOcean/Linode/Hetzner)

### 2.1 VPS erstellen

**DigitalOcean Beispiel:**
1. Gehen Sie zu [digitalocean.com](https://www.digitalocean.com)
2. "Create Droplet" → Ubuntu 22.04 LTS
3. Plan: $5/Monat (1 GB RAM, 1 CPU)
4. Region: Ihre Nähe
5. Create

### 2.2 Mit SSH verbinden

```bash
# Von Ihrem lokalen PC
ssh root@YOUR_VPS_IP

# Passwort eingeben (DigitalOcean schickt per Email)
```

### 2.3 System Setup

```bash
# Updates
sudo apt update
sudo apt upgrade -y

# Python + Dependencies
sudo apt install -y python3 python3-pip git

# Benutzer erstellen (nicht als root laufen)
sudo useradd -m -s /bin/bash trader
sudo su - trader

# Projekt klonen
git clone https://github.com/YOUR_REPO/Super_Trader_Engine.git
cd Super_Trader_Engine

# Dependencies installieren
pip3 install -r requirements.txt

# .env erstellen
nano .env
# → Credentials eingeben → Ctrl+O, Enter, Ctrl+X
```

### 2.4 Mit systemd Service starten

**Datei erstellen:** `/etc/systemd/system/trader.service`

```bash
sudo nano /etc/systemd/system/trader.service
```

**Inhalt:**
```ini
[Unit]
Description=Super Trader Engine
After=network.target

[Service]
Type=simple
User=trader
WorkingDirectory=/home/trader/Super_Trader_Engine
ExecStart=/usr/bin/python3 /home/trader/Super_Trader_Engine/cli.py start
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Service aktivieren:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable trader
sudo systemctl start trader

# Status prüfen
sudo systemctl status trader

# Logs anschauen
sudo journalctl -u trader -f
```

### 2.5 Regelmäßige Updates

```bash
# Automatische System Updates
sudo apt install -y unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades

# Oder manuell
sudo apt update && sudo apt upgrade -y
```

---

## Option 3: Docker Deployment

### 3.1 Dockerfile erstellen

**`Dockerfile` im Projekt Root:**
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Code
COPY . .

# Config
ENV PYTHONUNBUFFERED=1

# Start
CMD ["python", "cli.py", "start"]
```

### 3.2 Docker-Compose (optional)

**`docker-compose.yml`:**
```yaml
version: '3.8'

services:
  trader:
    build: .
    restart: always
    environment:
      - SCAN_INTERVAL_SECONDS=900
      - MIN_CONFIDENCE=0.75
    volumes:
      - ./logs:/app/logs
      - ./.env:/app/.env:ro
    networks:
      - trader_network

networks:
  trader_network:
    driver: bridge
```

### 3.3 Bauen & Starten

```bash
# Bauen
docker build -t trader:latest .

# Laufen
docker run -d \
  --name trader \
  -v $(pwd)/.env:/app/.env:ro \
  -v $(pwd)/logs:/app/logs \
  --restart always \
  trader:latest

# Logs anschauen
docker logs -f trader

# Stoppen
docker stop trader
docker rm trader
```

**Mit Docker Compose:**
```bash
docker-compose up -d
docker-compose logs -f
docker-compose down
```

---

## Option 4: AWS EC2 Deployment

### 4.1 EC2 Instance erstellen

1. AWS Console → EC2
2. Launch Instance
3. Ubuntu 22.04 LTS AMI
4. t3.micro (Free Tier geeignet)
5. Security Group öffnen für Outbound (zur Binance API)

### 4.2 Connect & Setup

```bash
# SSH Connect (AWS gibt Anleitung)
ssh -i "your-key.pem" ubuntu@YOUR_EC2_PUBLIC_IP

# System Setup (wie VPS Schritt 2.3)
sudo apt update
sudo apt install -y python3 python3-pip git

# ... (wie VPS)
```

### 4.3 Auto-Scaling mit Lambda (optional)

Für sporadische Scans statt 24/7:
- Nutzen Sie AWS Lambda
- Trigger: CloudWatch Events (alle 15 Min)
- Runtime: Python 3.11
- Code: `cli.py once` Version

---

## Option 5: Raspberry Pi

### 5.1 Setup

```bash
# OS: Raspberry Pi OS (Linux)
# Hardware: Raspberry Pi 4 (empfohlen)

# SSH verbinden
ssh pi@192.168.x.x

# System Update
sudo apt update
sudo apt upgrade -y

# Python
sudo apt install -y python3 python3-pip git

# Project
git clone ...
cd Super_Trader_Engine
pip3 install -r requirements.txt

# Autostart
sudo crontab -e
# Hinzufügen:
@reboot python3 /home/pi/Super_Trader_Engine/cli.py start
```

---

## 📊 Monitoring & Logs

### Log Rotation

**`/etc/logrotate.d/trader`:**
```
/home/trader/Super_Trader_Engine/trader_engine.log {
    daily
    rotate 7
    compress
    delaycompress
    notifempty
    create 0640 trader trader
}
```

### Remote Monitoring

```bash
# SSH from local
ssh -N -f -L 9000:localhost:9000 trader@YOUR_VPS

# View logs remotely
tail -f trader_engine.log
```

### Uptime Monitoring

```bash
# Mit uptimerobot.com (kostenlos)
1. Erstelle HTTP Check alle 5 Min
2. Benachrichtigung wenn down
3. Logs werden gepusht
```

---

## 🔐 Security Best Practices

### 1. Credentials schützen
```bash
# .env Datei Permissions
chmod 600 .env

# Oder Env-Vars nutzen
export TELEGRAM_TOKEN="..."
python cli.py start
```

### 2. Firewall
```bash
# Nur Outbound erlauben (zu APIs)
sudo ufw allow out 443
sudo ufw allow out 80
sudo ufw deny incoming
```

### 3. SSH Key statt Password

```bash
# Local
ssh-keygen -t rsa -b 4096 -f ~/.ssh/trader_key

# VPS
ssh-copy-id -i ~/.ssh/trader_key.pub trader@YOUR_VPS_IP

# .ssh/config
Host trader_vps
    HostName YOUR_VPS_IP
    User trader
    IdentityFile ~/.ssh/trader_key
```

### 4. Updates automatisieren
```bash
# Ubuntu
sudo apt install unattended-upgrades
sudo systemctl enable unattended-upgrades
```

---

## ⚠️ Performance-Tipps

### RAM-Nutzung reduzieren

```python
# In cli.py - Weniger Assets scannen
engine = LiveTradingEngine(
    scan_interval=1800,  # 30 Min statt 15
    min_confidence=0.80  # Weniger Signals
)
```

### CPU-Nutzung reduzieren

- Länger Intervalle (900s → 1800s)
- Weniger Timeframes (nur 1h, nicht 15m+1h)
- Nur Crypto scannen (nicht Stocks/Forex)

### Disk-Nutzung

```bash
# Log-Dateien begrenzen
truncate -s 100M trader_engine.log

# oder mit logrotate (siehe oben)
```

---

## 🔧 Troubleshooting Production

### Engine fällt ständig aus?

```bash
# Mit Auto-Restart
python engine_service.py --mode restart --max-restarts 999

# oder mit systemd (siehe oben)
sudo systemctl restart trader
```

### Zu viel Memory?

```bash
# Top 10 Prozesse
top -b -n 1 | head -15

# Python Prozess Details
ps aux | grep python
```

### Netzwerk-Probleme?

```bash
# Binance erreichbar?
ping -c 1 api.binance.com

# DNS OK?
nslookup api.binance.com

# Rate-Limit?
# Engine hat Auto-Retry, normale Binance Limits sind OK
```

---

## 📋 Checkliste vor Production

```
[ ] .env mit echten Credentials
[ ] Logs funktionieren & werden rotiert
[ ] Email/Benachrichtigungen testen
[ ] 1 Stunde manuell beobachten
[ ] Auto-Restart konfiguriert
[ ] Backups der .env
[ ] Monitoring aktiv
[ ] SSH Key Setup
[ ] Firewall konfiguriert
[ ] Updates automatisiert
```

---

## 📞 Support

Deployment-Probleme?

1. Logs checken: `tail -f trader_engine.log`
2. Test: `python cli.py once`
3. Siehe [README.md](README.md) & [PROJECT_GUIDE.md](PROJECT_GUIDE.md)

---

**Viel Erfolg bei der Deployment!** 🚀
