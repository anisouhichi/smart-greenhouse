"""Unit tests for Firebase Realtime Database security rules and shared payload schemas."""

import json
from pathlib import Path
from typing import Any, Dict, Optional
import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
RULES_PATH = REPO_ROOT / "firebase" / "database.rules.json"
SCHEMAS_DIR = REPO_ROOT / "firebase" / "schemas"


def load_json(path: Path) -> Dict[str, Any]:
    """Helper to read and parse JSON files."""
    assert path.is_file(), f"Expected JSON file at {path}"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class FirebaseRuleEvaluator:
    """Evaluates rule logic matching Firebase Realtime Database semantics.
    
    Verifies the Single-Writer invariant:
    - Device users (auth != null) can write telemetry, status, and command acks.
    - Device users CANNOT write to commands/current or twin/state.
    - Admin users (auth.token.admin == True) can write commands and twin state.
    - Unauthenticated requests (auth == None) are denied everywhere.
    """

    def __init__(self, rules_dict: Dict[str, Any]):
        self.rules = rules_dict.get("rules", {})

    def evaluate_expression(self, expr: str, auth: Optional[Dict[str, Any]]) -> bool:
        """Evaluate a Firebase rule condition against an auth context."""
        if expr == "auth != null":
            return auth is not None
        if expr == "auth != null && auth.token.admin === true":
            if auth is None:
                return False
            token = auth.get("token", {})
            return token.get("admin") is True
        if expr in ("false", False):
            return False
        if expr in ("true", True):
            return True
        raise ValueError(f"Unsupported rule expression in test evaluator: {expr}")

    def can_write(self, path: str, auth: Optional[Dict[str, Any]]) -> bool:
        """Check write permission for a specific database path."""
        parts = [p for p in path.strip("/").split("/") if p]
        
        # Check root level
        if not parts:
            return self.evaluate_expression(self.rules.get(".write", False), auth)

        # Match /greenhouses/{greenhouse_id}/...
        if parts[0] == "greenhouses" and len(parts) >= 3:
            sub = parts[2]  # device, commands, twin
            gh_rules = self.rules.get("greenhouses", {}).get("$greenhouse_id", {})
            
            if sub == "device" and len(parts) >= 4:
                leaf = parts[3]  # telemetry or status
                expr = gh_rules.get("device", {}).get(leaf, {}).get(".write", False)
                return self.evaluate_expression(expr, auth)
            
            if sub == "commands" and len(parts) >= 4:
                leaf = parts[3]  # current or ack
                expr = gh_rules.get("commands", {}).get(leaf, {}).get(".write", False)
                return self.evaluate_expression(expr, auth)

            if sub == "twin":
                expr = gh_rules.get("twin", {}).get(".write", False)
                return self.evaluate_expression(expr, auth)

        return False

    def can_read(self, path: str, auth: Optional[Dict[str, Any]]) -> bool:
        """Check read permission for a specific database path."""
        parts = [p for p in path.strip("/").split("/") if p]
        if not parts:
            return self.evaluate_expression(self.rules.get(".read", False), auth)

        if parts[0] == "greenhouses" and len(parts) >= 3:
            sub = parts[2]
            gh_rules = self.rules.get("greenhouses", {}).get("$greenhouse_id", {})
            if sub in gh_rules:
                node = gh_rules[sub]
                if len(parts) >= 4 and parts[3] in node:
                    expr = node[parts[3]].get(".read", False)
                    return self.evaluate_expression(expr, auth)
                expr = node.get(".read", False)
                return self.evaluate_expression(expr, auth)

        return False


def test_rules_file_validity_and_root_security() -> None:
    """Verify that database.rules.json exists, is valid JSON, and locks root access."""
    rules = load_json(RULES_PATH)
    assert "rules" in rules
    assert rules["rules"][".read"] is False
    assert rules["rules"][".write"] is False

    gh = rules["rules"]["greenhouses"]["$greenhouse_id"]
    assert "device" in gh
    assert "commands" in gh
    assert "twin" in gh


