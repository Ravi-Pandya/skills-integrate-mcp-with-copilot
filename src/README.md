# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Teacher login to register or unregister students
- Publicly view activity participants

## Getting Started

1. Install the dependencies:

   ```
   pip install fastapi uvicorn
   ```

2. Configure teacher credentials and a session-signing secret in your shell. The password prompt does not echo the password; do not commit credentials to source control:

   ```
   read -r -p "Teacher username: " TEACHER_USERNAME
   export TEACHER_USERNAME
   read -r -s -p "Teacher password: " TEACHER_PASSWORD
   echo
   export TEACHER_PASSWORD
   export SESSION_SECRET="$(python -c "import secrets; print(secrets.token_urlsafe(32))")"
   ```

   The generated `SESSION_SECRET` is a random key of at least 32 bytes. Keep it the same between server restarts so active sessions remain valid. For an HTTPS deployment, also set `COOKIE_SECURE=true`. The default is suitable only for local HTTP development.

3. Run the application:

   ```
   uvicorn src.app:app --reload
   ```

4. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                          |
| ------ | ----------------------------------------------------------------- | -------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Publicly list activities and participants                            |
| GET    | `/auth/status`                                                    | Check whether the current browser session is authenticated           |
| POST   | `/auth/login`                                                     | Log in with the configured teacher username and password             |
| POST   | `/auth/logout`                                                    | End the teacher session                                              |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Register a student (teacher session and CSRF token required)          |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Unregister a student (teacher session and CSRF token required)    |

Activity viewing is public. Registration and removal require a teacher login; the browser interface hides those controls from unauthenticated visitors, and the API enforces the same restriction. Sessions use a signed, HTTP-only, SameSite cookie and require a CSRF token for changes.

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
