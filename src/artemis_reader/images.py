"""Image occurrence inventory and explicit, hash-checked whitelist embedding."""
from __future__ import annotations
from pathlib import Path
import base64
import hashlib
import json

from .corpus import raw_command, require

def inventory_images(corpus: dict) -> dict:
    grouped = {}
    for chapter in corpus["chapters"]:
        file = chapter["file"]
        navigation = corpus["files"][file]
        for block in navigation["blocks"]:
            for index, raw in enumerate(block["commands"]):
                name, fields = raw_command(raw)
                resource = fields.get("file")
                if name != "bg" or not isinstance(resource, str) or not resource: continue
                ast_path = fields.get("path")
                key = (resource, ast_path)
                if key not in grouped:
                    grouped[key] = {"id": f"image_{len(grouped) + 1:04d}", "resource": resource,
                                    "ast_path": ast_path, "occurrences": []}
                grouped[key]["occurrences"].append({"file": file, "block": block["block"], "command_index": index})
    return {"format": "artemis-image-inventory-v1", "note": "Candidates only. Review images manually before creating a whitelist.",
            "candidates": list(grouped.values())}

def _resolve(value, whitelist: Path) -> Path:
    require(isinstance(value, str) and value and not value.lower().startswith(("http:", "https:")),
            f"Image path must be local: {value!r}")
    path = Path(value)
    candidates = [path] if path.is_absolute() else [whitelist.parent / path]
    for candidate in candidates:
        if candidate.is_file(): return candidate.resolve()
    raise FileNotFoundError(f"Whitelist image not found: {value}")

def _mime(path: Path, data: bytes) -> str:
    by_extension = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
    extension = by_extension.get(path.suffix.lower())
    if data.startswith(b"\x89PNG\r\n\x1a\n"): actual = "image/png"
    elif data.startswith(b"\xff\xd8\xff"): actual = "image/jpeg"
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP": actual = "image/webp"
    else: actual = None
    require(extension is not None and extension == actual, f"Image extension and magic bytes differ: {path}")
    return extension

def load_whitelist(value: str | Path | None, corpus: dict):
    if value is None:
        return {}, [], {"mode": "text-only", "final_ready": True, "image_count": 0, "occurrence_count": 0}
    whitelist = Path(value)
    raw = json.loads(whitelist.read_text(encoding="utf-8"))
    require(isinstance(raw, dict) and isinstance(raw.get("images"), list), "Whitelist must be an object with images[]")
    images, occurrences, seen_ids, seen_occurrences = {}, [], set(), set()
    chapter_map = {chapter["file"]: chapter for chapter in corpus["chapters"]}
    for item in raw["images"]:
        require(isinstance(item, dict), "Whitelist entries must be objects")
        image_id, resource = item.get("id"), item.get("resource")
        require(isinstance(image_id, str) and image_id and image_id not in seen_ids, f"Invalid or duplicate image id: {image_id!r}")
        require(isinstance(resource, str) and resource, f"Image {image_id} missing resource")
        seen_ids.add(image_id)
        image_path = _resolve(item.get("path"), whitelist)
        data = image_path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        require(digest == str(item.get("sha256", "")).lower(), f"Image SHA-256 mismatch: {image_id}")
        mime = _mime(image_path, data)
        caption = item.get("caption") or resource
        require(isinstance(caption, str), f"Image caption must be a string: {image_id}")
        images[image_id] = {"id": image_id, "resource": resource, "caption": caption, "sha256": digest,
                            "mime": mime, "dataUri": f"data:{mime};base64," + base64.b64encode(data).decode("ascii")}
        entries = item.get("occurrences")
        require(isinstance(entries, list) and entries, f"Image has no occurrences: {image_id}")
        for occurrence in entries:
            require(isinstance(occurrence, dict), f"Image occurrence must be an object: {image_id}")
            file, block, index = occurrence.get("file"), occurrence.get("block"), occurrence.get("command_index")
            require(isinstance(file, str) and file in chapter_map, f"Image occurrence is not a configured chapter: {file!r}")
            require(type(block) is int and type(index) is int, "Image block/command_index must be integers")
            navigation = corpus["files"][file]
            require(1 <= block <= navigation["ast_block_count"], f"Image block out of range: {file}#{block}")
            commands = navigation["blocks"][block - 1]["commands"]
            require(0 <= index < len(commands), f"Image command index out of range: {file}#{block}/{index}")
            name, fields = raw_command(commands[index])
            require(name == "bg" and fields.get("file") == resource,
                    f"Image occurrence command/resource mismatch: {file}#{block}/{index}")
            if item.get("ast_path") is not None:
                require(fields.get("path") == item["ast_path"], f"Image AST path mismatch: {image_id}")
            key = (file, block, index)
            require(key not in seen_occurrences, f"Duplicate image occurrence: {key}")
            seen_occurrences.add(key)
            occurrences.append({"id": image_id, "file": file, "block": block, "command_index": index})
    return images, occurrences, {"mode": "whitelist", "final_ready": True,
                                 "image_count": len(images), "occurrence_count": len(occurrences)}
