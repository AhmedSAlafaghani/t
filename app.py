from flask import Flask, render_template_string, request, redirect, url_for, session
import pandas as pd
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

# Load calibration data from Excel
excel_file = "level.xlsx"
calibration_data = {}
sheets = pd.ExcelFile(excel_file).sheet_names
for sheet in sheets:
    df = pd.read_excel(excel_file, sheet_name=sheet, engine='openpyxl')
    df = df.dropna(how='all')
    header_row = df[df.apply(lambda row: row.astype(str).str.contains('Height').any(), axis=1)].index
    if len(header_row) > 0:
        start_idx = header_row[0] + 1
        height_col = df.iloc[header_row[0]].eq('Height').idxmax()
        volume_col = df.iloc[header_row[0]].eq('Volume').idxmax()
        data = df.iloc[start_idx:][[height_col, volume_col]].dropna()
        calibration_data[sheet] = dict(zip(data[height_col], data[volume_col]))

# Database setup
DB_FILE = "tank_measurements.db"
conn = sqlite3.connect(DB_FILE)
cursor = conn.cursor()
cursor.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT)")
cursor.execute("CREATE TABLE IF NOT EXISTS measurements (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, tank TEXT, height REAL, volume REAL, date TEXT, FOREIGN KEY(user_id) REFERENCES users(id))")
conn.commit()
conn.close()

app = Flask(__name__)
app.secret_key = "supersecretkey"

# HTML Templates
home_template = """
<!DOCTYPE html>
<html lang='en'>
<head>
<meta charset='UTF-8'>
<meta name='viewport' content='width=device-width, initial-scale=1'>
https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css
<title>Marj Al-Zohour Station</title>
</head>
<body class='bg-light'>
<div class='container text-center mt-5'>
https://upload.wikimedia.org/wikipedia/commons/thumb/6/6f/WFP_logo.svg/1200px-WFP_logo.svg.png
<h1 class='mt-3'>Marj Al-Zohour Station</h1>
<p class='lead'>Fuel Tank Measurement System</p>
/loginLogin</a>
/registerRegister</a>
</div>
</body>
</html>
"""

login_template = """
<div class='container mt-5'>
<h2>Login</h2>
<form method='POST' class='form-group'>
  <input type='text' name='username' placeholder='Username' class='form-control mb-2'>
  <input type='password' name='password' placeholder='Password' class='form-control mb-2'>
  <button type='submit' class='btn btn-primary'>Login</button>
</form>
/registerRegister</a>
</div>
"""

register_template = """
<div class='container mt-5'>
<h2>Register</h2>
<form method='POST' class='form-group'>
  <input type='text' name='username' placeholder='Username' class='form-control mb-2'>
  <input type='password' name='password' placeholder='Password' class='form-control mb-2'>
  <button type='submit' class='btn btn-success'>Register</button>
</form>
/loginLogin</a>
</div>
"""

measurement_template = """
<div class='container mt-5'>
<h2>Enter Measurement</h2>
<form method='POST' class='form-group'>
  <select name='tank' class='form-select mb-2'>
    {% for tank in tanks %}
    <option value='{{ tank }}'>{{ tank }}</option>
    {% endfor %}
  </select>
  <input type='number' step='0.01' name='height' placeholder='Height (cm)' class='form-control mb-2'>
  <button type='submit' class='btn btn-primary'>Calculate Volume</button>
</form>
{% if volume %}
<p class='mt-3'>Calculated Volume: <strong>{{ volume }}</strong> liters</p>
{% endif %}
/historyView History</a> | <logoutLogout</a>
</div>
"""

history_template = """
<div class='container mt-5'>
<h2>Measurement History</h2>
<table class='table table-bordered'>
<tr><th>Date</th><th>Tank</th><th>Height</th><th>Volume</th></tr>
{% for row in measurements %}
<tr><td>{{ row[5] }}</td><td>{{ row[2] }}</td><td>{{ row[3] }}</td><td>{{ row[4] }}</td></tr>
{% endfor %}
</table>
/measurementAdd New Measurement</a> | /logoutLogout</a>
</div>
"""

@app.route('/')
def home():
    return render_template_string(home)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        try:
            cursor.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, password))
            conn.commit()
        except sqlite3.IntegrityError:
            return "Username already exists"
        finally:
            conn.close()
        return redirect(url_for('login'))
    return render_template_string(register_template)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('SELECT (username,))
        user = cursor.fetchone()
        conn.close()
        if user and check_password_hash(user[1], password):
            session['user_id'] = user[0]
            return redirect(url_for('measurement'))
        else:
            return "Invalid credentials"
    return render_template_string(login_template)

@app.route('/measurement', methods=['GET', 'POST'])
def measurement():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    volume = None
    request.method == 'POST':
        tank = request.form['tank']
        height = float(request.form['height'])
        closest_height = min(calibration_data[tank].keys(), key=lambda h: abs(h - height))
        volume = calibration_data[tank][closest_height]
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('INSERT INTO measurements (user_id, tank, height, volume, date) VALUES (?, ?, ?, ?, ?)',
                       (session['user_id'], tank, height, volume, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
        conn.close()
    return render_template_string(measurement_template, volume=volume, tanks=list(calibration_data.keys()))

@app.route('/history')
def history():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM measurements WHERE user_id=? ORDER BY date DESC', (session['user_id'],))
    measurements = cursor.fetchall()
    conn.close()
    return render_template_string(history_template, measurements=measurements)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)