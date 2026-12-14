"""Build and verify standalone reader HTML files."""
from __future__ import annotations
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from importlib import resources
from pathlib import Path
import argparse
import base64
import hashlib
import json
import re
import subprocess
import tempfile

from .corpus import build_corpus, require
from .images import load_whitelist

MARKER = '<script id="reader-data" type="application/json">'

def build_payload(ast_dir: Path, config: dict, whitelist: Path | None = None) -> dict:
    corpus = build_corpus(ast_dir, config)
    images, occurrences, status = load_whitelist(whitelist, corpus)
    return {"format": "artemis-offline-reader-v1", "title": config["title"],
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "meta": {**corpus["meta"], "imageMode": status["mode"], "finalReady": status["final_ready"],
                     "imageCount": status["image_count"], "imageOccurrenceCount": status["occurrence_count"]},
            "volumes": corpus["volumes"], "chapters": corpus["chapters"],
            "images": images, "occurrences": occurrences}

def _template() -> str:
    return resources.files("artemis_reader").joinpath("templates/reader.html").read_text(encoding="utf-8")

def render_html(payload: dict, language: str = "zh") -> str:
    from html import escape
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # A script element uses raw-text parsing even with type=application/json.
    # Emit literal JSON escapes, not Python Unicode escapes that decode to
    # the original characters and allow a closing script tag in the data.
    data = data.replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e")
    data = data.replace("\u2028", r"\u2028").replace("\u2029", r"\u2029")
    replacements = {
        "__READER_DATA__": data,
        "__TITLE__": escape(payload["title"]),
        "__LANGUAGE__": escape(language, quote=True),
    }
    # Substitute only original template tokens; never rewrite inserted data.
    return re.sub(r"__READER_DATA__|__TITLE__|__LANGUAGE__",
                  lambda match: replacements[match.group(0)], _template())

def write_reader(ast_dir: Path, config: dict, whitelist: Path | None, output: Path) -> dict:
    payload = build_payload(ast_dir, config, whitelist)
    text = render_html(payload, config.get("language", "zh"))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8", newline="\n")
    reread = output.read_text(encoding="utf-8", errors="strict")
    start = reread.index(MARKER) + len(MARKER)
    end = reread.index("</script>", start)
    require(json.loads(reread[start:end]) == payload, "HTML payload changed during write/read")
    return {"output": str(output), "bytes": output.stat().st_size, **payload["meta"]}

class AuditHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags, self.external, self.csp = Counter(), [], []
    def handle_starttag(self, tag, attrs):
        self.tags[tag] += 1
        values = dict(attrs)
        if tag == "meta" and values.get("http-equiv", "").lower() == "content-security-policy":
            self.csp.append(values.get("content", ""))
        for key in ("src", "href", "poster", "action"):
            value = values.get(key)
            if value is None or value.startswith("#"): continue
            if tag == "img" and value.startswith("data:image/"): continue
            self.external.append((tag, key, value))

def verify_reader(ast_dir: Path, config: dict, whitelist: Path | None, html_path: Path,
                  report_path: Path | None = None, node: Path | None = None) -> dict:
    checks, issues, details = {}, [], {}
    def check(name, condition, detail=None):
        checks[name] = bool(condition)
        if not condition: issues.append(name + (f": {detail}" if detail is not None else ""))
    payload = None
    try:
        raw = html_path.read_bytes()
        text = raw.decode("utf-8", errors="strict")
        details["html_bytes"] = len(raw)
        details["html_sha256"] = hashlib.sha256(raw).hexdigest()
        check("html-utf8", True)
        check("single-reader-data-script", text.count(MARKER) == 1)
        start = text.index(MARKER) + len(MARKER)
        payload = json.loads(text[start:text.index("</script>", start)])
        check("payload-format", payload.get("format") == "artemis-offline-reader-v1")
        parser = AuditHTML(); parser.feed(text)
        check("no-external-resource-attributes", not parser.external, parser.external[:10])
        check("two-inline-scripts", parser.tags["script"] == 2, parser.tags["script"])
        check("no-external-link-or-frame", parser.tags["link"] == 0 and parser.tags["iframe"] == 0 and parser.tags["object"] == 0)
        check("csp-present", len(parser.csp) == 1)
        if parser.csp:
            csp = parser.csp[0]
            check("csp-no-network", "default-src 'none'" in csp and "connect-src 'none'" in csp and "img-src data:" in csp, csp)
        scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", text, re.S)
        code = scripts[-1] if scripts else ""
        for token in ("fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "navigator.sendBeacon", "import("):
            check("offline-code-no-" + token, token not in code)
        check("responsive-css", "@media(max-width:760px)" in text and "@media(max-width:1050px)" in text)
        check("dark-mode-css", ":root[data-theme=dark]" in text)
        if node:
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".js", delete=False) as handle:
                    handle.write(code); temporary = Path(handle.name)
                result = subprocess.run([str(node), "--check", str(temporary)], capture_output=True, text=True, timeout=60)
                check("inline-javascript-syntax", result.returncode == 0, (result.stdout + result.stderr).strip())
            except Exception as exc: check("inline-javascript-syntax", False, repr(exc))
            finally:
                if temporary and temporary.exists(): temporary.unlink()
    except Exception as exc:
        check("html-readable-and-parseable", False, repr(exc))
        text = ""
    if payload is not None:
        try:
            expected = build_payload(ast_dir, config, whitelist)
            details["expected_generated_at_ignored"] = True
            expected["generatedAt"] = payload.get("generatedAt")
            check("exact-source-payload-equality", payload == expected)
            # Reject altered executable code and markup even if the embedded
            # payload and the heuristic offline checks still look correct.
            check("exact-rendered-html-equality", text == render_html(expected, config.get("language", "zh")))
            embedded = [record for chapter in payload["chapters"] for record in chapter["records"]]
            check("dynamic-record-count", len(embedded) == payload["meta"]["recordCount"])
            options = sum(len(record.get("options", [])) for record in embedded)
            check("dynamic-option-count", options == payload["meta"]["optionCount"])
            check("dynamic-chapter-count", len(payload["chapters"]) == payload["meta"]["chapterCount"])
            check("dynamic-volume-count", len(payload["volumes"]) == payload["meta"]["volumeCount"])
            check("image-occurrence-count", len(payload["occurrences"]) == payload["meta"]["imageOccurrenceCount"])
            uris = re.findall(r"data:image/(?:png|jpeg|webp);base64,[A-Za-z0-9+/=]+", text)
            check("embedded-image-count", len(uris) == len(payload["images"]) == payload["meta"]["imageCount"], len(uris))
            check("embedded-image-uris-consistent", set(uris) == {image["dataUri"] for image in payload["images"].values()})
            check("text-only-mode-consistent", payload["meta"]["imageMode"] != "text-only" or not payload["images"])
        except Exception as exc: check("source-rebuild-and-image-validation", False, repr(exc))
    result = {"passed": not issues, "final_ready": bool(not issues and payload and payload["meta"]["finalReady"]),
              "status": "passed" if not issues else "failed", "issues": issues,
              "checks_total": len(checks), "checks_passed": sum(checks.values()), "details": details, "checks": checks}
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result
