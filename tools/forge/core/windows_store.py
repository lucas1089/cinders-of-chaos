"""The client's windows (O1164): the .otui files of client/overlay read into a tree the page can draw, and the owner's changes (place, size, colour,
text, hidden) written back one line at a time, for the computer or for the phone (`$mobile:`). Widgets are never made, moved to another parent or
removed here: the modules' Lua finds them by id. What Lua makes while the game runs is not in these files and the page says so."""
from __future__ import annotations

import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError

OVERLAY = "client/overlay"
PT = "client/overlay/modules/client_chaos_locale/pt_br.lua"
FONTS = "client/overlay/data/fonts"
TOKENS = "client/overlay/modules/client_chaos_theme/kit_tokens.lua"
HEAD = re.compile(r"^( *)([A-Z]\w*)(?:\s*<\s*(\w+))?\s*$")
PROP = re.compile(r"^( *)([!@&*]?[\w.\-]+)\s*:(?:\s+(.*?))?\s*$")
STATE = re.compile(r"^( *)\$([!\w\- ]+):\s*$")
TR = re.compile(r"""^tr\((["'])((?:\\.|(?!\1)[^\\\n])*)\1\)$""")
WINDOWS = {"UIWindow", "UIMessageBox", "UIInputBox", "UIMiniWindow"}
INT, PAIR, COLOUR, BOOL = re.compile(r"-?\d{1,4}\Z"), re.compile(r"-?\d{1,4} -?\d{1,4}\Z"), re.compile(r"(#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?|alpha)\Z"), re.compile(r"(true|false)\Z")
ALIGN = ("left", "right", "center", "top", "bottom", "topLeft", "topRight", "bottomLeft", "bottomRight")
KEYS: Dict[str, Any] = {**{k: INT for k in ("width", "height", "margin-top", "margin-right", "margin-bottom", "margin-left", "padding-top", "padding-right", "padding-bottom", "padding-left", "border-width")},
                        "size": PAIR, "text-offset": PAIR, "color": COLOUR, "background-color": COLOUR, "border-color": COLOUR, "image-color": COLOUR,
                        "visible": BOOL, "text-wrap": BOOL, "text-auto-resize": BOOL, "opacity": re.compile(r"(0(\.\d{1,2})?|1)\Z"), "text-align": re.compile("(" + "|".join(ALIGN) + r")\Z")}
WORDS = {"text": "!text", "tooltip": "!tooltip", "placeholder": "!placeholder"}
SIZES = {"desktop": (1280, 720), "phone": (960, 540)}


class Node:
    def __init__(self, tag: str, base: Optional[str], depth: int, line: int) -> None:
        self.tag, self.base, self.depth, self.line, self.end = tag, base, depth, line, line
        self.props: Dict[str, Tuple[str, int]] = {}
        self.layout: Dict[str, str] = {}
        self.states: List[Tuple[str, Dict[str, Tuple[str, int]], int, Dict[str, str]]] = []  # condition, properties, its line, layout
        self.children: List["Node"] = []


def parse(text: str) -> List[Node]:
    """the top blocks of a file; `line` counts from 0, `end` is the last line of the block"""
    tops: List[Node] = []
    stack: List[Node] = []
    state: Optional[Tuple[int, Any]] = None
    lay: Optional[Tuple[int, Dict[str, str]]] = None
    for n, raw in enumerate(text.split("\n")):
        s = raw.strip()
        if not s or s.startswith("//"):
            continue
        depth = len(raw) - len(raw.lstrip(" "))
        if lay and depth <= lay[0]:
            lay = None
        if state and depth <= state[0]:
            state = None
        m = HEAD.match(raw)
        if m:
            node = Node(m[2], m[3], depth, n)
            while stack and stack[-1].depth >= depth:
                stack.pop()
            (stack[-1].children if stack else tops).append(node)
            stack.append(node)
        else:
            while stack and stack[-1].depth >= depth:
                stack.pop()
            if not stack:
                raise PlanError(f"Não entendi a linha {n + 1} do arquivo.")
            st, m = STATE.match(raw), PROP.match(raw)
            if st:
                stack[-1].states.append((st[2].strip(), {}, n, {}))
                state = (depth, stack[-1].states[-1])
            elif m is None:
                raise PlanError(f"Não entendi a linha {n + 1} do arquivo.")
            elif lay:
                lay[1][m[2]] = m[3] or ""
            elif m[2] == "layout":
                into = state[1][3] if state else stack[-1].layout
                if m[3]:
                    into["type"] = m[3]
                lay = (depth, into)
            else:
                (state[1][1] if state else stack[-1].props)[m[2]] = (m[3] or "", n)
        for q in stack:
            q.end = n
    return tops


