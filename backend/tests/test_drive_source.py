import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.services import drive_source

USER = "11111111-1111-4111-8111-111111111111"


class DriveSourceTests(unittest.TestCase):
    def test_connected_status_reports_google_account_email(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            token_file = Path(temp_dir) / f"{USER}.json"
            secrets_file = Path(temp_dir) / "client_secret.json"
            token_file.write_text("{}", encoding="utf-8")
            secrets_file.write_text("{}", encoding="utf-8")
            response = Mock()
            response.json.return_value = {"user": {"emailAddress": "drive@example.com"}}
            credentials = SimpleNamespace(valid=True, token="access-token")

            with (
                patch.object(drive_source, "DRIVE_ENABLED", True),
                patch.object(drive_source, "TOKEN_DIR", token_file.parent),
                patch.object(drive_source, "SECRETS_FILE", secrets_file),
                patch.object(
                    drive_source.Credentials,
                    "from_authorized_user_file",
                    return_value=credentials,
                ),
                patch.object(drive_source.requests, "get", return_value=response) as get,
            ):
                status = drive_source.drive_status(USER)

        self.assertEqual(status["state"], "connected")
        self.assertEqual(status["account_email"], "drive@example.com")
        self.assertIn("fields", get.call_args.kwargs["params"])

    def test_disconnect_revokes_google_token_and_removes_local_token_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            token_file = Path(temp_dir) / f"{USER}.json"
            secrets_file = Path(temp_dir) / "client_secret.json"
            token_file.write_text("{}", encoding="utf-8")
            secrets_file.write_text("{}", encoding="utf-8")
            response = Mock()
            credentials = SimpleNamespace(
                refresh_token="refresh-token",
                token="access-token",
            )

            with (
                patch.object(drive_source, "DRIVE_ENABLED", True),
                patch.object(drive_source, "TOKEN_DIR", token_file.parent),
                patch.object(drive_source, "SECRETS_FILE", secrets_file),
                patch.object(drive_source, "_auth_states", {USER: "connected"}),
                patch.object(
                    drive_source.Credentials,
                    "from_authorized_user_file",
                    return_value=credentials,
                ),
                patch.object(drive_source.requests, "post", return_value=response) as post,
            ):
                status = drive_source.disconnect_drive(USER)

        self.assertFalse(token_file.exists())
        self.assertEqual(status["state"], "disconnected")
        self.assertEqual(
            post.call_args.kwargs["data"],
            {"token": "refresh-token"},
        )

    def test_failed_revocation_keeps_local_token_for_retry(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            token_file = Path(temp_dir) / f"{USER}.json"
            secrets_file = Path(temp_dir) / "client_secret.json"
            token_file.write_text("{}", encoding="utf-8")
            secrets_file.write_text("{}", encoding="utf-8")
            response = Mock()
            response.raise_for_status.side_effect = RuntimeError("revoke failed")
            credentials = SimpleNamespace(
                refresh_token="refresh-token",
                token="access-token",
            )

            with (
                patch.object(drive_source, "DRIVE_ENABLED", True),
                patch.object(drive_source, "TOKEN_DIR", token_file.parent),
                patch.object(drive_source, "SECRETS_FILE", secrets_file),
                patch.object(drive_source, "_auth_states", {USER: "connected"}),
                patch.object(
                    drive_source.Credentials,
                    "from_authorized_user_file",
                    return_value=credentials,
                ),
                patch.object(drive_source.requests, "post", return_value=response),
                patch.object(drive_source.logger, "exception"),
            ):
                with self.assertRaisesRegex(RuntimeError, "did not confirm"):
                    drive_source.disconnect_drive(USER)
                self.assertTrue(token_file.exists())

    def test_search_token_does_not_launch_oauth_when_disconnected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            secrets_file = Path(temp_dir) / "client_secret.json"
            secrets_file.write_text("{}", encoding="utf-8")

            with (
                patch.object(drive_source, "TOKEN_DIR", Path(temp_dir)),
                patch.object(drive_source, "SECRETS_FILE", secrets_file),
                patch.object(drive_source.InstalledAppFlow, "from_client_secrets_file") as flow,
            ):
                with self.assertRaisesRegex(RuntimeError, "Google Drive is disconnected"):
                    drive_source._token(USER)

        flow.assert_not_called()


if __name__ == "__main__":
    unittest.main()
