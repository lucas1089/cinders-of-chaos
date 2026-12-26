"""Reads a Lua data file as a tree of values that know their exact place in the text, and changes only those places.

A config stays as its author wrote it: comments, order, spacing and code are never rewritten. No Lua is run here.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Iterator, List, Optional, Tuple


class LuaError(ValueError):
    """The text is not Lua this reader understands, or a change does not fit."""


_TOKEN = re.compile(
    r"""(?P<space>\s+)
    |(?P<comment>--\[(?P<ce>=*)\[.*?\](?P=ce)\]|--[^\n]*)
    |(?P<long>\[(?P<le>=*)\[.*?\](?P=le)\])
    |(?P<str>"(?:\\(?:\r\n|.)|[^"\\\n])*"|'(?:\\(?:\r\n|.)|[^'\\\n])*')
    |(?P<num>0[xX][0-9a-fA-F]+(?:\.[0-9a-fA-F]*)?(?:[pP][+-]?\d+)?|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)
    |(?P<name>[A-Za-z_]\w*)
    |(?P<op>\.\.\.|\.\.|::|<<|>>|//|==|~=|<=|>=|[-+*/%^\#&~|<>=(){}\[\];:,.])""",
    re.X | re.S,
)
_WORDS = {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "goto", "if", "in", "local", "nil", "not", "or", "repeat", "return", "then", "true", "until", "while"}
_BINARY = {"+", "-", "*", "/", "%", "^", "..", "==", "~=", "<", ">", "<=", ">=", "and", "or", "//", "&", "|", "~", "<<", ">>"}
_NUMBER = re.compile(r"-?(?:0[xX][0-9a-fA-F]+|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)\Z")
_SUM = re.compile(r"[\d\s.+\-*/()]+\Z")
_ESC = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "\n": "\n"}
MAX_TEXT = 4 * 1024 * 1024


def unquote(raw: str) -> str:
    if raw[0] == "[":
        n = raw.index("[", 1) + 1
        body = raw[n:-n]
        return body[1:] if body.startswith("\n") else body

    def step(m: "re.Match[str]") -> str:
        s = m.group(1)
        if s[0].isdigit():
            return chr(0xDC00 + int(s)) if int(s) > 127 else chr(int(s))
        if s[0] == "x":
            v = int(s[1:], 16)
            return chr(0xDC00 + v) if v > 127 else chr(v)
        if s[0] == "z":
            return ""
        return _ESC.get(s, s)

    text = re.sub(r"\\(\d{1,3}|x[0-9a-fA-F]{2}|z\s*|.)", step, raw[1:-1], flags=re.S)
    return text.encode("utf-8", "surrogateescape").decode("utf-8", "replace") if any(0xDC80 <= ord(c) <= 0xDCFF for c in text) else text


def quote(value: str, mark: str = '"') -> str:
    body = value.replace("\\", "\\\\").replace(mark, "\\" + mark).replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t").replace("\0", "\\000")
    return mark + body + mark


class Node:
    """kind: num, str, bool, nil, sum (only numbers and signs), ref (a name the file gave a number), table, call (its arguments are the children) or code."""

    __slots__ = ("kind", "start", "end", "key", "keyed", "items", "value", "comment", "stop", "at", "head", "name")

    def __init__(self, kind: str, start: int, end: int) -> None:
        self.kind, self.start, self.end = kind, start, end
        self.key: str = ""
        self.keyed = False
        self.items: List["Node"] = []
        self.value: Any = None
        self.comment = ""
        self.stop = end  # where the field ends, its comma included
        self.head = start  # where the field starts, its key included
        self.at = ""  # the way from the root: "0/3/1"
        self.name = ""  # what a call calls

    def child(self, key: str) -> Optional["Node"]:
        return next((n for n in self.items if n.keyed and n.key == key), None)

    def walk(self) -> Iterator["Node"]:
        yield self
        for n in self.items:
            yield from n.walk()


