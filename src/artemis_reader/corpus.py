"""Convert parsed Artemis scripts into an ordered, validated reader IR."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import hashlib
import json
import re

from .ast import Atom, Node, atom_int, atom_text, parse_file

def require(condition, message):
    if not condition: raise ValueError(message)

def plain(value):
    if isinstance(value, Atom): return {"atom": value.text}
    if isinstance(value, Node):
        items = []
        for entry in value.items:
            item = {"value": plain(entry.value)}
            if entry.keyed: item.update(key=entry.key, bracketed=bool(entry.bracketed))
            else: item["positional"] = True
            items.append(item)
        return {"table": items}
    return value

def command_name(node): return node.command() if isinstance(node, Node) else None
def raw_attr(node, name): return node.get(name) if isinstance(node, Node) else None
def text_attr(node, name):
    value = raw_attr(node, name)
    return value if isinstance(value, str) else atom_text(value)
def int_attr(node, name): return atom_int(raw_attr(node, name))
def raw_command(raw):
    entries = raw.get("table", [])
    positional = [entry.get("value") for entry in entries if entry.get("positional")]
    fields = {str(entry.get("key")): entry.get("value") for entry in entries if "key" in entry}
    fields = {key: value["atom"] if isinstance(value, dict) and set(value) == {"atom"} else value
              for key, value in fields.items()}
    return (positional[0] if positional and isinstance(positional[0], str) else None), fields

def language_index(block):
    lang = text_attr(block, "lang")
    if lang is None: return None
    match = re.fullmatch(r"lang_(\d+)", lang)
    require(match is not None, f"Unexpected lang identifier: {lang}")
    return int(match.group(1))

def event_stream(ja):
    outer = ja.positional()
    require(len(outer) == 1 and isinstance(outer[0], Node), "Narrative ja needs one outer stream table")
    sequence = outer[0].positional()
    events = []
    index = 0
    while index < len(sequence):
        item = sequence[index]
        if isinstance(item, str):
            events.append({"type": "text", "value": item}); index += 1; continue
        require(isinstance(item, Node), f"Unexpected narrative token: {item!r}")
        name = command_name(item)
        if name in ("rt2", "nrt"):
            events.append({"type": name}); index += 1; continue
        if name == "ruby":
            reading = text_attr(item, "text")
            require(reading is not None, "ruby open missing reading attribute")
            require(index + 2 < len(sequence) and isinstance(sequence[index + 1], str), "Malformed ruby group")
            require(isinstance(sequence[index + 2], Node) and command_name(sequence[index + 2]) == "/ruby", "Malformed ruby group")
            base = sequence[index + 1]
            require(bool(base), "Ruby base unexpectedly empty")
            events.append({"type": "ruby", "reading": reading, "base": base}); index += 3; continue
        raise ValueError(f"Unknown narrative control token: {name}")
    return events

def story_file(path: Path) -> dict:
    root = parse_file(path)
    ast = root.get("ast")
    require(isinstance(ast, Node), f"Missing root ast in {path.name}")
    blocks = [entry.value for entry in ast.items if not entry.keyed]
    require(all(isinstance(block, Node) for block in blocks), f"Non-table AST block in {path.name}")
    text, labels = ast.get("text"), ast.get("label")
    if not isinstance(text, Node): text = Node()
    if not isinstance(labels, Node): labels = Node()
    record_nodes = {}
    for entry in text.fields():
        require(isinstance(entry.key, int), f"Non-numeric text key in {path.name}")
        require(entry.key not in record_nodes, f"Duplicate text id in {path.name}: {entry.key}")
        require(isinstance(entry.value, Node), f"Text entry is not a table in {path.name}")
        record_nodes[entry.key] = entry.value
    normalized, titles = [], []
    for number, block in enumerate(blocks, 1):
        lang = language_index(block)
        commands = [value for value in block.positional() if isinstance(value, Node)]
        for command in commands:
            if command_name(command) == "savetitle":
                titles.append({"block": number, "text": text_attr(command, "text")})
        normalized.append({
            "block": number, "lang_index": lang,
            "commands": [plain(command) for command in commands],
            "fields": [{"key": entry.key, "value": plain(entry.value)} for entry in block.fields()],
        })
    records = []
    for text_id, record_node in sorted(record_nodes.items()):
        require(1 <= text_id <= len(blocks), f"Text id out of AST range: {path.name}#{text_id}")
        block = blocks[text_id - 1]
        lang = language_index(block)
        require(lang is None or lang + 1 == text_id, f"text/lang alignment error: {path.name}#{text_id}")
        keys = {entry.key for entry in record_node.fields()}
        require(keys.issubset({"vo", "name", "pagebreak", "ja", "select"}), f"Unsupported text fields in {path.name}: {keys}")
        speaker_node = record_node.get("name")
        speaker = text_attr(speaker_node, "name") if isinstance(speaker_node, Node) else None
        voices = []
        voice_node = record_node.get("vo")
        if isinstance(voice_node, Node):
            for voice in voice_node.positional():
                if isinstance(voice, Node): voices.append({"file": text_attr(voice, "file"), "channel": text_attr(voice, "ch")})
        pagebreak = atom_text(record_node.get("pagebreak")) == "true"
        common = {"file": path.name, "text_id": text_id, "block": text_id, "lang_index": lang,
                  "speaker": speaker, "voices": voices, "pagebreak": pagebreak,
                  "titles": [title for title in titles if title["block"] == text_id]}
        select = record_node.get("select")
        if isinstance(select, Node):
            ja = select.get("ja")
            require(isinstance(ja, Node), f"Select record missing select.ja in {path.name}")
            options = ja.positional()
            require(all(isinstance(option, str) for option in options), f"Non-string select option in {path.name}")
            labelled, system = [], []
            for command in block.positional():
                if isinstance(command, Node) and command_name(command) == "select":
                    (system if text_attr(command, "mode") == "sys" else labelled).append(command)
            require(len(options) == len(labelled) and len(system) <= 1,
                    f"Select binding mismatch in {path.name}#{text_id}")
            choices = []
            for index, (option, command) in enumerate(zip(options, labelled), 1):
                choices.append({"index": index, "text": option, "label": text_attr(command, "label"),
                                "cond": text_attr(command, "cond"), "command": plain(command)})
            records.append({**common, "kind": "select", "options": choices})
        else:
            ja = record_node.get("ja")
            require(isinstance(ja, Node), f"Text record has neither ja nor select: {path.name}#{text_id}")
            records.append({**common, "kind": "narrative", "events": event_stream(ja)})
    label_map, label_list = {}, []
    for entry in labels.fields():
        require(isinstance(entry.value, Node), f"Invalid label definition in {path.name}")
        key = str(entry.key)
        require(key not in label_map, f"Duplicate label {key} in {path.name}")
        block, number = int_attr(entry.value, "block"), int_attr(entry.value, "label")
        require(block is not None and number is not None and 1 <= block <= len(blocks), f"Invalid label target in {path.name}: {key}")
        target = {"block": block, "label": number, "bracketed": bool(entry.bracketed)}
        label_map[key] = target
        label_list.append({"key": key, **target})
    for record in records:
        if record["kind"] != "select": continue
        for option in record["options"]:
            target = label_map.get(str(option["label"]))
            require(target is not None, f"Unresolved choice label {option['label']} in {path.name}")
            option["target"] = {"file": path.name, **target}
    navigation = {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                  "ast_block_count": len(blocks), "titles": titles, "blocks": normalized,
                  "labels": label_list, "text_record_ids": [record["text_id"] for record in records]}
    return {"path": path, "records": records, "navigation": navigation, "label_map": label_map}

def build_corpus(ast_dir: str | Path, config: dict) -> dict:
    ast_dir = Path(ast_dir)
    require(ast_dir.is_dir(), f"AST directory not found: {ast_dir}")
    paths = sorted(ast_dir.glob("*.ast"), key=lambda path: path.name.casefold())
    require(paths, f"No .ast files found in {ast_dir}")
    parsed = {path.name: story_file(path) for path in paths}
    chapters, volumes, records = [], [], []
    for volume in config["volumes"]:
        indices = []
        for file in volume["chapters"]:
            require(file in parsed, f"Configured chapter not found in AST directory: {file}")
            source = parsed[file]
            index = len(chapters)
            chapter_records = source["records"]
            chapters.append({"index": index, "file": file, "stem": Path(file).stem,
                             "blockCount": source["navigation"]["ast_block_count"],
                             "titles": source["navigation"]["titles"], "records": chapter_records,
                             "volume": volume["number"], "previous": index - 1 if index else None,
                             "next": None})
            if index: chapters[index - 1]["next"] = index
            indices.append(index)
            records.extend(chapter_records)
        volumes.append({"number": volume["number"], "title": volume["title"], "chapters": indices})
    chapter_map = {chapter["file"]: chapter for chapter in chapters}
    counts = Counter()
    for record in records:
        counts[record["kind"]] += 1
        counts["pagebreak"] += bool(record["pagebreak"])
        if record["kind"] == "select":
            require(record["options"], f"Empty select group: {record['file']}#{record['block']}")
            for option in record["options"]:
                counts["options"] += 1
                target = option["target"]
                require(target["file"] in chapter_map, f"Choice target is not a configured chapter: {target}")
                require(1 <= target["block"] <= chapter_map[target["file"]]["blockCount"], f"Choice target out of range: {target}")
        else:
            visible = False
            for event in record["events"]:
                counts[event["type"]] += 1
                if event["type"] == "text": visible |= bool(event["value"])
                elif event["type"] == "ruby": visible = True
            counts["control_only"] += not visible
    source = json.dumps({"config": config, "files": {name: item["navigation"]["sha256"] for name, item in sorted(parsed.items())}},
                        ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    fingerprint = hashlib.sha256(source).hexdigest()
    return {"chapters": chapters, "volumes": volumes, "records": records,
            "files": {name: item["navigation"] for name, item in parsed.items()},
            "meta": {"recordCount": len(records), "optionCount": counts["options"],
                     "selectGroups": counts["select"], "chapterCount": len(chapters),
                     "volumeCount": len(volumes), "sourceFileCount": len(parsed),
                     "sourceHash": fingerprint, "storageKey": "artemisReader." + fingerprint[:20]}}
