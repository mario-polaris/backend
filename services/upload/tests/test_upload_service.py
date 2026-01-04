"""Unit tests for upload service."""

import pytest
from unittest.mock import patch, MagicMock

from services.upload.app.services.upload_service import validate_file


class TestFileValidation:
    def test_valid_jpeg(self):
        validate_file("photo.jpg", "image/jpeg", 1024 * 1024, 100)

    def test_valid_png(self):
        validate_file("image.png", "image/png", 5 * 1024 * 1024, 100)

    def test_valid_pdf(self):
        validate_file("document.pdf", "application/pdf", 10 * 1024 * 1024, 100)

    def test_invalid_content_type(self):
        with pytest.raises(ValueError, match="Unsupported file type"):
            validate_file("script.js", "application/javascript", 1024, 100)

    def test_file_too_large(self):
        with pytest.raises(ValueError, match="File too large"):
            validate_file("big.jpg", "image/jpeg", 200 * 1024 * 1024, 100)

    def test_empty_filename(self):
        with pytest.raises(ValueError, match="Invalid filename"):
            validate_file("", "image/jpeg", 1024, 100)

    def test_filename_too_long(self):
        with pytest.raises(ValueError, match="Invalid filename"):
            validate_file("a" * 501, "image/jpeg", 1024, 100)

    def test_exact_size_limit(self):
        # 100MB exactly should pass
        validate_file("exact.jpg", "image/jpeg", 100 * 1024 * 1024, 100)

    def test_one_byte_over_limit(self):
        with pytest.raises(ValueError, match="File too large"):
            validate_file("over.jpg", "image/jpeg", 100 * 1024 * 1024 + 1, 100)

    def test_webp_supported(self):
        validate_file("image.webp", "image/webp", 1024, 100)

    def test_gif_supported(self):
        validate_file("anim.gif", "image/gif", 1024, 100)