class _Reader:
    def __init__(self, text: str) -> None:
        self.text = text
        self.toks: List[Tuple[str, str, int, int]] = []
        self.comments: List[Tuple[int, int]] = []
        pos = 0
        if text.startswith("#"):
            pos = text.find("\n") + 1 or len(text)
        while pos < len(text):
            m = _TOKEN.match(text, pos)
            if not m:
                raise LuaError(f"Linha {text.count(chr(10), 0, pos) + 1}: símbolo que não é Lua.")
            kind = m.lastgroup or ""
            if m.group("comment"):
                self.comments.append((m.start(), m.end()))
            elif not m.group("space"):
                kind = next(k for k in ("long", "str", "num", "name", "op") if m.group(k) is not None)
                word = m.group()
                if kind == "name" and word in _WORDS:
                    kind = "word"
                self.toks.append((kind, word, m.start(), m.end()))
            pos = m.end()
        self.toks.append(("eof", "", len(text), len(text)))
        self.i = 0

    # ---- small steps
    def peek(self, n: int = 0) -> str:
        t = self.toks[min(self.i + n, len(self.toks) - 1)]
        return t[1] if t[0] in ("op", "word") else ""

    def next(self) -> Tuple[str, str, int, int]:
        t = self.toks[self.i]
        self.i = min(self.i + 1, len(self.toks) - 1)
        return t

    def take(self, what: str) -> Tuple[str, str, int, int]:
        t = self.toks[self.i]
        if self.peek() != what:
            raise LuaError(f"Linha {self.line(t[2])}: esperava '{what}' e veio '{t[1] or 'o fim'}'.")
        return self.next()

    def maybe(self, what: str) -> bool:
        if self.peek() == what:
            self.next()
            return True
        return False

    def line(self, pos: int) -> int:
        return self.text.count("\n", 0, pos) + 1

    def name(self) -> str:
        t = self.next()
        if t[0] != "name":
            raise LuaError(f"Linha {self.line(t[2])}: esperava um nome.")
        return t[1]

    # ---- expressions
    def expr(self) -> Node:
        first = self.i
        n = self.one()
        while self.peek() in _BINARY:
            self.next()
            m = self.one()
            n = Node("code", n.start, m.end)
        if n.kind == "code":
            toks = self.toks[first:self.i]
            if all(t[0] == "num" or t[1] in ("+", "-", "*", "/", "(", ")") for t in toks):
                n.kind = "sum"
            elif all(t[0] == ("op" if i % 2 else "str") and (t[0] == "str" or t[1] == "..") for i, t in enumerate(toks)):
                n.kind = "str"  # a long text written in pieces
                n.value = "".join(unquote(t[1]) for t in toks)
                return n
            n.value = self.text[n.start:n.end]
        return n

    def one(self) -> Node:
        kind, word, a, b = self.toks[self.i]
        if word in ("-", "not", "#", "~") and kind in ("op", "word"):
            self.next()
            n = self.one()
            if word == "-" and n.kind == "num" and not self.text[n.start:n.end].startswith("-"):
                n.start, n.value = a, "-" + n.value
                if self.text[a + 1:a + 2].isspace():
                    return Node("code", a, n.end)
                n.head = a
                return n
            return Node("code", a, n.end)
        n = self.simple()
        if self.peek() == "^":
            self.next()
            m = self.one()
            n = Node("code", n.start, m.end)
        return n

    def simple(self) -> Node:
        kind, word, a, b = self.toks[self.i]
        if kind == "num":
            self.next()
            n = Node("num", a, b)
            n.value = word
            return n
        if kind in ("str", "long"):
            self.next()
            n = Node("str", a, b)
            n.value = unquote(word)
            return self.suffix(n)
        if word in ("true", "false", "nil") and kind == "word":
            self.next()
            n = Node("nil" if word == "nil" else "bool", a, b)
            n.value = word == "true"
            return n
        if word == "function" and kind == "word":
            self.next()
            end = self.body()
            return Node("code", a, end)
        if word == "..." and kind == "op":
            self.next()
            return Node("code", a, b)
        if word == "{" and kind == "op":
            return self.table()
        if word == "(" and kind == "op":
            self.next()
            self.expr()
            end = self.take(")")[3]
            return self.suffix(Node("code", a, end))
        if kind == "name":
            self.next()
            return self.suffix(Node("code", a, b))
        raise LuaError(f"Linha {self.line(a)}: esperava um valor e veio '{word or 'o fim'}'.")

    def suffix(self, n: Node) -> Node:
        while True:
            p = self.peek()
            kind = self.toks[self.i][0]
            if n.kind == "str" and p != ":":
                return n
            if p == ".":
                self.next()
                self.name()
                n = Node("code", n.start, self.toks[self.i - 1][3])
            elif p == "[":
                self.next()
                self.expr()
                n = Node("code", n.start, self.take("]")[3])
            elif p == ":" or p in ("(", "{") or kind in ("str", "long"):
                called = self.text[n.start:n.end]
                if p == ":":
                    self.next()
                    called += ":" + self.name()
                    p, kind = self.peek(), self.toks[self.i][0]
                m = Node("call", n.start, n.end)
                m.name = called
                if p == "(":
                    self.next()
                    while self.peek() != ")":
                        m.items.append(self.expr())
                        if not self.maybe(","):
                            break
                    m.end = self.take(")")[3]
                elif p == "{" or kind in ("str", "long"):
                    m.items.append(self.table() if p == "{" else self.simple_text())
                    m.end = m.items[-1].end
                else:
                    raise LuaError(f"Linha {self.line(n.start)}: chamada sem argumentos.")
                for q in m.items:
                    q.stop = q.end
                m.stop = m.end
                n = m
            else:
                return n

    def simple_text(self) -> Node:
        _, word, a, b = self.next()
        n = Node("str", a, b)
        n.value = unquote(word)
        return n

    def table(self) -> Node:
        a = self.take("{")[2]
        out = Node("table", a, a)
        place = 0
        while self.peek() != "}":
            t = self.toks[self.i]
            if t[0] == "name" and self.peek(1) == "=":
                self.i += 2
                n = self.expr()
                n.key, n.keyed = t[1], True
            elif self.peek() == "[":
                self.next()
                k = self.expr()
                self.take("]")
                self.take("=")
                n = self.expr()
                n.key, n.keyed = (str(k.value) if k.kind in ("str", "num") else self.text[k.start:k.end]), True
            else:
                place += 1
                n = self.expr()
                n.key = str(place)
            n.head = t[2]
            n.stop = n.end
            out.items.append(n)
            if self.peek() in (",", ";"):
                n.stop = self.next()[3]
            elif self.peek() != "}":
                raise LuaError(f"Linha {self.line(self.toks[self.i][2])}: falta uma vírgula ou uma chave.")
        out.end = out.stop = self.take("}")[3]
        return out

    # ---- statements: only what a data file gives names to is kept
    def body(self) -> int:
        self.take("(")
        while self.peek() != ")":
            self.next()
            if self.toks[self.i][0] == "eof":
                raise LuaError("Função sem fim.")
        self.next()
        self.block([])
        return self.take("end")[3]

    def block(self, out: List[Node]) -> None:
        while True:
            t = self.toks[self.i]
            p = self.peek()
            if t[0] == "eof" or p in ("end", "else", "elseif", "until"):
                return
            if p == ";":
                self.next()
            elif p == "return":
                self.next()
                if self.toks[self.i][0] != "eof" and self.peek() not in ("end", "else", "elseif", "until", ";"):
                    n = self.expr()
                    n.key, n.keyed, n.head = "return", True, t[2]
                    out.append(n)
                    while self.maybe(","):
                        self.expr()
            elif p in ("break",):
                self.next()
            elif p == "goto":
                self.next()
                self.name()
            elif p == "::":
                self.next()
                self.name()
                self.take("::")
            elif p == "do":
                self.next()
                self.block([])
                self.take("end")
            elif p == "while":
                self.next()
                self.expr()
                self.take("do")
                self.block([])
                self.take("end")
            elif p == "repeat":
                self.next()
                self.block([])
                self.take("until")
                self.expr()
            elif p == "if":
                self.next()
                self.expr()
                self.take("then")
                self.block([])
                while self.peek() in ("else", "elseif"):
                    if self.next()[1] == "elseif":
                        self.expr()
                        self.take("then")
                    self.block([])
                self.take("end")
            elif p == "for":
                self.next()
                while self.peek() not in ("=", "in"):
                    self.next()
                self.next()
                self.expr()
                while self.maybe(","):
                    self.expr()
                self.take("do")
                self.block([])
                self.take("end")
            elif p == "function":
                self.next()
                while self.peek() != "(":
                    self.next()
                self.body()
            elif p == "local" and self.peek(1) == "function":
                self.i += 2
                self.name()
                self.body()
            else:
                self.assign(out, p == "local")

    def assign(self, out: List[Node], local: bool) -> None:
        start = self.toks[self.i][2]
        if local:
            self.next()
        names = []
        while True:
            a = self.toks[self.i][2]
            if local:
                self.name()
                if self.maybe("<"):
                    self.name()
                    self.take(">")
                last = None
            else:
                last = self.simple()
            names.append(self.text[a:self.toks[self.i - 1][3]])
            if not self.maybe(","):
                break
        if not self.maybe("="):
            if not local and (last is None or last.kind != "call"):
                raise LuaError(f"Linha {self.line(start)}: comando que não entendi.")
            if not local and last is not None and any(q.kind == "table" for q in last.items):  # register{...}: its rows are data
                last.key, last.keyed, last.head = last.name, True, start
                out.append(last)
            return
        for i in range(10 ** 6):
            n = self.expr()
            if i < len(names):
                n.key, n.keyed, n.head = names[i], True, start
                out.append(n)
            if not self.maybe(","):
                return


