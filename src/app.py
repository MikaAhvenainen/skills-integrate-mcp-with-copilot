"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from pydantic import BaseModel
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
import os
from pathlib import Path

SESSION_COOKIE_NAME = "teacher_session"
CSRF_COOKIE_NAME = "teacher_csrf"
SESSION_DURATION_SECONDS = 8 * 60 * 60
PASSWORD_HASH_ITERATIONS = 310_000
CONFIGURED_SESSION_SECRET = os.getenv("SESSION_SECRET")
SESSION_SECRET = (
    CONFIGURED_SESSION_SECRET.encode()
    if CONFIGURED_SESSION_SECRET
    else secrets.token_bytes(32)
)
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "").lower() in {"1", "true", "yes"}

app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")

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


class LoginRequest(BaseModel):
    username: str
    password: str


def _teacher_config() -> tuple[str, str] | None:
    username = os.getenv("TEACHER_USERNAME")
    password_hash = os.getenv("TEACHER_PASSWORD_HASH")
    if not username or not password_hash:
        return None
    return username, password_hash


def _verify_password(password: str, password_hash: str) -> bool:
    algorithm, salt_hex, digest_hex = password_hash.split("$")
    if algorithm != "pbkdf2_sha256":
        raise ValueError("Unsupported teacher password hash")

    salt = bytes.fromhex(salt_hex)
    expected_digest = bytes.fromhex(digest_hex)
    if len(salt) < 16 or len(expected_digest) != 32:
        raise ValueError("Invalid teacher password hash")

    actual_digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt,
        PASSWORD_HASH_ITERATIONS,
        dklen=32,
    )
    return hmac.compare_digest(actual_digest, expected_digest)


def _encode_session(username: str) -> str:
    payload = json.dumps({
        "sub": username,
        "exp": int(time.time()) + SESSION_DURATION_SECONDS,
    }).encode()
    encoded_payload = base64.urlsafe_b64encode(payload).rstrip(b"=").decode()
    signature = hmac.new(
        SESSION_SECRET, encoded_payload.encode(), hashlib.sha256
    ).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
    return f"{encoded_payload}.{encoded_signature}"


def _session_username(token: str | None) -> str | None:
    config = _teacher_config()
    if not token or not config:
        return None

    try:
        encoded_payload, encoded_signature = token.split(".", 1)
        expected_signature = hmac.new(
            SESSION_SECRET, encoded_payload.encode(), hashlib.sha256
        ).digest()
        signature = base64.urlsafe_b64decode(
            encoded_signature + "=" * (-len(encoded_signature) % 4)
        )
        if not hmac.compare_digest(signature, expected_signature):
            return None

        payload = base64.urlsafe_b64decode(
            encoded_payload + "=" * (-len(encoded_payload) % 4)
        )
        session = json.loads(payload)
        username = session["sub"]
        if session["exp"] <= time.time():
            return None
        if not hmac.compare_digest(username.encode(), config[0].encode()):
            return None
        return username
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None


def require_teacher(
    request: Request,
    x_csrf_token: Annotated[str | None, Header()] = None,
) -> str:
    username = _session_username(request.cookies.get(SESSION_COOKIE_NAME))
    if username is None:
        raise HTTPException(status_code=401, detail="Teacher login required")

    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME, "")
    if not csrf_cookie or not x_csrf_token or not hmac.compare_digest(
        csrf_cookie, x_csrf_token
    ):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")
    return username


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/auth/status")
def auth_status(request: Request):
    return {"is_teacher": _session_username(
        request.cookies.get(SESSION_COOKIE_NAME)
    ) is not None}


@app.post("/auth/login")
def login(credentials: LoginRequest, response: Response):
    config = _teacher_config()
    if config is None:
        raise HTTPException(
            status_code=503, detail="Teacher login is not configured"
        )
    if CONFIGURED_SESSION_SECRET and len(SESSION_SECRET) < 32:
        raise HTTPException(
            status_code=503, detail="SESSION_SECRET must be at least 32 characters"
        )

    try:
        username_matches = hmac.compare_digest(
            credentials.username.encode(), config[0].encode()
        )
        password_matches = _verify_password(credentials.password, config[1])
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=503, detail="Teacher authentication is misconfigured"
        ) from None

    if not (username_matches and password_matches):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    response.set_cookie(
        SESSION_COOKIE_NAME,
        _encode_session(config[0]),
        max_age=SESSION_DURATION_SECONDS,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
        path="/",
    )
    response.set_cookie(
        CSRF_COOKIE_NAME,
        secrets.token_urlsafe(32),
        max_age=SESSION_DURATION_SECONDS,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="strict",
        path="/",
    )
    return {"message": "Logged in as teacher"}


@app.post("/auth/logout", dependencies=[Depends(require_teacher)])
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE_NAME, path="/", samesite="strict")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/", samesite="strict")
    return {"message": "Logged out"}


@app.get("/activities")
def get_activities():
    return activities


@app.post(
    "/activities/{activity_name}/signup",
    dependencies=[Depends(require_teacher)],
)
def signup_for_activity(activity_name: str, email: str):
    """Sign up a student for an activity"""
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


@app.delete(
    "/activities/{activity_name}/unregister",
    dependencies=[Depends(require_teacher)],
)
def unregister_from_activity(activity_name: str, email: str):
    """Unregister a student from an activity"""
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
