import json
import sys
import time
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import auth_service


AUTH_CONFIG = {
    "url": "https://example.supabase.co",
    "anon_key": "test-anon-key",
}


def json_response(body):
    response = MagicMock()
    response.read.return_value = json.dumps(body).encode("utf-8")
    response.__enter__.return_value = response
    return response


class AuthServiceTests(unittest.TestCase):
    def test_signup_sends_credentials_to_provider_and_keeps_tokens_server_side(self):
        provider_response = {
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "expires_in": 3600,
            "user": {
                "id": "user-id",
                "email": "taylor@example.com",
                "user_metadata": {"full_name": "Taylor User"},
            },
        }
        with patch(
            "auth_service.urlopen", return_value=json_response(provider_response)
        ) as request:
            session = auth_service.sign_up(
                AUTH_CONFIG,
                "Taylor User",
                "taylor@example.com",
                "a-secure-password",
            )

        sent_request = request.call_args.args[0]
        self.assertEqual(
            sent_request.full_url,
            "https://example.supabase.co/auth/v1/signup",
        )
        self.assertEqual(sent_request.get_header("Apikey"), "test-anon-key")
        self.assertEqual(
            json.loads(sent_request.data.decode("utf-8")),
            {
                "email": "taylor@example.com",
                "password": "a-secure-password",
                "data": {"full_name": "Taylor User"},
            },
        )
        self.assertEqual(session["user"]["name"], "Taylor User")
        self.assertEqual(session["access_token"], "access-token")
        self.assertGreater(session["expires_at"], time.time())

    def test_signup_without_session_supports_email_confirmation(self):
        provider_response = {
            "user": {"id": "user-id", "email": "taylor@example.com"}
        }
        with patch(
            "auth_service.urlopen", return_value=json_response(provider_response)
        ):
            session = auth_service.sign_up(
                AUTH_CONFIG,
                "Taylor User",
                "taylor@example.com",
                "a-secure-password",
            )
        self.assertIsNone(session)

    def test_logout_uses_session_token_and_rejects_non_https_provider(self):
        response = MagicMock()
        response.read.return_value = b""
        response.__enter__.return_value = response
        current_session = {"access_token": "session-access-token"}

        with patch("auth_service.urlopen", return_value=response) as request:
            auth_service.log_out(AUTH_CONFIG, current_session)

        sent_request = request.call_args.args[0]
        self.assertEqual(sent_request.full_url, "https://example.supabase.co/auth/v1/logout")
        self.assertEqual(
            sent_request.get_header("Authorization"),
            "Bearer session-access-token",
        )
        with self.assertRaises(auth_service.AuthServiceError):
            auth_service._validate_config(
                {"url": "http://example.supabase.co", "anon_key": "test"}
            )


if __name__ == "__main__":
    unittest.main()
