from getpass import getpass
from pathlib import Path

from dotenv import set_key

path = Path(__file__).resolve().parents[1] / ".env"

key = getpass("Gemini API key (hidden): ").strip()
model = input("Gemini model ID: ").strip()

if not key or not model:
    raise SystemExit("Key and model are required. Configuration unchanged.")

path.touch(mode=0o600, exist_ok=True)
path.chmod(0o600)

set_key(str(path), "GEMINI_API_KEY", key)
set_key(str(path), "GEMINI_MODEL", model)
set_key(str(path), "RESOLVEAI_MODE", "deterministic")

print("Configuration saved. Deterministic mode remains enabled.")
print("No Gemini request was made.")
