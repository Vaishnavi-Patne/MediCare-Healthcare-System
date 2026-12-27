
from flask import Flask, render_template, request, redirect, session, flash, url_for
from database import get_db_connection
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Mail, Message
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from dotenv import load_dotenv
import os
import secrets
import hashlib
import hmac
import time

load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("SECRET_KEY is missing from your .env file")


# GMAIL CONFIGURATION
app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
app.config['MAIL_PORT'] = int(os.getenv('MAIL_PORT', 465))
app.config['MAIL_USE_TLS'] = False
app.config['MAIL_USE_SSL'] = True
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_DEFAULT_SENDER')

mail = Mail(app)

serializer = URLSafeTimedSerializer(app.secret_key)


# HOME
@app.route('/')
def home():
    return render_template('index.html')


# SEND REGISTRATION VERIFICATION EMAIL
def send_verification_email(patient_email, patient_name):

    token = serializer.dumps(
        patient_email,
        salt='email-verification'
    )

    verification_link = url_for(
        'verify_email',
        token=token,
        _external=True
    )

    message = Message(
        subject='Verify Your MediCare+ Account',
        sender=app.config['MAIL_DEFAULT_SENDER'],
        recipients=[patient_email]
    )

    message.body = f"""
Hello {patient_name},

Thank you for registering with MediCare+.

Please click the link below to verify your email address:

{verification_link}

This verification link expires in 1 hour.

If you did not create this account, you can ignore this email.

Regards,
MediCare+ Team
"""

    mail.send(message)


# PATIENT REGISTRATION
@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        name = request.form['name'].strip()
        email = request.form['email'].strip().lower()
        raw_password = request.form['password']

        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM patients WHERE email = %s",
                (email,)
            )

            existing_patient = cursor.fetchone()

            if existing_patient:

                if existing_patient['is_verified']:
                    flash("This email is already registered and verified. Please login.")
                    return redirect('/login')

                else:
                    send_verification_email(
                        existing_patient['email'],
                        existing_patient['name']
                    )

                    flash("This account is already registered but not verified. A new verification email has been sent.")
                    return redirect('/login')

            hashed_password = generate_password_hash(raw_password)

            cursor.execute(
                """
                INSERT INTO patients
                (name, email, password, is_verified)
                VALUES (%s, %s, %s, 0)
                """,
                (name, email, hashed_password)
            )

            conn.commit()

            try:
                send_verification_email(email, name)

                flash("Registration successful! Please check your email and verify your account.")

            except Exception as email_error:
                print("REGISTRATION EMAIL ERROR:", repr(email_error))

                flash("Account created, but verification email could not be sent. Please use Resend Verification.")

            return redirect('/login')

        except Exception as e:

            if conn:
                conn.rollback()

            print("Registration error:", repr(e))
            flash("Registration failed. Please try again.")

        finally:

            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

    return render_template('register.html')


# VERIFY REGISTRATION EMAIL
@app.route('/verify/<token>')
def verify_email(token):

    try:
        email = serializer.loads(
            token,
            salt='email-verification',
            max_age=3600
        )

    except SignatureExpired:
        return "Verification link expired. Please request a new link."

    except BadSignature:
        return "Invalid verification link."

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "UPDATE patients SET is_verified = 1 WHERE email = %s",
            (email,)
        )

        conn.commit()

        if cursor.rowcount == 0:
            flash("Account not found.")
            return redirect('/register')

        flash("Email verified successfully! You can now login.")
        return redirect('/login')

    except Exception as e:

        if conn:
            conn.rollback()

        print("Verification error:", repr(e))
        return "Unable to verify your email. Please try again."

    finally:

        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# RESEND REGISTRATION VERIFICATION EMAIL
