import webbrowser
from threading import Timer
import os
import secrets
import qrcode

from io import BytesIO
from datetime import datetime

from flask import (
    Flask, render_template, redirect,
    url_for, flash, abort, send_file, request
)

from flask_login import (
    LoginManager, login_user, login_required,
    logout_user, current_user
)

from flask_wtf import FlaskForm

from wtforms import (
    StringField, PasswordField, SubmitField,
    TextAreaField, SelectField, IntegerField
)

from wtforms.validators import (
    DataRequired, Email, Length, NumberRange
)

from werkzeug.security import (
    generate_password_hash, check_password_hash
)

from config import Config

from models import (
    db, User, Event, WorkshopSession,
    Participant, CheckIn
)


# ==================================
# APPLICATION CONFIGURATION
# ==================================

app = Flask(__name__)
app.config.from_object(Config)

os.makedirs(app.instance_path, exist_ok=True)
db.init_app(app)


# ==================================
# LOGIN MANAGER
# ==================================

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in first."


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ==================================
# USER REGISTRATION FORM
# ==================================

class RegisterForm(FlaskForm):

    username = StringField(
        "Username",
        validators=[DataRequired(), Length(min=3, max=100)]
    )

    email = StringField(
        "Email",
        validators=[DataRequired(), Email(), Length(max=120)]
    )

    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=8)]
    )

    submit = SubmitField("Register")


# ==================================
# LOGIN FORM
# ==================================

class LoginForm(FlaskForm):

    email = StringField(
        "Email",
        validators=[DataRequired(), Email()]
    )

    password = PasswordField(
        "Password",
        validators=[DataRequired()]
    )

    submit = SubmitField("Login")


# ==================================
# LOGOUT FORM
# ==================================

class LogoutForm(FlaskForm):
    submit = SubmitField("Logout")


# ==================================
# EVENT FORM
# ==================================

class EventForm(FlaskForm):

    title = StringField(
        "Event Name",
        validators=[DataRequired(), Length(max=150)]
    )

    description = TextAreaField("Description")
    location = StringField("Location")

    starts_at = StringField(
        "Start Date and Time",
        validators=[DataRequired()]
    )

    ends_at = StringField(
        "End Date and Time",
        validators=[DataRequired()]
    )

    submit = SubmitField("Create Event")


# ==================================
# WORKSHOP SESSION FORM
# ==================================

class SessionForm(FlaskForm):

    event_id = SelectField(
        "Select Event",
        coerce=int,
        validators=[DataRequired()]
    )

    title = StringField(
        "Session Title",
        validators=[DataRequired(), Length(max=150)]
    )

    starts_at = StringField(
        "Start Date and Time",
        validators=[DataRequired()]
    )

    ends_at = StringField(
        "End Date and Time",
        validators=[DataRequired()]
    )

    capacity = IntegerField(
        "Maximum Capacity",
        validators=[DataRequired(), NumberRange(min=1)]
    )

    submit = SubmitField("Create Session")


# ==================================
# PARTICIPANT FORM
# ==================================

class ParticipantForm(FlaskForm):

    event_id = SelectField(
        "Select Event",
        coerce=int,
        validators=[DataRequired()]
    )

    name = StringField(
        "Participant Name",
        validators=[DataRequired(), Length(max=100)]
    )

    email = StringField(
        "Email Address",
        validators=[DataRequired(), Email(), Length(max=120)]
    )

    submit = SubmitField("Register Participant")


# ==================================
# CHECK-IN FORM
# ==================================

class CheckInForm(FlaskForm):

    event_id = SelectField(
        "Select Event",
        coerce=int,
        validators=[DataRequired()]
    )

    session_id = SelectField(
        "Select Workshop Session",
        coerce=int,
        validators=[DataRequired()]
    )

    participant_code = StringField(
        "Participant Code",
        validators=[DataRequired(), Length(max=30)]
    )

    submit = SubmitField("Check In")


# ==================================
# HOME PAGE
# ==================================

@app.route("/")
def home():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    return render_template("home.html")


# ==================================
# USER REGISTRATION
# ==================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = RegisterForm()

    if form.validate_on_submit():

        username = form.username.data.strip()
        email = form.email.data.strip().lower()

        existing_user = User.query.filter(
            (User.email == email) |
            (User.username == username)
        ).first()

        if existing_user:

            flash("Username or email already exists.", "danger")

            return render_template("register.html", form=form)

        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(form.password.data),
            role="participant"
        )

        db.session.add(user)
        db.session.commit()

        flash("Registration successful! Please log in.", "success")

        return redirect(url_for("login"))

    return render_template("register.html", form=form)


# ==================================
# USER LOGIN
# ==================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = LoginForm()

    if form.validate_on_submit():

        email = form.email.data.strip().lower()

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(
            user.password_hash,
            form.password.data
        ):

            login_user(user)

            flash("Login successful!", "success")

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html", form=form)


# ==================================
# USER DASHBOARD
# ==================================

