from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
import sqlite3
from datetime import datetime, date
import os
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'hub_ethio_2024_secret')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'hub_system.db')
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

PRICES = {
    'workspace_hourly': 50,
    'workspace_daily': 200,
    'workspace_weekly': 1250,
    'workspace_monthly': 4800,
    'meeting_room': 450,
    'production_room': 600,
}

CHAPA_ACCOUNT = os.environ.get('CHAPA_ACCOUNT', '0942294551')
CHAPA_NAME = os.environ.get('CHAPA_NAME', 'Ethio Computer School Hub')

ALLOWED_EXT = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS admin_users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        name TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS employees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        position TEXT NOT NULL,
        phone TEXT,
        email TEXT,
        salary_type TEXT NOT NULL DEFAULT 'fixed',
        base_salary REAL DEFAULT 0,
        hourly_rate REAL DEFAULT 0,
        hire_date TEXT NOT NULL,
        status TEXT DEFAULT 'active',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        check_in TEXT,
        check_out TEXT,
        hours_worked REAL DEFAULT 0,
        notes TEXT,
        FOREIGN KEY (employee_id) REFERENCES employees(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS payroll (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER NOT NULL,
        month TEXT NOT NULL,
        base_salary REAL DEFAULT 0,
        overtime_hours REAL DEFAULT 0,
        overtime_pay REAL DEFAULT 0,
        deductions REAL DEFAULT 0,
        bonus REAL DEFAULT 0,
        net_salary REAL DEFAULT 0,
        status TEXT DEFAULT 'pending',
        paid_date TEXT,
        notes TEXT,
        FOREIGN KEY (employee_id) REFERENCES employees(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT NOT NULL,
        client_phone TEXT,
        service_type TEXT NOT NULL,
        booking_date TEXT NOT NULL,
        start_time TEXT,
        end_time TEXT,
        hours REAL DEFAULT 0,
        unit_price REAL NOT NULL,
        total_amount REAL NOT NULL,
        payment_status TEXT DEFAULT 'unpaid',
        payment_screenshot TEXT,
        chapa_ref TEXT,
        notes TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS testimonials (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        role TEXT,
        message TEXT NOT NULL,
        rating INTEGER DEFAULT 5,
        is_active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # Default admin user
    existing = c.execute("SELECT id FROM admin_users LIMIT 1").fetchone()
    if not existing:
        hashed = generate_password_hash('admin123')
        c.execute("INSERT INTO admin_users (email, password, name) VALUES (?, ?, ?)",
                  ('admin@ethiocs.com', hashed, 'Admin'))

    # Default testimonials
    t_count = c.execute("SELECT COUNT(*) FROM testimonials").fetchone()[0]
    if t_count == 0:
        testimonials = [
            ('Abebe Girma', 'Freelance Designer', 'Ethio CS Hub ውስጥ ስሰራ በጣም productive ነኝ። WiFi ፈጣን ነው፣ ቦታው ምቹ ነው!', 5),
            ('Tigist Alemu', 'Startup Founder', 'Meeting Room ለ investor pitch ተጠቀምኩ — ፕሮፌሽናል ሁኔታ ነበር።', 5),
            ('Dawit Bekele', 'Content Creator', 'Production Room ምርጥ ነው! ቪዲዮዬ quality ብዙ ተሻሻለ።', 5),
        ]
        for t in testimonials:
            c.execute("INSERT INTO testimonials (name, role, message, rating) VALUES (?, ?, ?, ?)", t)

    conn.commit()
    conn.close()

# ============================================================
# AUTH
# ============================================================
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('admin_logged_in'):
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form['email'].strip()
        password = request.form['password']
        conn = get_db()
        user = conn.execute("SELECT * FROM admin_users WHERE email=?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user['password'], password):
            session['admin_logged_in'] = True
            session['admin_name'] = user['name']
            session['admin_email'] = user['email']
            return redirect(url_for('dashboard'))
        flash('ኢሜይል ወይም ፓስዎርድ ትክክል አይደለም!', 'danger')
    return render_template('login.html')

@app.route('/admin/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('admin_login'))

@app.route('/admin/change-password', methods=['POST'])
@login_required
def change_password():
    current = request.form['current_password']
    new_pw = request.form['new_password']
    conn = get_db()
    user = conn.execute("SELECT * FROM admin_users WHERE email=?", (session['admin_email'],)).fetchone()
    if user and check_password_hash(user['password'], current):
        conn.execute("UPDATE admin_users SET password=? WHERE email=?",
                     (generate_password_hash(new_pw), session['admin_email']))
        conn.commit()
        flash('ፓስዎርድ ተቀይሯል!', 'success')
    else:
        flash('የአሁኑ ፓስዎርድ ትክክል አይደለም!', 'danger')
    conn.close()
    return redirect(url_for('dashboard'))

# ============================================================
# PUBLIC LANDING PAGE
# ============================================================
@app.route('/')
@app.route('/home')
def home():
    conn = get_db()
    testimonials = conn.execute(
        "SELECT * FROM testimonials WHERE is_active=1 ORDER BY id DESC LIMIT 6"
    ).fetchall()
    conn.close()
    today = date.today().isoformat()
    return render_template('home.html', testimonials=testimonials, today=today)

@app.route('/book', methods=['GET', 'POST'])
def public_book():
    booked = False
    booking_id = None
    total_amount = 0
    service_label = ''

    if request.method == 'POST':
        conn = get_db()
        service = request.form['service_type']
        client_name = request.form['client_name']
        client_phone = request.form['client_phone']
        booking_date = request.form['booking_date']
        notes = request.form.get('notes', '')

        unit_price = PRICES.get(service, 200)

        if 'workspace' in service:
            hours = 1
            if service == 'workspace_hourly': hours = float(request.form.get('hours') or 1)
            elif service == 'workspace_weekly': hours = 7
            elif service == 'workspace_monthly': hours = 30
            total = unit_price
        else:
            hours = float(request.form.get('hours') or 1)
            total = unit_price * hours

        cur = conn.execute('''INSERT INTO bookings
            (client_name, client_phone, service_type, booking_date,
             start_time, end_time, hours, unit_price, total_amount, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (client_name, client_phone, service, booking_date,
             request.form.get('start_time',''), request.form.get('end_time',''),
             hours, unit_price, total, notes))
        conn.commit()
        booking_id = cur.lastrowid
        total_amount = total

        SERVICE_LABELS = {
            'workspace_hourly': 'Work Space (ሰዓታዊ)',
            'workspace_daily': 'Work Space (ዕለታዊ)',
            'workspace_weekly': 'Work Space (ሳምንታዊ)',
            'workspace_monthly': 'Work Space (ወርሃዊ)',
            'meeting_room': 'Meeting Room',
            'production_room': 'Production Room',
        }
        service_label = SERVICE_LABELS.get(service, service)
        conn.close()
        booked = True

    today = date.today().isoformat()
    return render_template('public_booking.html',
                           booked=booked, booking_id=booking_id,
                           total_amount=total_amount, service_label=service_label,
                           chapa_account=CHAPA_ACCOUNT, chapa_name=CHAPA_NAME,
                           today=today)

@app.route('/upload-payment/<int:booking_id>', methods=['POST'])
def upload_payment(booking_id):
    file = request.files.get('screenshot')
    if file and file.filename and allowed_file(file.filename):
        filename = secure_filename(f"pay_{booking_id}_{file.filename}")
        file.save(os.path.join(UPLOAD_FOLDER, filename))
        conn = get_db()
        conn.execute("UPDATE bookings SET payment_screenshot=?, payment_status='pending' WHERE id=?",
                     (filename, booking_id))
        conn.commit()
        conn.close()
        return render_template('payment_success.html', booking_id=booking_id)
    flash('ፋይል ይምረጡ (PNG ወይም JPG)', 'danger')
    return redirect(url_for('public_book'))

# ============================================================
# ADMIN DASHBOARD
# ============================================================
@app.route('/admin')
@login_required
def dashboard():
    conn = get_db()
    total_employees = conn.execute("SELECT COUNT(*) FROM employees WHERE status='active'").fetchone()[0]
    today = date.today().isoformat()
    present_today = conn.execute("SELECT COUNT(*) FROM attendance WHERE date=?", (today,)).fetchone()[0]
    month = datetime.now().strftime('%Y-%m')
    revenue = conn.execute(
        "SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE booking_date LIKE ? AND payment_status='paid'",
        (f'{month}%',)).fetchone()[0]
    unpaid = conn.execute(
        "SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE payment_status='unpaid'").fetchone()[0]
    pending_payment = conn.execute(
        "SELECT COUNT(*) FROM bookings WHERE payment_status='pending'").fetchone()[0]
    recent_bookings = conn.execute(
        "SELECT * FROM bookings ORDER BY created_at DESC LIMIT 8").fetchall()
    payroll_total = conn.execute(
        "SELECT COALESCE(SUM(net_salary),0) FROM payroll WHERE month=?", (month,)).fetchone()[0]
    conn.close()
    return render_template('dashboard.html',
        total_employees=total_employees, present_today=present_today,
        revenue=revenue, unpaid=unpaid, pending_payment=pending_payment,
        recent_bookings=recent_bookings, payroll_total=payroll_total, today=today)

# ============================================================
# EMPLOYEES
# ============================================================
@app.route('/employees')
@login_required
def employees():
    conn = get_db()
    emps = conn.execute("SELECT * FROM employees ORDER BY name").fetchall()
    conn.close()
    return render_template('employees.html', employees=emps)

@app.route('/employees/add', methods=['GET', 'POST'])
@login_required
def add_employee():
    if request.method == 'POST':
        conn = get_db()
        conn.execute('''INSERT INTO employees (name, position, phone, email, salary_type, base_salary, hourly_rate, hire_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (request.form['name'], request.form['position'], request.form['phone'],
             request.form['email'], request.form['salary_type'],
             float(request.form.get('base_salary') or 0),
             float(request.form.get('hourly_rate') or 0),
             request.form['hire_date']))
        conn.commit()
        conn.close()
        flash('ሰራተኛ ተጨምሯል!', 'success')
        return redirect(url_for('employees'))
    return render_template('employee_form.html', employee=None)

@app.route('/employees/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_employee(id):
    conn = get_db()
    if request.method == 'POST':
        conn.execute('''UPDATE employees SET name=?, position=?, phone=?, email=?,
            salary_type=?, base_salary=?, hourly_rate=?, status=? WHERE id=?''',
            (request.form['name'], request.form['position'], request.form['phone'],
             request.form['email'], request.form['salary_type'],
             float(request.form.get('base_salary') or 0),
             float(request.form.get('hourly_rate') or 0),
             request.form['status'], id))
        conn.commit()
        conn.close()
        flash('ተዘምኗል!', 'success')
        return redirect(url_for('employees'))
    emp = conn.execute("SELECT * FROM employees WHERE id=?", (id,)).fetchone()
    conn.close()
    return render_template('employee_form.html', employee=emp)

@app.route('/employees/delete/<int:id>', methods=['POST'])
@login_required
def delete_employee(id):
    conn = get_db()
    conn.execute("UPDATE employees SET status='inactive' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash('ተሰርዟል!', 'info')
    return redirect(url_for('employees'))

# ============================================================
# ATTENDANCE
# ============================================================
@app.route('/attendance')
@login_required
def attendance():
    selected_date = request.args.get('date', date.today().isoformat())
    conn = get_db()
    records = conn.execute('''
        SELECT a.*, e.name, e.position FROM attendance a
        JOIN employees e ON a.employee_id = e.id
        WHERE a.date = ? ORDER BY e.name
    ''', (selected_date,)).fetchall()
    employees_list = conn.execute("SELECT * FROM employees WHERE status='active' ORDER BY name").fetchall()
    conn.close()
    return render_template('attendance.html', records=records,
                           employees=employees_list, selected_date=selected_date)

@app.route('/attendance/add', methods=['POST'])
@login_required
def add_attendance():
    conn = get_db()
    emp_id = request.form['employee_id']
    att_date = request.form['date']
    check_in = request.form.get('check_in', '')
    check_out = request.form.get('check_out', '')
    hours = 0
    if check_in and check_out:
        t1 = datetime.strptime(check_in, '%H:%M')
        t2 = datetime.strptime(check_out, '%H:%M')
        hours = round((t2 - t1).seconds / 3600, 2)
    existing = conn.execute("SELECT id FROM attendance WHERE employee_id=? AND date=?", (emp_id, att_date)).fetchone()
    if existing:
        conn.execute("UPDATE attendance SET check_in=?, check_out=?, hours_worked=?, notes=? WHERE employee_id=? AND date=?",
                     (check_in, check_out, hours, request.form.get('notes',''), emp_id, att_date))
    else:
        conn.execute("INSERT INTO attendance (employee_id, date, check_in, check_out, hours_worked, notes) VALUES (?, ?, ?, ?, ?, ?)",
                     (emp_id, att_date, check_in, check_out, hours, request.form.get('notes','')))
    conn.commit()
    conn.close()
    flash('ተመዝግቧል!', 'success')
    return redirect(url_for('attendance', date=att_date))

# ============================================================
# PAYROLL
# ============================================================
@app.route('/payroll')
@login_required
def payroll():
    month = request.args.get('month', datetime.now().strftime('%Y-%m'))
    conn = get_db()
    records = conn.execute('''
        SELECT p.*, e.name, e.position FROM payroll p
        JOIN employees e ON p.employee_id = e.id
        WHERE p.month = ? ORDER BY e.name
    ''', (month,)).fetchall()
    employees_list = conn.execute("SELECT * FROM employees WHERE status='active' ORDER BY name").fetchall()
    total = conn.execute("SELECT COALESCE(SUM(net_salary),0) FROM payroll WHERE month=?", (month,)).fetchone()[0]
    conn.close()
    return render_template('payroll.html', records=records,
                           employees=employees_list, month=month, total=total)

@app.route('/payroll/generate', methods=['POST'])
@login_required
def generate_payroll():
    month = request.form['month']
    conn = get_db()
    employees_list = conn.execute("SELECT * FROM employees WHERE status='active'").fetchall()
    for emp in employees_list:
        existing = conn.execute("SELECT id FROM payroll WHERE employee_id=? AND month=?", (emp['id'], month)).fetchone()
        if not existing:
            hours = conn.execute(
                "SELECT COALESCE(SUM(hours_worked),0) FROM attendance WHERE employee_id=? AND date LIKE ?",
                (emp['id'], f'{month}%')).fetchone()[0]
            if emp['salary_type'] == 'fixed':
                base = emp['base_salary']
                ot = max(0, hours - 176)
                ot_pay = ot * (emp['base_salary'] / 176) * 1.5
            else:
                base = hours * emp['hourly_rate']
                ot = 0; ot_pay = 0
            conn.execute("INSERT INTO payroll (employee_id, month, base_salary, overtime_hours, overtime_pay, net_salary) VALUES (?, ?, ?, ?, ?, ?)",
                         (emp['id'], month, base, ot, ot_pay, base + ot_pay))
    conn.commit()
    conn.close()
    flash(f'{month} ደሞወዝ ተዘጋጅቷል!', 'success')
    return redirect(url_for('payroll', month=month))

@app.route('/payroll/update/<int:id>', methods=['POST'])
@login_required
def update_payroll(id):
    conn = get_db()
    deductions = float(request.form.get('deductions') or 0)
    bonus = float(request.form.get('bonus') or 0)
    status = request.form.get('status', 'pending')
    record = conn.execute("SELECT * FROM payroll WHERE id=?", (id,)).fetchone()
    net = record['base_salary'] + record['overtime_pay'] + bonus - deductions
    paid_date = date.today().isoformat() if status == 'paid' else None
    conn.execute("UPDATE payroll SET deductions=?, bonus=?, net_salary=?, status=?, paid_date=? WHERE id=?",
                 (deductions, bonus, net, status, paid_date, id))
    conn.commit()
    conn.close()
    flash('ተዘምኗል!', 'success')
    return redirect(url_for('payroll', month=record['month']))

# ============================================================
# BOOKINGS
# ============================================================
@app.route('/bookings')
@login_required
def bookings():
    status_filter = request.args.get('status', 'all')
    conn = get_db()
    if status_filter == 'all':
        records = conn.execute("SELECT * FROM bookings ORDER BY created_at DESC").fetchall()
    else:
        records = conn.execute("SELECT * FROM bookings WHERE payment_status=? ORDER BY created_at DESC", (status_filter,)).fetchall()
    summary = {
        'workspace': conn.execute("SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE service_type LIKE 'workspace%'").fetchone()[0],
        'meeting_room': conn.execute("SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE service_type='meeting_room'").fetchone()[0],
        'production_room': conn.execute("SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE service_type='production_room'").fetchone()[0],
    }
    conn.close()
    return render_template('bookings.html', bookings=records,
                           prices=PRICES, summary=summary, status_filter=status_filter)

@app.route('/bookings/add', methods=['POST'])
@login_required
def add_booking():
    conn = get_db()
    service = request.form['service_type']
    hours = float(request.form.get('hours') or 1)
    unit_price = PRICES.get(service, 200)
    total = unit_price if 'workspace' in service else unit_price * hours
    conn.execute('''INSERT INTO bookings (client_name, client_phone, service_type, booking_date,
        start_time, end_time, hours, unit_price, total_amount, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        (request.form['client_name'], request.form.get('client_phone',''), service,
         request.form['booking_date'], request.form.get('start_time',''),
         request.form.get('end_time',''), hours, unit_price, total, request.form.get('notes','')))
    conn.commit()
    conn.close()
    flash('ምዝገባ ተጠናቋል!', 'success')
    return redirect(url_for('bookings'))

@app.route('/bookings/pay/<int:id>', methods=['POST'])
@login_required
def mark_paid(id):
    conn = get_db()
    conn.execute("UPDATE bookings SET payment_status='paid' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash('ክፍያ ተረጋግጧል!', 'success')
    return redirect(url_for('bookings'))

@app.route('/bookings/delete/<int:id>', methods=['POST'])
@login_required
def delete_booking(id):
    conn = get_db()
    conn.execute("DELETE FROM bookings WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash('ተሰርዟል!', 'info')
    return redirect(url_for('bookings'))

# ============================================================
# TESTIMONIALS (ADMIN)
# ============================================================
@app.route('/testimonials')
@login_required
def testimonials():
    conn = get_db()
    items = conn.execute("SELECT * FROM testimonials ORDER BY id DESC").fetchall()
    conn.close()
    return render_template('testimonials.html', testimonials=items)

@app.route('/testimonials/add', methods=['POST'])
@login_required
def add_testimonial():
    conn = get_db()
    conn.execute("INSERT INTO testimonials (name, role, message, rating) VALUES (?, ?, ?, ?)",
                 (request.form['name'], request.form['role'],
                  request.form['message'], int(request.form.get('rating', 5))))
    conn.commit()
    conn.close()
    flash('Testimonial ተጨምሯል!', 'success')
    return redirect(url_for('testimonials'))

@app.route('/testimonials/toggle/<int:id>', methods=['POST'])
@login_required
def toggle_testimonial(id):
    conn = get_db()
    t = conn.execute("SELECT is_active FROM testimonials WHERE id=?", (id,)).fetchone()
    conn.execute("UPDATE testimonials SET is_active=? WHERE id=?", (0 if t['is_active'] else 1, id))
    conn.commit()
    conn.close()
    return redirect(url_for('testimonials'))

@app.route('/testimonials/delete/<int:id>', methods=['POST'])
@login_required
def delete_testimonial(id):
    conn = get_db()
    conn.execute("DELETE FROM testimonials WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('testimonials'))

# ============================================================
# REPORTS
# ============================================================
@app.route('/reports')
@login_required
def reports():
    month = request.args.get('month', datetime.now().strftime('%Y-%m'))
    conn = get_db()
    revenue_by_service = conn.execute('''
        SELECT service_type, COUNT(*) as count, SUM(total_amount) as total,
               SUM(CASE WHEN payment_status='paid' THEN total_amount ELSE 0 END) as paid
        FROM bookings WHERE booking_date LIKE ? GROUP BY service_type
    ''', (f'{month}%',)).fetchall()
    attendance_summary = conn.execute('''
        SELECT e.name, e.position, COUNT(a.id) as days_worked, COALESCE(SUM(a.hours_worked), 0) as total_hours
        FROM employees e LEFT JOIN attendance a ON e.id = a.employee_id AND a.date LIKE ?
        WHERE e.status = 'active' GROUP BY e.id ORDER BY e.name
    ''', (f'{month}%',)).fetchall()
    payroll_summary = conn.execute('''
        SELECT e.name, p.base_salary, p.bonus, p.deductions, p.net_salary, p.status
        FROM payroll p JOIN employees e ON p.employee_id = e.id
        WHERE p.month = ? ORDER BY e.name
    ''', (month,)).fetchall()
    conn.close()
    return render_template('reports.html',
                           revenue_by_service=revenue_by_service,
                           attendance_summary=attendance_summary,
                           payroll_summary=payroll_summary, month=month)

@app.context_processor
def inject_globals():
    return {'now': datetime.now(), 'admin_logged_in': session.get('admin_logged_in', False)}

init_db()

if __name__ == '__main__':
    print("Hub System running at http://127.0.0.1:5000")
    app.run(debug=True)
