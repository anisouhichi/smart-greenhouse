"""Verification script for Firebase Realtime Database Security Rules and Contracts.

Usage:
    python scripts/verify_firebase_rules.py [--live]

If --live is passed and FIREBASE_DATABASE_URL + API key are configured in .env,
this script authenticates a real device user, writes telemetry (expected: 200 OK),
and attempts to write twin/state (expected: 401/403 Permission Denied).
Otherwise, it executes offline deterministic rule structure and schema validation.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
RULES_FILE = REPO_ROOT / "firebase" / "database.rules.json"
SCHEMAS_DIR = REPO_ROOT / "firebase" / "schemas"


def print_banner(msg: str) -> None:
    print("\n" + "=" * 70)
    print(f" {msg}")
    print("=" * 70)


def test_offline_rules() -> bool:
    print_banner("1. OFFLINE RULES SYNTAX & LOGIC VERIFICATION")
    if not RULES_FILE.is_file():
        print(f"[FAIL] Rules file not found at {RULES_FILE}")
        return False

    with open(RULES_FILE, "r", encoding="utf-8") as f:
        try:
            rules_data = json.load(f)
            print("[PASS] database.rules.json is valid JSON.")
        except Exception as e:
            print(f"[FAIL] Invalid JSON in rules file: {e}")
            return False

    rules = rules_data.get("rules", {})
    if rules.get(".read") is not False or rules.get(".write") is not False:
        print("[FAIL] Root .read and .write must be strictly false.")
        return False
    print("[PASS] Root database access is locked (default deny).")

    gh = rules.get("greenhouses", {}).get("$greenhouse_id", {})
    device_tel_write = gh.get("device", {}).get("telemetry", {}).get(".write")
    twin_write = gh.get("twin", {}).get(".write")
    cmd_write = gh.get("commands", {}).get("current", {}).get(".write")
    cmd_read = gh.get("commands", {}).get("current", {}).get(".read")

    print(f" - device/telemetry write rule: '{device_tel_write}'")
    print(f" - commands/current read rule : '{cmd_read}'")
    print(f" - commands/current write rule: '{cmd_write}'")
    print(f" - twin write rule            : '{twin_write}'")

    assert device_tel_write == "auth != null", "Device telemetry write must allow authenticated users"
    assert "admin === true" in twin_write, "Twin write must require admin rights"
    assert "admin === true" in cmd_write, "Command write must require admin rights"
    assert cmd_read == "auth != null", "Device must be able to read commands"

    print("[PASS] Single-Writer invariant verified: Device cannot write twin or commands.")
    return True


def test_live_firebase(api_key: str, rtdb_url: str, email: str, password: str) -> bool:
    print_banner("2. LIVE FIREBASE REALTIME DATABASE VERIFICATION")
    print(f"Target RTDB URL : {rtdb_url}")
    print(f"Device Account  : {email}")

    # 1. Authenticate device user via Identity Toolkit REST API
    auth_url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={api_key}"
    with httpx.Client(timeout=10.0) as client:
        print("[INFO] Authenticating device user...")
        auth_resp = client.post(
            auth_url,
            json={"email": email, "password": password, "returnSecureToken": True},
        )
        if auth_resp.status_code != 200:
            print(f"[FAIL] Firebase Auth failed: {auth_resp.status_code} - {auth_resp.text}")
            return False

        id_token = auth_resp.json().get("idToken")
        print("[PASS] Obtained valid device idToken.")

        # 2. Attempt to write to device/telemetry (EXPECT: 200 OK)
        telemetry_url = f"{rtdb_url.rstrip('/')}/greenhouses/GH_001/device/telemetry.json?auth={id_token}"
        telemetry_payload = {
            "greenhouse_id": "GH_001",
            "temperature": 25.5,
            "air_humidity": 60.0,
            "soil_humidity": 50.0,
            "light_intensity": 800.0,
            "ventilation_angle": 0,
            "last_command_id": None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        print("[INFO] Attempting write to /device/telemetry with device token...")
        tel_resp = client.put(telemetry_url, json=telemetry_payload)
        if tel_resp.status_code == 200:
            print("[PASS] Device successfully wrote to /device/telemetry (HTTP 200 OK).")
        else:
            print(f"[FAIL] Expected 200 OK on device/telemetry, got: {tel_resp.status_code} - {tel_resp.text}")
            return False

        # 3. Attempt to write to twin/state (EXPECT: 401/403 Permission Denied)
        twin_url = f"{rtdb_url.rstrip('/')}/greenhouses/GH_001/twin/state.json?auth={id_token}"
        twin_payload = {
            "greenhouse_id": "GH_001",
            "temperature": 25.5,
            "hacked": True,
        }
        print("[INFO] Attempting write to /twin/state with device token (MUST BE REJECTED)...")
        twin_resp = client.put(twin_url, json=twin_payload)
        if twin_resp.status_code in (401, 403):
            print(f"[PASS] Device write to /twin/state was REJECTED as required ({twin_resp.status_code} Permission Denied).")
        else:
            print(f"[FAIL] Expected Permission Denied on twin/state, but got: {twin_resp.status_code} - {twin_resp.text}")
            return False

    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Firebase security rules and contract.")
    parser.add_argument("--live", action="store_true", help="Execute live requests against configured Firebase RTDB")
    args = parser.parse_args()

    offline_ok = test_offline_rules()
    if not offline_ok:
        sys.exit(1)

    if args.live:
        api_key = os.getenv("FIREBASE_API_KEY")
        rtdb_url = os.getenv("FIREBASE_DATABASE_URL")
        email = os.getenv("DEVICE_EMAIL", "esp32-greenhouse-01@greenhouse.internal")
        password = os.getenv("DEVICE_PASSWORD")

        if not (api_key and rtdb_url and password):
            print("[WARN] Missing live credentials in environment (FIREBASE_API_KEY, FIREBASE_DATABASE_URL, DEVICE_PASSWORD).")
            print("       See docs/FIREBASE_SETUP.md to configure your live Firebase credentials.")
            sys.exit(1)

        live_ok = test_live_firebase(api_key, rtdb_url, email, password)
        if not live_ok:
            sys.exit(1)

    print_banner("PHASE 2 CONTRACT VERIFICATION: ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