@app.route('/resend-verification', methods=['GET', 'POST'])
def resend_verification():

    if request.method == 'POST':

        email = request.form['email'].strip().lower()

        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT name, email, is_verified
                FROM patients
                WHERE email = %s
                """,
                (email,)
            )

            patient = cursor.fetchone()

            if not patient:
                flash("No account found with this email.")
                return redirect('/resend-verification')

            if patient['is_verified']:
                flash("Your email is already verified. Please login.")
                return redirect('/login')

            send_verification_email(
                patient['email'],
                patient['name']
            )

            flash("Verification email sent successfully! Check Inbox and Spam.")
            return redirect('/login')

        except Exception as e:

            print("RESEND EMAIL ERROR:", repr(e))
            flash("Unable to send verification email. Please try again.")

        finally:

            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

    return render_template('resend_verification.html')


# PATIENT LOGIN
@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email = request.form['email'].strip().lower()
        password = request.form['password']

        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM patients WHERE email = %s",
                (email,)
            )

            patient = cursor.fetchone()

            if patient and check_password_hash(
                patient['password'], password
            ):

                if not patient['is_verified']:
                    flash("Please verify your email before logging in.")
                    return redirect('/login')

                session.clear()
                session['patient_id'] = patient['id']
                session['patient_name'] = patient['name']

                return redirect('/dashboard')

            flash("Invalid email or password.")

        except Exception as e:

            print("Login error:", repr(e))
            flash("Unable to connect to database.")

        finally:

            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

    return render_template('login.html')


# PATIENT DASHBOARD
@app.route('/dashboard')
def dashboard():

    if 'patient_id' not in session:
        return redirect('/login')

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                a.id,
                d.name AS doctor_name,
                d.department,
                a.appointment_date,
                a.appointment_time,
                a.status
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            WHERE a.patient_id = %s
            ORDER BY a.appointment_date DESC,
                     a.appointment_time DESC
        """, (session['patient_id'],))

        appointments = cursor.fetchall()

        total_appointments = len(appointments)

        return render_template(
            'dashboard.html',
            appointments=appointments,
            total_appointments=total_appointments
        )

    except Exception as e:

        print("Dashboard error:", repr(e))
        return "Unable to load dashboard. Please try again."

    finally:

        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# DOCTORS
@app.route('/doctors')
def doctors():

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM doctors")

        doctors_list = cursor.fetchall()

        print("DOCTORS FOUND:", len(doctors_list))

        return render_template(
            'doctors.html',
            doctors=doctors_list
        )

    except Exception as e:

        print("DOCTOR ERROR:", repr(e))
        return "Unable to load doctors."

    finally:

        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# APPOINTMENT OTP REQUEST
@app.route('/appointment', methods=['GET', 'POST'])
def appointment():

    if 'patient_id' not in session:
        flash("Please login before booking an appointment.")
        return redirect('/login')

    if request.method == 'POST':

        doctor_id = request.form.get('doctor_id')
        appointment_date = request.form.get('appointment_date')
        appointment_time = request.form.get('appointment_time')

        if not doctor_id or not appointment_date or not appointment_time:
            flash("Please fill in all appointment details.")
            return redirect('/appointment')

        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT name, email
                FROM patients
                WHERE id = %s AND is_verified = 1
                """,
                (session['patient_id'],)
            )

            patient = cursor.fetchone()

            cursor.execute(
                """
                SELECT name, department
                FROM doctors
                WHERE id = %s
                """,
                (doctor_id,)
            )

            doctor = cursor.fetchone()

            if not patient or not doctor:
                flash("Invalid patient or doctor.")
                return redirect('/appointment')

            otp = str(secrets.randbelow(900000) + 100000)

            session['appointment_otp_hash'] = hashlib.sha256(
                otp.encode()
            ).hexdigest()

            session['pending_appointment'] = {
                'doctor_id': int(doctor_id),
                'appointment_date': appointment_date,
                'appointment_time': appointment_time
            }

            session['appointment_otp_expiry'] = int(time.time()) + 300
            session['appointment_otp_attempts'] = 0

            message = Message(
                subject="MediCare+ Appointment Verification OTP",
                sender=app.config['MAIL_DEFAULT_SENDER'],
                recipients=[patient['email']]
            )

            message.body = f"""
Hello {patient['name']},

Your MediCare+ appointment verification OTP is:

{otp}

This OTP is valid for 5 minutes.

APPOINTMENT DETAILS

Doctor: {doctor['name']}
Department: {doctor['department']}
Date: {appointment_date}
Time: {appointment_time}

Do not share this OTP with anyone.

