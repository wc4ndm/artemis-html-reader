"""Small, dependency-free parser for the textual Artemis AST representation."""
from __future__ import annotations
from pathlib import Path
import json
import re

class Atom:
    """An unquoted scalar whose meaning is defined by the containing command."""
    __slots__ = ("text",)
    def __init__(self, text: str): self.text = text
    def __repr__(self): return f"Atom({self.text!r})"

class Entry:
    __slots__ = ("key", "value", "keyed", "bracketed")
    def __init__(self, key, value, keyed: bool, bracketed: bool = False):
        self.key, self.value, self.keyed, self.bracketed = key, value, keyed, bracketed

class Node:
    __slots__ = ("items",)
    def __init__(self, items=None): self.items = items or []
    def get(self, key, default=None):
        for item in self.items:
            if item.keyed and item.key == key: return item.value
        return default
    def positional(self): return [item.value for item in self.items if not item.keyed]
    def fields(self): return [item for item in self.items if item.keyed]
    def command(self):
        values = self.positional()
        return values[0] if values and isinstance(values[0], str) else None

_DELIMS = set("{},=[]")
_INTEGER = re.compile(r"^-?\d+$")

def lex(source: str):
    tokens = []
    i, line = 0, 1
    while i < len(source):
        char = source[i]
        if char.isspace():
            if char == "\n": line += 1
            i += 1
            continue
        start, token_line = i, line
        if char in _DELIMS:
            tokens.append((char, char, token_line)); i += 1; continue
        if char == '"':
            i += 1
            escaped = False
            while i < len(source):
                current = source[i]
                if current == "\n": line += 1
                if escaped: escaped = False
                elif current == "\\": escaped = True
                elif current == '"':
                    i += 1
                    break
                i += 1
            else: raise ValueError(f"Unterminated string at line {token_line}")
            raw = source[start:i]
            try: value = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Bad string at line {token_line}: {exc}") from exc
            tokens.append(("string", value, token_line)); continue
        while i < len(source) and not source[i].isspace() and source[i] not in _DELIMS: i += 1
        if i == start: raise ValueError(f"Unexpected character at line {token_line}")
        tokens.append(("atom", source[start:i], token_line))
    tokens.append(("eof", None, line))
    return tokens

class Parser:
    def __init__(self, source: str): self.tokens, self.pos = lex(source), 0
    @property
    def current(self): return self.tokens[self.pos]
    def advance(self):
        token = self.current; self.pos += 1; return token
    def expect(self, kind):
        token = self.advance()
        if token[0] != kind: raise ValueError(f"Expected {kind}, got {token}")
        return token
    def value(self):
        token = self.advance()
        if token[0] == "{": return self.node()
        if token[0] == "string": return token[1]
        if token[0] == "atom": return Atom(token[1])
        raise ValueError(f"Expected value, got {token}")
    def key(self):
        token = self.advance()
        if token[0] not in ("string", "atom"): raise ValueError(f"Expected key, got {token}")
        text = str(token[1])
        return int(text) if _INTEGER.fullmatch(text) else text
    def entries(self, terminator):
        result = []
        while True:
            kind = self.current[0]
            if terminator is None and kind == "eof": return result
            if terminator is not None and kind == terminator:
                self.advance(); return result
            if kind == ",": self.advance(); continue
            if kind == "eof": raise ValueError("Unexpected EOF inside block")
            if kind == "[":
                self.advance(); key = self.key(); self.expect("]"); self.expect("=")
                result.append(Entry(key, self.value(), True, True)); continue
            if kind in ("string", "atom") and self.tokens[self.pos + 1][0] == "=":
                key = self.key(); self.advance()
                result.append(Entry(key, self.value(), True)); continue
            result.append(Entry(None, self.value(), False))
    def node(self): return Node(self.entries("}"))
    def root(self): return Node(self.entries(None))

def parse_text(source: str) -> Node: return Parser(source).root()
def parse_file(path: str | Path) -> Node:
    return parse_text(Path(path).read_text(encoding="utf-8-sig", errors="strict"))
def atom_text(value): return value.text if isinstance(value, Atom) else None
def atom_int(value):
    if isinstance(value, Atom) and _INTEGER.fullmatch(value.text): return int(value.text)
    return None
