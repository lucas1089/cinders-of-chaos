"""Keep the Forge up to date (O1184): the newest version of the project, and the files that are not in git (the map, the items, the
monsters and NPCs of the base, the sprite pair) from the newest package on GitHub.

GitHub is asked through the owner's own `gh`; without it, the public addresses. No token is read here. What comes down is held to the
sha256 GitHub gives for it, unpacked by a closed list of names into tools/forge/out/files/vN and only then used: a broken download never
touches the files in use. The version of the project only moves forward (`git merge --ff-only`): own changes are never lost."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, BinaryIO, Callable, Dict, List, Optional, Tuple

from .config import ForgeConfig, ensure_under
from .jobs import JobManager, JobRecord
from .publish_store import PublishError, PublishStore

WINDOWS = os.name == "nt"
TAG = re.compile(r"^winpkg-(\d+)$")
# the packages of a release and what is taken out of each: (file, [(name inside, where it goes)])
WANT: List[Tuple[str, List[Tuple[str, str]]]] = [
    ("CindersOfChaos-MapFiles.zip", [(r"^[^/]+/data/1098/(Tibia\.(?:dat|spr|otfi))$", r"pair/\1"), (r"^[^/]+/(luajit/[\w.-]+)$", r"\1")]),
    ("CindersOfChaos-Server-Windows.zip", [(r"^[^/]+/server/(data/.+)$", r"server/\1"), (r"^[^/]+/server/(config\.lua)$", r"server/\1")]),
]
NEEDED = ("pair/Tibia.dat", "pair/Tibia.spr", "server/data/items/items.otb", "server/data/items/items.xml", "server/data/monster/monsters.xml")
DAT_SIGNATURE = (0x42A3).to_bytes(4, "little")
SPARE = 512 * 1024 * 1024  # free space left after the unpacking
CHUNK = 1024 * 1024
SEEN_FOR = 600  # seconds an answer of GitHub is good for, unless the page asks anew


class SyncError(ValueError):
    pass


def mb(n: float) -> str:
    return f"{n / 1024 ** 3:.1f} GB".replace(".", ",") if n >= 1024 ** 3 else f"{max(1, round(n / 1024 ** 2))} MB"


def newest(releases: Any) -> Optional[Dict[str, Any]]:
    """the package with the highest number that has every file of WANT, or None"""
    best: Optional[Dict[str, Any]] = None
    for r in releases if isinstance(releases, list) else []:
        m = TAG.match(str(r.get("tag_name") or "")) if isinstance(r, dict) else None
        if not m or r.get("draft"):
            continue
        have = {a.get("name"): a for a in r.get("assets") or [] if a.get("state", "uploaded") == "uploaded"}
        if all(n in have for n, _ in WANT) and (best is None or int(m[1]) > best["n"]):
            best = {"n": int(m[1]), "at": str(r.get("published_at") or ""), "assets": [
                {"id": int(have[n]["id"]), "name": n, "size": int(have[n]["size"]), "digest": str(have[n].get("digest") or ""), "url": str(have[n].get("browser_download_url") or "")} for n, _ in WANT]}
    return best


def places(name: str, members: List[str]) -> Dict[str, str]:
    """member of a package -> where it goes; everything else stays in the package"""
    rules = [(re.compile(a), b) for a, b in dict(WANT)[name]]
    out: Dict[str, str] = {}
    for m in members:
        if m.endswith("/") or "\\" in m or ".." in m.split("/") or ":" in m:
            continue
        for rx, to in rules:
            if rx.match(m):
                out[m] = rx.sub(to, m)
                break
    return out


def luajit_dir(files: Path) -> Optional[Path]:
    """the luajit that came with the files, for a Windows without one"""
    d = files / "luajit"
    return d if WINDOWS and (d / "luajit.exe").is_file() else None


class SyncStore:
    def __init__(self, cfg: ForgeConfig, jobs: JobManager, publish: PublishStore, use: Callable[[str, str], None], root: Optional[Path] = None) -> None:
        self.cfg, self.jobs, self.publish, self.use = cfg, jobs, publish, use
        self.root = Path(root) if root else cfg.out_dir() / "files"
        self.lock = threading.Lock()
        self.seen: Tuple[float, Dict[str, Any]] = (0.0, {})
        self.work = threading.Lock()  # a stopped job may still be on its way out

    # ------------------------------------------------------------ what is here
    def current(self) -> Optional[Path]:
        """the folder of ours the settings point at"""
        pair = self.cfg.resolved_pair_dir()
        d = pair.parent if pair else None
        return d if d and d.parent == self.root.resolve() and (d / "files.json").is_file() else None

    @staticmethod
    def _note(d: Optional[Path]) -> Dict[str, Any]:
        try:
            note = json.loads((d / "files.json").read_text(encoding="utf-8")) if d else {}
            return note if isinstance(note, dict) else {}
        except (OSError, ValueError):
            return {}

    def _before(self) -> Dict[str, str]:
        try:
            b = json.loads((self.root / "before.json").read_text(encoding="utf-8"))
            return {k: str(b.get(k) or "") for k in ("base_dir", "pair_dir")} if isinstance(b, dict) else {}
        except (OSError, ValueError):
            return {}

    def tools(self) -> List[Dict[str, Any]]:
        """the programs the Forge calls, and how to get a missing one"""
        pip = f'"{sys.executable}" -m pip install'
        rows = [("git", "Atualizar e publicar", ("git",), "winget install Git.Git", "sudo apt install git"),
                ("LuaJIT ou Lua 5.3", "Regras do servidor: simulações, mapas e missões", ("luajit", "lua5.3", "lua53"), "Vem junto nos pacotes novos do jogo.", "sudo apt install luajit"),
                ("gh", "Abrir o PR sozinho e baixar os arquivos quando o projeto é fechado", ("gh",), "winget install GitHub.cli", "sudo apt install gh"),
                ("ffmpeg", "Cortar sons e gravar vídeos", ("ffmpeg",), "winget install Gyan.FFmpeg", "sudo apt install ffmpeg")]
        out = [{"name": n, "use": use, "have": any(shutil.which(x) for x in names), "how": win if WINDOWS else nix} for n, use, names, win, nix in rows]
        for mod, name, use in (("numpy", "numpy", "Gerador de mundo, checagem de mapas e imagens"), ("PIL", "Pillow", "Imagens e sprites")):
            out.append({"name": name, "use": use, "have": importlib.util.find_spec(mod) is not None, "how": f"{pip} {name}"})
        return out

    # ------------------------------------------------------------ what is new
    def _get(self, url: str, have: int = 0, timeout: int = 30) -> Any:
        head = {"User-Agent": "cinders-forge", "Accept": "application/octet-stream" if have or "/releases/download/" in url else "application/vnd.github+json"}
        if have:
            head["Range"] = f"bytes={have}-"
        return urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=timeout)

    def _releases(self, slug: str) -> Any:
        path = f"repos/{slug}/releases?per_page=60"
        got = self.publish.gh(path)
        if got is not None:
            return got
        try:
            with self._get(f"https://api.github.com/{path}") as r:
                return json.loads(r.read().decode("utf-8"))
        except (OSError, ValueError) as e:
            raise SyncError("Não consegui ver os pacotes no GitHub. Confira a internet, ou entre com gh auth login se o projeto for fechado.") from e

    def forge(self, fetch: bool = True, timeout: int = 60) -> Dict[str, Any]:
        """how far this copy of the project is behind the main branch"""
        p = self.publish
        if not p.git("rev-parse", "--is-inside-work-tree", ok=False).strip():
            return {"git": False, "behind": 0, "news": []}
        main = p.main()
        if fetch:
            p.git("fetch", "--quiet", "origin", main, timeout=timeout)
        br, ref = p.branch(), f"origin/{main}"
        n = p.git("rev-list", "--count", f"HEAD..{ref}", ok=False).strip()
        return {"git": True, "branch": br, "on_main": br == main, "behind": int(n) if n.isdigit() else 0, "commit": p.git("rev-parse", "--short", "HEAD", ok=False).strip(),
                "at": p.git("log", "-1", "--format=%cI", ok=False).strip(), "news": p.git("log", "-12", "--format=%s", f"HEAD..{ref}", ok=False).splitlines()}

    def state(self, fresh: bool = False) -> Dict[str, Any]:
        with self.lock:
            if fresh or not self.seen[1] or time.time() - self.seen[0] > SEEN_FOR:
                bad: List[str] = []
                try:
                    code = self.forge()
                except PublishError as e:
                    bad.append(str(e))
                    code = self.forge(fetch=False)
                pack = None
                try:
                    slug = self.publish.slug()
                    pack = newest(self._releases(slug)) if slug else None
                except SyncError as e:
                    bad.append(str(e))
                self.seen = (time.time(), {"forge": code, "pack": pack, "errors": bad})
            code, pack, bad = (self.seen[1][k] for k in ("forge", "pack", "errors"))
        here = self.current()
        note, own = self._note(here), self.cfg.to_public_dict()
        return {"auto": bool(self.cfg.auto_update), "forge": code, "errors": bad, "tools": self.tools(), "checked": self.seen[0],
                "files": {"have": note.get("n") or 0, "at": note.get("at") or "", "ready": own["pair_ready"] and own["base_dir_exists"], "own": here is None and bool(self.cfg.pair_dir or self.cfg.base_dir),
                          "back": bool(self._before()) and here is not None,
                          "new": {"n": pack["n"], "at": pack["at"], "size": mb(sum(a["size"] for a in pack["assets"]))} if pack and pack["n"] != note.get("n") else None}}

    # ------------------------------------------------------------ the files
    def _open(self, rec: JobRecord, a: Dict[str, Any], have: int) -> Tuple[BinaryIO, Callable[[], str]]:
        """the bytes of a package from `have` on, and a check at the end that gives the error, if any"""
        slug, tool = self.publish.slug(), shutil.which("gh")
        path = f"repos/{slug}/releases/assets/{a['id']}"
        if tool and self.publish.gh(path) is not None:
            err = tempfile.TemporaryFile()
            cmd = [tool, "api", "-H", "Accept: application/octet-stream", *(["-H", f"Range: bytes={have}-"] if have else []), path]
            proc = subprocess.Popen(cmd, cwd=str(self.publish.repo), stdout=subprocess.PIPE, stderr=err)
            rec.current_proc = proc

            def end() -> str:
                proc.stdout.close()
                code = proc.wait()
                rec.current_proc = None
                err.seek(0)
                text = err.read().decode("utf-8", "replace").strip()
                err.close()
                return (text[-300:] or "O gh parou no meio.") if code else ""

            return proc.stdout, end
        try:
            r = self._get(a["url"], have)
        except (OSError, ValueError) as e:
            raise SyncError("O GitHub não entregou o arquivo. Se o projeto for fechado, entre com gh auth login.") from e
        if have and r.status != 206:  # the whole file again: the part here is of no use
            r.close()
            raise SyncError("O GitHub não continua um download parado. Tente de novo.")

        def done() -> str:
            r.close()
            return ""

        return r, done

    def _download(self, rec: JobRecord, a: Dict[str, Any], lo: int, hi: int) -> Path:
        done = ensure_under(self.root / f"{a['id']}-{a['name']}", self.root)
        part = done.with_name(done.name + ".part")
        if done.is_file() and done.stat().st_size == a["size"]:
            return done
        for turn in range(3):  # a line that drops goes on where it stopped
            have = part.stat().st_size if part.is_file() else 0
            if have > a["size"]:
                part.unlink()
                have = 0
            if have == a["size"]:
                break
            try:
                stream, end = self._open(rec, a, have)
                with part.open("ab") as out:
                    while True:
                        block = stream.read(CHUNK)
                        if not block or rec.cancel_requested:
                            break
                        out.write(block)
                        have += len(block)
                        rec.progress = lo + int((hi - lo) * min(have, a["size"]) / max(1, a["size"]))
                        rec.output = f"Baixando {a['name']}: {mb(have)} de {mb(a['size'])}."
                why = "" if rec.cancel_requested else end()
            except (OSError, SyncError) as e:
                why = str(e) if isinstance(e, SyncError) else "A internet caiu no meio do download."
                if turn == 1:  # what is here may be the reason: once from the start
                    part.unlink(missing_ok=True)
            if rec.cancel_requested:
                raise SyncError("Parado. O que já baixou fica para a próxima vez.")
            if have != a["size"] and turn == 2:
                raise SyncError(f"{why or 'O download parou no meio.'} O que já baixou fica: tente de novo.")
        rec.output = f"Conferindo {a['name']}."
        want = a["digest"].partition("sha256:")[2]
        if want:
            h = hashlib.sha256()
            with part.open("rb") as fh:
                for block in iter(lambda: fh.read(CHUNK), b""):
                    h.update(block)
            if h.hexdigest() != want:
                part.unlink()
                raise SyncError(f"{a['name']} chegou com defeito e foi apagado. Tente de novo.")
        os.replace(part, done)
        return done

    def _unpack(self, rec: JobRecord, zips: List[Path], names: List[str], to: Path, lo: int, hi: int) -> None:
        open_zips: List[zipfile.ZipFile] = []
        broken = False
        try:
            for path in zips:
                open_zips.append(zipfile.ZipFile(path))
            todo = [(z, i, where) for z, n in zip(open_zips, names) for i in z.infolist() for where in [places(n, [i.filename]).get(i.filename)] if where]
            total, done = sum(i.file_size for _z, i, _w in todo), 0
            if shutil.disk_usage(self.root).free < total + SPARE:
                raise SyncError(f"Falta espaço no disco: preciso de {mb(total + SPARE)} livres.")
            for z, i, where in todo:
                if rec.cancel_requested:
                    raise SyncError("Parado. O que já baixou fica para a próxima vez.")
                put = ensure_under(to / where, to)
                put.parent.mkdir(parents=True, exist_ok=True)
                with z.open(i) as src, put.open("wb") as out:
                    for block in iter(lambda: src.read(CHUNK), b""):
                        out.write(block)
                        done += len(block)
                        rec.progress = lo + int((hi - lo) * done / max(1, total))
                rec.output = f"Abrindo os arquivos: {mb(done)} de {mb(total)}."
        except (zipfile.BadZipFile, EOFError) as e:
            broken = True
            raise SyncError("Um pacote chegou com defeito. Tente de novo.") from e
        finally:
            for z in open_zips:
                z.close()
            if broken:
                for path in zips:
                    path.unlink(missing_ok=True)

    @staticmethod
    def _good(d: Path) -> None:
        for n in NEEDED:
            if not (d / n).is_file():
                raise SyncError(f"O pacote veio sem {n}. Nada mudou aqui.")
        with (d / "pair" / "Tibia.dat").open("rb") as fh:
            if fh.read(4) != DAT_SIGNATURE:
                raise SyncError("O par do pacote não é o da versão 10.98. Nada mudou aqui.")
        if not list((d / "server" / "data" / "world").glob("*.otbm")):
            raise SyncError("O pacote veio sem o mapa. Nada mudou aqui.")

    def _clean(self, keep: Path) -> None:
        """older folders and packages of ours; one that Windows still holds goes the next time"""
        for d in list(self.root.iterdir()):
            if d == keep or d.name == "before.json":
                continue
            if d.is_dir() and not d.is_symlink() and re.fullmatch(r"\.new|\.old-v\d+|v\d+", d.name):
                if d.name.startswith("v"):  # renamed first: a folder Windows still reads stays whole
                    if not (d / "files.json").is_file():
                        continue
                    try:
                        d = d.rename(d.with_name(f".old-{d.name}"))
                    except OSError:
                        continue
                shutil.rmtree(d, ignore_errors=True)
            elif d.is_file() and re.fullmatch(r"\d+-CindersOfChaos-[\w-]+\.zip(\.part)?", d.name):
                try:
                    d.unlink()
                except OSError:
                    pass

    def _files(self, rec: JobRecord, lo: int, hi: int) -> str:
        slug = self.publish.slug()
        if not slug:
            raise SyncError("Esta pasta não veio do GitHub: não sei de onde baixar.")
        rec.output = "Procurando o pacote mais novo."
        pack = newest(self._releases(slug))
        if not pack:
            raise SyncError("Não achei um pacote com os arquivos no GitHub.")
        here = self.current()
        if self._note(here).get("n") == pack["n"]:
            return f"Os arquivos já são os do pacote {pack['n']}."
        self.root.mkdir(parents=True, exist_ok=True)
        size = sum(a["size"] for a in pack["assets"])
        if shutil.disk_usage(self.root).free < size + SPARE:
            raise SyncError(f"Falta espaço no disco: preciso de {mb(size + SPARE)} livres.")
        zips, at, cut = [], lo, lo + (hi - lo) * 0.8
        for a in pack["assets"]:
            to = at + (cut - lo) * a["size"] / size
            zips.append(self._download(rec, a, int(at), int(to)))
            at = to
        new, final = self.root / ".new", self.root / f"v{pack['n']}"
        shutil.rmtree(new, ignore_errors=True)
        new.mkdir(parents=True)
        try:
            self._unpack(rec, zips, [a["name"] for a in pack["assets"]], new, int(cut), hi)
            self._good(new)
        except BaseException:
            shutil.rmtree(new, ignore_errors=True)
            raise
        (new / "files.json").write_text(json.dumps({"n": pack["n"], "at": pack["at"], "assets": pack["assets"]}), encoding="utf-8")
        if final.exists():  # an older try that was never used, or files the settings no longer point at
            shutil.rmtree(final)
        os.replace(new, final)
        if here is None and (self.cfg.base_dir or self.cfg.pair_dir):
            (self.root / "before.json").write_text(json.dumps({"base_dir": self.cfg.base_dir, "pair_dir": self.cfg.pair_dir}), encoding="utf-8")
        self.use(str(final / "server" / "data"), str(final / "pair"))
        self._clean(final)
        return f"Arquivos do pacote {pack['n']} em uso."

    def back(self) -> Dict[str, Any]:
        """the folders the settings had before the first download"""
        self._free()
        was = self._before()
        if not was or self.current() is None:
            raise SyncError("Não há pastas de antes para voltar.")
        self.use(was["base_dir"], was["pair_dir"])
        (self.root / "before.json").unlink(missing_ok=True)
        return self.state()

    # ------------------------------------------------------------ the project
    def _code(self, rec: JobRecord) -> str:
        was = self.publish.git("rev-parse", "HEAD").strip()
        self.publish.bring(rec)
        return "" if self.publish.git("rev-parse", "HEAD").strip() == was else "A Forge está na versão mais nova."

    def _free(self) -> None:
        if any(j["status"] in ("running", "pending") for j in self.jobs.list()):
            raise SyncError("Há um trabalho em andamento. Espere terminar.")

    def run(self, what: Any) -> Dict[str, Any]:
        """what: code, files or all"""
        if what not in ("code", "files", "all"):
            raise SyncError("Pedido desconhecido.")
        self._free()

        def go(rec: JobRecord) -> None:
            if not self.work.acquire(blocking=False):
                raise SyncError("A atualização de antes ainda está parando. Tente de novo em instantes.")
            try:
                one(rec)
            finally:
                self.work.release()

        def one(rec: JobRecord) -> None:
            said = []
            if what != "code":
                said.append(self._files(rec, 2, 90 if what == "all" else 99))
                rec.result = {"files": True}
            if what != "files":
                rec.output = "Buscando a versão nova da Forge."
                text = self._code(rec)
                said.append(text or "A Forge já está na versão mais nova.")
                rec.result = {**(rec.result or {}), "restart": bool(text)}
            self.seen = (0.0, {})
            rec.output = " ".join(said)

        return self.jobs.start("sync", "Atualizar a Forge", go, assignee="forge")

    def at_start(self, say: Callable[[str], None]) -> bool:
        """before the page opens: the newest version, when that takes nothing but a step forward. True: start again with it"""
        here = self.current()
        if here:
            self._clean(here)
        if not self.cfg.auto_update:
            return False
        try:
            code = self.forge(timeout=20)
            if not code["behind"] or not code["on_main"]:
                return False
            self.publish.git("merge", "--ff-only", f"origin/{self.publish.main()}", timeout=120)
        except (PublishError, OSError, subprocess.SubprocessError) as e:
            say(f"Sem atualizar agora: {e}")
            return False
        say(f"Forge atualizada: {code['behind']} mudança(s) nova(s).")
        return True
