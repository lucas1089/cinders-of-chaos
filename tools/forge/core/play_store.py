"""Play what was edited: a throwaway copy of the server, brought up with the repository's content, and the game's client.

The copy lives in tools/forge/play/ (never in git). The game folder of forge.json is only read: its server is copied, its MariaDB
programs run on a database of the copy's own, its client is started. Everything listens on 127.0.0.1.

A start brings the copy up to date first. A file the install steps leave alone is copied by itself (seconds); anything else runs
server/tools/install_all.py on the copy (about a minute).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import mechs, send_map
from .config import FORGE_DIR, ForgeConfig, ensure_under
from .jobs import JobManager, JobRecord
from .otbm_edit import OtbmDoc

HERO, ACCOUNT, PASSWORD = "Forja Teste", "forja", "forja"
DB_PORT, LOGIN_PORT, GAME_PORT = 3317, 7171, 7172
WINDOWS = os.name == "nt"
LEAVE = ("data/logs", "data/reports", "build", "src", "world-backups", "crashes")
KINDS = ("info", "reload", "go", "npc", "class", "monster", "clear", "item", "spell", "kit", "heal", "immortal", "storage")
SLOT = 1000  # squares between two pieces of map laid in the empty part of the world
MAX_RADIUS = 200


class PlayError(ValueError):
    pass


def sha(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0


def set_config(text: str) -> str:
    """config.lua of the copy: this computer only, the copy's own database"""
    want = {"ip": '"127.0.0.1"', "bindOnlyGlobalAddress": "true", "loginProtocolPort": str(LOGIN_PORT), "gameProtocolPort": str(GAME_PORT),
            "statusProtocolPort": str(LOGIN_PORT), "mysqlHost": '"127.0.0.1"', "mysqlUser": '"root"', "mysqlPass": '""',
            "mysqlDatabase": '"chaos"', "mysqlPort": str(DB_PORT), "mysqlSock": '""'}
    for key, value in want.items():
        text, n = re.subn(r"^%s[ \t]*=[^\r\n]*" % key, lambda _m: f"{key} = {value}", text, count=1, flags=re.M)
        if n != 1:
            raise PlayError(f"O config.lua do servidor não tem a linha {key}.")
    # the robots log in without the game's client (O1148); this copy takes connections of this computer only
    text = re.sub(r"^clientGuardMode[ \t]*=[^\r\n]*", 'clientGuardMode = "off"', text, count=1, flags=re.M)
    return text


def cut_map(doc: OtbmDoc, spawns: List[Dict[str, Any]], x: int, y: int, radius: int, to: Tuple[int, int]) -> Tuple[bytes, List[Dict[str, Any]], int]:
    """(otbm, monsters, tiles) of the square of `radius` round x, y on every floor, moved so that its corner is `to`"""
    x0, y0, size = max(0, x - radius), max(0, y - radius), radius * 2 + 1
    dx, dy = to[0] - x0, to[1] - y0
    inside = lambda px, py: x0 <= px < x0 + size and y0 <= py < y0 + size  # noqa: E731

    def move(it: Any) -> Any:
        if isinstance(it, int):
            return it
        out = {k: v for k, v in it.items() if k != "dr"}  # no house here: a door is a plain door
        if out.get("to") and inside(out["to"][0], out["to"][1]):
            out["to"] = [out["to"][0] + dx, out["to"][1] + dy, out["to"][2]]
        if out.get("c"):
            out["c"] = [move(q) for q in out["c"]]
        return out

    new, n = OtbmDoc(width=65535, height=65535, name="forge_area"), 0
    for z in range(16):
        for cy in range(y0 >> 5, (y0 + size - 1 >> 5) + 1):
            for cx in range(x0 >> 5, (x0 + size - 1 >> 5) + 1):
                for row in doc.chunk(cx, cy, z):
                    px, py = cx * 32 + row[0] % 32, cy * 32 + row[0] // 32
                    if inside(px, py) and row[3]:
                        new.set((px + dx, py + dy, z), [row[1], 0, [move(i) for i in row[3]]])
                        n += 1
    people = []
    for s in spawns:
        for m in s["m"]:
            px, py = s["x"] + m[1], s["y"] + m[2]
            if inside(px, py) and not m[4]:
                people.append({"name": m[0], "x": px + dx, "y": py + dy, "z": s["z"], "every": int(m[3] or 60)})
    return new.to_bytes(), people, n


