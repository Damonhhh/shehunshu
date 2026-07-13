import json
import os
from pathlib import Path
from typing import Any


REQUIRED_KEYS = {
    "temp_root",
    "ffmpeg",
    "ffprobe",
    "asr_python",
    "model",
    "codex_skills_root",
}


def default_local_profile() -> Path:
    if "SHEHUNSHU_PROFILE" in os.environ:
        return Path(os.environ["SHEHUNSHU_PROFILE"]).expanduser()
    return Path.home() / ".config" / "shehunshu" / "profile.json"


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as profile_file:
        profile: Any = json.load(profile_file)
    if not isinstance(profile, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return profile


def load_profile(
    example_path: Path,
    local_path: Path | None = None,
) -> dict[str, Any]:
    profile = _read_json(example_path)
    profile.update(_read_json(local_path or default_local_profile()))

    missing = sorted(REQUIRED_KEYS.difference(profile))
    if missing:
        raise ValueError(f"missing required profile keys: {', '.join(missing)}")

    for key in sorted(REQUIRED_KEYS):
        value = profile[key]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"profile key '{key}' must be a non-empty string")
    return profile
