import time
import unittest
from unittest.mock import Mock, patch

import jwt
import requests
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app import main
from app.core import auth

USER = "11111111-1111-4111-8111-111111111111"
URL = "https://project.supabase.co"
KEY = ec.generate_private_key(ec.SECP256R1())
PUBLIC_ROUTES = {"/health"}


def make_token(key=KEY, algorithm="ES256", **changes):
    claims = {
        "sub": USER,
        "aud": "authenticated",
        "iss": f"{URL}/auth/v1",
        "exp": int(time.time()) + 600,
        **changes,
    }
    claims = {name: value for name, value in claims.items() if value is not None}
    return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": "test"})


class AuthTests(unittest.TestCase):
    def setUp(self):
        jwks = Mock()
        jwks.get_signing_key_from_jwt.return_value = Mock(key=KEY.public_key())
        self.jwks = jwks
        for patcher in (
            patch.object(auth, "SUPABASE_URL", URL),
            patch.object(auth, "SUPABASE_ANON_KEY", "anon-key"),
            patch.object(auth, "_jwks_client", return_value=jwks),
            patch.object(main, "run_chat", side_effect=lambda user_id, *args: {"user": user_id}),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        # Not used as a context manager, so startup (and its database migration) does not run.
        self.client = TestClient(main.app)

    def chat(self, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return self.client.post("/chat", json={"session_id": "s", "message": "hi"}, headers=headers)

    def test_every_route_except_health_rejects_a_request_without_a_token(self):
        paths = self.client.get("/openapi.json").json()["paths"]
        routes = [
            (method, path)
            for path, methods in paths.items()
            for method in methods
            if path not in PUBLIC_ROUTES
        ]
        self.assertGreaterEqual(len(routes), 10)
        for method, path in routes:
            with self.subTest(route=f"{method} {path}"):
                response = self.client.request(method, path.replace("{source_id}", "1"))
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.headers["www-authenticate"], "Bearer")

    def test_health_stays_public(self):
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_valid_token_reaches_the_route_as_its_own_user(self):
        response = self.chat(make_token())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"user": USER})

    def test_bad_tokens_are_rejected(self):
        other_key = ec.generate_private_key(ec.SECP256R1())
        tokens = {
            "not a token": "nonsense",
            "signed by someone else": make_token(key=other_key),
            "expired": make_token(exp=int(time.time()) - 60),
            "no expiry": make_token(exp=None),
            "another project": make_token(iss="https://other.supabase.co/auth/v1"),
            "not a signed-in user": make_token(aud="anon"),
            "user ID is a path": make_token(sub="../../secrets"),
            "unsigned": make_token(key=None, algorithm="none"),
        }
        for reason, token in tokens.items():
            with self.subTest(reason):
                self.assertEqual(self.chat(token).status_code, 401)

    def test_hs256_token_is_checked_by_supabase(self):
        token = make_token(key="x" * 32, algorithm="HS256")
        accepted = Mock(status_code=200, json=Mock(return_value={"id": USER}))
        with patch.object(auth.requests, "get", return_value=accepted) as get:
            self.assertEqual(self.chat(token).json(), {"user": USER})
        self.assertEqual(get.call_args.args[0], f"{URL}/auth/v1/user")
        self.jwks.get_signing_key_from_jwt.assert_not_called()

        with patch.object(auth.requests, "get", return_value=Mock(status_code=403)):
            self.assertEqual(self.chat(token).status_code, 401)

    def test_request_is_refused_when_the_token_cannot_be_checked(self):
        hs256 = make_token(key="x" * 32, algorithm="HS256")
        with patch.object(auth.requests, "get", side_effect=requests.ConnectionError):
            self.assertEqual(self.chat(hs256).status_code, 503)
        self.jwks.get_signing_key_from_jwt.side_effect = jwt.PyJWKClientConnectionError("down")
        self.assertEqual(self.chat(make_token()).status_code, 503)
        with patch.object(auth, "SUPABASE_URL", ""):
            self.assertEqual(self.chat(make_token()).status_code, 503)
            self.assertEqual(self.chat().status_code, 401)


if __name__ == "__main__":
    unittest.main()
