"""The bundled clients must sign in when calling routes the backend protects."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROTECTED = re.compile(r"/(wallet|crawler)/|/me/")


def _calls(source):
    """Yield the text of each direct fetch() call, up to the end of its statement."""
    for match in re.finditer(r"(?<![A-Za-z])fetch\(", source):
        yield source[match.start():].split(");", 1)[0][:400]


class ClientAuthTests(unittest.TestCase):
    def test_web_uses_authenticated_fetch_for_protected_routes(self):
        source = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        bare = [call[:120] for call in _calls(source) if PROTECTED.search(call)]
        self.assertEqual(bare, [])

    def test_mobile_sends_authorization_to_protected_routes(self):
        source = (ROOT / "mobile" / "App.js").read_text(encoding="utf-8")
        bare = [call[:120] for call in _calls(source)
                if PROTECTED.search(call) and "Authorization" not in call and "headers," not in call]
        self.assertEqual(bare, [])


if __name__ == "__main__":
    unittest.main()