class PlayStore:
    def __init__(self, cfg: ForgeConfig, jobs: JobManager, root: Optional[Path] = None) -> None:
        self.cfg, self.jobs = cfg, jobs
        self.repo = cfg.resolved_repo_dir()
        self.root = Path(root) if root else FORGE_DIR / "play"
        self.server = self.root / "server"
        self.lock = threading.Lock()
        self.db: Optional[subprocess.Popen] = None
        self.game: Optional[subprocess.Popen] = None
        self.client: Optional[subprocess.Popen] = None
        self._ids = 0
        self.laid: Dict[str, Any] = {}
        self._stale: Tuple[float, Dict[str, Any]] = (0.0, {})

    # ------------------------------------------------------------ what is there
    def home(self) -> Path:
        raw = (self.cfg.game_dir or "").strip()
        if not raw:
            raise PlayError("Aponte a pasta do jogo em tools/forge/forge.json (game_dir): a que tem server, mariadb e client.")
        home = Path(raw).expanduser().resolve()
        if not (home / "server" / "config.lua").is_file() or not (home / "server" / "data").is_dir():
            raise PlayError(f"Não achei server/config.lua em {home}. Use a pasta do pacote completo.")
        self.engine(home / "server")
        self.tool("mariadbd", home)
        return home

    @staticmethod
    def engine(server: Path) -> Path:
        for name in ("ChaosServer.exe",) if WINDOWS else ("tfs",):
            if (server / name).is_file():
                return server / name
        raise PlayError("A pasta do jogo não tem o programa do servidor deste sistema (ChaosServer.exe no Windows, tfs no Linux).")

    def tool(self, name: str, home: Optional[Path] = None) -> Path:
        path = (home or self.home()) / "mariadb" / "bin" / (name + (".exe" if WINDOWS else ""))
        if not path.is_file():
            raise PlayError(f"A pasta do jogo não tem {path.name} em mariadb/bin.")
        return path

    def client_command(self) -> Optional[List[str]]:
        try:
            home = self.home()
        except PlayError:
            return None
        if WINDOWS:
            exe = home / "client" / "CindersLauncher.exe"
            return [str(exe), "--play-local", "--dir", str(home / "client")] if exe.is_file() else None
        exe = home / "client" / "run-client.sh"
        return [str(exe)] if exe.is_file() else None

    def _note(self) -> Dict[str, Any]:
        try:
            note = json.loads((self.root / "play.json").read_text(encoding="utf-8"))
            return note if isinstance(note, dict) else {}
        except (OSError, ValueError):
            return {}

    def _remember(self, **more: Any) -> None:
        note = {**self._note(), **more}
        self.root.mkdir(parents=True, exist_ok=True)
        tmp = self.root / "play.json.tmp"
        tmp.write_text(json.dumps(note), encoding="utf-8")
        os.replace(tmp, self.root / "play.json")

    def ours(self) -> bool:
        """a server of this Forge is up (also one a Forge started before this one was opened)"""
        if self.game is not None:
            if self.game.poll() is None:
                return port_open(LOGIN_PORT)
            self.game = None
        return bool(self._note().get("up")) and port_open(LOGIN_PORT) and port_open(DB_PORT)

    def state(self) -> Dict[str, Any]:
        why = ""
        try:
            self.home()
        except PlayError as exc:
            why = str(exc)
        up = self.ours()
        log = self.root / "logs" / "server.log"
        tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-60:] if log.is_file() else []
        out: Dict[str, Any] = {"ready": not why, "reason": why, "made": self._note().get("made", ""), "running": up, "log": tail,
                               "errors": [q for q in tail if re.search(r"\berror\b|attempt to|\[Error", q, re.I)][-12:],
                               "account": ACCOUNT, "password": PASSWORD, "character": HERO, "client": self.client_command() is not None,
                               "client_running": self.client is not None and self.client.poll() is None,
                               "taken": not up and port_open(LOGIN_PORT)}
        if not why and out["made"]:
            when, plan = self._stale
            if time.time() - when > 4:
                plan = self.plan()
                self._stale = (time.time(), plan)
            out["pending"] = {"mode": plan["mode"], "count": len(plan["files"]), "files": plan["files"][:12]}
        return out

    # ------------------------------------------------------------ bringing the copy up to date
    def _installer(self) -> Any:
        path = self.repo / "server" / "tools" / "install_all.py"
        spec = importlib.util.spec_from_file_location("forge_install_all", path)
        mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        return mod

    def _direct(self) -> Dict[str, Path]:
        """data-relative name -> repository file, of every file the step `files` copies as it is"""
        ia = self._installer()
        root, out = self.repo / "server" / "data", {}
        for sub, keep, deep in ia.COPY:
            for path in (root / sub).rglob("*") if deep else (root / sub).glob("*"):
                rel = path.relative_to(root).as_posix()
                if path.is_file() and not ia.IGNORE.search(rel) and (keep is None or keep(path.name)) and rel not in ia.KEEP_SWITCH:
                    out[rel] = path
        return out

    def _rest(self, direct: Iterable[str]) -> str:
        """one digest of everything else the install reads: other data, the install tools, the SQL"""
        known, h = set(direct), hashlib.sha1()
        base = self.repo / "server"
        for top in ("data", "tools", "sql"):
            for folder, dirs, files in os.walk(base / top):
                dirs[:] = sorted(d for d in dirs if d != "__pycache__")
                for name in sorted(files):
                    path = Path(folder) / name
                    rel = path.relative_to(base).as_posix()
                    if name.endswith((".pyc", ".forge.tmp")) or (top == "tools" and name.endswith("_test.py")) or rel[5:] in known and top == "data":
                        continue
                    st = path.stat()
                    h.update(f"{rel}|{st.st_size}|{st.st_mtime_ns}\n".encode())
        return h.hexdigest()

    def plan(self) -> Dict[str, Any]:
        """{mode: none | quick | full, files: [...]}: what a start has to do to the copy"""
        note = self._note()
        if not note.get("made") or not note.get("files"):
            return {"mode": "full", "files": [], "why": "primeira vez"}
        direct = self._direct()
        if note.get("rest") != self._rest(direct):
            return {"mode": "full", "files": [], "why": "mudou algo que passa pelos passos de instalação"}
        was, files, mode = note["files"], [], "quick"
        for rel, path in direct.items():
            st = path.stat()
            old = was.get(rel)
            if old and old[1] == st.st_mtime_ns and old[2] == st.st_size:
                continue
            if old and old[0] == sha(path):
                continue
            files.append(rel)
            if old is None and rel.startswith("monster/") or old and not old[3]:
                mode = "full"  # a new monster needs its registration; a step of the install rewrites this file
        gone = [rel for rel in was if rel not in direct]
        if gone:
            files, mode = files + gone, "full"
        return {"mode": mode if files else "none", "files": sorted(files)}

    def _snapshot(self) -> Tuple[Dict[str, List[Any]], str]:
        """the repository as it is now: {file: [digest, time, size]} of what is copied, and one digest of the rest"""
        direct, files = self._direct(), {}
        for rel, path in direct.items():
            st = path.stat()
            files[rel] = [sha(path), st.st_mtime_ns, st.st_size]
        return files, self._rest(direct)

    def _record(self, seen: Tuple[Dict[str, List[Any]], str]) -> None:
        """`seen`: the snapshot of before the copy, so a file saved while it ran still counts as changed"""
        data, files = self.server / "data", {}
        for rel, row in seen[0].items():
            there = data / rel
            files[rel] = [*row, there.is_file() and sha(there) == row[0]]
        self._remember(files=files, rest=seen[1])
        self._stale = (0.0, {})

    def _make(self, home: Path) -> None:
        if self.server.exists():
            shutil.rmtree(ensure_under(self.server, self.root))
        self.root.mkdir(parents=True, exist_ok=True)
        skip = {(home / "server" / q).resolve() for q in LEAVE}
        shutil.copytree(home / "server", self.server, ignore=lambda folder, names: [n for n in names if (Path(folder) / n).resolve() in skip])
        for name in ("logs", "data/logs", "data/reports"):
            (self.server / name).mkdir(parents=True, exist_ok=True)

    def _finish(self) -> None:
        """the lines of our own in the copy: config, helper"""
        cfg = self.server / "config.lua"
        text = cfg.read_text(encoding="latin-1")
        new = set_config(text)
        if new != text:
            cfg.write_text(new, encoding="latin-1", newline="")
        here = FORGE_DIR / "playtest"
        shutil.copyfile(here / "forge_play_core.lua", self.server / "data" / "forge_play_core.lua")
        shutil.copyfile(here / "forge_play.lua", self.server / "data" / "scripts" / "zz_forge_play.lua")
        shutil.copyfile(here / "forge_bots_core.lua", self.server / "data" / "forge_bots_core.lua")
        shutil.copyfile(here / "forge_bots.lua", self.server / "data" / "scripts" / "zz_forge_robots.lua")

    # ------------------------------------------------------------ database and server
    def _env(self) -> Dict[str, str]:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CHAOS_", "MYSQL_"))}
        env["TZ"] = "America/Sao_Paulo"
        return env

    def _spawn(self, cmd: List[str], cwd: Path, log: Path, env: Dict[str, str]) -> subprocess.Popen:
        log.parent.mkdir(parents=True, exist_ok=True)
        more: Dict[str, Any] = {"creationflags": 0x08000000 | 0x00000200} if WINDOWS else {"start_new_session": True}
        with open(log, "wb") as out:
            return subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=env, **more)

    def _sql(self, text: str, database: str = "chaos", force: bool = False) -> str:
        cmd = [str(self.tool("mariadb")), "--no-defaults", "--host=127.0.0.1", f"--port={DB_PORT}", "--user=root", "--batch", "--skip-column-names"]
        r = subprocess.run(cmd + (["--force"] if force else []) + ([database] if database else []), input=text.encode("utf-8"), capture_output=True, timeout=120, env=self._env())
        if r.returncode and not force:
            raise PlayError("O banco recusou: " + r.stderr.decode("utf-8", "replace").strip()[:300])
        return r.stdout.decode("utf-8", "replace")

    def _db_up(self) -> None:
        if port_open(DB_PORT):
            if self._note().get("db") or self.db is not None:
                return
            raise PlayError(f"Outro programa usa a porta {DB_PORT}. Feche-o e tente de novo.")
        home, data = self.home(), self.root / "database"
        base = home / "mariadb"
        root_user = [] if WINDOWS or os.geteuid() else ["--user=root"]
        if not (data / "mysql").is_dir():
            if WINDOWS:
                cmd = [str(self.tool("mariadb-install-db", home)), f"--datadir={data}", f"--port={DB_PORT}"]
            else:
                cmd = [str(base / "scripts" / "mariadb-install-db"), "--no-defaults", f"--basedir={base}", f"--datadir={data}",
                       "--auth-root-authentication-method=normal", "--skip-test-db", *root_user]
            r = subprocess.run(cmd, capture_output=True, timeout=180, env=self._env())
            if r.returncode:
                raise PlayError("O banco não foi criado: " + (r.stderr or r.stdout).decode("utf-8", "replace").strip()[-300:])
        cmd = [str(self.tool("mariadbd", home)), "--no-defaults", *root_user, f"--basedir={base}", f"--datadir={data}", f"--port={DB_PORT}",
               "--bind-address=127.0.0.1", "--skip-name-resolve", "--max-allowed-packet=64M", "--innodb-buffer-pool-size=256M"]
        if not WINDOWS:
            sock = "/tmp/forge-play-%s.sock" % hashlib.sha1(str(self.root).encode()).hexdigest()[:12]
            cmd += [f"--plugin-dir={base}/lib/plugin", f"--lc-messages-dir={base}/share", f"--socket={sock}"]
        self.db = self._spawn(cmd, self.root, self.root / "logs" / "database.log", self._env())
        for _ in range(120):
            if self.db.poll() is not None:
                break
            if port_open(DB_PORT):
                self._remember(db=True)
                return
            time.sleep(0.5)
        raise PlayError("O banco não subiu. Veja tools/forge/play/logs/database.log.")

    def _db_fill(self) -> None:
        if self._sql("SHOW DATABASES LIKE 'chaos'", "").strip() and self._note().get("filled"):
            return
        self._sql("DROP DATABASE IF EXISTS chaos; CREATE DATABASE chaos CHARACTER SET utf8mb4", "")
        for path in sorted((self.server / "sql-setup").glob("*.sql")):
            self._sql(path.read_text(encoding="utf-8", errors="replace"), force=True)
        self._remember(filled=True)

    def _hero(self) -> None:
        """the test character: a copy of the package's Test Warrior, on an account of its own, never logged in"""
        cols = "vocation,level,experience,health,healthmax,mana,manamax,cap,soul,looktype,lookaddons,sex,town_id,posx,posy,posz"
        self._sql(f"INSERT IGNORE INTO accounts (name, password, type, creation) VALUES ('{ACCOUNT}', SHA1('{PASSWORD}'), 1, UNIX_TIMESTAMP());"
                  f"INSERT INTO players (name, group_id, account_id, lastlogin, {cols}) SELECT '{HERO}', 1, a.id, 0, {', '.join('p.' + c for c in cols.split(','))} "
                  f"FROM accounts a JOIN players p ON p.name = 'Test Warrior' WHERE a.name = '{ACCOUNT}' AND NOT EXISTS (SELECT 1 FROM players q WHERE q.name = '{HERO}');"
                  f"INSERT IGNORE INTO player_storage (player_id, `key`, value) SELECT id, 7100252, 101 FROM players WHERE name = '{HERO}';")
        campaign = self.server / "data" / "scripts" / "chaos" / "campaign_config.lua"
        if campaign.is_file():  # the campaign sends a character without it out of its later zones
            body = campaign.read_text(encoding="utf-8", errors="replace")
            hit = re.search(r"^\s*storage = \{base = (\d+),[^\n]*\bfinished = (\d+)", body, re.M)
            if hit:
                self._sql(f"INSERT IGNORE INTO player_storage (player_id, `key`, value) SELECT id, {int(hit.group(1)) + int(hit.group(2))}, 1 FROM players WHERE name = '{HERO}'")
        if not self._sql(f"SELECT id FROM players WHERE name = '{HERO}'").strip():
            raise PlayError("O personagem de teste não foi criado: falta o Test Warrior em server/sql-setup da pasta do jogo.")

    def stop(self, tell: Any = None) -> Dict[str, Any]:
        if self.ours() or (self.game is not None and self.game.poll() is None):
            (self.server / "stop.request").write_text("stop\n", encoding="ascii")
            if tell:
                tell(10, "Fechando o servidor de teste. Ele salva antes.")
            for _ in range(120):
                if (self.game is None or self.game.poll() is not None) and not port_open(LOGIN_PORT):
                    break
                time.sleep(0.5)
            else:
                if self.game is None:
                    raise PlayError("O servidor de teste não fechou. Feche a janela dele e tente de novo.")
                self.game.terminate()
                self.game.wait(20)
        self.game = None
        self._remember(up=False)
        return {"ok": True}

    def close(self) -> Dict[str, Any]:
        """server and database down"""
        self.stop()
        if port_open(DB_PORT) and (self.db is not None or self._note().get("db")):
            try:
                self._sql("SHUTDOWN", "")
            except PlayError:
                pass
            for _ in range(60):
                if not port_open(DB_PORT):
                    break
                time.sleep(0.5)
        if self.db is not None:
            try:
                self.db.wait(20)
            except subprocess.TimeoutExpired:
                self.db.terminate()
        self.db = None
        self._remember(db=False)
        return {"ok": True}

    def forget(self) -> Dict[str, Any]:
        """throws the copy and its database away; the game folder is not touched"""
        self.close()
        for name in ("server", "database", "logs"):
            path = ensure_under(self.root / name, self.root)
            if path.is_dir():
                shutil.rmtree(path)
        (self.root / "play.json").unlink(missing_ok=True)
        return {"ok": True}

    def _bring_up(self, rec: JobRecord, fresh: bool) -> None:
        def tell(pct: int, text: str) -> None:
            if rec.cancel_requested:
                raise PlayError("Cancelado.")
            rec.progress = pct
            rec.output = text

        home = self.home()
        if not self.ours() and port_open(LOGIN_PORT):
            raise PlayError(f"Já existe um servidor na porta {LOGIN_PORT} deste computador. Feche-o e tente de novo.")
        tell(3, "Vendo o que mudou.")
        build = home / "BUILD_INFO.txt"
        engine = self.engine(home / "server").stat()
        origin = [str(home), sha(build) if build.is_file() else "", engine.st_size, engine.st_mtime_ns]
        note = self._note()
        if fresh or note.get("origin") != origin or not (self.server / "config.lua").is_file():
            self.stop(tell)
            tell(8, "Copiando o servidor da pasta do jogo.")
            self._make(home)
            self._remember(origin=origin, made="", files={}, rest="", filled=False)
        seen = self._snapshot()  # before the plan: what is saved from here on waits for the next start
        plan = self.plan()
        only_monsters = plan["mode"] == "quick" and all(f.startswith("monster/") for f in plan["files"])
        if self.ours() and plan["mode"] != "none" and not only_monsters:
            self.stop(tell)
        if plan["mode"] == "full":
            tell(15, "Subindo o banco de teste.")
            self._finish()
            self._db_up()
            self._db_fill()
            tell(20, "Instalando o conteúdo do repositório na cópia. Leva cerca de um minuto.")
            rc, text = self.jobs.run_command(rec, [
                sys.executable, "-I", str(self.repo / "server" / "tools" / "install_all.py"), str(self.server), "--quiet", "--mysql", str(self.tool("mariadb", home)),
                "--db", "chaos", "--db-host", "127.0.0.1", "--db-port", str(DB_PORT), "--db-user", "root"], cwd=str(self.repo), timeout=1200)
            (self.root / "logs").mkdir(exist_ok=True)
            (self.root / "logs" / "install.log").write_text(text, encoding="utf-8")
            if rc:
                bad = [q for q in text.splitlines() if re.search(r"\[FAIL|ERROR|failed|exited with", q)]
                raise PlayError("A instalação falhou: " + (" | ".join(bad[:4]) or text[-400:]))
            self._finish()
            self._record(seen)
            self._remember(made=time.strftime("%Y-%m-%d %H:%M"))
        elif plan["mode"] == "quick":
            tell(60, f"Copiando {len(plan['files'])} arquivo(s) mudado(s).")
            data = self.repo / "server" / "data"
            for rel in plan["files"]:
                dst = ensure_under(self.server / "data" / rel, self.server / "data")
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(data / rel, dst)
            self._record(seen)
            if self.ours():
                self.ask([{"do": "reload", "what": "monsters"}])
        self._finish()
        if not self.ours():
            tell(75, "Subindo o servidor de teste.")
            self._db_up()
            self._db_fill()
            self._hero()
            for name in ("stop.request", "data/forge_play.in", "data/forge_play.out"):
                (self.server / name).unlink(missing_ok=True)
            for old in (self.server / "data" / "world").glob("forge_area_*.otbm"):
                old.unlink()
            log = self.root / "logs" / "server.log"
            self.game = self._spawn([str(self.engine(self.server))], self.server, log, self._env())
            self._remember(up=True)  # said now: a Forge closed while the server starts finds it again and can stop it
            for _ in range(360):
                text = log.read_text(encoding="utf-8", errors="replace")
                if "Server Online" in text and port_open(LOGIN_PORT):
                    break
                if self.game.poll() is not None or rec.cancel_requested:
                    self.game = None if self.game.poll() is not None else self.game
                    raise PlayError("O servidor de teste não subiu: " + " | ".join(q for q in text.splitlines()[-6:] if q.strip()))
                time.sleep(0.5)
            else:
                raise PlayError("O servidor de teste não respondeu em três minutos. Veja o registro.")

    # ------------------------------------------------------------ talking to the running game
    def ask(self, wants: List[Dict[str, Any]], wait: float = 6.0) -> List[Dict[str, Any]]:
        """sends requests to the helper in the copy and returns its answers, in order"""
        with self.lock:
            inbox, outbox = self.server / "data" / "forge_play.in", self.server / "data" / "forge_play.out"
            until = time.time() + wait
            while inbox.exists():
                if time.time() > until:
                    raise PlayError("O servidor de teste não está lendo os pedidos. Veja o registro.")
                time.sleep(0.1)
            rows = []
            for w in wants:
                self._ids += 1
                rows.append({**w, "id": f"{int(time.time())}-{self._ids}"})
            seen = outbox.stat().st_size if outbox.is_file() else 0
            tmp = inbox.with_suffix(".tmp")
            tmp.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            os.replace(tmp, inbox)
            got: Dict[str, Dict[str, Any]] = {}
            until = time.time() + wait
            while time.time() < until and len(got) < len(rows):
                time.sleep(0.15)
                if not outbox.is_file():
                    continue
                with open(outbox, "rb") as f:
                    f.seek(seen)
                    for line in f.read().decode("utf-8", "replace").splitlines():
                        try:
                            a = json.loads(line)
                            got[a["id"]] = a
                        except (ValueError, KeyError):
                            pass  # the last line is still being written
            return [got.get(r["id"]) or {"ok": False, "text": "sem resposta"} for r in rows]

    def info(self) -> Dict[str, Any]:
        return self.ask([{"do": "info"}])[0] if self.ours() else {"online": False}

    def do(self, wants: Any) -> Dict[str, Any]:
        if not isinstance(wants, list) or not 0 < len(wants) <= 30 or not all(isinstance(w, dict) and w.get("do") in KINDS for w in wants):
            raise PlayError("Pedido desconhecido.")
        if not self.ours():
            raise PlayError("O servidor de teste está parado. Use Testar no jogo.")
        return {"ok": True, "answers": self.ask(wants)}

    def lay_map(self, editor: Any, x: int, y: int, z: int, radius: int) -> List[Dict[str, Any]]:
        """the editor's map round a square, laid in an empty part of the running world; the requests that take the character there"""
        people, (dx, dy), _size = self.lay(editor, x, y, radius, z)
        wants: List[Dict[str, Any]] = [{"do": "go", "x": x + dx, "y": y + dy, "z": z}]
        if people:
            wants.insert(0, {"do": "spawns", "list": people[:5000]})
        return wants

    def lay(self, editor: Any, x: int, y: int, radius: int, z: int = 7) -> Tuple[List[Dict[str, Any]], Tuple[int, int], int]:
        """(monsters of the piece at their new places, how far the piece moved, its side)"""
        radius = max(8, min(MAX_RADIUS, radius))
        with editor.lock:
            doc = editor._need()
            spawns = list(editor.spawns)
        size = radius * 2 + 1
        start = int(self._note().get("slot") or 0)
        for i in range(start, start + 30):
            to = (SLOT + (i % 30) * SLOT, SLOT + (i // 30 % 25) * SLOT)
            if self.ask([{"do": "empty", "x": to[0], "y": to[1], "z": 7, "w": size, "h": size}])[0].get("ok"):
                break
        else:
            raise PlayError("Não achei lugar vazio no mundo de teste. Feche o servidor de teste e abra de novo.")
        with editor.lock:
            raw, people, tiles = cut_map(doc, spawns, x, y, radius, to)
        if not tiles:
            raise PlayError("Não há nada do mapa nesse lugar.")
        name = f"forge_area_{i}.otbm"
        (self.server / "data" / "world" / name).write_bytes(raw)
        self._remember(slot=i + 1)
        got = self.ask([{"do": "map", "file": name}], wait=60)[0]
        if not got.get("ok"):
            raise PlayError(f"O servidor recusou o pedaço do mapa: {got.get('text')}")
        dx, dy = to[0] - max(0, x - radius), to[1] - max(0, y - radius)
        self.laid = self._things(editor, spawns, (x, y, z), (max(0, x - radius), max(0, y - radius), max(0, x - radius) + size - 1, max(0, y - radius) + size - 1), dx, dy)
        return people, (dx, dy), size

    def _things(self, editor: Any, spawns: List[Dict[str, Any]], at: Tuple[int, int, int], box: Tuple[int, int, int, int], dx: int, dy: int) -> Dict[str, Any]:
        """the NPCs and the mechanisms of the piece, put on the laid map (O1166): {npcs (at their new places), mechs, left (what was not laid and why)}"""
        npcs = [{"name": m[0], "x": s["x"] + m[1] + dx, "y": s["y"] + m[2] + dy, "z": s["z"]} for s in spawns for m in s["m"]
                if m[4] and box[0] <= s["x"] + m[1] <= box[2] and box[1] <= s["y"] + m[2] <= box[3]][:200]
        with editor.lock:
            good, left = mechs.piece(editor, box, at)
        if npcs:
            got = self.ask([{"do": "npcs", "list": npcs}], wait=20)[0]
            for i in got.get("bad") if got.get("ok") and isinstance(got.get("bad"), list) else []:
                npcs[i - 1]["bad"] = True
        if good:
            moved = send_map._tools(self.repo).MM.moved(good, dx, dy)
            got = self.ask([{"do": "mechs", "level": 1, "list": moved}], wait=20)[0]
            if not got.get("ok"):
                left.append({"pos": list(at), "text": f"Os mecanismos ficaram de fora: {got.get('text')}."})
                good = []
        return {"npcs": npcs, "mechs": len(good), "left": left}

    def open_client(self) -> bool:
        cmd = self.client_command()
        if cmd is None or (self.client is not None and self.client.poll() is None):
            return False
        env = {**os.environ, "CHAOS_FORGE_PLAY": "1", "CHAOS_LIVE_ACCOUNT": ACCOUNT, "CHAOS_LIVE_PASSWORD": PASSWORD, "CHAOS_LIVE_CHARACTER": HERO, "CHAOS_UPDATE_OFF": "1"}
        self.client = self._spawn(cmd, Path(cmd[-1] if WINDOWS else cmd[0]).parent if not WINDOWS else Path(cmd[-1]), self.root / "logs" / "client.log", env)
        return True

    def go(self, wants: Any, area: Any, editor: Any, fresh: bool = False, client: bool = True) -> Dict[str, Any]:
        """the one click: copy up to date, server up, client open, the character where it was asked"""
        wants = wants if isinstance(wants, list) else []
        if wants and (len(wants) > 30 or not all(isinstance(w, dict) and w.get("do") in KINDS for w in wants)):
            raise PlayError("Pedido desconhecido.")
        if any(j["kind"] == "play" and j["status"] == "running" for j in self.jobs.list()):
            raise PlayError("Já estou preparando o teste.")
        self.home()
        spot = None
        if isinstance(area, dict):
            spot = tuple(int(area[k]) for k in ("x", "y", "z")) + (int(area.get("radius") or 64),)

        def run(rec: JobRecord) -> None:
            try:
                self._bring_up(rec, fresh)
                todo = list(wants)
                if spot:
                    rec.progress, rec.output = 92, "Levando o pedaço do mapa para o jogo."
                    todo = self.lay_map(editor, *spot) + todo
                shut = self.client is not None and self.client.poll() is not None  # the owner closed it; the character may still stand in the game
                opened = self.open_client() if client and (shut or not self.info().get("online")) else False
                answers = self.ask(todo) if todo else []
                rec.result = {"answers": answers, "client": opened, "online": bool(self.info().get("online"))}
                bad = [a["text"] for a in answers if not a.get("ok")]
                rec.output = "Pronto." if not bad else "Pronto, mas: " + "; ".join(bad)
            except PlayError as exc:
                rec.output = str(exc)
                rec.status = "canceled" if rec.cancel_requested else "failed"

        return self.jobs.start(kind="play", label="Testar no jogo", runner=run, assignee="forge-play")
