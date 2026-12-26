"""Point the web pages and the scheduler at your own server and sign-in service.

python3 scripts/set_deployment.py --api https://your-api.example.com --auth https://your-neon-auth-url
"""
import argparse
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent

parser = argparse.ArgumentParser()
parser.add_argument("--api", required=True)
parser.add_argument("--auth", required=True)
args = parser.parse_args()
for value in (args.api, args.auth):
    if not re.fullmatch(r"https://[A-Za-z0-9./_-]+", value):
        parser.error("Use a plain https:// address.")


def replace(name, pattern, value):
    path = ROOT / name
    text, count = re.subn(pattern, lambda match: value, path.read_text())
    path.write_text(text)
    print(name, count, "change(s)")


for name in ("web/auth.html", "web/index.html", ".github/workflows/alerts-scheduler.yml"):
    replace(name, r"https://huntx-ai-api\.onrender\.com", args.api.rstrip("/"))
replace("web/auth.html", r'(?<=const AUTH_URL=")[^"]+', args.auth.rstrip("/"))
