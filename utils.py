import json
import os
import re
from typing import Any, Dict, List

# Reasonable email validation for common addresses.
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def ensure_app_directories(base_dir: str) -> Dict[str, str]:
    target_base_dir = base_dir
    logs_dir = os.path.join(target_base_dir, "logs")

    try:
        os.makedirs(logs_dir, exist_ok=True)
    except PermissionError:
        fallback_root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        target_base_dir = os.path.join(fallback_root, "RecruitersColdEmailSender")
        logs_dir = os.path.join(target_base_dir, "logs")
        os.makedirs(logs_dir, exist_ok=True)

    return {
        "logs_dir": logs_dir,
        "log_file": os.path.join(logs_dir, "email_logs.txt"),
        "config_file": os.path.join(target_base_dir, "config.json"),
    }


def validate_email(email: str) -> bool:
    return bool(EMAIL_REGEX.match(email.strip()))


def parse_recipient_emails(raw_text: str) -> List[str]:
    normalized = raw_text.replace("\n", ",").replace(";", ",")
    items = [item.strip() for item in normalized.split(",")]
    return [item for item in items if item]


def _default_config() -> Dict[str, Any]:
    return {
        "sender_name": "",
        "sender_email": "",
        "app_password": "",
        "subject": "",
        "body": "",
        "last_template": "",
        "templates": {},
    }


def _normalize_template(raw_template: Any) -> Dict[str, str]:
    if not isinstance(raw_template, dict):
        return {
            "sender_name": "",
            "sender_email": "",
            "app_password": "",
            "subject": "",
            "body": "",
        }

    return {
        "sender_name": str(raw_template.get("sender_name", "")),
        "sender_email": str(raw_template.get("sender_email", "")),
        "app_password": str(raw_template.get("app_password", "")),
        "subject": str(raw_template.get("subject", "")),
        "body": str(raw_template.get("body", "")),
    }


def _migrate_legacy_config(raw_data: Any) -> Dict[str, Any]:
    default_data = _default_config()
    if not isinstance(raw_data, dict):
        return default_data

    sender_name = str(raw_data.get("sender_name", ""))
    sender_email = str(raw_data.get("sender_email", ""))
    app_password = str(raw_data.get("app_password", ""))
    subject = str(raw_data.get("subject", ""))
    body = str(raw_data.get("body", ""))
    last_template = str(raw_data.get("last_template", ""))

    templates: Dict[str, Dict[str, str]] = {}
    raw_templates = raw_data.get("templates", {})
    if isinstance(raw_templates, dict):
        for name, template_data in raw_templates.items():
            clean_name = str(name).strip()
            if clean_name:
                templates[clean_name] = _normalize_template(template_data)

    if not templates and (sender_name or sender_email or app_password or subject or body):
        templates["Default"] = {
            "sender_name": sender_name,
            "sender_email": sender_email,
            "app_password": app_password,
            "subject": subject,
            "body": body,
        }
        if not last_template:
            last_template = "Default"

    if not last_template and templates:
        last_template = sorted(templates.keys(), key=str.lower)[0]

    return {
        "sender_name": sender_name,
        "sender_email": sender_email,
        "app_password": app_password,
        "subject": subject,
        "body": body,
        "last_template": last_template,
        "templates": templates,
    }


def load_config(config_path: str) -> Dict[str, Any]:
    default_data = _default_config()

    if not os.path.exists(config_path):
        return default_data

    try:
        with open(config_path, "r", encoding="utf-8") as file:
            data = json.load(file)
            return _migrate_legacy_config(data)
    except (json.JSONDecodeError, OSError):
        return default_data


def save_config(config_path: str, config_data: Dict[str, Any]) -> None:
    clean_data = _migrate_legacy_config(config_data)

    payload = {
        "sender_name": clean_data.get("sender_name", ""),
        "sender_email": clean_data.get("sender_email", ""),
        "app_password": clean_data.get("app_password", ""),
        "subject": clean_data.get("subject", ""),
        "body": clean_data.get("body", ""),
        "last_template": clean_data.get("last_template", ""),
        "templates": clean_data.get("templates", {}),
    }

    with open(config_path, "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)
