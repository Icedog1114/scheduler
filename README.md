# ScheduleIt

A local schedule coordination tool — like when2meet, with calendar integration and live sync.

## Quick Start

```bash
# 1. Install dependencies (only Flask + icalendar)
pip install -r requirements.txt

# 2. Run
python app.py

# 3. Open in browser
# http://localhost:5000
```

When the server starts, it prints your local network URL:
```
==================================================
  ScheduleIt is running!
  Local:   http://localhost:5000
  Network: http://192.168.x.x:5000  ← share this with people on your WiFi
==================================================
```

---

## Who can join?

**Same WiFi network**: Anyone on the same WiFi as the machine running the server
can open the Network URL and join instantly. No download required.

**Outside your network (different location)**: Install [ngrok](https://ngrok.com/download)
and run `ngrok http 5000`. It gives you a public `https://xxxx.ngrok.io` URL
you can share with anyone, anywhere.

---

## Live Updates

The page polls the server every 3 seconds. Everyone sees each other's changes
automatically — no refreshing needed. A green pulsing dot in the header confirms
the connection is live. If it goes grey, the server isn't reachable.

---

## Calendar Integration (ICS — works with any calendar app)

All major calendar apps can export a standard `.ics` file:

- **Apple Calendar**: File → Export → Export…
- **Google Calendar**: Settings → Import & Export → Export → unzip → upload the `.ics` file inside
- **Outlook**: File → Open & Export → Import/Export → Export to iCalendar (.ics)

Upload your ICS file via the sidebar. Your busy times will be grayed out on the
grid, and excluded from the Best Times rankings.

---

## Data

All data is stored in `data/schedule_data.json`. No database needed.
Delete the file to start fresh.
