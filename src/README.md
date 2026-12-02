# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- View activity participants without signing in
- Require teacher sign-in to register or unregister students

## Getting Started

1. Install the dependencies:

   ```
   pip install -r requirements.txt
   ```

2. Configure a teacher username, password hash, and session signing secret. Keep these values in your environment or deployment secret manager; do not commit credentials.

   ```
   export TEACHER_USERNAME=teacher
   export TEACHER_PASSWORD_HASH="$(python -c 'import getpass, hashlib, secrets; salt=secrets.token_bytes(16); password=getpass.getpass(); digest=hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000, dklen=32); print("pbkdf2_sha256$" + salt.hex() + "$" + digest.hex())')"
   export SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
   ```

3. Run the application from the repository root:

   ```
   python -m uvicorn app:app --app-dir src --reload
   ```

4. Open your browser and go to:
   - Activities page: http://localhost:8000/
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                          |
| ------ | ----------------------------------------------------------------- | -------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Get all activities and participant lists                             |
| GET    | `/auth/status`                                                    | Check whether the current browser has a teacher session               |
| POST   | `/auth/login`                                                     | Sign in with the configured teacher username and password             |
| POST   | `/auth/logout`                                                    | End the current teacher session                                       |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Register a student (teacher session and CSRF token required)          |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Unregister a student (teacher session and CSRF token required)      |

The application hashes the teacher password using PBKDF2-HMAC-SHA256 with 310,000 iterations. `SESSION_SECRET` must be at least 32 characters. Teacher sessions use signed, HTTP-only cookies; mutating requests also require a CSRF token. Set `COOKIE_SECURE=true` when serving the application over HTTPS. If no teacher credentials are configured, public activity viewing remains available and sign-in responds with a configuration error.

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

All data is stored in memory, which means data will be reset when the server restarts.
