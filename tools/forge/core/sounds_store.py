"""The sounds of the game (O1091): hear every one as loud as the game plays it, set how loud and how often a sound plays, put another
recording in a file's place, and give a monster another voice. A new recording is cut and levelled by the generators' own code
(client/tools/gen_world_sfx.py), its source row, licence and credit written with it. Nothing leaves this computer."""
from __future__ import annotations

import csv
import hashlib
import importlib
import io
import math
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import lua_tree
from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError

MODULES = "client/overlay/modules"
LOGIC, STEPS = f"{MODULES}/game_chaossound/soundlogic.lua", f"{MODULES}/game_chaosfootsteps/footsteplogic.lua"
LEVELS, CREDITS = f"{MODULES}/game_chaossound/soundlevels.lua", "docs/CREDITS.md"
FAMILIES = "server/data/monster/monster_families.csv"
SOUNDS = f"{MODULES}/game_chaossound/sounds"
# where the files of each kind live, their source rows, the generator that checks them, and how the credits call them
KINDS = {
    "game": {"dir": SOUNDS, "csv": "client/tools/sfx_sources.csv", "gen": "gen_sfx", "word": "game sound"},
    "world": {"dir": f"{SOUNDS}/world", "csv": "client/tools/world_sfx_sources.csv", "gen": "gen_world_sfx", "word": "world sound"},
    "monsters": {"dir": f"{SOUNDS}/monsters", "csv": "client/tools/monster_sfx_sources.csv", "gen": "gen_monster_sfx", "word": "monster sound"},
    "steps": {"dir": f"{MODULES}/game_chaosfootsteps/sounds", "csv": "client/tools/footstep_sfx_sources.csv", "gen": "gen_footstep_sfx", "word": "footstep"},
}
ONLY_HEAR = {"events": f"{MODULES}/game_chaossound/events", "synth": f"{MODULES}/game_chaossound/synth", "music": f"{MODULES}/game_chaosmusic/music", "ambience": f"{MODULES}/game_chaosambience/ambience"}
KEY = re.compile(r"([a-z]+)/([a-z0-9_]{1,48})\Z")
CACHE = 100000  # the engine streams a longer sound, and a stream failed in the field (gen_sfx.py)
MAX_UPLOAD, MAX_SECONDS = 64 * 1024 * 1024, 120
FORMATS = "wav,mp3,ogg,flac,aiff,mov,matroska,aac"
WORD = re.compile(r"[^\x00-\x1f*<>|\"\\]{2,80}\Z")
AUTHOR = re.compile(r"[A-Za-z0-9_.-]{1,50}\Z")


