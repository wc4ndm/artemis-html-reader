"""Project configuration loaded from TOML (Python 3.11+)."""
from __future__ import annotations
from pathlib import Path
import tomllib

def require(condition, message):
    if not condition: raise ValueError(message)

def load_config(path: str | Path) -> dict:
    path = Path(path)
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    require(isinstance(raw.get("title"), str) and raw["title"].strip(), "Config title must be a non-empty string")
    language = raw.get("language", "zh")
    require(isinstance(language, str) and language.strip(), "Config language must be a non-empty string")
    volumes = raw.get("volumes")
    require(isinstance(volumes, list) and volumes, "Config requires at least one [[volumes]] table")
    seen = set()
    normalized = []
    for number, volume in enumerate(volumes, 1):
        require(isinstance(volume, dict), f"Volume {number} must be a table")
        title = volume.get("title", f"Volume {number}")
        chapters = volume.get("chapters")
        require(isinstance(title, str) and title.strip(), f"Volume {number} has an invalid title")
        require(isinstance(chapters, list) and chapters, f"Volume {number} needs a non-empty chapters array")
        for file in chapters:
            require(isinstance(file, str) and file.endswith(".ast") and Path(file).name == file and "\\" not in file and ":" not in file and "\x00" not in file, f"Invalid chapter filename: {file!r}")
            require(file not in seen, f"Chapter configured twice: {file}")
            seen.add(file)
        normalized.append({"number": number, "title": title, "chapters": chapters})
    return {"title": raw["title"].strip(), "language": language, "volumes": normalized}
