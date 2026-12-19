"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

import base64
import binascii
import hmac
import json
import os
import secrets
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")


SESSION_COOKIE_NAME = "teacher_session"
SESSION_LIFETIME_SECONDS = 8 * 60 * 60


class TeacherCredentials(BaseModel):
    username: str
    password: str


def get_auth_settings():
    username = os.environ.get("TEACHER_USERNAME")
    password = os.environ.get("TEACHER_PASSWORD")
    secret = os.environ.get("SESSION_SECRET")

    if not username or not password or not secret:
        raise HTTPException(
            status_code=503,
            detail=(
                "Teacher authentication is not configured. Set "
                "TEACHER_USERNAME, TEACHER_PASSWORD, and SESSION_SECRET."
            ),
        )

    secret_bytes = secret.encode("utf-8")
    if len(secret_bytes) < 32:
        raise HTTPException(
            status_code=503,
            detail="SESSION_SECRET must be at least 32 bytes.",
        )

    return username, password, secret_bytes


def create_session_token(username: str, secret: bytes):
    csrf_token = secrets.token_urlsafe(32)
    payload = json.dumps(
        {
            "username": username,
            "expires_at": int(time.time()) + SESSION_LIFETIME_SECONDS,
            "csrf_token": csrf_token,
        },
        separators=(",", ":"),
    ).encode("utf-8")
    encoded_payload = base64.urlsafe_b64encode(payload).rstrip(b"=")
    signature = hmac.new(secret, encoded_payload, "sha256").digest()
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=")
    return (
        encoded_payload.decode("ascii") + "." + encoded_signature.decode("ascii"),
        csrf_token,
    )


def get_session(request: Request, username: str, secret: bytes):
    token = request.cookies.get(SESSION_COOKIE_NAME, "")
    try:
        encoded_payload, encoded_signature = token.split(".", 1)
        payload_part = encoded_payload.encode("ascii")
        signature = base64.urlsafe_b64decode(
            encoded_signature + "=" * (-len(encoded_signature) % 4)
        )
        payload = base64.urlsafe_b64decode(
            encoded_payload + "=" * (-len(encoded_payload) % 4)
        )
        expected_signature = hmac.new(secret, payload_part, "sha256").digest()
        if not hmac.compare_digest(signature, expected_signature):
            return None

        session = json.loads(payload)
    except (ValueError, binascii.Error):
        return None

    if (
        not isinstance(session, dict)
        or session.get("username") != username
        or not isinstance(session.get("expires_at"), int)
        or session["expires_at"] <= int(time.time())
        or not isinstance(session.get("csrf_token"), str)
    ):
        return None

    return session


def require_teacher(request: Request):
    username, _, secret = get_auth_settings()
    session = get_session(request, username, secret)
    if session is None:
        raise HTTPException(status_code=401, detail="Teacher login required")

    csrf_token = request.headers.get("X-CSRF-Token", "")
    if not hmac.compare_digest(
        csrf_token.encode("utf-8"), session["csrf_token"].encode("utf-8")
    ):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")


# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=os.path.join(Path(__file__).parent,
          "static")), name="static")

# In-memory activity database
activities = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    return activities


@app.post("/auth/login")
def login(credentials: TeacherCredentials, response: Response):
    username, password, secret = get_auth_settings()
    username_matches = hmac.compare_digest(
        credentials.username.encode("utf-8"), username.encode("utf-8")
    )
    password_matches = hmac.compare_digest(
        credentials.password.encode("utf-8"), password.encode("utf-8")
    )
    if not username_matches or not password_matches:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    token, _ = create_session_token(username, secret)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=os.environ.get("COOKIE_SECURE", "false").lower() == "true",
        samesite="strict",
        max_age=SESSION_LIFETIME_SECONDS,
        path="/",
    )
    return {"message": "Logged in"}


@app.get("/auth/status")
def auth_status(request: Request):
    username, _, secret = get_auth_settings()
    session = get_session(request, username, secret)
    if session is None:
        return {"authenticated": False}
    return {"authenticated": True, "csrf_token": session["csrf_token"]}


@app.post("/auth/logout")
def logout(request: Request, response: Response):
    require_teacher(request)
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        secure=os.environ.get("COOKIE_SECURE", "false").lower() == "true",
        httponly=True,
        samesite="strict",
        path="/",
    )
    return {"message": "Logged out"}


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(activity_name: str, email: str, request: Request):
    """Sign up a student for an activity"""
    require_teacher(request)

    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is not already signed up
    if email in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is already signed up"
        )

    # Add student
    activity["participants"].append(email)
    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(activity_name: str, email: str, request: Request):
    """Unregister a student from an activity"""
    require_teacher(request)

    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is signed up
    if email not in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is not signed up for this activity"
        )

    # Remove student
    activity["participants"].remove(email)
    return {"message": f"Unregistered {email} from {activity_name}"}