def test_device_token_permissions_single_writer() -> None:
    """CRITICAL ACCEPTANCE TEST:
    Verify that an authenticated device user can write device/telemetry,
    read commands/current, write commands/ack, BUT is strictly REJECTED on twin/state
    and commands/current.
    """
    rules_data = load_json(RULES_PATH)
    evaluator = FirebaseRuleEvaluator(rules_data)

    device_auth = {
        "uid": "esp32_device_001",
        "token": {
            "email": "esp32-greenhouse-01@greenhouse.internal",
            "admin": False,
        },
    }

    # 1. Device CAN write telemetry
    assert evaluator.can_write("/greenhouses/GH_001/device/telemetry", device_auth) is True

    # 2. Device CAN write status
    assert evaluator.can_write("/greenhouses/GH_001/device/status", device_auth) is True

    # 3. Device CAN read commands/current
    assert evaluator.can_read("/greenhouses/GH_001/commands/current", device_auth) is True

    # 4. Device CAN write commands/ack
    assert evaluator.can_write("/greenhouses/GH_001/commands/ack", device_auth) is True

    # 5. Device CANNOT write commands/current (Only Backend Admin can dispatch commands)
    assert evaluator.can_write("/greenhouses/GH_001/commands/current", device_auth) is False

    # 6. Device CANNOT write twin/state (Only Backend Admin writes digital twin)
    assert evaluator.can_write("/greenhouses/GH_001/twin/state", device_auth) is False


def test_unauthenticated_access_is_completely_rejected() -> None:
    """Verify that clients without auth cannot read or write any greenhouse nodes."""
    rules_data = load_json(RULES_PATH)
    evaluator = FirebaseRuleEvaluator(rules_data)

    unauth = None

    assert evaluator.can_write("/greenhouses/GH_001/device/telemetry", unauth) is False
    assert evaluator.can_read("/greenhouses/GH_001/commands/current", unauth) is False
    assert evaluator.can_write("/greenhouses/GH_001/twin/state", unauth) is False


def test_admin_permissions_can_write_twin_and_commands() -> None:
    """Verify that an administrative identity (Admin SDK) can write twin state and dispatch commands."""
    rules_data = load_json(RULES_PATH)
    evaluator = FirebaseRuleEvaluator(rules_data)

    admin_auth = {
        "uid": "fastapi_backend_admin",
        "token": {
            "email": "backend-service@greenhouse.iam.gserviceaccount.com",
            "admin": True,
        },
    }

    assert evaluator.can_write("/greenhouses/GH_001/commands/current", admin_auth) is True
    assert evaluator.can_write("/greenhouses/GH_001/twin/state", admin_auth) is True


def test_telemetry_schema_validation() -> None:
    """Verify telemetry JSON schema accepts compliant payloads and rejects malformed data."""
    schema = load_json(SCHEMAS_DIR / "telemetry.schema.json")

    valid_payload = {
        "greenhouse_id": "GH_001",
        "temperature": 28.5,
        "air_humidity": 65.0,
        "soil_humidity": 55.0,
        "light_intensity": 750.0,
        "ventilation_angle": 0,
        "last_command_id": None,
        "timestamp": "2026-11-14T10:00:00Z",
    }
    jsonschema.validate(instance=valid_payload, schema=schema)

    # Missing required field
    invalid_payload = valid_payload.copy()
    del invalid_payload["temperature"]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=invalid_payload, schema=schema)

    # Angle out of physical bounds (0 to 90 degrees)
    out_of_bounds_payload = valid_payload.copy()
    out_of_bounds_payload["ventilation_angle"] = 180
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=out_of_bounds_payload, schema=schema)


def test_command_and_ack_schemas() -> None:
    """Verify command dispatch and command ack schemas."""
    cmd_schema = load_json(SCHEMAS_DIR / "command.schema.json")
    ack_schema = load_json(SCHEMAS_DIR / "command_ack.schema.json")

    valid_cmd = {
        "command_id": "CMD_101",
        "type": "SET_VENTILATION_ANGLE",
        "target_angle": 90,
        "created_at": "2026-11-14T10:00:00Z",
        "status": "PENDING",
    }
    jsonschema.validate(instance=valid_cmd, schema=cmd_schema)

    valid_ack = {
        "command_id": "CMD_101",
        "applied_angle": 90,
        "status": "ACKNOWLEDGED",
        "acked_at": "2026-11-14T10:00:05Z",
    }
    jsonschema.validate(instance=valid_ack, schema=ack_schema)