Regards,
MediCare+ Team
"""

            mail.send(message)

            flash("OTP sent successfully! Please check your registered email.")
            return redirect(url_for('verify_appointment_otp'))

        except Exception as e:

            print("APPOINTMENT OTP ERROR:", repr(e))
            flash("Unable to send OTP. Please try again.")
            return redirect('/appointment')

        finally:

            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()


    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM doctors")
        doctors_list = cursor.fetchall()

        return render_template(
            'appointment.html',
            doctors=doctors_list
        )

    except Exception as e:

        print("APPOINTMENT PAGE ERROR:", repr(e))
        return "Unable to load appointment page."

    finally:

        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# VERIFY APPOINTMENT OTP
@app.route('/verify-appointment-otp', methods=['GET', 'POST'])
def verify_appointment_otp():

    if 'patient_id' not in session:
        return redirect('/login')

    if (
        'pending_appointment' not in session
        or 'appointment_otp_hash' not in session
    ):
        flash("No pending appointment found. Please book again.")
        return redirect('/appointment')

    if request.method == 'POST':

        entered_otp = request.form.get('otp', '').strip()

        if time.time() > session.get('appointment_otp_expiry', 0):

            session.pop('appointment_otp_hash', None)
            session.pop('pending_appointment', None)
            session.pop('appointment_otp_expiry', None)
            session.pop('appointment_otp_attempts', None)

            flash("OTP expired. Please book your appointment again.")
            return redirect('/appointment')

        attempts = session.get('appointment_otp_attempts', 0)

        if attempts >= 5:

            session.pop('appointment_otp_hash', None)
            session.pop('pending_appointment', None)
            session.pop('appointment_otp_expiry', None)
            session.pop('appointment_otp_attempts', None)

            flash("Too many incorrect attempts. Please book again.")
            return redirect('/appointment')

        entered_hash = hashlib.sha256(
            entered_otp.encode()
        ).hexdigest()

        stored_hash = session.get('appointment_otp_hash', '')

        if not hmac.compare_digest(entered_hash, stored_hash):

            session['appointment_otp_attempts'] = attempts + 1

            flash("Incorrect OTP. Please try again.")
            return redirect(url_for('verify_appointment_otp'))

        booking = session['pending_appointment']

        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT name, email
                FROM patients
                WHERE id = %s AND is_verified = 1
                """,
                (session['patient_id'],)
            )

            patient = cursor.fetchone()

            cursor.execute(
                """
                SELECT name, department
                FROM doctors
                WHERE id = %s
                """,
                (booking['doctor_id'],)
            )

            doctor = cursor.fetchone()

            if not patient or not doctor:
                flash("Invalid patient or doctor.")
                return redirect('/appointment')

            cursor.execute("""
                INSERT INTO appointments
                (
                    patient_id,
                    doctor_id,
                    appointment_date,
                    appointment_time,
                    status
                )
                VALUES (%s, %s, %s, %s, 'Pending')
            """, (
                session['patient_id'],
                booking['doctor_id'],
                booking['appointment_date'],
                booking['appointment_time']
            ))

            conn.commit()

            session.pop('appointment_otp_hash', None)
            session.pop('pending_appointment', None)
            session.pop('appointment_otp_expiry', None)
            session.pop('appointment_otp_attempts', None)

            message = Message(
                subject="MediCare+ Appointment Booked Successfully",
                sender=app.config['MAIL_DEFAULT_SENDER'],
                recipients=[patient['email']]
            )

            message.body = f"""
Hello {patient['name']},

Your appointment has been booked successfully!

APPOINTMENT DETAILS

Doctor: {doctor['name']}
Department: {doctor['department']}
Date: {booking['appointment_date']}
Time: {booking['appointment_time']}
Status: Pending

Thank you for choosing MediCare+.

Regards,
MediCare+ Team
"""

            try:
                mail.send(message)
                flash("Your booking is confirmed successfully! Confirmation email sent.")

            except Exception as email_error:
                print("CONFIRMATION EMAIL ERROR:", repr(email_error))
                flash("Your booking is confirmed successfully, but confirmation email could not be sent.")

            return redirect('/appointment')

        except Exception as e:

            if conn:
                conn.rollback()

            print("APPOINTMENT SAVE ERROR:", repr(e))
            flash("Unable to save appointment. Please try again.")
            return redirect('/appointment')

        finally:

            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

    return render_template('otp_verification.html')


# TEST GMAIL CONFIGURATION
@app.route('/test-email')
def test_email():

    try:
        recipient = app.config['MAIL_USERNAME']

        if not recipient or not app.config['MAIL_PASSWORD']:
            return "Gmail configuration missing. Check your .env file."

        message = Message(
            subject="MediCare+ Gmail Test",
            sender=app.config['MAIL_DEFAULT_SENDER'],
            recipients=[recipient],
            body="""
Hello!

Your Gmail SMTP connection is working.

MediCare+ email notification is ready.

Regards,
MediCare+ Team
"""
        )

        mail.send(message)

        return "SUCCESS! Test email sent. Check Inbox and Spam."

    except Exception as e:

        print("GMAIL ERROR:", type(e).__name__, repr(e))

        return "Gmail sending failed. Check your VS Code terminal."


# LOGOUT
@app.route('/logout')
def logout():

    session.clear()

    return redirect('/')


# RUN FLASK - LOCAL NETWORK / MOBILE ACCESS
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
