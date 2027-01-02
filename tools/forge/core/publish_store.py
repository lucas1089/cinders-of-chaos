"""Publish what was edited (O1077): what changed in plain words, generated files, the checks that fit, commit, push and the pull request.

The Forge never pushes to the main branch and never rewrites history. GitHub is asked only through the owner's own `gh`; without it the
page gets a link with the pull request already filled in. No token is read here."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import quote, urlencode

from .checks import build_check_specs
from .config import ForgeConfig, ensure_under
from .jobs import JobManager, JobRecord

# area, words, the paths it takes (first match wins), the groups of checks.py it asks for
AREAS: List[Tuple[str, str, str, Tuple[str, ...]]] = [
    ("generated", "Arquivos gerados", r"(spelldata|credits_data|codex_data|howitworks_data|helpsearch_data|forms_data|awakened_data)\.lua$|(wiki_data|credits_data|guide_data|starter_builds_data|calendar_data|mechanics)\.json$|chaos_unique_specs\.lua$|chaos_base_wands\.lua$", ()),
    ("monsters", "Monstros", r"^server/data/monster/|^server/tools/tune_monsters\.py", ("monsters",)),
    ("spells", "Magias", r"^server/data/spells/|spell|rotation", ("spells",)),
    ("npcs", "NPCs", r"^server/data/npc/", ("npcs", "items")),
    ("quests", "Missões", r"(mainquest|campaign|tales|quest)\w*\.lua$", ("npcs", "texts")),
    ("items", "Itens", r"^server/data/items/|(loot|unique|item|weapon)\w*_config\.lua$", ("items",)),
    ("map", "Mapa", r"areaplan|areagen|\.otbm$|^server/data/world/|^mapeditor/", ("map",)),
    ("sprites", "Sprites e arte", r"^client/tools/sprites/|\.(png|webp)$", ("sprites", "credits")),
    ("texts", "Textos e traduções", r"pt_br\.lua$|i18n|_pt\.(csv|tsv)$|patchnotes", ("texts",)),
    ("configs", "Configurações", r"^server/data/(scripts|lib)/.*_config\.lua$", ("monsters",)),
    ("scripts", "Scripts do servidor", r"^server/", ("monsters",)),
    ("client", "Cliente", r"^client/", ("client_site",)),
    ("site", "Site", r"^website/", ("client_site",)),
    ("docs", "Documentos", r"^docs/|\.md$", ("credits",)),
    ("tools", "Ferramentas", r"^tools/|^\.github/|^desktop/|^launcher/|^android/", ()),
    ("other", "Outros", r"", ()),
]
EXTRAS = "server/tools/areaplan/world/extras"
MONSTER_CHECKS = ("tune_monsters", "check_content", "onehit_model", "audit_monster_loot")
# made from other files, in seconds: the checks on GitHub refuse an old one. (folder, script, every file it writes): a file saved in another
# tab while they run is not theirs and stays out of the commit
GENERATORS: List[Tuple[str, str, Tuple[str, ...]]] = [
    (".", "client/tools/gen_spell_data.py", ("client/overlay/modules/game_chaosspells/spelldata.lua",)),
    (".", "client/tools/gen_spell_previews.py", ("client/overlay/modules/game_spellbook/spellpreview_data.lua",)),
    (".", "client/tools/gen_credits.py", ("client/overlay/modules/client_chaos_credits/credits_data.lua", "website/overlay/plugins/chaos/credits/credits_data.json",)),
    ("server", "tools/gen_unique_specs.py", ("server/data/lib/chaos_unique_specs.lua", "server/data/lib/chaos_unique_desc_pt.lua", "client/overlay/modules/client_chaos_locale/pt_br.lua",)),
    (".", "server/tools/gen_base_wands.py", ("server/data/lib/chaos_base_wands.lua",)),
    (".", "server/tools/gen_item_prices.py", ("server/data/lib/chaos_item_prices_data.lua", "server/data/scripts/chaos/sell_prices.lua",)),
    (".", "tools/forge/gen_mechanics.py", ("tools/forge/data/mechanics.json", "tools/forge/data/boss_shape_vectors.json",)),
    ("server", "tools/gen_codex_data.lua", ("client/overlay/modules/game_codex/codex_data.lua",)),
    ("server", "tools/gen_wiki_data.lua", ("website/overlay/plugins/chaos/wiki/wiki_data.json",)),
    ("server", "tools/gen_starter_builds.lua", ("website/overlay/plugins/chaos/guide/starter_builds_data.json",)),
    ("server", "tools/gen_howitworks_data.lua", ("client/overlay/modules/game_howitworks/howitworks_data.lua",)),
    ("server", "tools/gen_guide_data.lua", ("client/overlay/modules/game_helpsearch/helpsearch_data.lua", "website/overlay/plugins/chaos/guide/guide_data.json",)),
    ("server", "tools/gen_forms_data.lua", ("client/overlay/modules/game_spellranks/forms_data.lua",)),
    ("server", "tools/gen_awakened_data.lua", ("client/overlay/modules/game_spellranks/awakened_data.lua",)),
    ("server", "tools/gen_mainquest_script.lua", ("docs/ROTEIRO_QUEST_PRINCIPAL.md",)),
    ("server", "tools/gen_card_descriptions.lua", ("server/data/items/card_descriptions.csv",)),
    (".", "website/tools/gen_calendar_data.py", ("website/overlay/plugins/chaos/calendar/calendar_data.json",)),
    (".", "website/tools/gen_worldmap_data.py", ("website/overlay/plugins/chaos/worldmap/worldmap_data.json",)),
    (".", "server/tools/gen_tester_scenarios.py", ("server/tools/tester_scenarios.json",)),
]
SECRET_PATH = re.compile(r"(^|/)(\.env[^/]*|[^/]*\.(pem|p12|pfx|key|keystore|jks)|id_(rsa|ed25519)|credentials\.json|forge\.json|config\.lua|settings\.local\.json)$", re.I)
SECRET_TEXT = re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}|\bAIza[0-9A-Za-z_-]{35}|\bsk-[A-Za-z0-9_-]{32,}")
PAIR = re.compile(r"\.(dat|spr|otb)$", re.I)
BIG = 10 * 1024 * 1024
DIFF_MAX = 120_000


class PublishError(ValueError):
    pass


def area_of(path: str) -> str:
    return next(a[0] for a in AREAS if re.search(a[2], path))


def slug_of(remote: str) -> Optional[str]:
    m = re.search(r"github\.com[:/]([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(?:\.git)?/?$", (remote or "").strip())
    return f"{m.group(1)}/{m.group(2)}" if m else None


def branch_name(title: str, now: Optional[float] = None) -> str:
    import unicodedata
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    words = "-".join(re.findall(r"[a-z0-9]+", plain))[:40].strip("-") or "mudancas"
    return f"forge/{words}-{int(now if now is not None else time.time())}"


def parse_status(raw: str) -> List[Dict[str, str]]:
    """git status --porcelain=v1 -z"""
    out, parts, i = [], raw.split("\0"), 0
    while i < len(parts):
        row = parts[i]
        i += 1
        if len(row) < 4:
            continue
        code, path = row[:2], row[3:]
        old = ""
        if code[0] in "RC":
            old = parts[i] if i < len(parts) else ""
            i += 1
        kind = "conflict" if "U" in code or code in ("AA", "DD") else "new" if code == "??" or "A" in code else "removed" if "D" in code else "changed"
        out.append({"path": path, "kind": kind, "old": old})
    return sorted(out, key=lambda r: r["path"])


def suggest(files: List[Dict[str, Any]]) -> Dict[str, str]:
    """a title and a text from the files, for the owner to correct"""
    groups: Dict[str, List[str]] = {}
    for f in files:
        if f["area"] != "generated":
            groups.setdefault(f["label"], []).append(Path(f["path"]).stem)
    parts = []
    for label, names in groups.items():
        parts.append(f"{label.lower()} ({', '.join(names[:3])}{f' e mais {len(names) - 3}' if len(names) > 3 else ''})")
    title = "Forge: " + (", ".join(parts) or "arquivos gerados")
    if len(title) > 90:
        title = "Forge: " + ", ".join(f"{k.lower()} ({len(v)})" for k, v in groups.items())
    words = {"new": "novo", "removed": "removido", "changed": "mudado", "conflict": "em conflito"}
    body = "\n".join(f"- {f['label']}: `{f['path']}` {words[f['kind']]}" for f in files[:60]) + (f"\n- e mais {len(files) - 60} arquivo(s)" if len(files) > 60 else "")
    return {"title": title[:120], "body": body}


class PublishStore:
    def __init__(self, cfg: ForgeConfig, jobs: JobManager) -> None:
        self.cfg, self.jobs = cfg, jobs
        self.lock = threading.Lock()
        self.pr_seen: Optional[Dict[str, Any]] = None

    # --- git and GitHub ---------------------------------------------------------------------------------------
    @property
    def repo(self) -> Path:
        return self.cfg.resolved_repo_dir()

    def git(self, *args: str, ok: bool = True, timeout: int = 60) -> str:
        import os
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
        try:
            r = subprocess.run(["git", *args], cwd=str(self.repo), capture_output=True, timeout=timeout, env=env)
        except FileNotFoundError as e:
            raise PublishError("Não achei o git neste computador.") from e
        except subprocess.TimeoutExpired as e:
            raise PublishError("O git demorou demais. Confira a internet e o login do git.") from e
        out = r.stdout.decode("utf-8", "replace")
        if ok and r.returncode:
            raise PublishError(self._why(r.stderr.decode("utf-8", "replace") or out))
        return out if ok or not r.returncode else ""

    @staticmethod
    def _why(text: str) -> str:
        t = text.strip()
        for word, pt in (("Please tell me who you are", "O git não sabe quem você é. Rode: git config --global user.name e user.email."),
                         ("could not read Username", "O git não tem login do GitHub neste computador. Entre uma vez pelo GitHub Desktop ou com gh auth login."),
                         ("Authentication failed", "O GitHub recusou o login do git."), ("Permission to", "Esta conta do GitHub não pode enviar para este repositório."),
                         ("non-fast-forward", "O GitHub tem commits deste ramo que faltam aqui. Use Atualizar antes."), ("fetch first", "O GitHub tem commits deste ramo que faltam aqui. Use Atualizar antes."),
                         ("would be overwritten", "Um arquivo seu ainda não publicado mudou também na versão nova. Publique-o primeiro."),
                         ("Could not resolve host", "Sem internet.")):
            if word in t:
                return pt
        return t[-600:] or "O git falhou."

    def slug(self) -> Optional[str]:
        return slug_of(self.git("config", "--get", "remote.origin.url", ok=False))

    def main(self) -> str:
        head = self.git("symbolic-ref", "--short", "refs/remotes/origin/HEAD", ok=False).strip()
        return head.split("/", 1)[1] if "/" in head else "main"

    def branch(self) -> str:
        return self.git("branch", "--show-current").strip()

    def gh(self, path: str, *args: str) -> Any:
        """the owner's own gh; None when it is missing or refused"""
        tool = shutil.which("gh")
        if not tool:
            return None
        try:
            r = subprocess.run([tool, "api", path, *args], cwd=str(self.repo), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
            return json.loads(r.stdout) if r.returncode == 0 else None
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None

    # --- the world with the sent maps (O1145) -----------------------------------------------------------------
    def world(self) -> Dict[str, Any]:
        """the sent maps already on the main branch, the runs of the World release, and its page for who has no gh"""
        main, slug = self.main(), self.slug()
        self.git("fetch", "--quiet", "origin", main, ok=False)
        names = self.git("ls-tree", "-d", "--name-only", f"origin/{main}:{EXTRAS}", ok=False).split()
        runs = self.gh(f"repos/{slug}/actions/workflows/world-release.yml/runs?per_page=1") if slug else None
        last = ((runs or {}).get("workflow_runs") or [None])[0]
        return {"on_main": names, "gh": bool(shutil.which("gh")), "url": f"https://github.com/{slug}/actions/workflows/world-release.yml" if slug else "",
                "run": {"status": last["status"], "conclusion": last["conclusion"], "at": last["created_at"], "url": last["html_url"]} if last else None}

    def build_world(self) -> Dict[str, Any]:
        """asks GitHub for the World release of the main branch, through the owner's own gh"""
        slug, tool, main = self.slug(), shutil.which("gh"), self.main()
        if not slug or not tool:
            raise PublishError("Falta o programa gh. Abra a página do World release e clique em Run workflow.")
        now = self.world()["run"]
        if now and now["status"] != "completed":
            raise PublishError("O mundo já está sendo montado. Espere essa rodada terminar.")
        r = subprocess.run([tool, "api", "-X", "POST", f"repos/{slug}/actions/workflows/world-release.yml/dispatches", "-f", f"ref={main}"], cwd=str(self.repo),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        if r.returncode:
            raise PublishError("O GitHub não aceitou o pedido. Confira o login com gh auth status.")
        return {"ok": True}

    # --- what the page shows ----------------------------------------------------------------------------------
    def files(self) -> List[Dict[str, Any]]:
        label = {a[0]: a[1] for a in AREAS}
        out = []
        for f in parse_status(self.git("status", "--porcelain=v1", "-z", "-uall")):
            a = area_of(f["path"])
            p = self.repo / f["path"]
            row: Dict[str, Any] = {**f, "area": a, "label": label[a], "size": p.stat().st_size if p.is_file() else 0, "stop": "", "warn": ""}
            row["stop"] = self._stop(row, p)
            if not row["stop"] and row["size"] > BIG:
                row["warn"] = f"Arquivo grande: {row['size'] // (1 << 20)} MB."
            out.append(row)
        order = [a[0] for a in AREAS]
        return sorted(out, key=lambda r: (order.index(r["area"]) if r["area"] != "generated" else 99, r["path"]))

    @staticmethod
    def _stop(row: Dict[str, Any], p: Path) -> str:
        if row["kind"] == "conflict":
            return "Arquivo em conflito. Resolva antes."
        if row["kind"] == "removed":
            return ""
        if SECRET_PATH.search(row["path"]):
            return "Pode ter senha ou chave. Não vai para o GitHub."
        if PAIR.search(row["path"]):
            return "O par de sprites não vai para o GitHub."
        if p.is_file() and row["size"] <= BIG and SECRET_TEXT.search(p.read_bytes()):
            return "Tem uma chave escrita dentro. Tire-a antes."
        return ""

    def state(self) -> Dict[str, Any]:
        files, br, main = self.files(), self.branch(), self.main()
        ahead = self.git("rev-list", "--count", f"origin/{main}..HEAD", ok=False).strip() or "0"
        behind = self.git("rev-list", "--count", f"HEAD..origin/{main}", ok=False).strip() or "0"
        unsent = self.git("rev-list", "--count", f"origin/{br}..HEAD", ok=False).strip() if br else ""
        return {"branch": br, "main": main, "on_main": br == main or not br, "files": files, "ahead": int(ahead), "behind": int(behind), "unsent": int(unsent or ahead), "slug": self.slug(),
                "gh": bool(shutil.which("gh")), "pr": self.pr_seen if self.pr_seen and self.pr_seen.get("branch") == br else None, "suggest": suggest([f for f in files if not f["stop"]])}

    def diff(self, path: str) -> Dict[str, Any]:
        row = next((f for f in self.files() if f["path"] == path), None)
        if not row:
            raise PublishError("Este arquivo não mudou.")
        p = ensure_under(self.repo / path, self.repo)
        if row["stop"] and "chave" in row["stop"]:
            return {"path": path, "diff": "", "note": row["stop"]}
        if p.is_file() and b"\0" in p.read_bytes()[:8000]:
            return {"path": path, "diff": "", "note": f"Arquivo binário, {row['size']} bytes."}
        if row["kind"] == "new" and not self.git("ls-files", "--", path, ok=False).strip():
            text = p.read_text(encoding="utf-8", errors="replace").splitlines()
            out = f"--- /dev/null\n+++ b/{path}\n@@ -0,0 +1,{len(text)} @@\n" + "\n".join("+" + q for q in text)
        else:
            out = self.git("diff", "HEAD", "--", path)
        return {"path": path, "diff": out[:DIFF_MAX], "note": "Só o começo: o arquivo é grande." if len(out) > DIFF_MAX else ""}

    def pr(self) -> Dict[str, Any]:
        """the pull request of this branch and its checks, asked on GitHub"""
        br, slug = self.branch(), self.slug()
        if not slug or not br or br == self.main():
            return {"pr": None}
        rows = self.gh(f"repos/{slug}/pulls?head={quote(slug.split('/')[0])}:{quote(br)}&state=all&per_page=5")
        if not rows:
            return {"pr": None, "gh": rows is not None}
        q = next((r for r in rows if r["state"] == "open"), rows[0])
        out: Dict[str, Any] = {"number": q["number"], "url": q["html_url"], "title": q["title"], "branch": br, "draft": q["draft"], "head": q["head"]["sha"], "merged_as": q.get("merge_commit_sha") or "",
                               "state": "merged" if q.get("merged_at") else q["state"], "checks": None}
        runs = self.gh(f"repos/{slug}/commits/{q['head']['sha']}/check-runs?per_page=100")
        if runs:
            rr = runs["check_runs"]
            out["checks"] = {"total": runs["total_count"], "running": sum(r["status"] != "completed" for r in rr),
                             "bad": [{"name": r["name"], "url": r["html_url"]} for r in rr if r["conclusion"] in ("failure", "timed_out", "cancelled", "action_required")]}
        self.pr_seen = out
        return {"pr": out}

    # --- the work ----------------------------------------------------------------------------------------------
    def _run(self, rec: JobRecord, cmd: List[str], cwd: str, timeout: int = 400) -> Tuple[int, str]:
        """like JobManager.run_command, but several may run at once"""
        try:
            p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        except OSError as e:
            return 127, str(e)
        end = time.time() + timeout
        while True:
            try:
                out, _ = p.communicate(timeout=0.4)
                return p.returncode, (out or "").strip()
            except subprocess.TimeoutExpired:
                if rec.cancel_requested or time.time() > end:
                    p.kill()
                    p.communicate()
                    return -1, "Cancelado." if rec.cancel_requested else "Passou do tempo."

    def specs(self, files: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """the checks the changed files ask for, names always; the server test beside a changed config or core"""
        want = {g for f in files for a in AREAS if a[0] == f["area"] for g in a[3]}
        out = [s for s in build_check_specs(self.cfg, "all") if s["key"] == "check_names" or s.get("group") in want or ("monsters" in want and s["key"] in MONSTER_CHECKS)]
        lua, server = shutil.which("luajit") or shutil.which("lua5.3") or shutil.which("lua"), self.repo / "server"
        names = {re.sub(r"_(config|core)$", "", Path(f["path"]).stem) for f in files if f["path"].startswith("server/data/scripts/chaos/") and f["path"].endswith(".lua")}
        for n in sorted(names):
            if (server / "tests" / f"{n}_test.lua").is_file():
                out.append({"key": f"test_{n}", "label": f"Teste do servidor: {n}", "cmd": [lua, f"tests/{n}_test.lua"] if lua else None, "skip_reason": "Falta o LuaJIT ou o Lua 5.3 neste computador.", "cwd": str(server)})
        return out

    def generate(self, rec: JobRecord) -> List[str]:
        """the generated files made again; the names that failed"""
        lua, bad = shutil.which("luajit") or shutil.which("lua5.3"), []
        todo = [(d, s) for d, s, _ in GENERATORS if (self.repo / d / s).is_file() and (s.endswith(".py") or lua)]
        for i, (d, s) in enumerate(todo):
            rc, out = self._run(rec, [sys.executable, "-I", s] if s.endswith(".py") else [str(lua), s], str(self.repo / d), 120)
            rec.progress = 2 + i * 13 // max(1, len(todo))
            if rc:
                bad.append(Path(s).name)
                rec.steps.append({"key": Path(s).name, "label": f"Gerar: {Path(s).name}", "status": "failed", "output": out[-4000:]})
        return bad

    def check(self, rec: JobRecord, files: List[Dict[str, Any]], lo: int, hi: int) -> bool:
        specs, done, good = self.specs(files), [0], [True]

        def one(s: Dict[str, Any]) -> Dict[str, Any]:
            if s["cmd"] is None:
                rc, out, status = 0, s.get("skip_reason", ""), "skipped"
            else:
                rc, out = self._run(rec, [str(c) for c in s["cmd"]], s["cwd"])
                status = "passed" if rc == 0 else "failed"
            with self.lock:
                done[0] += 1
                good[0] = good[0] and status != "failed"
                rec.steps.append({"key": s["key"], "label": s["label"], "status": status, "output": out[-4000:]})
                rec.progress = lo + (hi - lo) * done[0] // len(specs)
                rec.output = f"Checagens: {done[0]} de {len(specs)}."
            return s

        with ThreadPoolExecutor(3) as ex:
            list(ex.map(one, specs))
        return good[0]

    def _chosen(self, wanted: Any) -> List[Dict[str, Any]]:
        files = self.files()
        if wanted is None:
            rows = [f for f in files if not f["stop"]]
        else:
            if not isinstance(wanted, list) or not all(isinstance(q, str) for q in wanted):
                raise PublishError("Lista de arquivos errada.")
            by = {f["path"]: f for f in files}
            gone = [q for q in wanted if q not in by]
            if gone:
                raise PublishError(f"Este arquivo não mudou: {gone[0]}")
            rows = [by[q] for q in dict.fromkeys(wanted)]
        bad = next((f for f in rows if f["stop"]), None)
        if bad:
            raise PublishError(f"{bad['path']}: {bad['stop']}")
        return rows

    def _busy(self) -> None:
        if any(j["kind"] == "publish" and j["status"] in ("running", "pending") for j in self.jobs.list()):
            raise PublishError("Já há uma publicação em andamento.")

    def publish(self, title: Any, body: Any = "", files: Any = None, generate: bool = True, send: bool = True) -> Dict[str, Any]:
        title, body = " ".join(str(title or "").split()), str(body or "").strip()
        if not 3 <= len(title) <= 120:
            raise PublishError("Escreva um título de 3 a 120 letras.")
        self._busy()
        chosen = self._chosen(files)
        st = self.state()
        if send and not st["slug"]:
            raise PublishError("Esta pasta não tem o endereço do GitHub em origin.")
        if not chosen and not (send and not st["on_main"] and st["unsent"]):
            raise PublishError("Não há nada para publicar.")
        return self.jobs.start("publish", "Publicar", lambda rec: self._publish(rec, title, body, chosen, generate, send), assignee="forge")

    def _sha(self, path: str) -> str:
        p = self.repo / path
        return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else ""

    def _publish(self, rec: JobRecord, title: str, body: str, chosen: List[Dict[str, Any]], generate: bool, send: bool) -> None:
        def stop(text: str) -> None:
            rec.output, rec.status = text, "failed"

        def moved(paths: List[str]) -> Optional[str]:
            return next((q for q in paths if pins.get(q) != self._sha(q)), None)

        again = "{} mudou durante a publicação. Nada foi enviado. Publique de novo."
        before, outputs = {f["path"] for f in self.files()}, {o for _, _, outs in GENERATORS for o in outs}
        pins = {f["path"]: self._sha(f["path"]) for f in chosen}  # what was chosen is what goes, never a later save
        if generate and chosen:
            rec.output = "Atualizando os arquivos gerados."
            bad = self.generate(rec)
            if rec.cancel_requested:
                return
            if bad:
                return stop(f"Um gerador falhou: {', '.join(bad)}. Nada foi enviado.")
            late = moved([f["path"] for f in chosen if f["path"] not in outputs])
            if late:
                return stop(again.format(late))
            made = [f for f in self.files() if f["path"] in outputs and f["path"] not in before and not f["stop"]]  # only what the generators write
            chosen = chosen + made
            pins = {f["path"]: self._sha(f["path"]) for f in chosen}
        paths = [f["path"] for f in chosen] + [f["old"] for f in chosen if f["old"]]
        if chosen:
            if not self.check(rec, chosen, 15, 80):
                return None if rec.cancel_requested else stop("Uma checagem falhou. Nada foi enviado.")
            if rec.cancel_requested:
                return
            late = moved(list(pins))
            if late:
                return stop(again.format(late))
        main, br = self.main(), self.branch()
        old, sent = br, ""
        if br in ("", main):
            br = branch_name(title)
            self.git("switch", "-c", br)
        elif send:
            seen = self.pr()["pr"]
            if seen and seen["state"] != "open":
                sent = self._merged_up_to(seen, br)
                if sent:
                    self._fetch_beside(main, set(paths))
                br = branch_name(title)  # that one is finished: the new work gets its own
                self.git("switch", "-c", br)
        if chosen:
            rec.output, rec.progress = "Gravando o commit.", 84
            late = moved(list(pins))
            if late:
                return stop(again.format(late))
            try:
                known = set(self.git("ls-files", "-z", "--", *paths).split("\0"))  # a deletion staged before is in neither place, and add refuses it
                there = [q for q in paths if q in known or (self.repo / q).is_file()]
                if there:
                    self.git("add", "-A", "--", *there)
                self.git("commit", "-m", title, *(["-m", body] if body else []), "--", *paths)
            except BaseException:
                self.git("reset", "-q", "--", *paths, ok=False)  # nothing stays staged behind the page's back
                raise
        if sent:
            self._onto_main(main, sent, old, br, paths)
            if self.git("rev-list", "--count", f"origin/{main}..HEAD").strip() == "0":
                raise PublishError("Não há nada para publicar.")
        sha = self.git("rev-parse", "--short", "HEAD").strip()
        rec.result = {"branch": br, "commit": sha, "files": len(paths), "url": None, "number": None}
        if not send:
            rec.output = f"Commit {sha} guardado neste computador, no ramo {br}."
            return
        if rec.cancel_requested:
            return
        rec.output, rec.progress = "Enviando para o GitHub.", 90
        self.git("push", "-u", "origin", f"HEAD:refs/heads/{br}", timeout=600)
        slug = self.slug()
        rec.output, rec.progress = "Abrindo o pedido de mudança.", 96
        seen = self.pr()["pr"]
        if not seen or seen["state"] != "open":
            made_pr = self.gh(f"repos/{slug}/pulls", "-f", f"title={title}", "-f", f"head={br}", "-f", f"base={main}", "-f", f"body={body}", "-F", "draft=true")
            seen = self.pr()["pr"] if made_pr else None
        if seen:
            rec.result.update(url=seen["url"], number=seen["number"])
            rec.output = f"Publicado no PR #{seen['number']}. As checagens do GitHub começaram."
        else:
            rec.result["url"] = f"https://github.com/{slug}/compare/{quote(main)}...{quote(br)}?" + urlencode({"expand": 1, "title": title, "body": body[:3000]})
            rec.output = "Enviado. Falta um clique: abra a página do GitHub e crie o PR."

    # GitHub merges a pull request as one new commit, so its own commits are not part of the main branch: what comes after them
    # must leave them behind, or the next pull request conflicts with itself
    def _merged_up_to(self, seen: Dict[str, Any], br: str) -> str:
        """the last commit of this branch that went into the main branch with its pull request; empty when there is nothing to leave behind"""
        if seen["state"] != "merged" or (seen["merged_as"] and self.git("merge-base", "HEAD", seen["merged_as"], ok=False).strip() == seen["merged_as"]):
            return ""  # closed without a merge, or the merged version was already brought here
        return next((s for s in (self.git("merge-base", "HEAD", ref, ok=False).strip() for ref in (seen["head"], f"origin/{br}")) if s), "")

    def _fetch_beside(self, main: str, mine: set) -> None:
        """the newest main branch; stops when it changes a file that stays here unpublished, before anything moves"""
        self.git("fetch", "origin", main, timeout=600)
        theirs = set(self.git("diff", "--name-only", "--no-renames", "-z", "HEAD", f"origin/{main}").split("\0"))
        if any(p in theirs and p not in mine for f in self.files() for p in (f["path"], f["old"]) if p):
            raise PublishError(self._why("would be overwritten"))

    def _onto_main(self, main: str, sent: str, old: str, br: str, paths: List[str]) -> None:
        """the commits after `sent`, none of them on GitHub yet, onto the main branch; when they do not fit, all is as it was on `old`"""
        try:
            self.git("rebase", "--autostash", "--onto", f"origin/{main}", sent, timeout=600)
        except PublishError:
            if any((self.repo / self.git("rev-parse", "--git-path", d).strip()).exists() for d in ("rebase-merge", "rebase-apply")):
                self.git("rebase", "--abort")
            self.git("reset", "--soft", old)
            self.git("switch", old)
            self.git("branch", "-D", br)
            if paths:
                self.git("reset", "-q", "--", *paths)
            raise PublishError("A versão nova mexe nas mesmas linhas que você. Nada mudou aqui. Peça ajuda para juntar as duas.") from None

    def update(self) -> Dict[str, Any]:
        """bring the newest version of the main branch; the owner's unpublished files stay"""
        self._busy()
        return self.jobs.start("publish", "Atualizar", self.bring, assignee="forge")

    def bring(self, rec: JobRecord) -> None:
        main, br = self.main(), self.branch()
        rec.output, rec.progress = "Buscando a versão nova.", 20
        self.git("fetch", "origin", main, timeout=600)
        seen = self.pr()["pr"] if br not in ("", main) else None
        sent = self._merged_up_to(seen, br) if seen else ""
        left = self.git("rev-list", "--count", f"{sent or f'origin/{br}'}..HEAD", ok=False).strip() if seen else "1"
        rec.progress = 60
        if seen and seen["state"] == "merged" and left == "0":
            self.git("switch", main)  # published and merged: back to the main branch
            br = main
        elif sent:  # merged, with a commit made after it: that one goes on alone
            self._fetch_beside(main, set())
            old, br = br, branch_name(self.git("log", "-1", "--format=%s"))
            self.git("switch", "-c", br)
            self._onto_main(main, sent, old, br, [])
        if br == main:
            self.git("merge", "--ff-only", f"origin/{main}")
        else:
            try:
                self.git("merge", "--no-edit", f"origin/{main}")
            except PublishError:
                if (self.repo / self.git("rev-parse", "--git-path", "MERGE_HEAD").strip()).exists():
                    self.git("merge", "--abort")
                    raise PublishError("A versão nova mexe nas mesmas linhas que você. Nada mudou aqui. Peça ajuda para juntar as duas.") from None
                raise
        rec.output = f"Em dia com a versão mais nova, no ramo {br}. Reabra a Forge se ela mesma mudou."
