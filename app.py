
# ngrok http 5000

import json
import os
import re
import socket
from datetime import datetime, date, timedelta
from flask import Flask, request, jsonify, send_from_directory

app = Flask(__name__)

DATA_FILE = os.path.join(os.path.dirname(__file__), 'data', 'schedule_data.json')

# ics import functionality
try:
    from icalendar import Calendar as ICalendar
    ICAL_LIB = True
except ImportError:
    ICAL_LIB = False

# holy helpers
def load_data():
    if not os.path.exists(DATA_FILE):
        return {}
    with open(DATA_FILE, 'r') as f:
        return json.load(f)

def save_data(data):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, 'w') as f:
        json.dump(data, f, indent=2)

def get_user(username):
    return load_data().get(username, {
        'slots': [], 'busy_slots': [],
        'calendar_linked': False, 'calendar_type': None
    })

def set_user(username, user_data):
    data = load_data()
    data[username] = user_data
    save_data(data)


def parse_ics_with_lib(content):
    cal = ICalendar.from_ical(content)
    blocks = []
    for component in cal.walk():
        if component.name != 'VEVENT':
            continue
        dtstart = component.get('DTSTART')
        dtend   = component.get('DTEND')
        if not (dtstart and dtend):
            continue
        start, end = dtstart.dt, dtend.dt
        if isinstance(start, date) and not isinstance(start, datetime):
            start = datetime(start.year, start.month, start.day)
        if isinstance(end, date) and not isinstance(end, datetime):
            end = datetime(end.year, end.month, end.day)
        from datetime import timezone as _tz
        if getattr(start, 'tzinfo', None):
            start = start.astimezone(_tz.utc).replace(tzinfo=None)
        else:
            pass
        if getattr(end, 'tzinfo', None):
            end = end.astimezone(_tz.utc).replace(tzinfo=None)
        else:
            pass
        blocks.append({
            'start': start.isoformat(),
            'end':   end.isoformat(),
            'title': str(component.get('SUMMARY', 'Busy'))
        })
    return blocks

def parse_ics_fallback(content):
    blocks = []
    for event_text in re.findall(r'BEGIN:VEVENT(.*?)END:VEVENT', content, re.DOTALL):
        def extract(field):
            m = re.search(rf'{field}(?:;[^:]+)?:([^\r\n]+)', event_text)
            return m.group(1).strip() if m else None

        def parse_dt(raw):
            if not raw:
                return None
            raw = raw.replace('Z', '')
            try:
                return datetime.strptime(raw[:15], '%Y%m%dT%H%M%S') if 'T' in raw \
                       else datetime.strptime(raw[:8], '%Y%m%d')
            except Exception:
                return None

        start = parse_dt(extract('DTSTART'))
        end   = parse_dt(extract('DTEND') or extract('DTSTART'))
        title = extract('SUMMARY') or 'Busy'
        if start and end:
            blocks.append({'start': start.isoformat(), 'end': end.isoformat(), 'title': title})
    return blocks

def parse_ics(content):
    if isinstance(content, bytes):
        content = content.decode('utf-8', errors='ignore')
    if ICAL_LIB:
        try:
            return parse_ics_with_lib(content)
        except Exception:
            pass
    return parse_ics_fallback(content)

def busy_blocks_to_slots(blocks, interval_minutes=30):
    DAY_MAP = {0:'Mon', 1:'Tue', 2:'Wed', 3:'Thu', 4:'Fri', 5:'Sat', 6:'Sun'}
    slots = set()
    for block in blocks:
        try:
            start = datetime.fromisoformat(block['start'])
            end   = datetime.fromisoformat(block['end'])
        except Exception:
            continue
        cur = start.replace(second=0, microsecond=0,
                            minute=(start.minute // interval_minutes) * interval_minutes)
        while cur < end:
            day = DAY_MAP.get(cur.weekday())
            if day:
                m = '00' if cur.minute == 0 else str(cur.minute)
                slots.add(f"{day}:{cur.hour}:{m}")
            cur += timedelta(minutes=interval_minutes)
    return list(slots)


@app.route('/')
def index():
    return send_from_directory('templates', 'index.html')

@app.route('/api/users')
def get_users():
    data = load_data()
    return jsonify({
        name: {
            'slots':           udata.get('slots', []),
            'busy_slots':      udata.get('busy_slots', []),
            'calendar_linked': udata.get('calendar_linked', False),
            'calendar_type':   udata.get('calendar_type', None),
        }
        for name, udata in data.items()
    })

@app.route('/api/user/<username>')
def get_user_route(username):
    return jsonify(get_user(username))

@app.route('/api/user/<username>/slots', methods=['POST'])
def update_slots(username):
    user = get_user(username)
    user['slots'] = request.get_json().get('slots', [])
    set_user(username, user)
    return jsonify({'ok': True})

@app.route('/api/user/<username>/clear', methods=['POST'])
def clear_user(username):
    user = get_user(username)
    user['slots'] = []
    set_user(username, user)
    return jsonify({'ok': True})

@app.route('/api/user/<username>/upload-ics', methods=['POST'])
def upload_ics(username):
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    content = request.files['file'].read()
    blocks     = parse_ics(content)
    busy_slots = busy_blocks_to_slots(blocks)
    user = get_user(username)
    user.update({'busy_slots': busy_slots, 'calendar_linked': True, 'calendar_type': 'ics'})
    set_user(username, user)
    return jsonify({'ok': True, 'events_found': len(blocks), 'busy_slots': len(busy_slots)})

@app.route('/api/user/<username>/unlink-calendar', methods=['POST'])
def unlink_calendar(username):
    user = get_user(username)
    user.update({'busy_slots': [], 'calendar_linked': False, 'calendar_type': None})
    set_user(username, user)
    return jsonify({'ok': True})


if __name__ == '__main__':
    os.makedirs('data', exist_ok=True)

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        local_ip = s.getsockname()[0]
        s.close()
    except Exception:
        local_ip = '127.0.0.1'

    print("\n Scheduler running \n")
    print(f"  Local:   http://localhost:5000")
    print(f"  Network: http://{local_ip}:5000")
    print("Easy Peasy Lemon Squeezy")

    app.run(host='0.0.0.0', debug=False, port=5000)
