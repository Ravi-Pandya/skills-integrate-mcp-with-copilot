import importlib
import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import Response

app_module = importlib.import_module("src.app")


def make_request(session_token=None, csrf_token=None):
    headers = []
    if session_token:
        headers.append(
            (b"cookie", f"{app_module.SESSION_COOKIE_NAME}={session_token}".encode())
        )
    if csrf_token:
        headers.append((b"x-csrf-token", csrf_token.encode()))
    return Request({"type": "http", "headers": headers})


class TeacherAuthTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                "TEACHER_USERNAME": "teacher",
                "TEACHER_PASSWORD": "safe-test-password",
                "SESSION_SECRET": "test-session-secret-long-enough-for-tests",
            },
        )
        self.environment.start()
        self.original_participants = {
            name: list(activity["participants"])
            for name, activity in app_module.activities.items()
        }

    def tearDown(self):
        for name, participants in self.original_participants.items():
            app_module.activities[name]["participants"] = participants
        self.environment.stop()

    def test_activity_list_remains_public(self):
        self.assertIn("Chess Club", app_module.get_activities())

    def test_signup_requires_teacher_session_and_csrf_token(self):
        with self.assertRaises(HTTPException) as unauthenticated:
            app_module.signup_for_activity(
                "Chess Club", "new-student@mergington.edu", make_request()
            )
        self.assertEqual(unauthenticated.exception.status_code, 401)

        token, csrf_token = app_module.create_session_token(
            "teacher", b"test-session-secret-long-enough-for-tests"
        )
        with self.assertRaises(HTTPException) as missing_csrf:
            app_module.signup_for_activity(
                "Chess Club", "new-student@mergington.edu", make_request(token)
            )
        self.assertEqual(missing_csrf.exception.status_code, 403)

        result = app_module.signup_for_activity(
            "Chess Club",
            "new-student@mergington.edu",
            make_request(token, csrf_token),
        )
        self.assertIn(
            "new-student@mergington.edu",
            app_module.activities["Chess Club"]["participants"],
        )
        self.assertIn("Signed up", result["message"])

    def test_unregister_requires_teacher_session(self):
        with self.assertRaises(HTTPException) as unauthenticated:
            app_module.unregister_from_activity(
                "Chess Club", "michael@mergington.edu", make_request()
            )
        self.assertEqual(unauthenticated.exception.status_code, 401)

        token, csrf_token = app_module.create_session_token(
            "teacher", b"test-session-secret-long-enough-for-tests"
        )
        result = app_module.unregister_from_activity(
            "Chess Club",
            "michael@mergington.edu",
            make_request(token, csrf_token),
        )
        self.assertNotIn(
            "michael@mergington.edu",
            app_module.activities["Chess Club"]["participants"],
        )
        self.assertIn("Unregistered", result["message"])

    def test_login_rejects_invalid_password_and_sets_http_only_cookie(self):
        response = Response()
        with self.assertRaises(HTTPException) as invalid_login:
            app_module.login(
                app_module.TeacherCredentials(
                    username="teacher", password="incorrect"
                ),
                response,
            )
        self.assertEqual(invalid_login.exception.status_code, 401)

        app_module.login(
            app_module.TeacherCredentials(
                username="teacher", password="safe-test-password"
            ),
            response,
        )
        self.assertIn("httponly", response.headers["set-cookie"].lower())

    def test_authentication_requires_environment_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as missing_config:
                app_module.get_auth_settings()
        self.assertEqual(missing_config.exception.status_code, 503)

        with patch.dict(
            os.environ,
            {
                "TEACHER_USERNAME": "teacher",
                "TEACHER_PASSWORD": "password",
                "SESSION_SECRET": "too-short",
            },
            clear=True,
        ):
            with self.assertRaises(HTTPException) as short_secret:
                app_module.get_auth_settings()
        self.assertEqual(short_secret.exception.status_code, 503)

    def test_malformed_session_cookie_is_rejected(self):
        with self.assertRaises(HTTPException) as invalid_session:
            app_module.signup_for_activity(
                "Chess Club",
                "new-student@mergington.edu",
                make_request("invalid-cookie%%%"),
            )
        self.assertEqual(invalid_session.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
