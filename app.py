from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import sqlite3
from datetime import datetime, date
import os

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'hub_system_secret_2024')

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hub_system.db')

# Service prices
PRICES = {
    'workspace': 200,      # flat rate per day
    'meeting_room': 450,   # per hour
    'production_room': 600 # per hour
}

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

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

    c.execute('''CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT,
        email TEXT,
        company TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER,
        client_name TEXT NOT NULL,
        service_type TEXT NOT NULL,
        booking_date TEXT NOT NULL,
        start_time TEXT,
        end_time TEXT,
        hours REAL DEFAULT 0,
        unit_price REAL NOT NULL,
        total_amount REAL NOT NULL,
        status TEXT DEFAULT 'active',
        payment_status TEXT DEFAULT 'unpaid',
        notes TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )''')

    conn.commit()
    conn.close()

# ========== PUBLIC BOOKING PAGE ==========
@app.route('/', methods=['GET', 'POST'])
@app.route('/book', methods=['GET', 'POST'])
def public_book():
    booked = False
    if request.method == 'POST':
        conn = get_db()
        service = request.form['service_type']
        hours = float(request.form.get('hours') or 1)
        unit_price = PRICES[service]
        if service == 'workspace':
            total = unit_price
            hours = 1
        else:
            total = unit_price * hours
        conn.execute('''INSERT INTO bookings
            (client_name, service_type, booking_date, start_time, end_time, hours, unit_price, total_amount, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (request.form['client_name'], service, request.form['booking_date'],
             request.form.get('start_time',''), request.form.get('end_time',''),
             hours, unit_price, total, request.form.get('notes',''))
        )
        conn.commit()
        conn.close()
        booked = True
    today = date.today().isoformat()
    return render_template('public_booking.html', booked=booked, today=today)

# ========== DASHBOARD ==========
@app.route('/admin')
def dashboard():
    conn = get_db()

    # Stats
    total_employees = conn.execute("SELECT COUNT(*) FROM employees WHERE status='active'").fetchone()[0]

    today = date.today().isoformat()
    present_today = conn.execute(
        "SELECT COUNT(*) FROM attendance WHERE date=?", (today,)
    ).fetchone()[0]

    # This month revenue
    month = datetime.now().strftime('%Y-%m')
    revenue = conn.execute(
        "SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE booking_date LIKE ? AND payment_status='paid'",
        (f'{month}%',)
    ).fetchone()[0]

    unpaid = conn.execute(
        "SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE payment_status='unpaid'"
    ).fetchone()[0]

    # Recent bookings
    recent_bookings = conn.execute(
        "SELECT * FROM bookings ORDER BY created_at DESC LIMIT 5"
    ).fetchall()

    # Payroll this month
    payroll_total = conn.execute(
        "SELECT COALESCE(SUM(net_salary),0) FROM payroll WHERE month=?", (month,)
    ).fetchone()[0]

    conn.close()

    return render_template('dashboard.html',
        total_employees=total_employees,
        present_today=present_today,
        revenue=revenue,
        unpaid=unpaid,
        recent_bookings=recent_bookings,
        payroll_total=payroll_total,
        today=today
    )

# ========== EMPLOYEES ==========
@app.route('/employees')
def employees():
    conn = get_db()
    emps = conn.execute("SELECT * FROM employees ORDER BY name").fetchall()
    conn.close()
    return render_template('employees.html', employees=emps)

@app.route('/employees/add', methods=['GET', 'POST'])
def add_employee():
    if request.method == 'POST':
        conn = get_db()
        conn.execute('''INSERT INTO employees (name, position, phone, email, salary_type, base_salary, hourly_rate, hire_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (request.form['name'], request.form['position'], request.form['phone'],
             request.form['email'], request.form['salary_type'],
             float(request.form.get('base_salary') or 0),
             float(request.form.get('hourly_rate') or 0),
             request.form['hire_date'])
        )
        conn.commit()
        conn.close()
        flash('ሰራተኛ በተሳካ ሁኔታ ተጨምሯል!', 'success')
        return redirect(url_for('employees'))
    return render_template('employee_form.html', employee=None)

@app.route('/employees/edit/<int:id>', methods=['GET', 'POST'])
def edit_employee(id):
    conn = get_db()
    if request.method == 'POST':
        conn.execute('''UPDATE employees SET name=?, position=?, phone=?, email=?,
            salary_type=?, base_salary=?, hourly_rate=?, status=? WHERE id=?''',
            (request.form['name'], request.form['position'], request.form['phone'],
             request.form['email'], request.form['salary_type'],
             float(request.form.get('base_salary') or 0),
             float(request.form.get('hourly_rate') or 0),
             request.form['status'], id)
        )
        conn.commit()
        conn.close()
        flash('ሰራተኛ መረጃ ተዘምኗል!', 'success')
        return redirect(url_for('employees'))
    emp = conn.execute("SELECT * FROM employees WHERE id=?", (id,)).fetchone()
    conn.close()
    return render_template('employee_form.html', employee=emp)

@app.route('/employees/delete/<int:id>', methods=['POST'])
def delete_employee(id):
    conn = get_db()
    conn.execute("UPDATE employees SET status='inactive' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash('ሰራተኛ ተሰርዟል!', 'info')
    return redirect(url_for('employees'))

# ========== ATTENDANCE ==========
@app.route('/attendance')
def attendance():
    selected_date = request.args.get('date', date.today().isoformat())
    conn = get_db()
    records = conn.execute('''
        SELECT a.*, e.name, e.position FROM attendance a
        JOIN employees e ON a.employee_id = e.id
        WHERE a.date = ? ORDER BY e.name
    ''', (selected_date,)).fetchall()

    employees_list = conn.execute(
        "SELECT * FROM employees WHERE status='active' ORDER BY name"
    ).fetchall()
    conn.close()
    return render_template('attendance.html', records=records,
                          employees=employees_list, selected_date=selected_date)

@app.route('/attendance/add', methods=['POST'])
def add_attendance():
    conn = get_db()
    emp_id = request.form['employee_id']
    att_date = request.form['date']
    check_in = request.form.get('check_in', '')
    check_out = request.form.get('check_out', '')

    hours = 0
    if check_in and check_out:
        fmt = '%H:%M'
        t1 = datetime.strptime(check_in, fmt)
        t2 = datetime.strptime(check_out, fmt)
        hours = round((t2 - t1).seconds / 3600, 2)

    existing = conn.execute(
        "SELECT id FROM attendance WHERE employee_id=? AND date=?", (emp_id, att_date)
    ).fetchone()

    if existing:
        conn.execute('''UPDATE attendance SET check_in=?, check_out=?, hours_worked=?, notes=?
            WHERE employee_id=? AND date=?''',
            (check_in, check_out, hours, request.form.get('notes',''), emp_id, att_date))
    else:
        conn.execute('''INSERT INTO attendance (employee_id, date, check_in, check_out, hours_worked, notes)
            VALUES (?, ?, ?, ?, ?, ?)''',
            (emp_id, att_date, check_in, check_out, hours, request.form.get('notes','')))

    conn.commit()
    conn.close()
    flash('የስራ ሰዓት ተመዝግቧል!', 'success')
    return redirect(url_for('attendance', date=att_date))

# ========== PAYROLL ==========
@app.route('/payroll')
def payroll():
    month = request.args.get('month', datetime.now().strftime('%Y-%m'))
    conn = get_db()

    records = conn.execute('''
        SELECT p.*, e.name, e.position FROM payroll p
        JOIN employees e ON p.employee_id = e.id
        WHERE p.month = ? ORDER BY e.name
    ''', (month,)).fetchall()

    employees_list = conn.execute(
        "SELECT * FROM employees WHERE status='active' ORDER BY name"
    ).fetchall()

    total = conn.execute(
        "SELECT COALESCE(SUM(net_salary),0) FROM payroll WHERE month=?", (month,)
    ).fetchone()[0]

    conn.close()
    return render_template('payroll.html', records=records,
                          employees=employees_list, month=month, total=total)

@app.route('/payroll/generate', methods=['POST'])
def generate_payroll():
    month = request.form['month']
    conn = get_db()

    employees_list = conn.execute(
        "SELECT * FROM employees WHERE status='active'"
    ).fetchall()

    for emp in employees_list:
        existing = conn.execute(
            "SELECT id FROM payroll WHERE employee_id=? AND month=?",
            (emp['id'], month)
        ).fetchone()

        if not existing:
            # Calculate hours for the month
            hours = conn.execute(
                "SELECT COALESCE(SUM(hours_worked),0) FROM attendance WHERE employee_id=? AND date LIKE ?",
                (emp['id'], f'{month}%')
            ).fetchone()[0]

            if emp['salary_type'] == 'fixed':
                base = emp['base_salary']
                overtime_hours = max(0, hours - 176)  # standard 176 hrs/month
                overtime_pay = overtime_hours * (emp['base_salary'] / 176) * 1.5
            else:
                base = hours * emp['hourly_rate']
                overtime_hours = 0
                overtime_pay = 0

            net = base + overtime_pay

            conn.execute('''INSERT INTO payroll
                (employee_id, month, base_salary, overtime_hours, overtime_pay, net_salary)
                VALUES (?, ?, ?, ?, ?, ?)''',
                (emp['id'], month, base, overtime_hours, overtime_pay, net))

    conn.commit()
    conn.close()
    flash(f'{month} የደሞወዝ ሪፖርት ተዘጋጅቷል!', 'success')
    return redirect(url_for('payroll', month=month))

@app.route('/payroll/update/<int:id>', methods=['POST'])
def update_payroll(id):
    conn = get_db()
    deductions = float(request.form.get('deductions') or 0)
    bonus = float(request.form.get('bonus') or 0)
    status = request.form.get('status', 'pending')

    record = conn.execute("SELECT * FROM payroll WHERE id=?", (id,)).fetchone()
    net = record['base_salary'] + record['overtime_pay'] + bonus - deductions

    paid_date = date.today().isoformat() if status == 'paid' else None

    conn.execute('''UPDATE payroll SET deductions=?, bonus=?, net_salary=?, status=?, paid_date=?
        WHERE id=?''', (deductions, bonus, net, status, paid_date, id))
    conn.commit()
    conn.close()
    flash('የደሞወዝ መረጃ ተዘምኗል!', 'success')
    return redirect(url_for('payroll', month=record['month']))

# ========== BOOKINGS / HUB SERVICES ==========
@app.route('/bookings')
def bookings():
    status_filter = request.args.get('status', 'all')
    conn = get_db()

    if status_filter == 'all':
        records = conn.execute(
            "SELECT * FROM bookings ORDER BY booking_date DESC, start_time DESC"
        ).fetchall()
    else:
        records = conn.execute(
            "SELECT * FROM bookings WHERE payment_status=? ORDER BY booking_date DESC",
            (status_filter,)
        ).fetchall()

    # Summary
    summary = {
        'workspace': conn.execute(
            "SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE service_type='workspace'"
        ).fetchone()[0],
        'meeting_room': conn.execute(
            "SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE service_type='meeting_room'"
        ).fetchone()[0],
        'production_room': conn.execute(
            "SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE service_type='production_room'"
        ).fetchone()[0],
    }

    conn.close()
    return render_template('bookings.html', bookings=records,
                          prices=PRICES, summary=summary, status_filter=status_filter)

@app.route('/bookings/add', methods=['POST'])
def add_booking():
    conn = get_db()
    service = request.form['service_type']
    hours = float(request.form.get('hours') or 1)
    unit_price = PRICES[service]

    if service == 'workspace':
        total = unit_price  # flat per day
        hours = 1
    else:
        total = unit_price * hours

    conn.execute('''INSERT INTO bookings
        (client_name, service_type, booking_date, start_time, end_time, hours, unit_price, total_amount, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        (request.form['client_name'], service, request.form['booking_date'],
         request.form.get('start_time',''), request.form.get('end_time',''),
         hours, unit_price, total, request.form.get('notes',''))
    )
    conn.commit()
    conn.close()
    flash('ቦታ ምዝገባ ተጠናቋል!', 'success')
    return redirect(url_for('bookings'))

@app.route('/bookings/pay/<int:id>', methods=['POST'])
def mark_paid(id):
    conn = get_db()
    conn.execute(
        "UPDATE bookings SET payment_status='paid' WHERE id=?", (id,)
    )
    conn.commit()
    conn.close()
    flash('ክፍያ ተመዝግቧል!', 'success')
    return redirect(url_for('bookings'))

@app.route('/bookings/delete/<int:id>', methods=['POST'])
def delete_booking(id):
    conn = get_db()
    conn.execute("DELETE FROM bookings WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash('ምዝገባ ተሰርዟል!', 'info')
    return redirect(url_for('bookings'))

# ========== REPORTS ==========
@app.route('/reports')
def reports():
    month = request.args.get('month', datetime.now().strftime('%Y-%m'))
    conn = get_db()

    # Revenue by service
    revenue_by_service = conn.execute('''
        SELECT service_type, COUNT(*) as count, SUM(total_amount) as total,
               SUM(CASE WHEN payment_status='paid' THEN total_amount ELSE 0 END) as paid
        FROM bookings WHERE booking_date LIKE ?
        GROUP BY service_type
    ''', (f'{month}%',)).fetchall()

    # Attendance summary
    attendance_summary = conn.execute('''
        SELECT e.name, e.position,
               COUNT(a.id) as days_worked,
               COALESCE(SUM(a.hours_worked), 0) as total_hours
        FROM employees e
        LEFT JOIN attendance a ON e.id = a.employee_id AND a.date LIKE ?
        WHERE e.status = 'active'
        GROUP BY e.id ORDER BY e.name
    ''', (f'{month}%',)).fetchall()

    # Payroll summary
    payroll_summary = conn.execute('''
        SELECT e.name, p.base_salary, p.bonus, p.deductions, p.net_salary, p.status
        FROM payroll p JOIN employees e ON p.employee_id = e.id
        WHERE p.month = ? ORDER BY e.name
    ''', (month,)).fetchall()

    conn.close()
    return render_template('reports.html',
                          revenue_by_service=revenue_by_service,
                          attendance_summary=attendance_summary,
                          payroll_summary=payroll_summary,
                          month=month)

@app.context_processor
def inject_now():
    return {'now': datetime.now()}

# Initialize DB on startup (works for both local and Render)
init_db()

if __name__ == '__main__':
    print("Hub Management System is running...")
    print("Open: http://127.0.0.1:5000")
    app.run(debug=True)
