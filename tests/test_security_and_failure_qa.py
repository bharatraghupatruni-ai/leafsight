"""
Offline Security & Failure-Mode QA Tests for LEAFSIGHT Phase 6.

Verifies upload rejection, disguised GIF/TIFF rejection, >10 MB rejection,
DB-outage 503 honesty (never faking success), and zero secret leaks in errors.
"""

from __future__ import annotations

import io
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from backend.auth.rate_limit import rate_limiter
from backend.main import MAX_UPLOAD_BYTES, app


def _make_format_bytes(fmt: str) -> bytes:
    img = Image.new("RGB", (32, 32), (10, 120, 30))
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


class TestSecurityAndFailureQA(unittest.TestCase):
    def setUp(self) -> None:
        rate_limiter.reset()
        self.client = TestClient(app, base_url="http://localhost:5173")

    def tearDown(self) -> None:
        rate_limiter.reset()

    def test_empty_corrupted_disguised_and_oversized_uploads_rejected(self) -> None:
        # Empty upload -> 400
        r_empty = self.client.post("/api/predict", files={"file": ("empty.jpg", b"", "image/jpeg")})
        self.assertEqual(r_empty.status_code, 400)

        # Corrupted upload -> 400
        r_bad = self.client.post("/api/predict", files={"file": ("bad.jpg", b"not-an-image", "image/jpeg")})
        self.assertEqual(r_bad.status_code, 400)

        # Disguised GIF renamed as .jpg -> 415
        gif_bytes = _make_format_bytes("GIF")
        r_gif = self.client.post("/api/predict", files={"file": ("fake.jpg", gif_bytes, "image/jpeg")})
        self.assertEqual(r_gif.status_code, 415)

        # Disguised TIFF renamed as .png -> 415
        tiff_bytes = _make_format_bytes("TIFF")
        r_tiff = self.client.post("/api/predict", files={"file": ("fake.png", tiff_bytes, "image/png")})
        self.assertEqual(r_tiff.status_code, 415)

        # Unsupported extension -> 415
        r_svg = self.client.post("/api/predict", files={"file": ("vec.svg", b"<svg/>", "image/svg+xml")})
        self.assertEqual(r_svg.status_code, 415)

        # Oversized (> 10 MB) -> 413
        big = b"0" * (MAX_UPLOAD_BYTES + 1024)
        r_big = self.client.post("/api/predict", files={"file": ("huge.jpg", big, "image/jpeg")})
        self.assertEqual(r_big.status_code, 413)

    def test_db_outage_returns_honest_503_without_leaking_secrets(self) -> None:
        secret_uri = "mongodb+srv://qauser:TopSecretPass999!@cluster.example.net/"
        with patch.dict(
            os.environ,
            {
                "MONGODB_URI": secret_uri,
                "JWT_SECRET_KEY": "S" * 48,
            },
            clear=False,
        ):
            with patch("backend.auth.dependencies.get_db", side_effect=RuntimeError("MongoDB database is not initialized.")):
                r_login = self.client.post("/api/auth/login", json={"email": "a@example.org", "password": "Password1!"})
                self.assertEqual(r_login.status_code, 503)
                self.assertNotIn("TopSecretPass999", r_login.text)
                self.assertNotIn("qauser", r_login.text)

                r_me = self.client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
                self.assertEqual(r_me.status_code, 503)
                self.assertNotIn("TopSecretPass999", r_me.text)

                r_pred = self.client.get("/api/predictions")
                self.assertEqual(r_pred.status_code, 503)

                r_ana = self.client.get("/api/analytics")
                self.assertEqual(r_ana.status_code, 503)

    def test_path_traversal_on_samples_blocked(self) -> None:
        r1 = self.client.get("/api/samples/Bacterialblight/..%5C..%5C.env")
        self.assertIn(r1.status_code, (400, 404))
        r2 = self.client.get("/api/samples/UnknownClass/foo.jpg")
        self.assertEqual(r2.status_code, 404)


if __name__ == "__main__":
    unittest.main()