def parse(text: str) -> Node:
    if len(text) > MAX_TEXT:
        raise LuaError("Arquivo grande demais.")
    r = _Reader(text)
    root = Node("file", 0, len(text))
    try:
        r.block(root.items)
    except RecursionError as exc:
        raise LuaError("Aninhado demais.") from exc
    if r.toks[r.i][0] != "eof":
        raise LuaError(f"Linha {r.line(r.toks[r.i][2])}: sobrou '{r.toks[r.i][1]}'.")
    names = {n.key for n in root.items if n.kind in ("num", "sum")}
    for n in root.walk():
        if n.kind == "code" and text[n.start:n.end] in names:
            n.kind, n.value = "ref", text[n.start:n.end]
    _number(root)
    _comments(root, r)
    return root


def _number(root: Node) -> None:
    todo = [root]
    while todo:
        n = todo.pop()
        for i, c in enumerate(n.items):
            c.at = f"{n.at}/{i}" if n.at else str(i)
            todo.append(c)


def _comments(root: Node, r: _Reader) -> None:
    """a value's words: the comment that ends its line, else the comment lines right above it"""
    text = r.text
    ends: Dict[int, str] = {}
    lines: Dict[int, str] = {}
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    import bisect
    row = lambda pos: bisect.bisect_right(starts, pos) - 1  # noqa: E731
    for a, b in r.comments:
        said = re.sub(r"\A--(?:\[=*\[)?-*\s?|\]=*\]\Z", "", text[a:b]).strip()
        said = re.sub(r"\A[-=]{4,}\s*|\s*[-=]{4,}\Z", "", said)
        k = row(a)
        (lines if not text[starts[k]:a].strip() else ends)[k] = said
    taken = set()
    for n in root.walk():
        if n is root:
            continue
        a, b = row(n.head), row(n.stop - 1 if n.stop > n.start else n.start)
        if b in ends and b not in taken and not text[n.stop:starts[b + 1] if b + 1 < len(starts) else len(text)].split("--")[0].strip():
            n.comment = ends[b]
            taken.add(b)
        elif n.kind == "table" and a in ends and a not in taken and b != a:
            n.comment = ends[a]
            taken.add(a)
        if not n.comment and not text[starts[a]:n.head].strip():
            got = []
            k = a - 1
            while k in lines and len(got) < 12:
                got.insert(0, lines[k])
                k -= 1
            n.comment = " ".join(got)