@app.route("/dashboard")
@login_required
def dashboard():

    sessions = WorkshopSession.query.order_by(
        WorkshopSession.id.desc()
    ).all()

    return render_template(
        "dashboard.html",
        user=current_user,
        logout_form=LogoutForm(),
        sessions=sessions
    )


# ==================================
# USER LOGOUT
# ==================================

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    form = LogoutForm()

    if form.validate_on_submit():

        logout_user()

        flash("You have logged out successfully.", "success")

        return redirect(url_for("home"))

    flash("Invalid logout request.", "danger")

    return redirect(url_for("dashboard"))


# ==================================
# CREATE EVENT
# ==================================

@app.route("/create-event", methods=["GET", "POST"])
@login_required
def create_event():

    if current_user.role not in ["organizer", "admin"]:
        abort(403)

    form = EventForm()

    if form.validate_on_submit():

        try:

            start = datetime.strptime(
                form.starts_at.data,
                "%Y-%m-%dT%H:%M"
            )

            end = datetime.strptime(
                form.ends_at.data,
                "%Y-%m-%dT%H:%M"
            )

            if end <= start:

                flash("End date must be after start date.", "danger")

                return render_template("create_event.html", form=form)

            event = Event(
                title=form.title.data.strip(),
                description=form.description.data,
                location=form.location.data,
                starts_at=start,
                ends_at=end,
                created_by=current_user.id
            )

            db.session.add(event)
            db.session.commit()

            flash("Event created successfully!", "success")

            return redirect(url_for("dashboard"))

        except ValueError:

            flash("Please enter valid dates and times.", "danger")

    return render_template("create_event.html", form=form)


# ==================================
# CREATE WORKSHOP SESSION
# ==================================

@app.route("/create-session", methods=["GET", "POST"])
@login_required
def create_session():

    if current_user.role not in ["organizer", "admin"]:
        abort(403)

    form = SessionForm()

    events = Event.query.order_by(Event.id.desc()).all()

    form.event_id.choices = [
        (event.id, event.title) for event in events
    ]

    if not events:

        flash("Please create an event first.", "danger")

        return redirect(url_for("create_event"))

    if form.validate_on_submit():

        try:

            start = datetime.strptime(
                form.starts_at.data,
                "%Y-%m-%dT%H:%M"
            )

            end = datetime.strptime(
                form.ends_at.data,
                "%Y-%m-%dT%H:%M"
            )

            if end <= start:

                flash("End time must be after start time.", "danger")

                return render_template("create_session.html", form=form)

            session = WorkshopSession(
                event_id=form.event_id.data,
                title=form.title.data.strip(),
                starts_at=start,
                ends_at=end,
                capacity=form.capacity.data
            )

            db.session.add(session)
            db.session.commit()

            flash("Workshop session created successfully!", "success")

            return redirect(url_for("dashboard"))

        except ValueError:

            flash("Please enter valid dates and times.", "danger")

    return render_template("create_session.html", form=form)


# ==================================
# PARTICIPANT REGISTRATION + QR CODE
# ==================================

@app.route("/register-participant", methods=["GET", "POST"])
def register_participant():

    form = ParticipantForm()

    events = Event.query.order_by(Event.id.desc()).all()

    form.event_id.choices = [
        (event.id, event.title) for event in events
    ]

    if not events:

        flash(
            "No events available. Please create an event first.",
            "danger"
        )

        return redirect(url_for("login"))

    if form.validate_on_submit():

        email = form.email.data.strip().lower()

        existing = Participant.query.filter_by(
            event_id=form.event_id.data,
            email=email
        ).first()

        if existing:

            flash(
                "Participant already registered for this event.",
                "danger"
            )

        else:

            participant = Participant(
                event_id=form.event_id.data,
                name=form.name.data.strip(),
                email=email,
                participant_code="EVT-" + secrets.token_hex(4).upper()
            )

            db.session.add(participant)
            db.session.commit()

            flash("Participant registered successfully!", "success")

            return redirect(
                url_for(
                    "register_participant",
                    participant_code=participant.participant_code
                )
            )

    code = request.args.get("participant_code")

    registered_participant = None

    if code:

        registered_participant = Participant.query.filter_by(
            participant_code=code
        ).first()

    return render_template(
        "register_participant.html",
        form=form,
        registered_participant=registered_participant
    )


# ==================================
# GENERATE PARTICIPANT QR CODE
# ==================================

@app.route("/participant-qr/<string:participant_code>")
def participant_qr(participant_code):

    participant = Participant.query.filter_by(
        participant_code=participant_code
    ).first()

    if not participant:
        abort(404)

    qr = qrcode.make(participant.participant_code)

    img_io = BytesIO()

    qr.save(img_io, "PNG")

    img_io.seek(0)

    return send_file(
        img_io,
        mimetype="image/png",
        download_name="participant_qr.png"
    )


# ==================================
# QR CODE SCANNER PAGE
# ==================================

