import unittest

from app.services.avatar_service import build_avatar_url, is_valid_avatar_filename


class AvatarServiceTest(unittest.TestCase):
    def test_build_avatar_url_uses_api_path(self):
        self.assertEqual(
            build_avatar_url("abc123.png"),
            "/api/v1/users/avatar/abc123.png",
        )

    def test_rejects_path_traversal_filename(self):
        self.assertFalse(is_valid_avatar_filename("../secret.png"))
        self.assertFalse(is_valid_avatar_filename("avatars/secret.png"))


if __name__ == "__main__":
    unittest.main()