# ---------------------------------------------------------------- changes
def key_name(k: Any) -> str:
    """a key as a table takes it: plain when it is a Lua name, else in brackets"""
    return k if re.fullmatch(r"[A-Za-z_]\w*", str(k)) and k not in _WORDS else f"[{k if isinstance(k, int) else quote(str(k))}]"


def to_lua(value: Any, tabs: int = 0, wide: int = 110) -> str:
    """a plain value written the way the configs of the repository write it"""
    if value is None:
        return "nil"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if value != value or value in (float("inf"), float("-inf")):
            raise LuaError("Número sem valor.")
        return repr(int(value)) if float(value).is_integer() and abs(value) < 1e15 else repr(value)
    if isinstance(value, str):
        return quote(value)
    if isinstance(value, Raw):
        return value.text
    if isinstance(value, (list, tuple)):
        parts = [to_lua(v, tabs + 1, wide) for v in value]
    elif isinstance(value, dict):
        parts = []
        for k, v in value.items():
            parts.append(f"{key_name(k)} = {to_lua(v, tabs + 1, wide)}")
    else:
        raise LuaError("Valor que não vira Lua.")
    line = "{" + ", ".join(parts) + "}"
    if len(line) + tabs * 4 <= wide and "\n" not in line:
        return line
    pad = "\t" * (tabs + 1)
    return "{\n" + ",\n".join(pad + p for p in parts) + "\n" + "\t" * tabs + "}"


