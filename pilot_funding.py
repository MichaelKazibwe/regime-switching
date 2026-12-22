"""Private, revision-bound cash-only research previews and immutable receipts."""

from datetime import datetime, timezone
from decimal import Decimal
import re

from global_mandate_research import funded_research_plan
from strategy_integrity import fingerprint, strict_json
from strategy_receipts import atomic_json


def preview(inputs):
    required = {"mandate", "multi_goal", "as_of", "cash_accounts", "obligations", "settlement_buffer_days"}
    if not isinstance(inputs, dict) or set(inputs) - {"name", "tags", "editor", "profile"} != required:
        raise ValueError("Complete cash-only funding inputs required")
    if "name" in inputs:
        name = inputs["name"]
        if not isinstance(name, str) or not name.strip() or len(name) > 80 or not name.isprintable():
            raise ValueError("Invalid plan name")
    if "profile" in inputs:
        profile = inputs["profile"]
        if (not inputs.get("name") or not isinstance(profile, dict)
                or set(profile) != {"objective", "horizon_months", "base_currency", "loss_limit_bps"}
                or profile["objective"] not in ("liquidity", "preservation", "income", "growth", "balanced")
                or profile["base_currency"] not in ("USD", "EUR", "GBP", "UGX")
                or type(profile["horizon_months"]) is not int or profile["horizon_months"] < 1
                or type(profile["loss_limit_bps"]) is not int or not 0 <= profile["loss_limit_bps"] <= 10000):
            raise ValueError("Invalid research profile")
    tags = inputs.get("tags", [])
    if (not isinstance(tags, list) or len(tags) > 8 or any(
            not isinstance(tag, str) or not tag or tag.strip() != tag or len(tag) > 32
            or not tag.isprintable() or "," in tag for tag in tags)
            or len({tag.casefold() for tag in tags}) != len(tags)):
        raise ValueError("Use up to eight distinct tags of 1–32 characters")
    if "editor" in inputs and not isinstance(inputs["editor"], dict):
        raise ValueError("Invalid allocation editor")
    accounts = inputs["cash_accounts"]
    if not isinstance(accounts, dict) or not accounts or not isinstance(inputs["obligations"], list):
        raise ValueError("Accounts and dated payments required")
    for code, account in accounts.items():
        if not isinstance(account, dict) or set(account) != {"opening_cash", "reserve"}:
            raise ValueError("Enter balance and reserve")
        for value in account.values():
            check_amount(code, value)
    for row in inputs["obligations"]:
        if not isinstance(row, dict) or set(row) != {"currency", "due", "amount"}:
            raise ValueError("Complete dated payment required")
        check_amount(row["currency"], row["amount"])
    plan = funded_research_plan(editor=inputs.get("editor"), **{key: inputs[key] for key in required})
    for code, amounts in plan["allocations"].items():
        unit = Decimal(1 if code == "UGX" else "0.01")
        exact = {key: Decimal(value) / unit for key, value in amounts.items()}
        rounded = {key: int(value) for key, value in exact.items()}
        remainder = int(sum(exact.values())) - sum(rounded.values())
        for key in sorted(exact, key=lambda key: rounded[key] - exact[key])[:remainder]:
            rounded[key] += 1
        if "editor" in inputs:
            total = sum(rounded.values())
            for key, row in inputs["editor"]["rows"].items():
                if not row["min"] * total <= rounded[key] * 10000 <= row["max"] * total:
                    raise ValueError(f"{code} rounding violates {key} bounds. Change capital or review limits.")
        plan["allocations"][code] = {key: str(unit * value) for key, value in rounded.items()}
    content = {"inputs": inputs, "plan": plan, "mode": "ENTERED_CASH_ONLY", "schema_version": 1,
               "execution_enabled": False, "promotion_enabled": False}
    return {**content, "revision": fingerprint(content)}


def check_amount(code, value):
    if code not in ("USD", "EUR", "GBP", "UGX") or type(value) not in (int, float) or not 0 <= value <= 1e12:
        raise ValueError("Unsupported currency or amount")
    factor = 1 if code == "UGX" else 100
    units = Decimal(str(value)) * factor
    if units != int(units):
        raise ValueError("Invalid currency precision")


def funding_request(directory, body):
    if not isinstance(body, dict):
        raise ValueError("Funding request must be an object")
    action = body.get("action")
    if body == {"action": "list"}:
        records = []
        unavailable = 0
        for item in directory.glob("*.json"):
            try:
                record = funding_request(directory, {"action": "open", "revision": item.stem})
                inputs = record["inputs"]
                records.append(dict(name=inputs.get("name", inputs["mandate"]), revision=item.stem, tags=inputs.get("tags", []),
                                    saved_at=record["saved_at"], as_of=inputs["as_of"]))
            except (ValueError, KeyError, TypeError, OSError):
                unavailable += 1
        records.sort(key=lambda row: row["saved_at"], reverse=True)
        return dict(records=records, unavailable=unavailable, execution_enabled=False, promotion_enabled=False)
    if action == "preview" and set(body) == {"action", "inputs"}:
        return preview(body["inputs"])
    revision = body.get("revision")
    if not isinstance(revision, str) or not re.fullmatch("[0-9a-f]{64}", revision):
        raise ValueError("Preview required")
    path = directory / (revision + ".json")
    if action == "save" and set(body) == {"action", "revision", "inputs"}:
        result = preview(body["inputs"])
        if result["revision"] != revision:
            raise ValueError("Preview changed")
        try:
            atomic_json(path, {**result, "saved_at": datetime.now(timezone.utc).isoformat()}, exclusive=True)
        except FileExistsError:
            pass
    elif action != "open" or set(body) != {"action", "revision"}:
        raise ValueError("Unknown funding action")
    if not path.is_file() or path.is_symlink():
        raise ValueError("Unknown funding record")
    record = strict_json(path)
    expected = {"revision", "saved_at", "inputs", "plan", "mode", "schema_version",
                "execution_enabled", "promotion_enabled"}
    if (not isinstance(record, dict) or set(record) != expected
            or not isinstance(record["saved_at"], str)
            or not isinstance(record["inputs"], dict) or not isinstance(record["plan"], dict)
            or record["mode"] != "ENTERED_CASH_ONLY" or record["schema_version"] != 1
            or record["execution_enabled"] is not False or record["promotion_enabled"] is not False):
        raise ValueError("Invalid funding receipt")
    saved_at = datetime.fromisoformat(record["saved_at"])
    if saved_at.tzinfo is None or saved_at.utcoffset() != timezone.utc.utcoffset(None):
        raise ValueError("UTC save timestamp required")
    if record["revision"] != revision or fingerprint({
        key: value for key, value in record.items() if key not in {"revision", "saved_at"}
    }) != revision:
        raise ValueError("Funding receipt changed")
    return record