class SoundsStore(FilePlan):
    KIND = "sounds"
    ACTIONS = ("play", "diff", "try", "cut")
    MAKERS_LABEL = "Refazer níveis, vozes e créditos"

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore) -> None:
        super().__init__(cfg, configs)
        self.MAKERS = tuple({"label": rel, "kind": "gerado", "cmd": [sys.executable, "-I", rel, *more], "cwd": ""} for rel, more in (
            ("client/tools/gen_sound_levels.py", ()), ("server/tools/gen_monster_families.py", ("--write",)), ("client/tools/gen_credits.py", ())))
        self._cuts: Dict[str, Dict[str, Any]] = {}
        self._long: Dict[Tuple[str, int, int], float] = {}

    # ---------------------------------------------------------------- reading
    def _gen(self, name: str) -> Any:
        """a generator of client/tools as a module: the page cuts with the same code"""
        folder = str(self.repo / "client" / "tools")
        if folder not in sys.path:
            sys.path.insert(0, folder)
        return importlib.import_module(name)

    def _rows(self, kind: str) -> List[Dict[str, str]]:
        return list(csv.DictReader(io.StringIO(self._read(KINDS[kind]["csv"]))))

    def path(self, key: str) -> Path:
        """the file of `world/chest_1`; only what the game's sound folders hold"""
        m = KEY.match(str(key))
        folder = {**{k: v["dir"] for k, v in KINDS.items()}, **ONLY_HEAR}.get(m.group(1)) if m else None
        path = self.repo / folder / f"{m.group(2)}.ogg" if folder and m else None
        if path is None or not path.is_file():
            raise KeyError("Este som não existe.")
        return path

    def _seconds(self, path: Path) -> float:
        s = path.stat()
        k = (str(path), s.st_mtime_ns, s.st_size)
        if k not in self._long:
            info = self._gen("gen_world_sfx").ogg_info(path.read_bytes())
            self._long[k] = round(info[2], 2) if info else 0.0
        return self._long[k]

    @staticmethod
    def _table(text: str, name: str) -> lua_tree.Node:
        return next(n for n in lua_tree.parse(text).items if n.key == name)

    def _levels(self) -> Dict[str, float]:
        return {k: float(v) for k, v in re.findall(r"\['([^']+)'\] = (-?[0-9.]+)", self._read(LEVELS))}

    @staticmethod
    def _key(folder: str, file: str) -> str:
        """`world/chest_1` of a set's file and folder, as this page names it"""
        if folder:
            return f"{folder.rstrip('/').rsplit('/', 1)[1]}/{file}"
        return file if "/" in file else f"game/{file}"

    @staticmethod
    def _most(kind: str, r: Dict[str, str]) -> int:
        """how long a sound may be, in ms: what the engine keeps whole (gen_sfx.py MAX_SECONDS), and a step ends before the next (F.STEP_MS)"""
        return {"game": 1100, "steps": 520}.get(kind) or int(CACHE / 2 / int(r["rate"]) * 1000)

    def _source(self, kind: str, r: Dict[str, str]) -> Dict[str, Any]:
        own = r.get("licence") == "own work" or r.get("pack") == "own"
        sid = r.get("freesound_id") if "freesound_id" in r else (r["source"] if r["pack"] == "freesound" else "")
        return {"own": own, "author": r.get("author") or ("" if own else "Kenney"), "title": r.get("title") or r.get("source") or "", "url": f"https://freesound.org/people/{r['author']}/sounds/{sid}/" if sid else ""}

    def overview(self) -> Dict[str, Any]:
        text, levels = self._read(LOGIC), self._levels()
        files: Dict[str, Dict[str, Any]] = {}
        for kind, k in KINDS.items():
            for r in self._rows(kind):
                key = f"{kind}/{r['file']}"
                files[key] = {"key": key, "level": float(r["level_made"]), "seconds": self._seconds(self.path(key)), "source": self._source(kind, r), "most": self._most(kind, r) / 1000}
        for name, folder in ONLY_HEAR.items():
            for p in sorted((self.repo / folder).glob("*.ogg")):
                files[f"{name}/{p.stem}"] = {"key": f"{name}/{p.stem}", "level": levels.get(f"{name}/{p.stem}"), "seconds": self._seconds(p), "source": None}
        sets = []
        for n in self._table(text, "S.SETS").items:
            v = lua_tree.plain(n, text)
            sets.append({"id": n.key, "group": v["group"], "db": v["db"], "gap": v["gap"], "files": [self._key(v.get("dir") or "", f) for f in v["files"]]})
        steps = self._read(STEPS)
        gains, by = lua_tree.plain(self._table(steps, "F.CLASS_GAIN"), steps), lua_tree.plain(self._table(steps, "F.FILES"), steps)
        voices = list(csv.DictReader(io.StringIO(self._read(FAMILIES))))
        return {"sets": sets, "events": lua_tree.plain(self._table(text, "S.MONSTER_EVENTS"), text), "families": lua_tree.plain(self._table(text, "S.FAMILIES"), text), "files": files,
                "steps": [{"id": c, "gain": gains[c], "files": [f"steps/{f}" for f in fs]} for c, fs in by.items()], "voices": [{"name": r["name"], "family": r["family"]} for r in voices], "ffmpeg": bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))}

    # ---------------------------------------------------------------- a new recording
    def _room(self) -> Path:
        folder = self.repo / "tools" / "forge" / "out" / "sounds"
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    @staticmethod
    def _tool(*cmd: str) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(cmd, capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
        except FileNotFoundError:
            raise PlanError("Falta o ffmpeg neste computador. Instale o ffmpeg e tente de novo.") from None
        except subprocess.TimeoutExpired:
            raise PlanError("O som demorou demais para ser lido.") from None

    def upload(self, data: bytes) -> Dict[str, Any]:
        """a recording of the owner's disk, read as plain sound: {id, seconds, peaks}"""
        if not 0 < len(data) <= MAX_UPLOAD:
            raise PlanError("O arquivo está vazio ou passa de 64 MB.")
        key = hashlib.sha256(data).hexdigest()[:16]
        src, wav = self._room() / f"{key}.in", self._room() / f"{key}.wav"
        if not wav.is_file():
            src.write_bytes(data)
            try:
                r = self._tool("ffmpeg", "-v", "error", "-y", "-protocol_whitelist", "file", "-format_whitelist", FORMATS, "-i", str(src), "-vn", "-t", str(MAX_SECONDS), "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", str(wav))
            finally:
                src.unlink(missing_ok=True)
            if r.returncode or not wav.is_file():
                wav.unlink(missing_ok=True)
                raise PlanError("Este arquivo não é um som que a Forge lê. Use WAV, OGG, MP3, FLAC ou M4A.")
        import wave
        from array import array
        with wave.open(str(wav), "rb") as w:
            pcm = array("h", w.readframes(w.getnframes()))
        step = max(1, len(pcm) // 600)
        return {"id": key, "seconds": round(len(pcm) / 44100, 3), "peaks": [round(max(abs(x) for x in pcm[i:i + step]) / 32768, 3) for i in range(0, len(pcm), step)]}

    def cut(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the piece of a recording a file would become, made as the generators make theirs"""
        key = str(body.get("key"))
        self.path(key)
        kind, name = key.split("/")
        if kind not in KINDS:
            raise PlanError("Este som é feito por código. Ele não troca de arquivo.")
        src = str(body.get("id"))
        wav = self._room() / f"{src}.wav"
        if not re.fullmatch(r"[0-9a-f]{16}", src) or not wav.is_file():
            raise PlanError("Escolha o arquivo de novo.")
        row = next(r for r in self._rows(kind) if r["file"] == name)
        most = self._most(kind, row)
        try:
            start, length = int(body["start"]), int(body["length"])
        except (KeyError, TypeError, ValueError):
            raise PlanError("Falta o começo ou a duração do corte.") from None
        if start < 0 or not 40 <= length <= most:
            raise PlanError(f"O corte deste som tem de 40 a {most} milésimos.")
        cut = hashlib.sha256(f"{src}|{key}|{start}|{length}".encode()).hexdigest()[:16]
        out = self._room() / f"cut_{cut}" / f"{name}.ogg"
        if cut not in self._cuts or not out.is_file():
            g, gen = self._gen("gen_world_sfx"), self._gen(KINDS[kind]["gen"])
            work = {"file": name, "freesound_id": src, "rate": row.get("rate") or "44100", "fade_in_ms": "3", "start_ms": str(start), "length_ms": str(length), "level_db": row["level_db"], "highpass_hz": ""}
            if kind == "steps":  # a step has no volume of its own: it sounds like the other steps of its ground
                near = [float(r["level_made"]) for r in self._rows(kind) if r["file"] != name and r["file"].rsplit("_", 1)[0] == name.rsplit("_", 1)[0]]
                work["level_db"] = f"{statistics.median(near):.1f}" if near else row["level_db"]
            folder = self._room() / f"in_{cut}"
            folder.mkdir(exist_ok=True)
            shutil.copyfile(wav, folder / f"{src}.ogg")  # the generators read by name; ffmpeg looks at the bytes
            window = (gen.RATE, gen.WINDOW_MS) if kind == "steps" else (g.LEVEL_RATE if kind == "world" else gen.RATE,)
            try:
                g.build_rows([work], str(folder), str(out.parent), g.window_measure(*window), "level_db", "level_made", getattr(gen, "PEAK_CEILING", None) if kind == "steps" else None, max_gain=getattr(gen, "MAX_GAIN", g.MAX_GAIN))
            except SystemExit as exc:
                raise PlanError("A gravação é baixa demais para este som. Escolha outra ou outro trecho." if "too quiet" in str(exc) else "Este trecho não ficou limpo. Escolha outro.") from None
            except FileNotFoundError:
                raise PlanError("Falta o ffmpeg neste computador. Instale o ffmpeg e tente de novo.") from None
            except (subprocess.CalledProcessError, AttributeError, ValueError):
                raise PlanError("Não consegui cortar este trecho. Escolha outro.") from None
            finally:
                shutil.rmtree(folder, ignore_errors=True)
            self._cuts[cut] = {"id": cut, "key": key, "start": start, "length": length, "sha": work["sha256"], "level": float(work["level_made"]), "seconds": self._seconds(out)}
        return self._cuts[cut]

    def cut_file(self, cut: str) -> Path:
        c = self._cuts.get(str(cut))
        if c is None:
            raise KeyError("Este corte não existe mais. Corte de novo.")
        return self._room() / f"cut_{c['id']}" / f"{c['key'].split('/')[1]}.ogg"

    # ---------------------------------------------------------------- the plan
    @staticmethod
    def _num(v: Any, lo: float, hi: float, what: str) -> float:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise PlanError(f"{what}: de {lo:g} a {hi:g}.")
        return int(v) if v == int(v) else round(v, 1)

    @staticmethod
    def _origin(o: Any, key: str) -> Dict[str, str]:
        o = o if isinstance(o, dict) else {}
        title = str(o.get("title") or "").strip()
        if not WORD.match(title):
            raise PlanError(f"{key}: escreva o nome da gravação.")
        if o.get("own") is True:
            return {"title": title, "author": "", "id": ""}
        m = re.fullmatch(r"https://freesound\.org/people/([^/]+)/sounds/(\d{1,9})/?", str(o.get("url") or "").strip())
        if not m or not AUTHOR.match(m.group(1)):
            raise PlanError(f"{key}: cole o endereço da página do Freesound, com o autor e o número.")
        if o.get("cc0") is not True:
            raise PlanError(f"{key}: só entram gravações com licença CC0. Confira na página e marque a caixa.")
        return {"title": title, "author": m.group(1), "id": m.group(2)}

    def _credit(self, text: str, word: str, file: str, old: Dict[str, Any], new: Dict[str, str]) -> str:
        """the file leaves the entry of the recording it had and joins the entry of the one it has"""
        begin, end = text.index("<!-- credits:begin -->"), text.index("<!-- credits:end -->")
        entry = r"- \*\*[^\n]+\*\*\n(?:  - [^\n]+\n)*?  - Source: %s\n"
        if old["url"]:
            m = re.compile(entry % re.escape(old["url"])).search(text, begin, end)
            if m:
                block = m.group(0)
                left = re.sub(rf"(?<=[ ,]){re.escape(file)}(?=,|\n)", "\0", block)
                left = re.sub(r", \0|\0, ", "", left)
                text = text[:m.start()] + ("" if "\0" in left else left) + text[m.end():]
        if new["id"]:
            url = f"https://freesound.org/people/{new['author']}/sounds/{new['id']}/"
            m = re.compile(entry % re.escape(url)).search(text, begin)
            if m:
                return text[:m.start()] + re.sub(r"(  - Used for: [^\n]+)", rf"\1, {word} {file}", m.group(0)) + text[m.end():]
            block = f"- **{new['title']}**\n  - Author: {new['author']} (Freesound)\n  - Licence: Creative Commons Zero 1.0 (CC0)\n  - Used for: {word} {file}\n  - Source: {url}\n"
            last = [m.end() for m in re.finditer(r"  - Source: https://freesound\.org/people/[^\n]+\n", text)][-1]
            text = text[:last] + block + text[last:]
        return text

    def _swap(self, key: str, given: Any, files: Dict[str, Tuple[Any, Any]], csvs: Dict[str, List[Dict[str, str]]]) -> Dict[str, Any]:
        given = given if isinstance(given, dict) else {}
        c = self._cuts.get(str(given.get("cut")))
        if c is None or c["key"] != key:
            raise PlanError(f"{key}: corte a gravação antes.")
        kind, name = key.split("/")
        k, origin = KINDS[kind], self._origin(given.get("origin"), key)
        data, rel = self.cut_file(c["id"]).read_bytes(), f"{k['dir']}/{name}.ogg"
        files[rel] = (self.path(key).read_bytes(), data)
        rows = csvs.setdefault(kind, self._rows(kind))
        row = next(r for r in rows if r["file"] == name)
        files[CREDITS] = (files[CREDITS][0], self._credit(files[CREDITS][1], k["word"], name, self._source(kind, row), origin)) if CREDITS in files else (self._read(CREDITS), self._credit(self._read(CREDITS), k["word"], name, self._source(kind, row), origin))
        row.update(author=origin["author"], title=origin["title"], start_ms=str(c["start"]), level_made=f"{c['level']:.1f}", sha256=c["sha"])
        if kind == "game":
            row.update(pack="freesound" if origin["id"] else "own", source=origin["id"], trim_ms=str(c["length"]), lowpass_hz="0")
        else:
            row.update(freesound_id=origin["id"], licence="CC0 1.0" if origin["id"] else "own work", length_ms=str(c["length"]), fade_in_ms="3", highpass_hz="")
        return c

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        files: Dict[str, Tuple[Any, Any]] = {}
        text = self._read(LOGIC)
        sets, events = self._table(text, "S.SETS"), self._table(text, "S.MONSTER_EVENTS")
        spans: Dict[Tuple[int, int], str] = {}

        def put(node: lua_tree.Node, k: str, v: float) -> None:
            c = node.child(k)
            if c is not None and lua_tree.plain(c, text) != v:
                spans[(c.start, c.end)] = f"{v:g}"
        for where, table in (("sets", sets), ("events", events)):
            for name, v in (body.get(where) or {}).items():
                node = table.child(str(name))
                if node is None or not isinstance(v, dict):
                    raise PlanError(f"{name}: som desconhecido.")
                put(node, "db", self._num(v.get("db"), -40, -8, f"{name}, volume em dB"))
                put(node, "gap", self._num(v.get("gap"), 10, 60000, f"{name}, espera em milésimos"))
        csvs: Dict[str, List[Dict[str, str]]] = {}
        moved = {str(key): self._swap(str(key), given, files, csvs) for key, given in (body.get("swaps") or {}).items()}
        for key, c in moved.items():  # how long a set sounds: the voice cap counts it
            kind, name = key.split("/")
            if kind == "monsters":
                node = next((events.child(e) for e in ("attack", "hurt", "death", "idle") if f"_{e}" in name), None)
                if node is not None and c["seconds"] * 1000 > float(node.child("ms").value):  # type: ignore[union-attr, arg-type]
                    put(node, "ms", int(-(-c["seconds"] * 1000 // 10) * 10))
            elif kind != "steps":
                for n in sets.items:
                    v = lua_tree.plain(n, text)
                    keys = [self._key(v.get("dir") or "", f) for f in v["files"]]
                    if key in keys:
                        put(n, "ms", int(-(-max(moved[f]["seconds"] if f in moved else self._seconds(self.path(f)) for f in keys) * 1000 // 10) * 10))
        now = text
        for (a, b), new in sorted(spans.items(), reverse=True):
            now = now[:a] + new + now[b:]
        files[LOGIC] = (text, now)
        for kind, rows in csvs.items():
            old, out = self._read(KINDS[kind]["csv"]), io.StringIO()
            w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
            files[KINDS[kind]["csv"]] = (old, out.getvalue())
        if "steps" in csvs:  # every ground stays at one loudness
            old = self._read(STEPS)
            level, gains, by = {r["file"]: float(r["level_made"]) for r in csvs["steps"]}, self._table(old, "F.CLASS_GAIN"), lua_tree.plain(self._table(old, "F.FILES"), old)
            gen, new = self._gen("gen_footstep_sfx"), old
            for n in sorted(gains.items, key=lambda n: -n.start):
                if any(f"steps/{f}" in moved for f in by[n.key]):
                    want = min(1.0, 10 ** ((gen.OWN_DB - 30 * math.log10(0.6) - statistics.median_high([level[f] for f in by[n.key]])) / 20))
                    new = new[:n.start] + f"{want:.2f}" + new[n.end:]
            files[STEPS] = (old, new)
        voices = body.get("voices") or {}
        if voices:
            old, out = self._read(FAMILIES), io.StringIO()
            rows, families = list(csv.DictReader(io.StringIO(old))), lua_tree.plain(self._table(text, "S.FAMILIES"), text)
            have = {r["name"]: r for r in rows}
            for name, fam in voices.items():
                if name not in have or fam not in families:
                    raise PlanError(f"{name}: voz desconhecida.")
                if have[name]["family"] != fam:
                    have[name].update(family=fam, why="hand")
            w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
            files[FAMILIES] = (old, out.getvalue())
        return {"name": "Sons do jogo", "files": files, "problems": []}

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        return {"problems": [], "changed": sorted(Path(r).name for r, (a, b) in self.plan(body)["files"].items() if a != b)}

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        lua: Optional[str] = shutil.which("luajit") or shutil.which("lua5.3")
        py = [f"client/tools/{k['gen']}.py" for k in KINDS.values()] + ["client/tools/gen_sound_levels.py", "client/tools/gen_event_sounds.py", "client/tools/gen_credits.py", "server/tools/gen_monster_families.py"]
        out = [{"label": rel, "kind": "checagem", "cmd": [sys.executable, "-I", rel, "--check"], "cwd": ""} for rel in py]
        out += [{"label": rel, "kind": "teste", "cmd": [sys.executable, "-I", rel], "cwd": ""} for rel in ("client/tools/gen_sound_mix_test.py", "tools/ci/check_credits.py")]
        out += [{"label": rel, "kind": "teste", "cmd": [lua, rel], "cwd": ""} for rel in (f"{MODULES}/game_chaossound/soundlogic_test.lua", f"{MODULES}/game_chaossound/chaossound_test.lua", f"{MODULES}/game_chaosfootsteps/footsteplogic_test.lua") if lua]
        out += [{"label": "server/tests/monstersound_test.lua", "kind": "teste", "cmd": [lua, "tests/monstersound_test.lua"], "cwd": "server"}] if lua else []
        return out