class Raw:
    """Lua text written as it is. Only this server's own code makes one, never a request."""

    def __init__(self, text: str) -> None:
        self.text = text


def _pieces(value: str, pad: str) -> str:
    """a long text the way the configs write one: pieces joined over lines"""
    out, line = [], ""
    for word in re.findall(r"\S*\s*", value):
        if line and len(line) + len(word) > 100:
            out.append(line)
            line = ""
        line += word
    return f"\n{pad}.. ".join(quote(p) for p in [*out, line] if p) or '""'


def literal(node: Node, value: Any, text: str, names: Tuple[str, ...] = ()) -> str:
    """the new text of one value; its kind stays what it was"""
    if node.kind == "ref" and str(value).strip() in names:
        return str(value).strip()
    if node.kind in ("num", "sum", "ref"):
        s = str(value).strip().replace(",", ".")
        if _NUMBER.match(s):
            return s
        if node.kind == "sum" and len(s) < 200 and _SUM.match(s) and "--" not in s and "//" not in s:
            n = parse("return " + s).items
            if len(n) == 1 and n[0].kind in ("sum", "num") and n[0].end == len("return " + s):
                return s
        raise LuaError(f"'{value}' não é um número.")
    if node.kind == "bool":
        if isinstance(value, bool):
            return "true" if value else "false"
        raise LuaError("Aqui só cabe ligado ou desligado.")
    if node.kind == "str":
        if not isinstance(value, str) or len(value) > 20000:
            raise LuaError("Aqui só cabe um texto.")
        if "\n" in text[node.start:node.end] and text[node.start] != "[":
            second = text[node.start:node.end].split("\n")[1]
            return _pieces(value, second[: len(second) - len(second.lstrip())])
        mark = text[node.start]
        return quote(value, mark if mark in "\"'" else '"')
    raise LuaError("Este valor é código: mude no arquivo.")


def find(root: Node, at: str) -> Node:
    n = root
    try:
        for i in str(at).split("/"):
            if not i.isdigit():
                raise ValueError
            n = n.items[int(i)]
    except (IndexError, ValueError) as exc:
        raise LuaError("O valor não está mais no arquivo. Abra de novo.") from exc
    return n


def _span(text: str, n: Node) -> Tuple[int, int]:
    """a list row with its comma and what is written after it on its line; whole lines when it stands alone on them"""
    a, b = n.head, n.stop
    line = text.rfind("\n", 0, a) + 1
    end = text.find("\n", b)
    end = len(text) if end < 0 else end
    rest = text[b:end].strip()
    if not text[line:a].strip() and (not rest or rest.startswith("--")):
        return line, min(len(text), end + 1)
    while b < len(text) and text[b] in " \t":
        b += 1
    return a, b


