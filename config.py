
import os

class Config:
    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "eventsync-development-key"
    )

    SQLALCHEMY_DATABASE_URI = "sqlite:///eventsync.db"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
