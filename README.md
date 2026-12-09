# Website BIO

Ein russischsprachiger Portfolio-Atlas mit Flask und SQLite. Du kannst Projekte veröffentlichen, Portfolios abonnieren und im Pixel-Studio eigene Cover zeichnen.

## Lokal starten

Getestet mit Python 3.12. Führe im Projektordner diese Befehle in PowerShell aus.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Öffne anschließend [die lokale Website](http://127.0.0.1:5000/). Beim ersten Start legt die App die Datenbank und den Ordner für Uploads automatisch an.