def _insert(text: str, table: Node, index: int, written: str) -> Tuple[int, int, str]:
    """where a new row goes in a table and its text, commas included"""
    rows = table.items
    if not rows:
        return table.start + 1, table.start + 1, written
    if index < len(rows):
        n = rows[index]
        a, _ = _span(text, n)
        pad = text[a:n.head] if not text[a:n.head].strip() else ""
        alone = a == text.rfind("\n", 0, n.head) + 1 and bool(pad or a == n.head)
        return a, a, f"{pad}{written},\n" if alone else f"{written}, "
    n = rows[-1]
    a = text.rfind("\n", 0, n.head) + 1
    comma = "" if n.stop > n.end else ","
    if not text[a:n.head].strip():  # a row of its own: the comma goes before the line's comment
        end = text.find("\n", n.stop)
        close = table.end - 1
        end = min(close, len(text) if end < 0 else end)
        tail = text[n.stop:end]
        return n.end, end, f"{',' if comma else text[n.end:n.stop]}{tail.rstrip()}\n{text[a:n.head]}{written}"
    return n.end, n.stop, f", {written}"


def _tabs(text: str, table: Node) -> int:
    """how deep a new row of this table stands"""
    n = table.items[-1] if table.items else table
    line = text[text.rfind("\n", 0, n.head) + 1:n.head]
    deep = len(line) - len(line.lstrip("\t"))
    return deep if table.items else deep + 1


def change(text: str, edits: List[Dict[str, Any]]) -> str:
    """edits: {at, value} sets a value; {at, op: "copy" | "del"} a list row; {at, op: "add", index, row} puts a new row in the
    table `at` (plain data, written by to_lua). All places are those of `text`"""
    root = parse(text)
    names = tuple(n.key for n in root.items if n.kind in ("num", "sum"))
    spans: List[Tuple[int, int, str]] = []
    for e in edits:
        n = find(root, e.get("at", ""))
        op = e.get("op") or "set"
        if op == "set":
            spans.append((n.start, n.end, literal(n, e.get("value"), text, names)))
        elif op in ("copy", "del"):
            parent = find(root, n.at.rsplit("/", 1)[0]) if "/" in n.at else root
            if parent.kind != "table" or n.keyed:
                raise LuaError("Só uma linha de lista pode ser copiada ou tirada.")
            i = parent.items.index(n)
            if op == "copy":
                a, b, new = _insert(text, parent, i + 1, text[n.head:n.end])
                spans.append((a, b, new))
            else:
                a, b = _span(text, n)
                if i == len(parent.items) - 1 and i and n.stop == n.end and a != text.rfind("\n", 0, n.head) + 1:
                    a = parent.items[i - 1].end  # the comma before the last one of a line goes with it
                    b = n.end
                spans.append((a, b, ""))
        elif op == "add":
            if n.kind != "table":
                raise LuaError("Só uma lista recebe linhas.")
            spans.append(_insert(text, n, int(e.get("index", len(n.items))), to_lua(e["row"], _tabs(text, n))))
        else:
            raise LuaError("Mudança desconhecida.")
    spans.sort(key=lambda s: (s[0], s[1]))
    for one, two in zip(spans, spans[1:]):
        if one[1] > two[0]:
            raise LuaError("Duas mudanças no mesmo lugar. Grave uma de cada vez.")
    out, pos = [], 0
    for a, b, new in spans:
        out += [text[pos:a], new]
        pos = b
    new_text = "".join(out) + text[pos:]
    parse(new_text)
    return new_text