@app.route("/qr-scanner", methods=["GET", "POST"])
@login_required
def qr_scanner():

    if current_user.role not in [
        "organizer", "admin", "volunteer_checker"
    ]:
        abort(403)

    form = CheckInForm()

    events = Event.query.order_by(Event.id.desc()).all()

    form.event_id.choices = [
        (event.id, event.title) for event in events
    ]

    if not events:
        flash("Please create an event first.", "danger")
        return redirect(url_for("dashboard"))

    selected_event_id = form.event_id.data

    if selected_event_id not in [event.id for event in events]:
        selected_event_id = events[0].id

    sessions = WorkshopSession.query.filter_by(
        event_id=selected_event_id
    ).all()

    form.session_id.choices = [
        (session.id, session.title) for session in sessions
    ]

    if not sessions:
        flash("No workshop sessions available.", "danger")
        return redirect(url_for("dashboard"))

    return render_template(
        "qr_scanner.html",
        form=form
    )

# ==================================
# WORKSHOP CHECK-IN
# ==================================

@app.route("/checkin", methods=["GET", "POST"])
@login_required
def checkin():

    if current_user.role not in [
        "organizer", "admin", "volunteer_checker"
    ]:
        abort(403)

    form = CheckInForm()

    events = Event.query.order_by(Event.id.desc()).all()

    form.event_id.choices = [
        (event.id, event.title) for event in events
    ]

    if not events:

        flash("Please create an event first.", "danger")

        return redirect(url_for("dashboard"))

    selected_event_id = form.event_id.data

    valid_event_ids = [event.id for event in events]

    if selected_event_id not in valid_event_ids:
        selected_event_id = events[0].id

    sessions = WorkshopSession.query.filter_by(
        event_id=selected_event_id
    ).all()

    form.session_id.choices = [
        (session.id, session.title) for session in sessions
    ]

    if not sessions:

        flash("No sessions available for this event.", "danger")

        return redirect(url_for("dashboard"))

    if form.validate_on_submit():

        participant = Participant.query.filter_by(
            event_id=form.event_id.data,
            participant_code=form.participant_code.data.strip().upper()
        ).first()

        if not participant:

            flash("Invalid participant code for this event.", "danger")

        else:

            session = WorkshopSession.query.filter_by(
                id=form.session_id.data,
                event_id=form.event_id.data
            ).first()

            if not session:

                flash("Invalid workshop session.", "danger")

            else:

                existing_checkin = CheckIn.query.filter_by(
                    participant_id=participant.id,
                    session_id=session.id
                ).first()

                if existing_checkin:

                    flash(
                        "This participant has already checked in!",
                        "danger"
                    )

                else:

                    attendance_count = CheckIn.query.filter_by(
                        session_id=session.id
                    ).count()

                    if attendance_count >= session.capacity:

                        flash("Workshop session is full!", "danger")

                    else:

                        new_checkin = CheckIn(
                            participant_id=participant.id,
                            session_id=session.id,
                            checked_by=current_user.id
                        )

                        db.session.add(new_checkin)

                        try:

                            db.session.commit()

                            flash(
                                "Check-in successful for "
                                + participant.name + "!",
                                "success"
                            )

                        except Exception:

                            db.session.rollback()

                            flash(
                                "Check-in failed. Please try again.",
                                "danger"
                            )

        return redirect(url_for("checkin"))

    return render_template("checkin.html", form=form)


# ==================================
# LIVE ATTENDANCE DASHBOARD
# ==================================

@app.route("/attendance-dashboard/<int:session_id>")
@login_required
def attendance_dashboard(session_id):

    if current_user.role not in [
        "organizer", "admin", "volunteer_checker"
    ]:
        abort(403)

    selected_session = db.session.get(
        WorkshopSession,
        session_id
    )

    if not selected_session:
        abort(404)

    selected_event = db.session.get(
        Event,
        selected_session.event_id
    )

    total_registered = Participant.query.filter_by(
        event_id=selected_session.event_id
    ).count()

    checkins = (
        db.session.query(CheckIn, Participant)
        .join(
            Participant,
            CheckIn.participant_id == Participant.id
        )
        .filter(CheckIn.session_id == session_id)
        .order_by(CheckIn.checked_in_at.desc())
        .all()
    )

    checked_in_count = len(checkins)

    remaining_seats = max(
        selected_session.capacity - checked_in_count,
        0
    )

    attendance_percentage = (
        round((checked_in_count / total_registered) * 100, 1)
        if total_registered > 0 else 0
    )

    return render_template(
        "attendance_dashboard.html",
        selected_session=selected_session,
        selected_event=selected_event,
        total_registered=total_registered,
        checked_in_count=checked_in_count,
        remaining_seats=remaining_seats,
        attendance_percentage=attendance_percentage,
        checkins=checkins
    )


# ==================================
# CREATE DATABASE TABLES
# ==================================

with app.app_context():
    db.create_all()


if __name__ == "__main__":

    Timer(
        1.5,
        lambda: webbrowser.open(
            "http://127.0.0.1:5000/dashboard"
        )
    ).start()

    app.run(debug=True, use_reloader=False)