def _plain(s: str) -> str:
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()


def words_of(value: Optional[str]) -> Optional[str]:
    """the English of `tr('...')`, None for any other expression"""
    m = TR.match(value or "")
    return re.sub(r"\\(.)", lambda q: "\n" if q[1] == "n" else q[1], m[2]) if m else None


class WindowsStore(FilePlan):
    KIND = "windows"

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore, texts: Any) -> None:
        super().__init__(cfg, configs)
        self.texts, self.base = texts, json.loads((Path(__file__).resolve().parent.parent / "data" / "window_base.json").read_text(encoding="utf-8"))
        self._files: Dict[str, Tuple[float, List[Node]]] = {}
        self._fonts: Optional[Dict[str, Any]] = None
        self._uses: Optional[Dict[str, int]] = None

    def reload(self) -> None:
        self._uses = None
        self.texts.reload()  # this tab writes pt_br.lua too

    # ---------------------------------------------------------------- the files
    def _tops(self, now: Dict[str, str]) -> Dict[str, List[Node]]:
        """every .otui of the overlay; `now` holds the texts of changed files"""
        out = {}
        for p in sorted((self.repo / OVERLAY).rglob("*.otui")):
            rel = p.relative_to(self.repo).as_posix()
            if rel in now:
                out[rel] = parse(now[rel])
                continue
            at = p.stat().st_mtime
            if rel not in self._files or self._files[rel][0] != at:
                self._files[rel] = (at, parse(p.read_text(encoding="utf-8")))
            out[rel] = self._files[rel][1]
        return out

    @staticmethod
    def _styles(tops: Dict[str, List[Node]], home: str) -> Dict[str, Tuple[str, int, Node]]:
        """style name -> its block: the file's own first, then the shared theme, then the others"""
        order = sorted(tops, key=lambda r: (r != home, not r.startswith(home.rsplit("/", 1)[0] + "/"), "/client_chaos_theme/" not in r, "/data/styles/" not in r, r))
        out: Dict[str, Tuple[str, int, Node]] = {}
        for rel in order:
            for i, n in enumerate(tops[rel]):
                if n.base and n.tag not in out:
                    out[n.tag] = (rel, i, n)
        return out

    def _class(self, name: str, styles: Dict[str, Tuple[str, int, Node]]) -> str:
        for _ in range(30):
            if name in styles:
                name = str(styles[name][2].base)
            elif name in self.base["styles"]:
                name = self.base["styles"][name][0]
            else:
                break
        return name

    def overview(self) -> Dict[str, Any]:
        tops, rows = self._tops({}), []
        for rel, blocks in tops.items():
            styles = self._styles(tops, rel)
            for i, n in enumerate(blocks):
                cls = self._class(n.base or n.tag, styles)
                if self._count(n) < 2 and cls not in WINDOWS:
                    continue
                title = next((words_of(q) for q in (n.props.get("!text", ("",))[0],) if words_of(q)), "")
                rows.append({"file": rel, "top": i, "name": n.tag if n.base else n.props.get("id", (n.tag,))[0], "module": rel.split("/")[3] if "/modules/" in rel else "data", "window": cls in WINDOWS, "title": title, "pt": self._pt(title) or title, "parts": self._count(n)})
        rows.sort(key=lambda r: (not (r["window"] and r["title"]), not r["window"], _plain(r["pt"] or r["name"]), r["name"]))
        colours = re.findall(r"\['([\w.]+)'\] = '(#[0-9a-f]{6,8})'", (self.repo / TOKENS).read_text(encoding="utf-8"))
        return {"windows": rows, "sizes": SIZES, "fonts": self.fonts(), "colours": colours, "align": ALIGN}

    def _count(self, n: Node) -> int:
        return 1 + sum(self._count(c) for c in n.children)

    def _pt(self, english: str) -> str:
        return next((str(r["pt"]) for r in self.texts.entries.get("client") or [] if r["key"] == english), "") if english else ""

    def _users(self) -> Dict[str, int]:
        """English text -> how many files of the client say it: one translation serves them all"""
        if self._uses is None:
            out: Dict[str, int] = {}
            for p in (self.repo / OVERLAY).rglob("*"):
                if p.suffix in (".lua", ".otui") and not p.name.endswith("_test.lua") and p != self.repo / PT:
                    for q in {m[0] for m in re.findall(r"""\btr\(((["'])(?:\\.|(?!\2)[^\\\n])*\2)""", p.read_text(encoding="utf-8", errors="ignore"))}:
                        en = words_of(f"tr({q})") or ""
                        out[en] = out.get(en, 0) + 1
            self._uses = out
        return self._uses

    def fonts(self) -> Dict[str, Any]:
        """the bitmap fonts of the overlay, for the page to write with the game's own letters"""
        if self._fonts is None:
            out = {}
            for p in sorted((self.repo / FONTS).rglob("*.otfont")):
                f = dict(re.findall(r"^\s+([\w-]+):\s*(.+?)\s*$", p.read_text(encoding="utf-8"), re.M))
                sheet = (p.parent / (f.get("texture", "") + ".png")).resolve()
                if not sheet.is_file() or self.repo / FONTS not in sheet.parents or "glyph-size" not in f:
                    continue
                two = lambda k, d="0 0", f=f: [int(q) for q in f.get(k, d).split()]  # noqa: E731
                out[f.get("name", p.stem).strip('"')] = {"sheet": sheet.relative_to(self.repo / OVERLAY).as_posix(), "height": int(f["height"]), "cell": two("glyph-size"), "first": int(f.get("first-glyph", 32)), "y": int(f.get("y-offset", 0)), "spacing": two("spacing"), "space": int(f.get("space-width", two("glyph-size")[0])), "fixed": int(f.get("fixed-glyph-width", 0))}
            self._fonts = out
        return self._fonts

    def picture(self, rel: str) -> Optional[Path]:
        """a picture of the overlay by its path under client/overlay; the base client's own ones are not in the repository"""
        root = (self.repo / OVERLAY).resolve()
        p = (root / rel).resolve()
        return p if p.suffix == ".png" and root in p.parents and p.is_file() else None

    # ---------------------------------------------------------------- the tree of one piece, its styles laid over each other
    def _tree(self, n: Node, at: Optional[List[int]], src: Tuple[str, int], styles: Dict[str, Tuple[str, int, Node]], view: str, seen: Tuple[str, ...] = (), first: bool = False, last: bool = False) -> Dict[str, Any]:
        chain: List[Tuple[Node, Tuple[str, int], bool]] = [(n, src, True)]
        name, props, layout = n.base or n.tag, {}, {}
        for _ in range(30):
            if name not in styles or name in seen:
                break
            rel, i, s = styles[name]
            chain.append((s, (rel, i), False))
            name = str(s.base)
        if name in self.base["styles"]:
            b = self.base["styles"][name]
            props.update(b[1])
            layout.update(b[2] if len(b) > 2 else {})
        cls = self._class(n.base or n.tag, styles)
        own = {k: v[0] for k, v in n.props.items()}
        for s, _, _ in reversed(chain):
            props.update({k: v[0] for k, v in s.props.items()})
            layout.update(s.layout)
        plain = dict(props)
        now = {"mobile": view == "phone", "first": first, "last": last, "disabled": props.get("enabled") == "false", "checked": props.get("checked") == "true"}
        for s, _, _ in reversed(chain):
            for cond, more, _, lay in s.states:
                if all(now.get(c.lstrip("!"), False) != c.startswith("!") for c in cond.split()):
                    props.update({k: v[0] for k, v in more.items()})
                    layout.update(lay)
        props = {k: self.base["vars"].get(v[1:], v) if v.startswith("$") else v for k, v in props.items()}
        phone = {k: v[0] for cond, more, _, _ in n.states if cond == "mobile" for k, v in more.items()}
        names = tuple(c[0].tag for c in chain if c[0].base) + seen
        kids = []
        for s, where, mine in reversed(chain):
            for j, c in enumerate(s.children):
                kids.append((c, at + [j] if mine and at is not None else None, where))
        words = {}
        for k, key in WORDS.items():
            raw = props.get(key)
            en = words_of(raw) if raw is not None else props.get(k)
            if raw is not None or en:
                words[k] = {"en": en if en is not None else "", "pt": (self._pt(en) or en) if en else "", "code": raw is not None and en is None, "uses": self._users().get(en or "", 0)}
        out = {"tag": n.tag, "base": n.base, "cls": cls, "id": props.get("id", ""), "at": at, "from": None if at is not None else {"file": src[0], "top": src[1]}, "line": n.line + 1, "props": {k: v for k, v in props.items() if k[0] not in "@!*"}, "plain": {k: plain[k] for k in KEYS if k in plain}, "own": own, "phone": phone,
               "layout": layout, "words": words, "styles": [{"name": c[0].tag, "file": c[1][0], "top": c[1][1]} for c in chain[1:]], "state": bool(n.states)}
        out["children"] = [self._tree(c, q, w, styles, view, names, j == 0, j == len(kids) - 1) for j, (c, q, w) in enumerate(kids)] if len(seen) < 60 else []
        return out

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the piece as the edited files have it, for the computer and for the phone, and as it was"""
        rel, top = body.get("file"), body.get("top")
        p = self.plan({"edits": body.get("edits") or []})
        out: Dict[str, Any] = {"problems": p["problems"], "files": sorted(r for r, (a, b) in p["files"].items() if a != b)}
        for key, now in (("now", {r: b for r, (_, b) in p["files"].items() if r.endswith(".otui")}), ("was", {})):
            tops = self._tops(now)
            if rel not in tops or isinstance(top, bool) or not isinstance(top, int) or not 0 <= top < len(tops[rel]):
                raise PlanError("Escolha uma janela da lista.")
            styles = self._styles(tops, rel)
            out[key] = {view: self._tree(tops[rel][top], [], (rel, top), styles, view) for view in SIZES}
        en = p["words"]
        for tree in out["now"].values():  # a new English text has its pt-BR in the plan, not yet in the file
            self._new_words(tree, en)
        return out

    def _new_words(self, n: Dict[str, Any], pt: Dict[str, str]) -> None:
        for w in n["words"].values():
            w["pt"] = pt.get(w["en"], w["pt"])
        for c in n["children"]:
            self._new_words(c, pt)

    # ---------------------------------------------------------------- the changes
    @staticmethod
    def _put(lines: List[str], n: Node, key: str, value: Optional[str], phone: bool) -> None:
        """one property of one widget: its line changed, added after its other properties, or taken out"""
        pad = " " * (n.depth + 2)
        if phone:
            st = next((s for s in n.states if s[0] == "mobile"), None)
            if st is None:
                if value is not None:
                    at = max([n.line] + [v[1] for v in n.props.values()] + [i for i in range(n.line + 1, n.end + 1) if re.match(rf" {{{n.depth + 4},}}\S", lines[i]) and _under_layout(lines, i, n.depth + 2)])
                    lines[at + 1:at + 1] = ["", f"{pad}$mobile:", f"{pad}  {key}: {value}"]
                return
            props, start, pad = st[1], st[2], pad + "  "
        else:
            props, start = n.props, n.line
        if key in props:
            i = props[key][1]
            if value is None:
                del lines[i]
                if phone and len(props) == 1 and not next(s for s in n.states if s[0] == "mobile")[3]:
                    del lines[start]  # the block had nothing else
                    if not lines[start - 1].strip():
                        del lines[start - 1]
            else:
                lines[i] = f"{pad}{key}: {value}"
        elif value is not None:
            at = max([start] + [v[1] for v in props.values()])
            lines.insert(at + 1, f"{pad}{key}: {value}")

    def _find(self, tops: List[Node], top: int, at: List[int]) -> Optional[Node]:
        try:
            n = tops[top]
            for i in at:
                n = n.children[i]
            return n
        except (IndexError, TypeError):
            return None

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        edits = body.get("edits")
        if not isinstance(edits, list) or len(edits) > 500:
            raise PlanError("Não entendi as mudanças.")
        old: Dict[str, str] = {}
        now: Dict[str, str] = {}
        problems: List[str] = []
        words: Dict[str, str] = {}
        root = (self.repo / OVERLAY).resolve()
        for e in edits:
            rel, top, at, key, value, phone = (e.get(k) for k in ("file", "top", "at", "key", "value", "phone")) if isinstance(e, dict) else (None,) * 6
            path = (self.repo / str(rel)).resolve()
            if not isinstance(rel, str) or not rel.endswith(".otui") or root not in path.parents or not path.is_file() or isinstance(top, bool) or not isinstance(top, int) or top < 0 or not isinstance(at, list) or not all(isinstance(i, int) and not isinstance(i, bool) and i >= 0 for i in at):
                raise PlanError("Não achei a peça que mudou.")
            rel = path.relative_to(self.repo.resolve()).as_posix()
            if rel not in now:
                old[rel] = now[rel] = self._read(rel)
            node = self._find(parse(now[rel]), top, at)
            if node is None:
                raise PlanError("Não achei a peça que mudou.")
            who = node.props.get("id", (node.tag,))[0]
            line: Optional[str]
            if key in WORDS:
                raw = node.props.get(WORDS[key], (None,))[0]
                if raw is not None and words_of(raw) is None:
                    problems.append(f"{who}: este texto é montado pelo código, não por aqui.")
                    continue
                en, pt = (str((value or {}).get(k) or "").strip() if isinstance(value, dict) else "" for k in ("en", "pt"))
                told = self._words(en, pt)
                if told:
                    problems.append(f"{who}: {told}")
                    continue
                words[en] = pt
                key, line, phone = WORDS[key], "tr('" + en.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n") + "')", False
                if raw is None and key[1:] in node.props:
                    key = key[1:]  # a plain `text:` line becomes a translated one
                    lines = now[rel].split("\n")
                    lines[node.props[key][1]] = f"{' ' * (node.depth + 2)}!{key}: {line}"
                    now[rel] = "\n".join(lines)
                    continue
            elif key == "font" and value in self.fonts():
                line = str(value)
            elif key in KEYS and (value is None or isinstance(value, str) and KEYS[key].match(value)):
                line = value
                if key in ("width", "height", "size", "border-width") and value is not None and any(int(q) < (1 if key != "border-width" else 0) for q in value.split()):
                    problems.append(f"{who}: o tamanho começa em 1.")
                    continue
            elif key == "font" and value is None:
                line = None
            else:
                problems.append(f"{who}: não entendi o valor de {str(key)[:30]}.")
                continue
            lines = now[rel].split("\n")
            self._put(lines, node, str(key), line, bool(phone))
            after = "\n".join(lines)
            new = self._find(parse(after), top, at)
            got = None if new is None else next((s[1] for s in new.states if s[0] == "mobile"), {}).get(str(key), (None,))[0] if phone else new.props.get(str(key), (None,))[0]
            if got != line:
                raise PlanError(f"{who}: não consegui escrever {key} no arquivo.")
            now[rel] = after
        files: Dict[str, Tuple[Optional[str], Optional[str]]] = {r: (old[r], now[r]) for r in now}
        have = {str(r["key"]): str(r["pt"]) for r in self.texts.entries.get("client") or []}
        text = was = self._read(PT)
        for en, pt in words.items():
            if have.get(en) != pt:
                text = self.texts._apply_change("client", en, pt, is_new=en not in have, text=text)[1]
        if text != was:
            files[PT] = (was, text)
        return {"files": files, "problems": problems, "name": "Janelas do cliente", "words": words}

    @staticmethod
    def _words(en: str, pt: str) -> str:
        if not en or not pt:
            return "escreva o texto em inglês e em português."
        if len(en) > 600 or len(pt) > 600 or re.search(r"[\x00-\x09\x0b-\x1f]", en + pt):
            return "o texto vai até 600 letras."
        try:
            (en + pt).encode("cp1252")
        except UnicodeEncodeError as x:
            return f"a letra do jogo não tem “{(en + pt)[x.start:x.end]}”."
        return "" if sorted(re.findall(r"%[\d.]*[a-z]", en)) == sorted(re.findall(r"%[\d.]*[a-z]", pt)) else "os dois idiomas precisam dos mesmos %s."

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        """the tests of the modules that changed, and the client's own rules for windows"""
        lua, rows = shutil.which("luajit") or shutil.which("lua5.3"), []
        folders = {str(Path(r).parent) for r in plan["files"] if "/modules/" in r and r != PT}
        for f in sorted(folders):
            for p in sorted((self.repo / f).glob("*_test.lua")) if lua else ():
                rel = p.relative_to(self.repo).as_posix()
                rows.append({"label": rel, "kind": "teste", "cmd": [lua, rel], "cwd": ""})
        for rel in ("client/tools/check_mobile_layout.py", "client/tools/check_text_fit.py", "client/tools/rml_window_audit_test.py", "tools/ci/check_locales.py", "tools/ci/check_pt_terms.py", "tools/ci/check_window_close.py", "tools/ci/check_topbar_widgets.py", "client/tools/gen_ui_kit_test.py"):
            rows.append({"label": rel, "kind": "checagem", "cmd": [sys.executable, "-I", rel], "cwd": ""})
        return rows


def _under_layout(lines: List[str], i: int, depth: int) -> bool:
    """does line i belong to a `layout:` block of the widget whose properties stand at `depth`?"""
    while i >= 0:
        s = lines[i]
        if s.strip() and len(s) - len(s.lstrip(" ")) <= depth:
            return bool(re.match(rf" {{{depth}}}layout:", s))
        i -= 1
    return False
