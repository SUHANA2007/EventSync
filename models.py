
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
from sqlalchemy import UniqueConstraint, CheckConstraint

# Initialize database
db = SQLAlchemy()


# =====================================
# 1. USER MODEL
# =====================================

class User(UserMixin, db.Model):

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    role = db.Column(
        db.String(30),
        nullable=False,
        default="participant"
    )


# =====================================
# 2. EVENT MODEL
# =====================================

class Event(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(
        db.String(150),
        nullable=False
    )

    description = db.Column(db.Text)

    location = db.Column(
        db.String(200)
    )

    starts_at = db.Column(
        db.DateTime,
        nullable=False
    )

    ends_at = db.Column(
        db.DateTime,
        nullable=False
    )

    created_by = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )


# =====================================
# 3. WORKSHOP SESSION MODEL
# =====================================

class WorkshopSession(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    event_id = db.Column(
        db.Integer,
        db.ForeignKey("event.id"),
        nullable=False
    )

    title = db.Column(
        db.String(150),
        nullable=False
    )

    starts_at = db.Column(
        db.DateTime,
        nullable=False
    )

    ends_at = db.Column(
        db.DateTime,
        nullable=False
    )

    capacity = db.Column(
        db.Integer,
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "capacity > 0",
            name="positive_session_capacity"
        ),
    )


# =====================================
# 4. PARTICIPANT MODEL
# =====================================

class Participant(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    event_id = db.Column(
        db.Integer,
        db.ForeignKey("event.id"),
        nullable=False
    )

    name = db.Column(
        db.String(100),
        nullable=False
    )

    email = db.Column(
        db.String(120),
        nullable=False
    )

    participant_code = db.Column(
        db.String(30),
        unique=True,
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "email",
            name="unique_participant_per_event"
        ),
    )


# =====================================
# 5. CHECK-IN MODEL
# =====================================

class CheckIn(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    participant_id = db.Column(
        db.Integer,
        db.ForeignKey("participant.id"),
        nullable=False
    )

    session_id = db.Column(
        db.Integer,
        db.ForeignKey("workshop_session.id"),
        nullable=False
    )

    checked_in_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    checked_by = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "participant_id",
            "session_id",
            name="unique_participant_session_checkin"
        ),
    )


# =====================================
# 6. AUDIT ENTRY MODEL
# =====================================

class AuditEntry(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    actor_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    action = db.Column(
        db.String(100),
        nullable=False
    )

    entity_type = db.Column(
        db.String(100)
    )

    entity_id = db.Column(
        db.Integer
    )

    old_state = db.Column(
        db.Text
    )

    new_state = db.Column(
        db.Text
    )

    result = db.Column(
        db.String(50),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )
