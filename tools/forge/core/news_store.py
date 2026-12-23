"""The news for the players (O1092): what changed since the last patch note, a draft in pt-BR and English from it, and the note itself with both
languages side by side. A note is server/data/patchnotes/ID.md and ID.pt-br.md; a draft has "_" before its name and nobody but the team sees
it. The game's own rules decide (patchnotes_core.lua: limits, both languages alike; gen_changelog.py: words no player should read)."""
from __future__ import annotations

import csv
import datetime
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .file_plan import FilePlan, PlanError

TERMS = "tools/ci/check_pt_terms.py"
NOTES = "server/data/patchnotes"
MONSTERS, SPELLS, UNIQUES, NPCS = "server/data/monster/monsters", "server/data/spells/chaos/spells_chaos.xml", "server/data/lib/chaos_unique_items.lua", "server/data/npc"
WORLD, PLACES, BOSSES = "server/tools/areaplan/world/examples/campaign_world.json", "server/data/lib/campaign_place_names_en.csv", "server/data/monster/boss_names_pt.csv"
CHANGELOG, OUT = "website/tools/gen_changelog.py", "website/overlay/plugins/chaos/news/news_data.json"
FILE = re.compile(r"(_?)(\d{4}-\d{2}-\d{2}(?:-\d{1,2})?)\.md\Z")
ID = re.compile(r"\d{4}-\d{2}-\d{2}(?:-\d{1,2})?\Z")
HEADS = {"new": ("Novidades", "New"), "changes": ("Mudanças", "Changes"), "fixes": ("Correções", "Fixes"), "balance": ("Balanceamento", "Balance")}
KIND_OF = {w.lower(): k for k, v in HEADS.items() for w in v}
LANGS = ("pt", "en")
TITLE, TEXT, ITEMS, INTRO, WIDTH = 80, 900, 60, 6, 120  # patchnotes_core.lua PN.limits, in bytes; the width of the files we have
SLOTS = {"pt": {"sword": "espada", "axe": "machado", "club": "clava", "head": "elmo", "body": "armadura", "legs": "calça", "feet": "bota", "ring": "anel", "necklace": "colar", "shield": "escudo", "distance": "arma de distância", "wand": "varinha"}}
OF = {"pt": ("de ", " e ", "nível"), "en": ("", " and ", "level")}


def lead_of(s: str) -> Dict[str, str]:
    m = re.match(r"\*\*(.+?)\*\*\s*(.*)\Z", s, re.S)
    return {"lead": m[1], "text": m[2]} if m else {"lead": "", "text": s}


def parse(text: str) -> Dict[str, Any]:
    """title, head lines, intro paragraphs and sections of one file, with the inline marks kept"""
    lines = re.sub(r"<!--.*?-->", "", text.replace("\r\n", "\n"), flags=re.S).split("\n")
    if not lines[0].startswith("# "):
        raise PlanError("A nota precisa começar com o título.")
    out: Dict[str, Any] = {"title": lines[0][2:].strip(), "head": [], "intro": [], "sections": []}
    i = 1
    while i < len(lines) and re.match(r"[A-Z][a-z]+: ", lines[i]):
        out["head"].append(lines[i].strip())
        i += 1
    cur: Optional[Dict[str, Any]] = None
    rows: Optional[List[Any]] = None
    for ln in lines[i:]:
        body, pad = ln.strip(), len(ln) - len(ln.lstrip())
        if not body:
            rows = None
        elif body.startswith("##"):
            name = body.lstrip("#").strip()
            if name.lower() not in KIND_OF:
                raise PlanError(f"Seção desconhecida: {name}.")
            cur, rows = {"kind": KIND_OF[name.lower()], "items": []}, None
            out["sections"].append(cur)
        elif cur is None:
            if rows is None:
                rows = [body]
                out["intro"].append(rows)
            else:
                rows.append(body)
        elif re.match(r"[-*+] ", body) or rows is None:
            bullet = re.match(r"[-*+] +", body)
            rows = [body[bullet.end():] if bullet else body]
            cur["items"].append({"level": 0 if not bullet else 2 if pad >= 2 else 1, "rows": rows})
        else:
            rows.append(body)
    out["intro"] = [" ".join(r) for r in out["intro"]]
    for s in out["sections"]:
        s["items"] = [{"level": x["level"], **lead_of(" ".join(x["rows"]))} for x in s["items"]]
    return out


def stop(t: Dict[str, str]) -> str:
    """the highlight ends its own sentence, unless the text goes on from it"""
    return t["lead"] + ("" if t["lead"][-1] in ".!?:," or not t["text"][:1].isupper() else ".")


def render(note: Dict[str, Any], lang: str) -> str:
    out, at = [f"# {note['title'][lang]}", f"Date: {note['id'][:10]}", *note["head"], ""], LANGS.index(lang)

    def wrap(s: str, first: str = "", rest: str = "") -> List[str]:
        return textwrap.wrap(s, WIDTH, initial_indent=first, subsequent_indent=rest, break_long_words=False, break_on_hyphens=False)
    for p in note["intro"]:
        out += [*wrap(p[lang]), ""]
    for s in note["sections"]:
        out += [f"## {HEADS[s['kind']][at]}", ""]
        for x in s["items"]:
            t = x[lang]
            line = (f"**{stop(t)}** " if t["lead"] else "") + t["text"]
            out += wrap(line, *{0: ("", ""), 1: ("- ", "  "), 2: ("  - ", "    ")}[x["level"]])
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def names(rows: List[str], lang: str) -> str:
    return rows[0] if len(rows) == 1 else ", ".join(rows[:-1]) + OF[lang][1] + rows[-1]


class NewsStore(FilePlan):
    KIND = "news"
    ACTIONS = ("play", "diff", "try", "draft")
    MAKERS = ({"label": "Novidades do site", "kind": "gerador", "cmd": [sys.executable, "-I", CHANGELOG], "cwd": ""},)
    MAKERS_LABEL = "Refazer as novidades do site"

    # ------------------------------------------------------------ what is there
    def _module(self, rel: str) -> Any:
        spec = importlib.util.spec_from_file_location("forge_" + Path(rel).stem + "_" + str(abs(hash(str(self.repo)))), self.repo / rel)
        mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        return mod

    def _notes(self) -> Dict[str, Dict[str, Any]]:
        out = {}
        for f in sorted((self.repo / NOTES).glob("*.md")):
            m = FILE.match(f.name)
            twin = f.with_name(f.name[:-3] + ".pt-br.md")
            if not m or not twin.is_file():
                continue
            row: Dict[str, Any] = {"id": m[2], "draft": bool(m[1]), "name": f.name[:-3], "why": ""}
            try:
                en, pt = parse(f.read_text(encoding="utf-8")), parse(twin.read_text(encoding="utf-8"))
                if len(en["intro"]) != len(pt["intro"]) or [(s["kind"], [x["level"] for x in s["items"]]) for s in en["sections"]] != [(s["kind"], [x["level"] for x in s["items"]]) for s in pt["sections"]]:
                    raise PlanError("As duas línguas não têm as mesmas partes.")
                row["title"] = {"pt": pt["title"], "en": en["title"]}
                row["head"] = [h for h in en["head"] if not h.startswith("Date: ")]
                row["intro"] = [{"pt": a, "en": b} for a, b in zip(pt["intro"], en["intro"])]
                row["sections"] = [{"kind": a["kind"], "items": [{"level": x["level"], "pt": {k: x[k] for k in ("lead", "text")}, "en": {k: y[k] for k in ("lead", "text")}} for x, y in zip(a["items"], b["items"])]} for a, b in zip(pt["sections"], en["sections"])]
            except PlanError as e:
                row.update({"title": {"pt": f.name, "en": f.name}, "why": str(e)})
            out[row["name"]] = row
        return out

    def overview(self) -> Dict[str, Any]:
        notes = self._notes()
        last = max((n["id"][:10] for n in notes.values() if not n["draft"]), default=datetime.date.today().isoformat())
        return {"notes": sorted(notes.values(), key=lambda n: (n["id"], n["draft"]), reverse=True), "last": last, "today": datetime.date.today().isoformat(), "kinds": {k: v[0] for k, v in HEADS.items()},
                "limits": {"title": TITLE, "text": TEXT, "items": ITEMS, "intro": INTRO}}

    # ------------------------------------------------------------ what changed since a day
    def _git(self, *args: str) -> str:
        r = subprocess.run(["git", *args], cwd=self.repo, capture_output=True, timeout=60)
        if r.returncode:
            raise PlanError("O git não respondeu: " + r.stderr.decode("utf-8", "replace").strip()[:200])
        return r.stdout.decode("utf-8", "replace")

    def _base(self, day: str) -> Tuple[str, bool]:
        """the last commit of that day; a copy with a cut history gives its first one"""
        rev = self._git("rev-list", "-1", "--first-parent", f"--before={day} 23:59:59", "HEAD").strip()
        return (rev, True) if rev else (self._git("rev-list", "--first-parent", "HEAD").split()[-1], False)

    def _old(self, base: str, rel: str) -> str:
        r = subprocess.run(["git", "show", f"{base}:{rel}"], cwd=self.repo, capture_output=True, timeout=60)
        return "" if r.returncode else r.stdout.decode("utf-8", "replace")

    def _table(self, rel: str, key: str, value: str) -> Dict[str, str]:
        p = self.repo / rel
        return {r[key]: r[value] for r in csv.DictReader(io.StringIO(p.read_text(encoding="utf-8")))} if p.is_file() else {}

    @staticmethod
    def _monster(text: str) -> Optional[Dict[str, Any]]:
        try:
            r = ET.fromstring(text.encode("utf-8"))
        except ET.ParseError:
            return None
        hp, lv = r.find("health"), r.find("level")
        boss = any(f.get("isboss") == "1" for f in r.iter("flag"))
        return {"name": r.get("name") or "", "health": int(hp.get("max", 0)) if hp is not None else 0, "boss": boss, "level": (int(lv.get("min", 0)) + int(lv.get("max", 0))) // 2 if lv is not None else 0}

    def _zones(self, text: str) -> Dict[str, Dict[str, Any]]:
        if not text:
            return {}
        return {z["id"]: z for c in json.loads(text)["campaign"]["continents"] for a in c["acts"] for z in a["zones"]}

    def facts(self, base: str) -> List[Dict[str, Any]]:
        """what the content itself says is new, each with the words of both languages"""
        out: List[Dict[str, Any]] = []
        tree = set(self._git("ls-tree", "-r", "--name-only", "-z", base, "--", MONSTERS, NPCS).split("\0"))
        now = set(self._git("ls-files", "-co", "--exclude-standard", "-z", "--", MONSTERS, NPCS).split("\0"))
        files = sorted(f for f in now if f.endswith(".xml") and (self.repo / f).is_file())
        bosses, places = self._table(BOSSES, "name", "pt"), self._table(PLACES, "name", "en")

        def add(kind: str, name: str, pt: str = "", **more: Any) -> None:
            out.append({"kind": kind, "en": name, "pt": pt or name, **more})
        changed = set(self._git("diff", "--name-only", "-z", base, "--", MONSTERS).split("\0"))
        old_names = {m["name"] for f in tree if f.startswith(MONSTERS) and f not in now and (m := self._monster(self._old(base, f)))}  # a file that moved is no new monster
        for f in files:
            if f.startswith(NPCS):
                if f not in tree:
                    add("npc", Path(f).stem)
                continue
            if f in tree and f not in changed:
                continue
            m = self._monster((self.repo / f).read_text(encoding="utf-8"))
            if not m or not m["name"] or "/pets/" in f:
                continue
            if f not in tree:
                if m["name"] not in old_names:
                    add("boss" if m["boss"] else "monster", m["name"], bosses.get(m["name"], ""), level=m["level"])
            else:
                was = self._monster(self._old(base, f))
                if was and was["health"] and was["health"] != m["health"]:
                    add("health", m["name"], bosses.get(m["name"], ""), old=was["health"], new=m["health"])

        def spells(text: str) -> Dict[str, Dict[str, Any]]:
            return {s.get("name", ""): {"level": int(s.get("level", 0)), "classes": [v.get("name", "") for v in s.findall("vocation")]} for s in ET.fromstring(b"<r>" + re.sub(r"<\?xml.*?\?>", "", text).encode("utf-8") + b"</r>").iter("instant")} if text else {}
        was_s, now_s = spells(self._old(base, SPELLS)), spells(self._now(SPELLS))
        for n, s in now_s.items():
            if n not in was_s:
                add("spell", n, level=s["level"], classes=s["classes"])
        for n in was_s:
            if n not in now_s:
                add("gone", n)
        unique = re.compile(r'\{ name = "([^"]+)", id = \d+, .*?level = (\d+), slot = "(\w+)"')
        was_u = {m[1] for m in unique.finditer(self._old(base, UNIQUES))}
        for m in unique.finditer(self._now(UNIQUES)):
            if m[1] not in was_u:
                add("unique", m[1], level=int(m[2]), slot=m[3])
        was_z = self._zones(self._old(base, WORLD))
        for i, z in self._zones(self._now(WORLD)).items():
            if i not in was_z:
                add("zone", places.get(z["name"], z["name"]), z["name"], level=z["level"][0], to=z["level"][1])
        return sorted(out, key=lambda f: (f["kind"], f.get("level", 0), f["en"]))

    def _now(self, rel: str) -> str:
        p = self.repo / rel
        return p.read_text(encoding="utf-8") if p.is_file() else ""

    def changes(self, day: str) -> List[Dict[str, Any]]:
        """the commits since that day that touched what players get, as the Discord bot reads them"""
        gc, ce = self._module("server/tools/gen_changelog.py"), self._module("server/deploy/discord_bot/changes_export.py")
        days = (datetime.date.today() - datetime.date.fromisoformat(day)).days + 1
        rows = ce.collect(str(self.repo), gc, days=max(1, min(days, 400)), max_commits=400)
        return [{"sha": r["sha"][:9], "date": r["date"], "text": r["subject"].lstrip("| "), "body": r["body"], "tags": r["tags"]} for r in rows if r["date"] > day and not r["subject"].startswith("Forge")]

    def _bullets(self, facts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        by: Dict[str, List[Dict[str, Any]]] = {}
        for f in facts:
            by.setdefault(f["kind"], []).append(f)
        parts: Dict[str, List[Dict[str, Any]]] = {k: [] for k in HEADS}

        def one(kind: str, pt: Tuple[str, str], en: Tuple[str, str]) -> None:
            parts[kind].append({"level": 1, "pt": {"lead": pt[0], "text": pt[1]}, "en": {"lead": en[0], "text": en[1]}})

        def rows(kind: str, fs: List[Dict[str, Any]], lead: Dict[str, Tuple[str, str]], word: Any) -> None:
            """one bullet, or more when the names do not fit in one"""
            left = list(fs)
            while left:
                n = len(left)
                while n > 1 and any(len(names([word(f, la) for f in left[:n]], la).encode()) > TEXT - 40 for la in LANGS):
                    n -= 1
                now, left = left[:n], left[n:]
                one(kind, *((lead[la][len(now) > 1].format(n=len(now)), names([word(f, la) for f in now], la) + ".") for la in LANGS))  # type: ignore[arg-type]

        def level(f: Dict[str, Any], la: str) -> str:
            return f"{f[la]} ({OF[la][2]} {f['level']}" + (f" {'a' if la == 'pt' else 'to'} {f['to']}" if f.get("to") else "") + ")" if f.get("level") else f[la]
        at = by.get
        rows("new", at("zone", []), {"pt": ("Uma caçada nova", "{n} caçadas novas"), "en": ("A new hunt", "{n} new hunts")}, level)
        rows("new", at("monster", []), {"pt": ("Um monstro novo", "{n} monstros novos"), "en": ("A new monster", "{n} new monsters")}, level)
        rows("new", at("boss", []), {"pt": ("Um chefe novo", "{n} chefes novos"), "en": ("A new boss", "{n} new bosses")}, level)
        classes: Dict[str, List[Dict[str, Any]]] = {}
        for f in at("spell", []):
            classes.setdefault(f["classes"][0] if f["classes"] else "", []).append(f)
        for c, fs in classes.items():
            tail = {"pt": f" ({c})" if c else "", "en": f" ({c})" if c else ""}
            rows("new", fs, {"pt": ("Uma magia nova" + tail["pt"], "{n} magias novas" + tail["pt"]), "en": ("A new spell" + tail["en"], "{n} new spells" + tail["en"])}, level)
        rows("new", at("unique", []), {"pt": ("Um item único novo", "{n} itens únicos novos"), "en": ("A new unique item", "{n} new unique items")}, level)
        rows("new", at("npc", []), {"pt": ("Um NPC novo", "{n} NPCs novos"), "en": ("A new NPC", "{n} new NPCs")}, lambda f, la: f[la])
        rows("changes", at("gone", []), {"pt": ("Uma magia saiu", "{n} magias saíram"), "en": ("A spell is gone", "{n} spells are gone")}, lambda f, la: f[la])
        num = {"pt": lambda v: f"{v:,}".replace(",", "."), "en": lambda v: f"{v:,}"}
        for up in (True, False):
            word = {"pt": "Mais vida" if up else "Menos vida", "en": "More health" if up else "Less health"}
            rows("balance", [f for f in at("health", []) if (f["new"] > f["old"]) == up], {la: (word[la], word[la]) for la in LANGS}, lambda f, la: f"{f[la]} ({'de ' if la == 'pt' else ''}{num[la](f['old'])} {'para' if la == 'pt' else 'to'} {num[la](f['new'])})")
        return [{"kind": k, "items": v} for k, v in parts.items() if v]

    def draft(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """{"since": day, "id": day} -> what changed after that day and a first note of it"""
        since, day = self._day(body.get("since"), "O dia de início"), self._day(body.get("id"), "O dia da nota")
        base, whole = self._base(since)
        facts = self.facts(base)
        return {"facts": facts, "changes": self.changes(since), "whole": whole, "note": {"id": day, "draft": True, "name": "", "head": ["Kind: news"], "title": {"pt": "", "en": ""}, "intro": [{"pt": "", "en": ""}], "sections": self._bullets(facts)}}

    @staticmethod
    def _day(v: Any, what: str) -> str:
        try:
            return datetime.date.fromisoformat(str(v)[:10]).isoformat()
        except ValueError:
            raise PlanError(f"{what} precisa ser uma data.") from None

    # ------------------------------------------------------------ the note
    def _clean(self, raw: Any) -> Dict[str, Any]:
        """the page's note in a known shape: every text one line, no mark that would open another part of the file"""
        if not isinstance(raw, dict):
            raise PlanError("A nota não chegou inteira.")
        nid = str(raw.get("id") or "")
        if not ID.match(nid):
            raise PlanError("O nome da nota é uma data, como 2027-01-29.")
        self._day(nid, "O nome da nota")

        def line(v: Any) -> str:
            s = " ".join(str(v if v is not None else "").split())
            if "<!--" in s or "-->" in s:
                raise PlanError("A nota não pode ter marcas de comentário.")
            return s

        def both(v: Any, inner: bool) -> Dict[str, Any]:
            v = v if isinstance(v, dict) else {}
            if not inner:
                return {la: line(v.get(la)) for la in LANGS}
            return {la: {k: line((v.get(la) or {}).get(k)) for k in ("lead", "text")} for la in LANGS}
        head = [line(h) for h in raw.get("head") or []]
        if any(not re.match(r"(Kind: news|Tag: \S+|Build: \S+|Image: [\w.-]+)\Z", h) for h in head):
            raise PlanError("O cabeçalho da nota tem uma linha desconhecida.")
        secs: List[Dict[str, Any]] = []
        for s in raw.get("sections") or []:
            if s.get("kind") not in HEADS:
                raise PlanError("A nota tem uma seção desconhecida.")
            items = [{"level": x.get("level") if x.get("level") in (0, 1, 2) else 1, **both(x, True)} for x in s.get("items") or []]
            items = [x for x in items if any(x[la][k] for la in LANGS for k in ("lead", "text"))]
            if items:
                secs.append({"kind": s["kind"], "items": items})
        intro = [p for p in (both(x, False) for x in raw.get("intro") or []) if p["pt"] or p["en"]]
        return {"id": nid, "draft": bool(raw.get("draft")), "head": head, "title": both(raw.get("title"), False), "intro": intro, "sections": secs}

    def _rules(self, note: Dict[str, Any]) -> Tuple[List[str], List[str]]:
        """what stops a save, and what to look at"""
        bad, warn = [], []
        site, terms = self._module(CHANGELOG), self._module(TERMS)
        seen = {p.split(": ...", 1)[-1] for p in terms.patchnote_problems("", render(note, "pt"), terms.place_names(str(self.repo)))}
        bad += [f"Texto em português com uma palavra que trocamos: {p}" for p in sorted(seen)]
        word = {"pt": "português", "en": "inglês"}

        def text(s: str, where: str, most: int) -> None:
            size = len(s.encode("utf-8"))
            if size >= most:
                bad.append(f"{where}: {size} de {most - 1} letras.")
            if site.NAME_HIT is None or site.NAME_HIT(s):
                bad.append(f"{where}: tem um nome que não pode aparecer.")
            m = site.INTERNAL.search(s)
            if m:
                warn.append(f"{where}: “{m.group(0)}” é palavra da equipe.")
            if "\u2014" in s:
                bad.append(f"{where}: troque o travessão por vírgula ou ponto.")
        for la in LANGS:
            if not note["title"][la]:
                bad.append(f"Falta o título em {word[la]}.")
            text(note["title"][la], f"Título em {word[la]}", TITLE + 1)
        if note["title"]["pt"] and note["title"]["pt"] == note["title"]["en"]:
            bad.append("O título é o mesmo nas duas línguas.")
        if not note["sections"]:
            bad.append("A nota precisa de pelo menos um item.")
        if len(note["intro"]) > INTRO:
            bad.append(f"A abertura tem no máximo {INTRO} parágrafos.")
        for i, p in enumerate(note["intro"], 1):
            for la in LANGS:
                if not p[la]:
                    bad.append(f"Abertura {i}: falta o texto em {word[la]}.")
                if p[la].startswith("#") or re.match(r"([-*+] |[A-Z][a-z]+: )", p[la]):
                    bad.append(f"Abertura {i}: comece com uma palavra.")
                text(p[la], f"Abertura {i} em {word[la]}", TEXT)
        if len({s["kind"] for s in note["sections"]}) != len(note["sections"]):
            bad.append("Cada seção aparece uma vez.")
        for s in note["sections"]:
            name = HEADS[s["kind"]][0]
            if len(s["items"]) > ITEMS:
                bad.append(f"{name}: no máximo {ITEMS} itens.")
            for i, x in enumerate(s["items"], 1):
                if bool(x["pt"]["lead"]) != bool(x["en"]["lead"]):
                    bad.append(f"{name} {i}: o destaque falta em uma das línguas.")
                for la in LANGS:
                    t = x[la]
                    if not t["text"] and not (t["lead"] and x["level"]):
                        bad.append(f"{name} {i}: falta o texto em {word[la]}.")
                    if "**" in t["lead"] or t["text"].startswith("**") or (x["level"] == 0 and not t["lead"] and re.match(r"(#|[-*+] )", t["text"])):
                        bad.append(f"{name} {i}: comece com uma palavra.")
                    text(t["text"], f"{name} {i} em {word[la]}", TEXT)
                    text(t["lead"], f"Destaque de {name} {i} em {word[la]}", TITLE + 1)
                if x["pt"] == x["en"] and len(x["pt"]["text"].split()) > 3:
                    warn.append(f"{name} {i}: o texto é o mesmo nas duas línguas.")
        return bad, warn

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        note, was = self._clean(body.get("note")), str(body.get("was") or "")
        notes = self._notes()
        if was and was not in notes:
            raise PlanError("A nota aberta não existe mais. Abra de novo.")
        bad, warn = self._rules(note)
        name = ("_" if note["draft"] else "") + note["id"]
        files: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
        for tail, la in ((".md", "en"), (".pt-br.md", "pt")):
            rel, new = f"{NOTES}/{name}{tail}", render(note, la)
            old = self._read(rel) if (self.repo / rel).is_file() else None
            if old is not None and name != was:
                bad.append(f"Já existe uma nota {name}. Abra a que existe ou mude a data.")
            if old is not None and self._same(old, new):
                new = old  # only the line breaks differ
            files[rel] = (old, new)
            if was and was != name:
                files[f"{NOTES}/{was}{tail}"] = (self._read(f"{NOTES}/{was}{tail}"), None)
        if was and not notes[was]["draft"] and note["draft"]:
            warn.append("Esta nota já saiu. Como rascunho, ela some do jogo e do site.")
        return {"files": files, "problems": bad, "warnings": warn, "name": f"Novidades {note['id']}"}

    @staticmethod
    def _same(a: str, b: str) -> bool:
        try:
            return parse(a) == parse(b)
        except PlanError:
            return False

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self.plan(body)
        return {"problems": p["problems"], "warnings": p["warnings"], "changed": any(a != b for a, b in p["files"].values())}

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        out = [{"label": f"server/tests/{t}.lua", "kind": "teste", "cmd": [lua, f"tests/{t}.lua"], "cwd": "server"} for t in ("patchnotes_test", "patchnotes_discord_test") if lua]
        return out + [{"label": n, "kind": "checagem", "cmd": [sys.executable, "-I", n, *more], "cwd": ""} for n, more in ((CHANGELOG, ["--check"]), ("website/tools/gen_changelog_test.py", []), (TERMS, []), ("tools/ci/check_names.py", []))]