def fields(text: str, at: str, sets: Dict[str, Any], drops: Tuple[str, ...] = ()) -> str:
    """the named fields of one table set, added after its last one or taken out; the rest of the text stays"""
    root = parse(text)
    n = find(root, at)
    if n.kind != "table" or not n.items:
        raise LuaError("Só uma tabela com campos muda assim.")
    spans: List[Tuple[int, int, str]] = []
    gone = [c for c in n.items if c.keyed and c.key in drops]
    first = len(n.items)  # the ones at the end with no comma after them go together, with the comma before the first of them
    while n.items[-1].stop == n.items[-1].end and first and n.items[first - 1] in gone:
        first -= 1
    if first < len(n.items):
        spans.append((n.items[first - 1].end if first else n.items[0].head, n.items[-1].end, ""))
    for c in gone:
        if c in n.items[first:]:
            continue
        a, b = c.head, c.stop
        while b < len(text) and text[b] in " \t":
            b += 1
        line = text.rfind("\n", 0, a) + 1
        if text[b:b + 1] == "\n" and not text[line:a].strip():
            a, b = line, b + 1  # it had the line for itself
        elif text[b:b + 1] == "\n" and text[a - 1] == " ":
            a -= 1
        spans.append((a, b, ""))
    new, deep = [], _tabs(text, n)
    for key, value in sets.items():
        c = n.child(key)
        if c is None:
            new.append(f"{key_name(key)} = {to_lua(value, deep)}")
        elif plain(c, text) != value or c.kind == "code":
            spans.append((c.start, c.end, to_lua(value, deep)))
    if new:
        kept = [c for c in n.items if c.key not in drops]
        if not kept:
            raise LuaError("A tabela ficaria vazia.")
        rows = len(kept) > 1 and all(not text[text.rfind("\n", 0, c.head) + 1:c.head].strip() for c in n.items)  # one field a line
        spans.append((kept[-1].end, kept[-1].end, "".join((",\n" + "\t" * deep if rows else ", ") + q for q in new)))
    spans.sort(key=lambda s: (s[0], s[1]))
    for one, two in zip(spans, spans[1:]):
        if one[1] > two[0]:
            raise LuaError("Duas mudanças no mesmo lugar.")
    out, pos = [], 0
    for a, b, s in spans:
        out += [text[pos:a], s]
        pos = b
    done = "".join(out) + text[pos:]
    parse(done)
    return done


def plain(n: Node, text: str) -> Any:
    """a node as plain data; code comes as {"$": its text}"""
    if n.kind == "num":
        v = float(int(n.value, 16)) if "x" in n.value.lower() else float(n.value)
        return int(v) if v.is_integer() else v
    if n.kind in ("str", "bool"):
        return n.value
    if n.kind == "nil":
        return None
    if n.kind == "table":
        if n.items and all(c.keyed for c in n.items):
            return {c.key: plain(c, text) for c in n.items}
        if not any(c.keyed for c in n.items):
            return [plain(c, text) for c in n.items]
        return {c.key: plain(c, text) for c in n.items}
    return {"$": text[n.start:n.end]}


def view(n: Node, text: str, starts: Optional[List[int]] = None) -> Dict[str, Any]:
    """a node for the page"""
    import bisect
    if starts is None:
        starts = [m.start() for m in re.finditer("\n", text)]
    d: Dict[str, Any] = {"at": n.at, "k": n.key, "t": n.kind, "line": bisect.bisect_left(starts, n.start) + 1}
    if n.keyed:
        d["n"] = 1
    if n.comment:
        d["c"] = n.comment[:600]
    if n.kind in ("table", "call", "file"):
        d["items"] = [view(c, text, starts) for c in n.items]
        if n.kind == "call":
            d["f"] = n.name[:60]
    elif n.kind == "code":
        d["v"] = text[n.start:n.end][:200]
    else:
        d["v"] = n.value
    return d


def merge(node: Node, value: Any, text: str, spans: List[Tuple[int, int, str]], deep: int) -> None:
    """the places where plain data differs from a node, as spans for `apply`: what stays keeps its text and its comments"""
    if plain(node, text) == value:
        return
    if node.kind == "table" and isinstance(value, dict) and node.items and all(c.keyed and c.key in value for c in node.items) and len(node.items) == len(value):
        for c in node.items:
            merge(c, value[c.key], text, spans, deep + 1)
    elif node.kind == "table" and isinstance(value, list) and len(value) == len(node.items):
        for c, v in zip(node.items, value):
            merge(c, v, text, spans, deep + 1)
    elif node.kind == "table" and isinstance(value, list):
        have = {json.dumps(plain(c, text), sort_keys=True): text[c.start:c.end] for c in node.items}
        pad = "\t" * (deep + 1)
        rows = [have.get(json.dumps(v, sort_keys=True)) or to_lua(v, deep + 1, 140) for v in value]
        spans.append((node.start, node.end, "{\n" + ",\n".join(pad + r for r in rows) + "\n" + "\t" * deep + "}"))
    else:
        spans.append((node.start, node.end, to_lua(value, deep)))


def apply(text: str, spans: List[Tuple[int, int, str]]) -> str:
    for a, b, new in sorted(spans, reverse=True):
        text = text[:a] + new + text[b:]
    parse(text)
    return text
