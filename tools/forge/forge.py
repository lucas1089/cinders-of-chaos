#!/usr/bin/env python3
"""Cinders Forge local web server (127.0.0.1 only, stdlib only).

Usage:
    python3 -I tools/forge/forge.py [--port 8765] [--no-open] [--config PATH]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

FORGE_DIR = Path(__file__).resolve().parent
STATIC_DIR = FORGE_DIR / "static"
STATIC_FILES = {
    "index.html": ("index.html", "text/html; charset=utf-8"),
    "forge.css": ("forge.css", "text/css; charset=utf-8"),
    "forge.js": ("forge.js", "application/javascript; charset=utf-8"),
    "lang.js": ("lang.js", "application/javascript; charset=utf-8"),
    "lang_en.json": ("lang_en.json", "application/json; charset=utf-8"),
    "items.js": ("items.js", "application/javascript; charset=utf-8"),
    "spells.js": ("spells.js", "application/javascript; charset=utf-8"),
    "spell_shapes.js": ("spell_shapes.js", "application/javascript; charset=utf-8"),
    "maker.js": ("maker.js", "application/javascript; charset=utf-8"),
    "news.js": ("news.js", "application/javascript; charset=utf-8"),
    "sounds.js": ("sounds.js", "application/javascript; charset=utf-8"),
    "season.js": ("season.js", "application/javascript; charset=utf-8"),
    "tree.js": ("tree.js", "application/javascript; charset=utf-8"),
    "lootplan.js": ("lootplan.js", "application/javascript; charset=utf-8"),
    "uniques.js": ("uniques.js", "application/javascript; charset=utf-8"),
    "huntmaker.js": ("huntmaker.js", "application/javascript; charset=utf-8"),
    "calendar.js": ("calendar.js", "application/javascript; charset=utf-8"),
    "campaign.js": ("campaign.js", "application/javascript; charset=utf-8"),
    "cutscene_play.js": ("cutscene_play.js", "application/javascript; charset=utf-8"),
    "cutscenes.js": ("cutscenes.js", "application/javascript; charset=utf-8"),
    "groups.js": ("groups.js", "application/javascript; charset=utf-8"),
    "history.js": ("history.js", "application/javascript; charset=utf-8"),
    "buildlab.js": ("buildlab.js", "application/javascript; charset=utf-8"),
    "journey.js": ("journey.js", "application/javascript; charset=utf-8"),
    "feats.js": ("feats.js", "application/javascript; charset=utf-8"),
    "ideas.js": ("ideas.js", "application/javascript; charset=utf-8"),
    "windows.js": ("windows.js", "application/javascript; charset=utf-8"),
    "window_layout.js": ("window_layout.js", "application/javascript; charset=utf-8"),
    "studio.js": ("studio.js", "application/javascript; charset=utf-8"),
    "shop.js": ("shop.js", "application/javascript; charset=utf-8"),
    "crafts.js": ("crafts.js", "application/javascript; charset=utf-8"),
    "links.js": ("links.js", "application/javascript; charset=utf-8"),
    "economy.js": ("economy.js", "application/javascript; charset=utf-8"),
    "players.js": ("players.js", "application/javascript; charset=utf-8"),
    "health.js": ("health.js", "application/javascript; charset=utf-8"),
    "npcmaker.js": ("npcmaker.js", "application/javascript; charset=utf-8"),
    "bossfight.js": ("bossfight.js", "application/javascript; charset=utf-8"),
    "spelldraw.js": ("spelldraw.js", "application/javascript; charset=utf-8"),
    "vocations.js": ("vocations.js", "application/javascript; charset=utf-8"),
    "monlab.js": ("monlab.js", "application/javascript; charset=utf-8"),
    "calc.js": ("calc.js", "application/javascript; charset=utf-8"),
    "npcs.js": ("npcs.js", "application/javascript; charset=utf-8"),
    "quests.js": ("quests.js", "application/javascript; charset=utf-8"),
    "texts.js": ("texts.js", "application/javascript; charset=utf-8"),
    "ids.js": ("ids.js", "application/javascript; charset=utf-8"),
    "map.js": ("map.js", "application/javascript; charset=utf-8"),
    "editor_core.js": ("editor_core.js", "application/javascript; charset=utf-8"),
    "editor_gen.js": ("editor_gen.js", "application/javascript; charset=utf-8"),
    "editor_learned.js": ("editor_learned.js", "application/javascript; charset=utf-8"),
    "editor_shape.js": ("editor_shape.js", "application/javascript; charset=utf-8"),
    "editor_region.js": ("editor_region.js", "application/javascript; charset=utf-8"),
    "editor_draw.js": ("editor_draw.js", "application/javascript; charset=utf-8"),
    "model3d.js": ("model3d.js", "application/javascript; charset=utf-8"),
    "editor_scripts.js": ("editor_scripts.js", "application/javascript; charset=utf-8"),
    "editor_kinds.js": ("editor_kinds.js", "application/javascript; charset=utf-8"),
    "editor_boss.js": ("editor_boss.js", "application/javascript; charset=utf-8"),
    "editor_fx.js": ("editor_fx.js", "application/javascript; charset=utf-8"),
    "editor_build.js": ("editor_build.js", "application/javascript; charset=utf-8"),
    "editor_studio.js": ("editor_studio.js", "application/javascript; charset=utf-8"),
    "editor_extras.js": ("editor_extras.js", "application/javascript; charset=utf-8"),
    "editor_more.js": ("editor_more.js", "application/javascript; charset=utf-8"),
    "editor_view.js": ("editor_view.js", "application/javascript; charset=utf-8"),
    "editor.js": ("editor.js", "application/javascript; charset=utf-8"),
    # the display face of the game, from the sources of the client's own fonts (OFL, docs/CREDITS.md)
    "cinzel.ttf": ("../../../client/fonts-src/Cinzel/Cinzel-VariableFont_wght.ttf", "font/ttf"),
    "editor.css": ("editor.css", "text/css; charset=utf-8"),
    "study.js": ("study.js", "application/javascript; charset=utf-8"),
    "sprites.js": ("sprites.js", "application/javascript; charset=utf-8"),
    "looks.js": ("looks.js", "application/javascript; charset=utf-8"),
    "luaform.js": ("luaform.js", "application/javascript; charset=utf-8"),
    "questform.js": ("questform.js", "application/javascript; charset=utf-8"),
    "pair.js": ("pair.js", "application/javascript; charset=utf-8"),
    "editor_aid_rules.js": ("editor_aid_rules.js", "application/javascript; charset=utf-8"),
    "editor_aids.js": ("editor_aids.js", "application/javascript; charset=utf-8"),
    "pixel_piece.js": ("pixel_piece.js", "application/javascript; charset=utf-8"),
    "objects.js": ("objects.js", "application/javascript; charset=utf-8"),
    "atelier.js": ("atelier.js", "application/javascript; charset=utf-8"),
    "editor_review.js": ("editor_review.js", "application/javascript; charset=utf-8"),
    "editor_mechs.js": ("editor_mechs.js", "application/javascript; charset=utf-8"),
    "editor_send.js": ("editor_send.js", "application/javascript; charset=utf-8"),
    "editor_looks.js": ("editor_looks.js", "application/javascript; charset=utf-8"),
    "editor_tools.js": ("editor_tools.js", "application/javascript; charset=utf-8"),
    "spritemaker.js": ("spritemaker.js", "application/javascript; charset=utf-8"),
    "refine.js": ("refine.js", "application/javascript; charset=utf-8"),
    "sync.js": ("sync.js", "application/javascript; charset=utf-8"),
    "publish.js": ("publish.js", "application/javascript; charset=utf-8"),
    "robots.js": ("robots.js", "application/javascript; charset=utf-8"),
    "play.js": ("play.js", "application/javascript; charset=utf-8"),
    "ops.js": ("ops.js", "application/javascript; charset=utf-8"),
}
if str(FORGE_DIR) not in sys.path:
    sys.path.insert(0, str(FORGE_DIR))

from core import checks as forge_checks  # noqa: E402
from core import closed_lists as forge_lists  # noqa: E402
from core.config import (  # noqa: E402
    DEFAULT_CONFIG_PATH,
    ForgeConfig,
    load_config,
    save_config,
    validate_config_update,
)
from core.configs_store import ConfigsStore, restore as restore_lua  # noqa: E402
from core.editor_store import MAX_UPLOAD as EDITOR_MAX_UPLOAD, EditorStore  # noqa: E402
from core.ids_store import IdsStore  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.items_store import ItemStore  # noqa: E402
from core.jobs import JobManager, JobRecord  # noqa: E402
from core.looks_store import LooksStore  # noqa: E402
from core.map_store import MapStore  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.npcs_store import NpcStore  # noqa: E402
from core.ops_store import OpsStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402
from core.atelier_store import AtelierStore  # noqa: E402
from core.objects_store import ObjectsStore  # noqa: E402
from core.maker_store import MakerStore  # noqa: E402
from core.refine_store import RefineStore  # noqa: E402
from core.pair_store import PairStore  # noqa: E402
from core.publish_store import PublishStore  # noqa: E402
from core.sync_store import SyncStore, luajit_dir  # noqa: E402
from core.play_store import PlayStore  # noqa: E402
from core.bots_store import MAX_BOTS, BotsStore  # noqa: E402
from core.quests_store import QuestsStore  # noqa: E402
from core.spells_store import KNOWN_VOCATIONS, SpellStore  # noqa: E402
from core.spelldraw_store import SpellDrawStore  # noqa: E402
from core.bosses_store import BossesStore  # noqa: E402
from core.npcmaker_store import NpcMakerStore  # noqa: E402
from core.calendar_store import CalendarStore  # noqa: E402
from core.campaign_store import CampaignStore  # noqa: E402
from core.health_store import HealthStore  # noqa: E402
from core.crafts_store import CraftsStore  # noqa: E402
from core.feats_store import FeatsStore  # noqa: E402
from core.ideas_store import IdeasStore  # noqa: E402
from core.windows_store import WindowsStore  # noqa: E402
from core.studio_store import StudioStore  # noqa: E402
from core.shop_store import ShopStore  # noqa: E402
from core.cutscene_store import CutsceneStore  # noqa: E402
from core.groups_store import GroupsStore  # noqa: E402
from core.players_store import PlayersStore  # noqa: E402
from core.build_lab_store import BuildLabStore  # noqa: E402
from core.economy_store import EconomyStore  # noqa: E402
from core.history_store import HistoryStore  # noqa: E402
from core.hunt_store import HuntStore  # noqa: E402
from core.journey_store import JourneyStore  # noqa: E402
from core.links_store import LinksStore  # noqa: E402
from core.lootplan_store import LootPlanStore  # noqa: E402
from core.uniques_store import UniquesStore  # noqa: E402
from core.news_store import NewsStore  # noqa: E402
from core.sounds_store import MAX_UPLOAD as SOUND_MAX_UPLOAD, SoundsStore  # noqa: E402
from core.season_store import SeasonStore  # noqa: E402
from core.tree_store import TreeStore  # noqa: E402
from core.sprite_studio_store import SpriteStudioStore  # noqa: E402
from core.sprites import SpriteProvider  # noqa: E402
from core.study_store import StudyStore  # noqa: E402
from core.texts_store import TextsStore  # noqa: E402
from core.vocations_store import VocationsStore  # noqa: E402


class ForgeApp:
    def __init__(self, cfg: Optional[ForgeConfig] = None, config_path: Optional[Path] = None) -> None:
        self.config_path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
        self.cfg = cfg if cfg is not None else load_config(self.config_path)
        self.jobs = JobManager()
        self.play: Optional[PlayStore] = None
        self.robots: Optional[BotsStore] = None
        self.editor: Optional[EditorStore] = None
        self.publish: Optional[PublishStore] = None
        self.sync: Optional[SyncStore] = None
        self.boot_id = f"{os.getpid()}-{time.time_ns()}"
        self.restart: Optional[Any] = None  # set by main(): stops this program and starts the new one
        self.undo_history: list[tuple[str, Dict[str, Any]]] = []
        self.undo_lock = threading.RLock()  # a job of its own thread records too
        self.rebuild_state()

    def rebuild_state(self) -> None:
        repo = self.cfg.resolved_repo_dir()
        base = self.cfg.resolved_base_dir()
        pair = self.cfg.resolved_pair_dir()
        self.lists = forge_lists.load_closed_lists(repo)
        self.ownership = OwnershipMap(repo)
        self.items = ItemsIndex(repo, base)
        self.monsters = MonsterStore(self.cfg, self.items, self.ownership, self.lists)
        self.item_store = ItemStore(self.cfg, self.items, self.monsters)
        self.spell_store = SpellStore(self.cfg, self.monsters)
        self.vocations = VocationsStore(self.cfg, self.monsters)
        self.npcs = NpcStore(self.cfg, self.items)
        self.quests = QuestsStore(self.cfg)
        self.texts = TextsStore(self.cfg)
        self.ids = IdsStore(self.cfg)
        self.maps = MapStore(self.cfg)
        self.sprites = SpriteProvider(repo, pair, base)
        if self.editor is None:  # it holds the open map: a change of the settings keeps it
            self.editor = EditorStore(self.cfg, self.sprites, self.items, self.jobs)
        else:
            self.editor.attach(self.cfg, self.sprites, self.items)
        self.sprite_studio = SpriteStudioStore(self.cfg, self.sprites, self.items, self.lists)
        self.looks = LooksStore(self.cfg, self.monsters, self.npcs, self.sprites, self.lists)
        self.ops = OpsStore(self.cfg)
        self.pair = PairStore(self.cfg, self.sprites, self.items, self.looks)
        self.configs = ConfigsStore(self.cfg, self.jobs)
        self.configs.saves = lambda: [entry for _kind, entry in list(self.undo_history)]
        self.spelldraw = SpellDrawStore(self.cfg, self.spell_store, self.configs)
        self.bosses = BossesStore(self.cfg, self.monsters, self.configs)
        self.npcmaker = NpcMakerStore(self.cfg, self.npcs, self.items, self.configs)
        self.health = HealthStore(self.cfg.resolved_repo_dir(), self.monsters, self.item_store, self.npcs, self.texts, self.bosses, self.spell_store)
        self.players = PlayersStore(repo, self.monsters, self.spell_store, self.vocations, self.health)
        self.build_lab = BuildLabStore(repo, self.item_store, self.monsters, list(KNOWN_VOCATIONS))
        self.economy = EconomyStore(repo, self.items, self.players)
        # the makers of core/file_plan.py, one address each: /api/plan/KIND, /api/plan/KIND/ACTION
        loot = LootPlanStore(self.cfg, self.configs, self.monsters, lambda: [q[:3] for q in self.health.lone_gear(self.health._lua())])
        campaign = CampaignStore(self.cfg, self.configs, self.jobs, lambda: list(loot.targets().values()))
        self.journey = JourneyStore(repo)
        self.links = LinksStore(repo, self.item_store, self.monsters, self.npcs, loot.targets)
        scenes = CutsceneStore(self.cfg, self.configs, self.monsters, self.npcs)
        self.plans = {p.KIND: p for p in (loot, campaign, HuntStore(self.cfg, self.configs, campaign, loot, self.npcmaker, scenes), TreeStore(self.cfg, self.configs), SeasonStore(self.cfg, self.configs, self.texts), GroupsStore(self.cfg, self.configs, self.texts, self.items, self.monsters), scenes, SoundsStore(self.cfg, self.configs), NewsStore(self.cfg, self.configs), UniquesStore(self.cfg, self.configs, self.item_store, loot.targets), CraftsStore(self.cfg, self.configs, self.item_store))}
        self.shop = self.plans["shop"] = ShopStore(self.cfg, self.configs)
        self.plans["feats"] = FeatsStore(self.cfg, self.configs, self.texts, self.monsters, self.items, self.journey)
        self.plans["windows"] = WindowsStore(self.cfg, self.configs, self.texts)
        self._picked: Tuple[str, Dict[str, Any]] = ("", {})
        self.studio = StudioStore(repo, self.item_store, self.monsters, lambda: self.sprites, self._zones_alive, self.plans["feats"]._targets, loot.targets)
        self.ideas = IdeasStore(repo, self._game_names, lambda: re.findall(r"\{ id: '(\w+)'", (STATIC_DIR / "forge.js").read_text(encoding="utf-8")))
        self.plans["history"] = HistoryStore(self.cfg, self.configs, self.items.name_of, self._read_again)
        self.calendar = CalendarStore(self.cfg)
        self.refine = RefineStore(self.cfg, self.sprite_studio, self.jobs)
        self.objects = ObjectsStore(self.cfg, self.sprites, self.sprite_studio, self.jobs)
        self.editor.facts.pending = self.objects.pending
        self.atelier = AtelierStore(self.objects, self.editor)
        self.maker = MakerStore(self.cfg, self.refine, self.atelier, self.jobs)
        if self.play is None:  # it holds the running programs: a change of the settings keeps it
            self.play = PlayStore(self.cfg, self.jobs)
        self.play.cfg = self.cfg
        if self.robots is None:
            self.robots = BotsStore(self.play, self.jobs)
        self.publish = PublishStore(self.cfg, self.jobs)
        if self.sync is None:  # what GitHub said stays
            self.sync = SyncStore(self.cfg, self.jobs, self.publish, self.use_files)
        self.sync.cfg, self.sync.publish = self.cfg, self.publish
        self.study = StudyStore(
            self.cfg,
            maps=self.maps,
            monsters=self.monsters,
            spells=self.spell_store,
            vocations=self.vocations,
            npcs=self.npcs,
            texts=self.texts,
        )

    def _zones_alive(self) -> List[Dict[str, Any]]:
        """the campaign's zones with who lives there: a zone without a list has its monsters picked by the world generator"""
        zones = self.journey.world_zones()
        if any(not z.get("monsters") for z in zones):
            text = json.dumps(zones, sort_keys=True)
            if self._picked[0] != text:
                self._picked = (text, self.plans["campaign"].overview()["facts"]["zones"])
            picked = self._picked[1]
            zones = [z if z.get("monsters") else {**z, "monsters": [m["name"] for m in (picked.get(z["id"]) or {}).get("monsters", [])]} for z in zones]
        return zones

    def _game_names(self) -> List[Tuple[str, str, str, str]]:
        """every name a report may speak of: (name, what it is, the tab that opens it, the key there)"""
        out: List[Tuple[str, str, str, str]] = []
        for kind, rows in self.links.names().items():
            for name, key in rows.values():
                out.append((name, kind, {"item": "items", "monster": "monsters", "npc": "npcs"}[kind] if key else "links", str(key) if key else f"{kind}:{name}"))
        have = {n: (tab, key) for n, k, tab, key in out if k == "monster"}
        for kind, rows in self.plans["feats"]._targets().items():
            for r in rows:
                tab, key = have.get(r["en"], ("campaign", r["key"])) if kind == "monster" else ("campaign", r["key"])
                out += [(n, kind, tab, key) for n in {r["en"], r["pt"]} if kind != "monster" or n != r["en"]]
        out += [(n, "tale", "quests", "") for t in self.plans["feats"]._lua()["tales"] for n in {t["name"]["en"], t["name"]["pt"]}]
        out += [(re.split(r",| the ", n)[0], k, tab, key) for n, k, tab, key in out if k == "monster" and re.search(r"\w,| the ", n)]  # "Vharzul" is Vharzul the ...
        return out + [(str(self.spell_store.player_spells[i]["attrs"].get("name") or ""), "spell", "spells", str(i)) for i in self.spell_store.player_order]

    def _read_again(self) -> None:
        """any content file may have moved (the visual history)"""
        self.items.load()
        for store in (self.monsters, self.item_store, self.spell_store, self.npcs, self.texts, self.quests, *(p for k, p in self.plans.items() if k != "history")):
            store.reload()

    def use_files(self, base_dir: str, pair_dir: str) -> None:
        """the folders the sync just filled (or the ones from before)"""
        self.cfg.base_dir, self.cfg.pair_dir = base_dir, pair_dir
        save_config(self.cfg, self.config_path)
        lua_in_path(self.cfg)
        self.rebuild_state()

    def start_again(self) -> Dict[str, Any]:
        if self.restart is None:
            raise ValueError("Feche a Forge e abra de novo.")
        if any(j["status"] in ("running", "pending") for j in self.jobs.list()):
            raise ValueError("Há um trabalho em andamento. Espere terminar.")
        if self.editor is not None and self.editor.dirty:
            raise ValueError("Grave o mapa aberto antes de reabrir a Forge.")
        if self.play is not None and self.play.ours():
            raise ValueError("Pare o jogo de teste antes de reabrir a Forge.")
        self.restart()
        return {"ok": True, "boot": self.boot_id}

    def undo_count(self) -> int:
        return len(self.undo_history)

    def record_undo(self, kind: str, payload: Dict[str, Any]) -> None:
        with self.undo_lock:
            self.undo_history.append((kind, payload))

    def undo_last(self) -> Dict[str, Any]:
        """takes back the last save; one that is refused (a file changed since) stays the last, and nothing is touched"""
        stacks = {"monster": self.monsters, "item": self.item_store, "spell": self.spell_store, "npc": self.npcs, "text": self.texts}
        with self.undo_lock:
            if self.undo_history:
                kind, payload = self.undo_history[-1]
                res = self._restore(kind, payload)
                self.undo_history.pop()
                if kind in stacks and stacks[kind].undo_stack:
                    stacks[kind].undo_stack.pop()
            else:
                kind = next((k for k, store in stacks.items() if store.undo_stack), "")
                if not kind:
                    return {"ok": False, "error": "Nada para desfazer."}
                res = self._restore(kind, stacks[kind].undo_stack[-1])
                stacks[kind].undo_stack.pop()
            res["undo_count"] = self.undo_count()
            return res

    def _restore(self, kind: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if kind == "config":
            res = restore_lua(self.cfg, payload)
            self.quests.reload()
            return res
        if kind in self.plans:
            return self.plans[kind].restore(payload)
        makers = {"spelldraw": self.spelldraw, "bossfight": self.bosses, "npcmaker": self.npcmaker, "object": self.atelier}
        if kind in makers:
            res = makers[kind].restore(payload)
            if kind == "object":
                self.maker.forget(payload)
            return res
        store = {"monster": self.monsters, "item": self.item_store, "spell": self.spell_store, "npc": self.npcs, "text": self.texts, "scaffold": self.ids,
                 "map_plan": self.maps, "study_profile": self.study, "sprite_catalog": self.sprite_studio}[kind]
        res = store.restore_undo_entry(payload)
        if kind == "monster":
            self.item_store.reload()
            self.spell_store.reload()
        elif kind == "item":
            self.monsters.reload()
        return res

    def status_dict(self) -> Dict[str, Any]:
        repo = self.cfg.resolved_repo_dir()
        mc = self.monsters.counts()
        gst = forge_checks.git_status(repo)
        return {
            "app": "Cinders Forge",
            "phase": 7,
            "config": self.cfg.to_public_dict(),
            "sprites": self.sprites.status(),
            "pair_name": self.lists["pair_name"],
            "pair_outfits": self.lists["pair_outfits"],
            "counts": {
                **mc,
                "items": len(self.items.items),
                "unique_items": len(self.item_store.uniques),
                "csv_items": len(self.item_store.csv_items),
                "spells": len(self.lists["spells"]),
                "spells_xml": len(self.spell_store.player_spells),
                "vocations": len(self.vocations.vocations),
                "npcs": len(self.npcs.npcs),
                "quests": len(self.quests.items),
                "storages": len(self.ids.storages),
                "map_plans": len(self.maps.plan_meta),
                "map_styles": len(self.maps.known_styles),
                "study_domains": 7,
                "sprite_catalog": len(self.sprite_studio.known_sprites),
                "looks": len(self.looks.entries),
                "credits": sum(len(s["entries"]) for s in self.ops.credits_sections),
                "client_modules": len(self.ops.client_modules),
                "configs": len(self.ops.known_configs),
                "effects": len(self.lists["magic_effects"]),
                "shoot_effects": len(self.lists["shoot_effects"]),
            },
            "rate_loot": self.monsters.rate_loot,
            "undo_count": self.undo_count(),
            "lang": self.cfg.lang,
            "git": gst,
        }


def _make_handler(app: ForgeApp):
    class ForgeHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        unread = False

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            if os.environ.get("FORGE_VERBOSE"):
                super().log_message(format, *args)

        def parse_request(self) -> bool:
            ok = super().parse_request()
            # a body nobody read would be taken for the next request of this connection: the answer that leaves one closes it
            self.unread = ok and (self.headers.get("Transfer-Encoding") is not None or (self.headers.get("Content-Length") or "0").strip() != "0")
            return ok

        def _take(self, length: int) -> bytes:
            raw = self.rfile.read(length)
            self.unread = self.headers.get("Transfer-Encoding") is not None
            return raw

        def end_headers(self) -> None:
            if self.unread:
                self.send_header("Connection", "close")  # the server class closes after a header that says so
            super().end_headers()

        def _drop_rest(self) -> None:
            """the browser is still sending what was refused: a moment to read the answer, or it only sees a cut connection"""
            try:
                self.connection.shutdown(socket.SHUT_WR)
                self.connection.settimeout(1)
                end = time.monotonic() + 5
                while time.monotonic() < end and self.rfile.read1(1 << 16):
                    pass
            except OSError:
                pass

        def _local(self, post: bool) -> bool:
            """only this computer's own page: a name of another site that points here is refused, and so is a write another site asks for"""
            def here(url: str) -> bool:
                try:
                    return urllib.parse.urlparse(url).hostname in ("127.0.0.1", "localhost")
                except ValueError:
                    return False

            origin = self.headers.get("Origin")
            if here("//" + self.headers.get("Host", "")) and not (post and origin and not here(origin)):
                return True
            self._send_json({"error": "Forbidden"}, HTTPStatus.FORBIDDEN)
            return False

        def do_GET(self) -> None:  # noqa: N802
            if self._local(False):
                self._get()
            if self.unread:
                self._drop_rest()

        def do_POST(self) -> None:  # noqa: N802
            if self._local(True):
                self._post()
            if self.unread:
                self._drop_rest()

        def _send_bytes(self, body: bytes, content_type: str, status: int = 200, download: str = "") -> None:
            if "\r" in content_type or "\n" in content_type:
                raise ValueError("Invalid Content-Type header")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if download:
                self.send_header("Content-Disposition", 'attachment; filename="%s"' % "".join(c for c in download if c.isalnum() or c in "-_. "))
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, data: Any, status: int = 200) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self._send_bytes(raw, "application/json; charset=utf-8", status)

        def _send_empty(self, status: int = 204) -> None:
            self.send_response(status)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

        def _send_editor(self, res: Any) -> None:
            """the map editor answers with JSON, or with (bytes, type, download name)"""
            if not isinstance(res, tuple):
                self._send_json(res)
                return
            raw, ctype, name = res
            self._send_bytes(raw, ctype, 200, name)

        def _read_json(self, limit: int = 10 * 1024 * 1024) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length") or "0")
            if length > limit:
                raise ValueError("Payload too large.")
            raw = self._take(length) if length > 0 else b"{}"
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON object expected.")
            return data

        def _serve_static(self, rel_path: str) -> None:
            entry = STATIC_FILES.get(rel_path)
            if entry is None:
                if ".." in rel_path or "/" in rel_path or "\\" in rel_path:
                    self._send_json({"error": "Forbidden"}, HTTPStatus.FORBIDDEN)
                else:
                    self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return
            filename, ctype = entry
            target = STATIC_DIR / filename
            if not target.is_file():
                self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return
            self._send_bytes(target.read_bytes(), ctype, 200)

        def _get(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            def q(key: str, default: str = "") -> str:
                vals = qs.get(key)
                return vals[0] if vals else default

            try:
                if path == "/" or path == "/index.html":
                    self._serve_static("index.html")
                    return
                if path == "/favicon.ico":
                    self._send_empty(HTTPStatus.NO_CONTENT)
                    return
                if path.startswith("/static/"):
                    self._serve_static(path[len("/static/"):])
                    return
                if path.startswith("/api/editor/"):
                    self._send_editor(app.editor.http_get(path[len("/api/editor/"):], q))
                    return
                if path == "/api/play/state":
                    self._send_json({**app.play.state(), "classes": [{"id": v["id"], "name": v["name"]} for v in app.vocations.vocations]})
                    return
                if path == "/api/sync/state":
                    self._send_json(app.sync.state(str((qs.get("fresh") or [""])[0]) == "1"))
                    return
                if path == "/api/sync/boot":
                    self._send_json({"boot": app.boot_id})
                    return
                if path == "/api/publish/state":
                    self._send_json(app.publish.state())
                    return
                if path == "/api/publish/diff":
                    self._send_json(app.publish.diff(str((qs.get("path") or [""])[0])))
                    return
                if path == "/api/publish/world":
                    self._send_json(app.publish.world())
                    return
                if path == "/api/publish/pr":
                    self._send_json(app.publish.pr())
                    return
                if path == "/api/robots/info":
                    self._send_json({"classes": app.robots.classes(), "most": MAX_BOTS})
                    return
                if path == "/api/robots/last":
                    self._send_json(app.robots.last())
                    return
                if path == "/api/play/info":
                    self._send_json(app.play.info())
                    return
                if path == "/api/status":
                    self._send_json(app.status_dict())
                    return
                if path == "/api/closed-lists":
                    self._send_json(forge_lists.public_closed_lists(app.lists))
                    return
                if path == "/api/monsters":
                    self._send_json({
                        "items": app.monsters.list_summary(),
                        "counts": app.monsters.counts(),
                        "rate_loot": app.monsters.rate_loot,
                    })
                    return
                if path == "/api/monsters/detail":
                    mid = q("id")
                    if not mid:
                        self._send_json({"error": "Missing id"}, HTTPStatus.BAD_REQUEST)
                        return
                    self._send_json(app.monsters.detail(mid))
                    return
                if path == "/api/items":
                    query = q("q", "")
                    limit = int(q("limit", "40") or "40")
                    self._send_json({"items": app.items.search(query, limit=limit)})
                    return
                if path == "/api/items/meta":
                    self._send_json(app.item_store.meta())
                    return
                if path == "/api/items/next-id":
                    self._send_json(app.item_store.next_free_ids())
                    return
                if path == "/api/items/list":
                    self._send_json(app.item_store.list_items(
                        query=q("q", ""),
                        filter_key=q("filter", "all"),
                        sort_key=q("sort", "id"),
                        page=int(q("page", "1") or "1"),
                        page_size=int(q("page_size", "60") or "60"),
                    ))
                    return
                if path == "/api/items/detail":
                    raw_id = q("id", "")
                    if not raw_id.isdigit():
                        self._send_json({"error": "Invalid numeric id"}, HTTPStatus.BAD_REQUEST)
                        return
                    src = q("source", "unique")
                    if src not in ("unique", "csv", "base"):
                        src = "unique"
                    self._send_json(app.item_store.detail(int(raw_id), source=src))
                    return
                if path == "/api/spells/meta":
                    self._send_json(app.spell_store.meta())
                    return
                if path == "/api/spells/next-id":
                    self._send_json(app.spell_store.next_free_id())
                    return
                if path == "/api/spells/list":
                    self._send_json(app.spell_store.list_spells(
                        query=q("q", ""),
                        filter_key=q("filter", "all"),
                        vocation=q("vocation", "all"),
                        sort_key=q("sort", "id"),
                        page=int(q("page", "1") or "1"),
                        page_size=int(q("page_size", "80") or "80"),
                    ))
                    return
                if path == "/api/sound/file":
                    s = app.plans["sounds"]
                    self._send_bytes((s.cut_file(q("cut")) if q("cut") else s.path(q("key"))).read_bytes(), "audio/ogg", 200)
                    return
                if path == "/api/tree/sheet":
                    self._send_bytes(app.plans["tree"].sheet(q("name", "")).read_bytes(), "image/png", 200)
                    return
                if path.startswith("/api/plan/"):
                    self._send_json(app.plans[path.split("/")[3]].overview())
                    return
                if path == "/api/history/file":  # a picture or a sound as it was
                    store, rel = app.plans["history"], (qs.get("path") or [""])[0]
                    data = store.content(store._path(rel), (qs.get("v") or [""])[0])
                    kind = {".png": "image/png", ".webp": "image/webp", ".ogg": "audio/ogg"}.get(Path(rel).suffix)
                    if data is None or not kind:
                        self._send_json({"error": "O arquivo não existe nesta versão."}, HTTPStatus.NOT_FOUND)
                    else:
                        self._send_bytes(data, kind, 200)
                    return
                if path == "/api/journey":
                    self._send_json(app.journey.read())
                    return
                if path == "/api/shop/wear":
                    look, way = int(q("look", "0") or "0"), {"n": 0, "e": 1, "s": 2, "w": 3}.get(q("dir", "s"), 2)
                    fit = app.shop.wear()
                    png = app.sprites.render_wear_png(look, q("kind", ""), q("dir", "s"), int(q("body", "128") or "128"), fit["anchor"].get(look), fit["shift"].get((look, way), (0, 0)))
                    if png is None:
                        self._send_empty(HTTPStatus.NO_CONTENT)
                    else:
                        self._send_bytes(png, "image/png", 200)
                    return
                if path == "/api/links/search":
                    self._send_json({"items": app.links.search(q("q", ""))})
                    return
                if path == "/api/build-lab":
                    self._send_json(app.build_lab.overview())
                    return
                if path == "/api/economy":
                    self._send_json(app.economy.overview())
                    return
                if path == "/api/players":
                    self._send_json(app.players.report((qs.get("id") or [None])[0]))
                    return
                if path == "/api/windows/image":
                    found = app.plans["windows"].picture((qs.get("path") or [""])[0])
                    if found is None:
                        self._send_json({"error": "Imagem fora do repositório."}, HTTPStatus.NOT_FOUND)
                    else:
                        self._send_bytes(found.read_bytes(), "image/png")
                    return
                if path == "/api/studio":
                    self._send_json(app.studio.subjects())
                    return
                if path == "/api/ideas":
                    self._send_json(app.ideas.overview())
                    return
                if path == "/api/health":
                    self._send_json(app.health.report())
                    return
                if path == "/api/npcmaker/list":
                    self._send_json(app.npcmaker.overview())
                    return
                if path == "/api/npcmaker":
                    self._send_json(app.npcmaker.detail(q("key", "")))
                    return
                if path == "/api/bossfight/list":
                    self._send_json(app.bosses.overview())
                    return
                if path == "/api/bossfight":
                    self._send_json(app.bosses.detail(q("key", "")))
                    return
                if path == "/api/spelldraw":
                    self._send_json(app.spelldraw.detail(int(q("id", "0") or "0")))
                    return
                if path == "/api/spells/detail":
                    src = q("source", "player")
                    if src not in ("player", "monster"):
                        src = "player"
                    raw_id = q("id", "")
                    if src == "player":
                        if not raw_id.isdigit():
                            self._send_json({"error": "Invalid numeric spell id"}, HTTPStatus.BAD_REQUEST)
                            return
                        self._send_json(app.spell_store.detail(int(raw_id), source="player"))
                    else:
                        if not raw_id:
                            self._send_json({"error": "Missing monster spell name"}, HTTPStatus.BAD_REQUEST)
                            return
                        self._send_json(app.spell_store.detail(raw_id, source="monster"))
                    return
                if path == "/api/vocations/overview":
                    self._send_json(app.vocations.overview(levels=q("levels", "")))
                    return
                if path == "/api/vocations/systems":
                    self._send_json(app.vocations.systems_overview())
                    return
                if path == "/api/npcs/list":
                    self._send_json(app.npcs.list_npcs(
                        query=q("q", ""),
                        filter_key=q("filter", "all"),
                        sort_key=q("sort", "name"),
                    ))
                    return
                if path == "/api/npcs/detail":
                    nid = q("id", "")
                    if not nid:
                        self._send_json({"error": "Missing npc id"}, HTTPStatus.BAD_REQUEST)
                        return
                    self._send_json(app.npcs.detail(nid))
                    return
                if path == "/api/quests/overview":
                    self._send_json(app.quests.overview())
                    return
                if path == "/api/quests/list":
                    self._send_json(app.quests.list_quests(group=q("group", "all"), query=q("q", "")))
                    return
                if path == "/api/quests/detail":
                    grp = q("group", "")
                    key = q("key", "")
                    if not grp or not key:
                        self._send_json({"error": "Missing group or key"}, HTTPStatus.BAD_REQUEST)
                        return
                    self._send_json(app.quests.detail(grp, key))
                    return
                if path == "/api/texts/list":
                    src = q("source", "server")
                    if src not in ("server", "client"):
                        src = "server"
                    self._send_json(app.texts.list_texts(
                        source=src,
                        query=q("q", ""),
                        filter_key=q("filter", "all"),
                        page=int(q("page", "1") or "1"),
                        page_size=int(q("page_size", "50") or "50"),
                    ))
                    return
                if path == "/api/ids/overview":
                    self._send_json(app.ids.overview())
                    return
                if path == "/api/calendar":
                    self._send_json(app.calendar.view(int(q("year", "0") or 0), q("launch", "")))
                    return
                if path == "/api/ids/calendar":
                    self._send_json(app.ids.calendar_overview())
                    return
                if path == "/api/map/overview":
                    self._send_json(app.maps.overview())
                    return
                if path == "/api/map/plans":
                    self._send_json({
                        "items": app.maps.list_plans(
                            source=q("source", "all"),
                            biome=q("biome", "all"),
                            q=q("q", ""),
                        )
                    })
                    return
                if path == "/api/map/plan":
                    pid = q("id", "")
                    if not pid:
                        self._send_json({"error": "Missing plan id"}, HTTPStatus.BAD_REQUEST)
                        return
                    self._send_json(app.maps.get_plan(pid))
                    return
                if path == "/api/study/overview":
                    self._send_json(app.study.overview())
                    return
                if path == "/api/study/domain":
                    dom = q("domain", "maps")
                    use_cache = q("fresh", "0") != "1"
                    self._send_json(app.study.analyze_domain(dom, use_cache=use_cache))
                    return
                if path == "/api/study/imports":
                    bucket = q("bucket", "") or None
                    self._send_json({"items": app.study.list_imports(bucket=bucket)})
                    return
                if path == "/api/sprites/overview":
                    self._send_json(app.sprite_studio.overview())
                    return
                if path == "/api/sprites/list":
                    self._send_json(app.sprite_studio.list_sprites(
                        status=q("status", "all"),
                        category=q("category", "all"),
                        query=q("q", ""),
                        archived=(q("archived", "0") == "1"),
                    ))
                    return
                if path == "/api/sprites/detail":
                    slug = q("slug", "")
                    if not slug:
                        self._send_json({"error": "Missing slug"}, HTTPStatus.BAD_REQUEST)
                        return
                    self._send_json(app.sprite_studio.detail(slug))
                    return
                if path == "/api/sprites/frame":
                    slug = q("slug", "")
                    mode = q("mode", "stand")
                    direction = q("dir", "S")
                    frame = int(q("frame", "0") or "0")
                    png = app.sprite_studio.render_frame_png(slug, mode=mode, direction=direction, frame=frame)
                    self._send_bytes(png, "image/png", 200)
                    return
                if path == "/api/sprites/export-file":
                    slug = q("slug", "")
                    kind = q("kind", "")
                    data, mime, fname = app.sprite_studio.read_export_file(slug, kind)
                    safe_name = fname.replace('"', "").replace("\r", "").replace("\n", "")
                    self.send_response(200)
                    self.send_header("Content-Type", mime)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Content-Disposition", f'attachment; filename="{safe_name}"')
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if path == "/api/pair/browse":
                    self._send_json(app.pair.browse(q("kind", "outfits"), q("q", ""), q("only", "all"), q("flag", ""), int(q("page", "1") or "1"), int(q("size", "60") or "60")))
                    return
                if path == "/api/refine":
                    self._send_json(app.refine.view(q("slug", "")))
                    return
                if path in ("/api/refine/strip", "/api/refine/picture"):
                    self._send_bytes(app.refine.strip(q("id", ""), q("side", ""), q("part", "")) if path.endswith("/strip") else app.refine.picture(q("id", ""), q("name", "")), "image/png", 200)
                    return
                if path == "/api/maker":
                    self._send_json(app.maker.view())
                    return
                if path in ("/api/maker/picture", "/api/maker/scene"):
                    self._send_bytes(app.maker.picture(q("id", ""), q("name", "")) if path.endswith("/picture") else app.maker.scene(q("id", ""), int(q("n", "0") or 0)), "image/png", 200)
                    return
                if path == "/api/objects":
                    self._send_json(app.objects.overview())
                    return
                if path == "/api/atelier/open":
                    self._send_json(app.atelier.open(int(q("id", "0") or 0)))
                    return
                if path == "/api/objects/picture":
                    self._send_bytes(app.objects.picture(q("key", "")), "image/png", 200)
                    return
                if path == "/api/pair/thing":
                    self._send_json(app.pair.detail(q("kind", ""), int(q("id", "0") or "0")))
                    return
                if path == "/api/pair/differs":
                    self._send_json(app.pair.differs(q("kind", "items"), q("how", ""), int(q("page", "1") or "1")))
                    return
                if path == "/api/pair/strip":
                    n = {k: int(q(k, "0") or "0") for k in ("id", "group", "x", "y", "z")}
                    store = app.pair.beside if q("other", "") == "1" else app.pair
                    if store is None:
                        raise KeyError("Compare com outro par antes.")
                    self._send_bytes(store.strip(q("kind", ""), n["id"], n["group"], n["x"], n["y"], n["z"], q("first", "") == "1"), "image/png", 200)
                    return
                if path == "/api/sprite/outfit":
                    look = int(q("look", "0") or "0")
                    direction = q("dir", "s")
                    phase = int(q("phase", "0") or "0")
                    head = int(q("head", "-1") or "-1")
                    body = int(q("body", "-1") or "-1")
                    legs = int(q("legs", "-1") or "-1")
                    feet = int(q("feet", "-1") or "-1")
                    addons = int(q("addons", "0") or "0")
                    show_mask = q("mask", "0") in ("1", "true", "yes")
                    png = app.sprites.render_outfit_png(
                        look,
                        direction=direction,
                        phase=phase,
                        head=head,
                        body=body,
                        legs=legs,
                        feet=feet,
                        addons=addons,
                        show_mask=show_mask,
                    )
                    if png is None:
                        self._send_empty(HTTPStatus.NO_CONTENT)
                        return
                    self._send_bytes(png, "image/png", 200)
                    return
                if path == "/api/sprite/monster":  # a monster with its colours, by id or name; `look` draws one the list does not have
                    lk = app.monsters.picture_of(q("m", "")) or {"type": int(q("look", "0") or "0")}
                    if lk["type"]:
                        png = app.sprites.render_outfit_png(lk["type"], direction=q("dir", "s"), phase=int(q("phase", "0") or "0"), **{k: lk[k] for k in ("head", "body", "legs", "feet", "addons") if k in lk})
                    else:
                        png = app.sprites.render_item_png(lk.get("item", 0))
                    if png is None:
                        self._send_empty(HTTPStatus.NO_CONTENT)
                        return
                    self._send_bytes(png, "image/png", 200)
                    return
                if path == "/api/looks/overview":
                    self._send_json(app.looks.overview())
                    return
                if path == "/api/looks/list":
                    self._send_json(app.looks.list_looks(
                        kind=q("kind", "all"),
                        query=q("q", ""),
                        only_used=q("only_used", "0") in ("1", "true"),
                        only_idle=q("only_idle", "0") in ("1", "true"),
                        page=int(q("page", "1") or "1"),
                        page_size=int(q("page_size", "48") or "48"),
                    ))
                    return
                if path == "/api/looks/detail":
                    lid = int(q("id", "0") or "0")
                    self._send_json(app.looks.detail(lid, kind=q("kind", "outfit")))
                    return
                if path == "/api/credits/overview":
                    self._send_json(app.ops.credits_overview())
                    return
                if path == "/api/ops/overview":
                    self._send_json(app.ops.overview(config_query=q("config_q", "")))
                    return
                if path == "/api/configs/tree":
                    self._send_json(app.configs.tree(q("name", "")))
                    return
                if path == "/api/ops/config-detail":
                    self._send_json(app.ops.config_detail(q("name", "")))
                    return
                if path == "/api/sprite/item":
                    iid = int(q("id", "0") or "0")
                    png = app.sprites.render_item_png(iid)
                    if png is None:
                        self._send_empty(HTTPStatus.NO_CONTENT)
                        return
                    self._send_bytes(png, "image/png", 200)
                    return
                if path == "/api/sprite/effect":
                    eid = int(q("id", "0") or "0")
                    phase = int(q("phase", "0") or "0")
                    png = app.sprites.render_effect_png(eid, phase=phase)
                    if png is None:
                        self._send_empty(HTTPStatus.NO_CONTENT)
                        return
                    self._send_bytes(png, "image/png", 200)
                    return
                if path == "/api/sprite/missile":
                    mid = int(q("id", "0") or "0")
                    direction = q("dir", "s")
                    png = app.sprites.render_missile_png(mid, direction=direction)
                    if png is None:
                        self._send_empty(HTTPStatus.NO_CONTENT)
                        return
                    self._send_bytes(png, "image/png", 200)
                    return
                if path == "/api/jobs":
                    self._send_json({"jobs": app.jobs.list()})
                    return
                if path.startswith("/api/jobs/"):
                    jid = path[len("/api/jobs/"):].strip("/")
                    job = app.jobs.get(jid)
                    if not job:
                        self._send_json({"error": "Job not found"}, HTTPStatus.NOT_FOUND)
                        return
                    self._send_json(job)
                    return
                if path == "/api/git/status":
                    self._send_json(forge_checks.git_status(app.cfg.resolved_repo_dir()))
                    return
                if path == "/api/config":
                    self._send_json(app.cfg.to_public_dict())
                    return
                self._send_json({"error": f"Unknown endpoint: {path}"}, HTTPStatus.NOT_FOUND)
            except KeyError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except Exception as exc:  # pragma: no cover - defensive
                self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def _post(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            def q(key: str, default: str = "") -> str:
                vals = qs.get(key)
                return vals[0] if vals else default

            try:
                if path == "/api/study/import":
                    bucket = q("bucket", "auto")
                    filename = q("filename", "") or self.headers.get("X-Filename", "")
                    category = q("category", "")
                    hint = q("hint", "")
                    try:
                        length = int(self.headers.get("Content-Length") or "0")
                    except ValueError as exc:
                        raise ValueError("Content-Length inválido.") from exc
                    if length <= 0:
                        raise ValueError("Arquivo vazio.")
                    if length > 64 * 1024 * 1024:
                        raise ValueError("Arquivo excede o limite de 64 MB.")
                    raw = self._take(length)
                    res = app.study.import_file(
                        bucket=bucket,
                        filename=filename,
                        raw=raw,
                        category=category,
                        active_hint=hint,
                    )
                    self._send_json(res, 200)
                    return
                if path == "/api/sound/upload":
                    length = int(self.headers.get("Content-Length") or "0")
                    if not 0 < length <= SOUND_MAX_UPLOAD:
                        raise ValueError("O arquivo está vazio ou passa de 64 MB.")
                    self._send_json(app.plans["sounds"].upload(self._take(length)))
                    return
                if path == "/api/editor/upload":
                    length = int(self.headers.get("Content-Length") or "0")
                    if not 0 < length <= EDITOR_MAX_UPLOAD:
                        raise ValueError("O arquivo está vazio ou passa de 512 MB.")
                    self._send_editor(app.editor.upload(q("filename", "mapa.otbm"), self._take(length), q("mode", "open")))
                    return
                if path.startswith("/api/editor/"):
                    self._send_editor(app.editor.http_post(path[len("/api/editor/"):], self._read_json(64 * 1024 * 1024)))
                    return
                body = self._read_json(*((32 * 1024 * 1024,) if path == "/api/maker/take" else ()))
                if path == "/api/monsters/validate":
                    mid = str(body.get("id") or "")
                    model = body.get("model") or {}
                    orig = body.get("orig_model")
                    res = app.monsters.validate_monster(mid, model, orig_model=orig)
                    self._send_json(res)
                    return
                if path == "/api/monsters/diff":
                    mid = str(body.get("id") or "")
                    model = body.get("model") or {}
                    self._send_json(app.monsters.preview_diff(mid, model))
                    return
                if path == "/api/monsters/save":
                    mid = str(body.get("id") or "")
                    model = body.get("model") or {}
                    res = app.monsters.save_monster(mid, model)
                    if res.get("ok") and res.get("changed"):
                        app.record_undo("monster", res.pop("undo_entry"))
                        app.item_store.reload()
                        res["undo_count"] = app.undo_count()
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/monsters/create":
                    res = app.monsters.create_monster(
                        name=str(body.get("name") or ""),
                        name_description=str(body.get("name_description") or ""),
                        folder=str(body.get("folder") or ""),
                        copy_from=str(body.get("copy_from") or ""),
                        family=str(body.get("family") or ""),
                        pt_name=str(body.get("pt_name") or ""),
                        dry_run=bool(body.get("dry_run", False)),
                    )
                    if res.get("ok") and not res.get("dry_run"):
                        app.record_undo("monster", res.pop("undo_entry"))
                        app.item_store.reload()
                        res["undo_count"] = app.undo_count()
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/items/validate":
                    entry = body.get("entry") or {}
                    is_new = bool(body.get("is_new", False))
                    self._send_json(app.item_store.validate_entry(entry, is_new=is_new))
                    return
                if path == "/api/items/diff":
                    iid = int(body.get("id") or 0)
                    raw_xml = body.get("raw_xml")
                    entry = body.get("entry")
                    res = app.item_store.preview_diff(iid, entry=entry, raw_xml=str(raw_xml) if raw_xml is not None else None)
                    self._send_json(res)
                    return
                if path == "/api/items/save":
                    iid = int(body.get("id") or 0)
                    raw_xml = body.get("raw_xml")
                    entry = body.get("entry")
                    res = app.item_store.save_item(iid, entry=entry, raw_xml=str(raw_xml) if raw_xml is not None else None)
                    if res.get("ok") and res.get("changed") and res.get("undo_entry"):
                        app.record_undo("item", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    else:
                        res.pop("undo_entry", None)
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/items/create":
                    res = app.item_store.create_item(
                        entry=body.get("entry") or {},
                        comment=str(body.get("comment") or ""),
                        dry_run=bool(body.get("dry_run", False)),
                    )
                    if res.get("ok") and not res.get("dry_run") and res.get("undo_entry"):
                        app.record_undo("item", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    else:
                        res.pop("undo_entry", None)
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/links":
                    self._send_json(app.links.find(str(body.get("kind")), body.get("key")))
                    return
                if path in ("/api/build-lab/options", "/api/build-lab/run", "/api/build-lab/best"):
                    self._send_json(getattr(app.build_lab, path.rsplit("/", 1)[1])(body))
                    return
                if path == "/api/economy/run":
                    self._send_json(app.economy.run(body))
                    return
                if path == "/api/players/paste":
                    self._send_json(app.players.paste(body.get("text")))
                    return
                if path == "/api/players/forget":
                    self._send_json(app.players.forget(body.get("id")))
                    return
                if path == "/api/studio/facts":
                    self._send_json(app.studio.facts(body.get("kind"), body.get("key")))
                    return
                if path in ("/api/studio/read", "/api/studio/background", "/api/studio/picture"):
                    self._send_json(getattr(app.studio, path.rsplit("/", 1)[1])(body))
                    return
                if path == "/api/ideas/paste":
                    self._send_json(app.ideas.paste(body.get("text")))
                    return
                if path in ("/api/ideas/add", "/api/ideas/set", "/api/ideas/remove"):
                    self._send_json(getattr(app.ideas, path.rsplit("/", 1)[1])(body))
                    return
                if path == "/api/health/mark":
                    self._send_json(app.health.mark(str(body.get("section") or ""), str(body.get("key") or ""), bool(body.get("fine"))))
                    return
                if path.startswith("/api/plan/"):
                    kind, act = (path.split("/") + ["", ""])[3:5]
                    store = app.plans[kind]
                    if act == "save":
                        res = store.save(body)
                        app.record_undo(kind, res.pop("undo_entry"))
                        self._send_json({**res, "undo_count": app.undo_count()})
                    elif act == "remake":
                        self._send_json(store.start_remake(app.record_undo))
                    elif act in store.ACTIONS:
                        self._send_json(store.act(act, body))
                    else:
                        self._send_json({"error": "Ação desconhecida."}, status=404)
                    return
                if path == "/api/npcmaker/play":
                    self._send_json(app.npcmaker.play(body))
                    return
                if path == "/api/npcmaker/diff":
                    self._send_json(app.npcmaker.diff(body))
                    return
                if path == "/api/npcmaker/save":
                    res = app.npcmaker.save(body)
                    app.record_undo("npcmaker", res.pop("undo_entry"))
                    self._send_json({**res, "undo_count": app.undo_count()})
                    return
                if path == "/api/npcmaker/try":
                    self._send_json(app.npcmaker.start_try(body))
                    return
                if path == "/api/npcmaker/remake":
                    self._send_json(app.npcmaker.start_remake(app.record_undo))
                    return
                if path == "/api/bossfight/play":
                    self._send_json(app.bosses.play(body))
                    return
                if path == "/api/bossfight/diff":
                    self._send_json(app.bosses.diff(body))
                    return
                if path == "/api/bossfight/save":
                    res = app.bosses.save(body)
                    app.record_undo("bossfight", res.pop("undo_entry"))
                    self._send_json({**res, "undo_count": app.undo_count()})
                    return
                if path == "/api/bossfight/try":
                    self._send_json(app.bosses.start_try(body))
                    return
                if path == "/api/bossfight/remake":
                    self._send_json(app.bosses.start_remake(app.record_undo))
                    return
                if path == "/api/spelldraw/look":
                    self._send_json(app.spelldraw.preview(body))
                    return
                if path == "/api/spelldraw/diff":
                    self._send_json(app.spelldraw.diff(body))
                    return
                if path == "/api/spelldraw/save":
                    res = app.spelldraw.save(body)
                    app.record_undo("spelldraw", res.pop("undo_entry"))
                    self._send_json({**res, "undo_count": app.undo_count()})
                    return
                if path == "/api/spelldraw/try":
                    self._send_json(app.spelldraw.start_try(body))
                    return
                if path == "/api/spelldraw/remake":
                    self._send_json(app.spelldraw.start_remake(app.record_undo))
                    return
                if path == "/api/spells/validate":
                    entry = body.get("entry") or {}
                    is_new = bool(body.get("is_new", False))
                    self._send_json(app.spell_store.validate_entry(entry, is_new=is_new))
                    return
                if path == "/api/spells/diff":
                    sid = int(body.get("id") or 0)
                    raw_xml = body.get("raw_xml")
                    entry = body.get("entry")
                    res = app.spell_store.preview_diff(sid, entry=entry, raw_xml=str(raw_xml) if raw_xml is not None else None)
                    self._send_json(res)
                    return
                if path == "/api/spells/save":
                    sid = int(body.get("id") or 0)
                    raw_xml = body.get("raw_xml")
                    entry = body.get("entry")
                    res = app.spell_store.save_spell(sid, entry=entry, raw_xml=str(raw_xml) if raw_xml is not None else None)
                    if res.get("ok") and res.get("changed") and res.get("undo_entry"):
                        app.record_undo("spell", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    else:
                        res.pop("undo_entry", None)
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/spells/create":
                    res = app.spell_store.create_spell(
                        entry=body.get("entry") or {},
                        comment=str(body.get("comment") or ""),
                        dry_run=bool(body.get("dry_run", False)),
                    )
                    if res.get("ok") and not res.get("dry_run") and res.get("undo_entry"):
                        app.record_undo("spell", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    else:
                        res.pop("undo_entry", None)
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/spells/damage":
                    sid = int(body.get("id") or 0)
                    lv = int(body.get("level") or 500)
                    ml = int(body.get("magic_level") or 80)
                    voc = str(body.get("vocation") or "Warrior")
                    self._send_json(app.spell_store.eval_damage(sid, level=lv, magic_level=ml, vocation=voc))
                    return
                if path == "/api/calc/simulate":
                    res = app.vocations.calculate_combat(
                        class_name=str(body.get("class_name") or "Juggernaut"),
                        level=int(body.get("level") or 500),
                        magic_level=int(body["magic_level"]) if body.get("magic_level") not in (None, "") else None,
                        monster_id=str(body.get("monster_id") or ""),
                        pack_size=int(body.get("pack_size") or 5),
                    )
                    self._send_json(res)
                    return
                if path == "/api/npcs/validate":
                    self._send_json(app.npcs.validate_entry(body.get("entry") or {}))
                    return
                if path == "/api/npcs/diff":
                    nid = str(body.get("id") or "")
                    raw_xml = body.get("raw_xml")
                    entry = body.get("entry")
                    self._send_json(app.npcs.preview_diff(nid, entry=entry, raw_xml=str(raw_xml) if raw_xml is not None else None))
                    return
                if path == "/api/play/go":
                    self._send_json(app.play.go(body.get("do"), body.get("area"), app.editor, bool(body.get("fresh")), body.get("client") is not False))
                    return
                if path == "/api/sync/run":
                    self._send_json(app.sync.run(body.get("what")), HTTPStatus.ACCEPTED)
                    return
                if path == "/api/sync/back":
                    self._send_json(app.sync.back())
                    return
                if path == "/api/sync/restart":
                    self._send_json(app.start_again())
                    return
                if path == "/api/publish/go":
                    self._send_json(app.publish.publish(body.get("title"), body.get("body"), body.get("files"), body.get("generate") is not False, body.get("send") is not False), HTTPStatus.ACCEPTED)
                    return
                if path == "/api/publish/world":
                    self._send_json(app.publish.build_world(), HTTPStatus.ACCEPTED)
                    return
                if path == "/api/publish/update":
                    self._send_json(app.publish.update(), HTTPStatus.ACCEPTED)
                    return
                if path == "/api/robots/go":
                    self._send_json(app.robots.start(body, app.editor), HTTPStatus.ACCEPTED)
                    return
                if path == "/api/play/do":
                    self._send_json(app.play.do(body.get("do")))
                    return
                if path in ("/api/play/stop", "/api/play/forget"):
                    self._send_json(app.play.close() if path.endswith("/stop") else app.play.forget())
                    return
                if path == "/api/objects/check":
                    self._send_json(app.objects.check(body))
                    return
                if path == "/api/pair/compare":
                    folder = str(body.get("folder") or "")

                    def _run_compare(rec: Any) -> None:
                        def tick(a: int, b: int) -> None:
                            rec.progress = int(98 * a / max(1, b))
                        rec.result = app.pair.compare(folder, tick)
                    self._send_json(app.jobs.start("pair_compare", "Comparar dois pares", _run_compare))
                    return
                if path == "/api/atelier/render":
                    self._send_json(app.atelier.render(body))
                    return
                if path in ("/api/objects/save", "/api/objects/remove", "/api/atelier/save"):
                    res = app.atelier.save(body) if path == "/api/atelier/save" else app.objects.save(body) if path.endswith("/save") else app.atelier.remove(str(body.get("key") or ""))
                    app.record_undo("object", res.pop("undo_entry"))
                    res["undo_count"] = app.undo_count()
                    self._send_json(res)
                    return
                if path == "/api/objects/build":
                    self._send_json(app.objects.build())
                    return
                if path == "/api/objects/drop-trial":
                    self._send_json(app.objects.drop_trial())
                    return
                if path in ("/api/configs/diff", "/api/configs/try", "/api/configs/save"):
                    args = (str(body.get("name") or ""), str(body.get("sha") or ""), body.get("edits"))
                    if path.endswith("/diff"):
                        self._send_json(app.configs.diff(*args))
                    elif path.endswith("/try"):
                        self._send_json(app.configs.start_try(*args))
                    else:
                        res = app.configs.save(*args)
                        if res.get("undo_entry"):
                            app.record_undo("config", res.pop("undo_entry"))
                            app.quests.reload()
                        res["undo_count"] = app.undo_count()
                        self._send_json(res)
                    return
                if path == "/api/npcs/save":
                    nid = str(body.get("id") or "")
                    raw_xml = body.get("raw_xml")
                    entry = body.get("entry")
                    res = app.npcs.save_npc(nid, entry=entry, raw_xml=str(raw_xml) if raw_xml is not None else None)
                    if res.get("ok") and res.get("changed") and res.get("undo_entry"):
                        app.record_undo("npc", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    else:
                        res.pop("undo_entry", None)
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/texts/diff":
                    src = str(body.get("source") or "server")
                    if src not in ("server", "client"):
                        src = "server"
                    self._send_json(app.texts.preview_diff(
                        source=src,
                        key=str(body.get("key") or ""),
                        pt_value=str(body.get("pt") if body.get("pt") is not None else ""),
                        is_new=bool(body.get("is_new", False)),
                    ))
                    return
                if path == "/api/texts/save":
                    src = str(body.get("source") or "server")
                    if src not in ("server", "client"):
                        src = "server"
                    res = app.texts.save_text(
                        source=src,
                        key=str(body.get("key") or ""),
                        pt_value=str(body.get("pt") if body.get("pt") is not None else ""),
                        is_new=bool(body.get("is_new", False)),
                    )
                    if res.get("ok") and res.get("changed") and res.get("undo_entry"):
                        app.record_undo("text", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    else:
                        res.pop("undo_entry", None)
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/ids/scaffold":
                    res = app.ids.scaffold_revscript(
                        slug=str(body.get("slug") or ""),
                        storage_size=int(body.get("storage_size") or 10),
                        need_opcode=bool(body.get("need_opcode", False)),
                        dry_run=bool(body.get("dry_run", True)),
                    )
                    if res.get("ok") and not res.get("dry_run") and res.get("undo_entry"):
                        app.record_undo("scaffold", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    else:
                        res.pop("undo_entry", None)
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/map/validate":
                    self._send_json(app.maps.validate_plan(
                        body.get("model") or {},
                        source=str(body.get("source") or "plan"),
                    ))
                    return
                if path == "/api/map/diff":
                    pid = str(body.get("id") or "")
                    self._send_json(app.maps.diff_plan(pid, body.get("model") or {}))
                    return
                if path == "/api/map/save":
                    pid = str(body.get("id") or "")
                    res = app.maps.save_plan(pid, body.get("model") or {})
                    if res.get("ok") and res.get("undo_entry"):
                        app.record_undo("map_plan", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/map/create":
                    res = app.maps.create_plan(
                        new_id=str(body.get("id") or ""),
                        source_id=str(body.get("source_id") or ""),
                    )
                    if res.get("ok") and res.get("undo_entry"):
                        app.record_undo("map_plan", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/map/preview":
                    pid = str(body.get("id") or "")
                    seed_val = body.get("seed")
                    seed_opt = int(seed_val) if seed_val not in (None, "") else None
                    override = body.get("model") if isinstance(body.get("model"), dict) else None
                    self._send_json(app.maps.preview_plan(pid, seed_override=seed_opt, plan_override=override))
                    return
                if path == "/api/map/seeds":
                    pid = str(body.get("id") or "")
                    count = max(1, min(8, int(body.get("count") or 8)))
                    if pid not in app.maps.known_plans:
                        self._send_json({"error": f"Unknown plan id: {pid}"}, HTTPStatus.NOT_FOUND)
                        return

                    def _run_seeds(rec: JobRecord) -> None:
                        def _cb(pct: int, msg: str) -> None:
                            rec.progress = pct
                            rec.output = msg
                        res_s = app.maps.rank_seeds(pid, n=count, progress_cb=_cb)
                        rec.result = res_s
                        rec.output = f"{res_s['count']} seeds avaliadas para {pid}."

                    job = app.jobs.start(kind="map_seeds", label=f"8 seeds: {pid}", runner=_run_seeds, assignee="area-planner")
                    self._send_json(job, HTTPStatus.ACCEPTED)
                    return
                if path == "/api/map/compile":
                    pid = str(body.get("id") or "")
                    seed_val = body.get("seed")
                    seed_opt = int(seed_val) if seed_val not in (None, "") else None
                    if pid not in app.maps.known_plans:
                        self._send_json({"error": f"Unknown plan id: {pid}"}, HTTPStatus.NOT_FOUND)
                        return

                    def _run_compile(rec: JobRecord) -> None:
                        def _cb(pct: int, msg: str) -> None:
                            rec.progress = pct
                            rec.output = msg
                        res_c = app.maps.compile_to_out(pid, seed_override=seed_opt, progress_cb=_cb)
                        rec.result = res_c
                        rec.output = f"Gerado em {res_c['out_dir']}: {', '.join(res_c['files'])}"

                    job = app.jobs.start(kind="map_compile", label=f"Compilar mapa: {pid}", runner=_run_compile, assignee="area-planner")
                    self._send_json(job, HTTPStatus.ACCEPTED)
                    return
                if path == "/api/map/learn":
                    sqm = int(body.get("sqm_px") or 32)
                    inc_main = bool(body.get("include_main_map", False))

                    def _run_learn(rec: JobRecord) -> None:
                        def _cb(pct: int, msg: str) -> None:
                            rec.progress = pct
                            rec.output = msg
                        res_l = app.maps.learn_style_library(sqm_px=sqm, include_main_map=inc_main, progress_cb=_cb)
                        rec.result = res_l
                        rec.output = f"Aprendido: {res_l['learned']} novo(s), {res_l['reused']} em cache."

                    job = app.jobs.start(kind="map_learn", label="Aprender biblioteca de estilos", runner=_run_learn, assignee="map-learner")
                    self._send_json(job, HTTPStatus.ACCEPTED)
                    return
                if path == "/api/study/run":
                    dom = str(body.get("domain") or "maps")
                    if dom not in ("sprites", "maps", "art_ui", "fx", "audio", "balance", "texts"):
                        self._send_json({"error": f"Unknown study domain: {dom}"}, HTTPStatus.BAD_REQUEST)
                        return

                    def _run_study(rec: JobRecord) -> None:
                        def _cb(pct: int, msg: str) -> None:
                            rec.progress = pct
                            rec.output = msg
                        res_st = app.study.analyze_domain(dom, use_cache=False, progress_cb=_cb)
                        rec.result = res_st
                        rec.output = f"Domínio {res_st['pt']}: {len(res_st['sources'])} fontes, {len(res_st['anomalies'])} anomalias."

                    job = app.jobs.start(kind="study", label=f"Estudar: {dom}", runner=_run_study, assignee="study-hub")
                    self._send_json(job, HTTPStatus.ACCEPTED)
                    return
                if path == "/api/study/profile/diff":
                    dom = str(body.get("domain") or "maps")
                    self._send_json(app.study.diff_profile(dom))
                    return
                if path == "/api/study/profile/save":
                    dom = str(body.get("domain") or "maps")
                    res = app.study.save_profile(dom)
                    if res.get("ok") and res.get("undo_entry"):
                        app.record_undo("study_profile", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/study/import/delete":
                    bucket = str(body.get("bucket") or "")
                    name = str(body.get("name") or "")
                    res = app.study.delete_import(bucket=bucket, name=name)
                    self._send_json(res, 200)
                    return
                if path == "/api/sprites/catalog/update":
                    slug = str(body.get("slug") or "")
                    res = app.sprite_studio.update_item(slug, body)
                    if res.get("ok") and res.get("undo_entry"):
                        app.record_undo("sprite_catalog", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/sprites/category/add":
                    res = app.sprite_studio.add_category(str(body.get("name") or ""))
                    if res.get("ok") and res.get("undo_entry"):
                        app.record_undo("sprite_catalog", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/sprites/annotate":
                    slug = str(body.get("slug") or "")
                    res = app.sprite_studio.save_annotation(slug, str(body.get("data_url") or ""))
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/sprites/export":
                    slug = str(body.get("slug") or "")
                    kind = str(body.get("kind") or "")
                    res = app.sprite_studio.export_sprite(slug, kind)
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/sprites/gate":
                    slug = str(body.get("slug") or "")
                    if slug not in app.sprite_studio.known_sprites:
                        self._send_json({"error": f"Unknown sprite slug: {slug}"}, HTTPStatus.NOT_FOUND)
                        return

                    def _run_gate(rec: JobRecord) -> None:
                        def _cb(pct: int, msg: str) -> None:
                            rec.progress = pct
                            rec.output = msg
                        gate_res = app.sprite_studio.run_sprite_gate(slug, progress_cb=_cb)
                        rec.result = {"slug": slug, "gate": gate_res}
                        rec.output = f"sprite_gate {slug}: {'PASS' if gate_res.get('pass') else 'FAIL'}"

                    job = app.jobs.start(kind="sprite_gate", label=f"sprite_gate: {slug}", runner=_run_gate, assignee="sprite-gate")
                    self._send_json(job, HTTPStatus.ACCEPTED)
                    return
                if path in ("/api/refine/draft", "/api/refine/send", "/api/refine/code", "/api/refine/accept", "/api/refine/drop"):
                    res = getattr(app.refine, path.rsplit("/", 1)[1])(body)
                    if res.get("undo_entry"):
                        app.record_undo("sprite_catalog", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    self._send_json(res)
                    return
                if path in ("/api/maker/draft", "/api/maker/send", "/api/maker/take", "/api/maker/finish", "/api/maker/keep", "/api/maker/drop"):
                    res = getattr(app.maker, path.rsplit("/", 1)[1])(body)
                    if isinstance(res, dict) and res.get("undo_entry"):
                        app.record_undo("object", res.pop("undo_entry"))
                        res["undo_count"] = app.undo_count()
                    self._send_json(res)
                    return
                if path == "/api/credits/run":
                    job_key = str(body.get("job_key") or "credits_check")
                    if job_key not in ("credits_check", "gen_credits_check", "gen_credits_run"):
                        self._send_json({"error": f"Job inválido para créditos: {job_key!r}"}, HTTPStatus.BAD_REQUEST)
                        return
                    job = app.ops.start_job(app.jobs, job_key)
                    self._send_json(job, HTTPStatus.ACCEPTED)
                    return
                if path == "/api/ops/run":
                    job_key = str(body.get("job_key") or "")
                    job = app.ops.start_job(app.jobs, job_key)
                    self._send_json(job, HTTPStatus.ACCEPTED)
                    return
                if path == "/api/undo":
                    res = app.undo_last()
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/checks/run":
                    target = str(body.get("target") or "all")
                    job = forge_checks.start_checks_job(app.jobs, app.cfg, target=target)
                    self._send_json(job, HTTPStatus.ACCEPTED)
                    return
                if path.startswith("/api/jobs/") and path.endswith("/cancel"):
                    jid = path[len("/api/jobs/") : -len("/cancel")].strip("/")
                    job = app.jobs.cancel(jid)
                    if not job:
                        self._send_json({"error": "Job not found"}, HTTPStatus.NOT_FOUND)
                        return
                    self._send_json(job)
                    return
                if path == "/api/git/commit":
                    msg = str(body.get("message") or "")
                    files = body.get("files")
                    res = forge_checks.git_commit_with_checks(
                        app.cfg,
                        msg,
                        files=[str(f) for f in files] if isinstance(files, list) else None,
                    )
                    self._send_json(res, 200 if res.get("ok") else HTTPStatus.BAD_REQUEST)
                    return
                if path == "/api/config":
                    new_cfg = validate_config_update(body, app.cfg)
                    save_config(new_cfg, app.config_path)
                    app.cfg = new_cfg
                    app.rebuild_state()
                    self._send_json({"ok": True, "config": app.cfg.to_public_dict(), "status": app.status_dict()})
                    return
                self._send_json({"error": f"Unknown endpoint: {path}"}, HTTPStatus.NOT_FOUND)
            except KeyError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except Exception as exc:  # pragma: no cover - defensive
                self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    return ForgeHandler


class ForgeServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        """a page that was closed or loaded again before its answer is no fault: the work was done, nobody waits for the words"""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def create_server(port: int = 8765, config_path: Optional[Path] = None, cfg: Optional[ForgeConfig] = None) -> Tuple[ThreadingHTTPServer, ForgeApp]:
    app = ForgeApp(cfg=cfg, config_path=config_path)
    server = ForgeServer(("127.0.0.1", int(port)), _make_handler(app))
    return server, app


def lua_in_path(cfg: ForgeConfig) -> None:
    """a Windows without a Lua of its own uses the luajit that came with the game's files"""
    pair = cfg.resolved_pair_dir()
    lua = luajit_dir(pair.parent) if pair else None
    if lua and not shutil.which("luajit"):
        os.environ["PATH"] = os.environ.get("PATH", "") + os.pathsep + str(lua)


def relaunch(port: int, cfg_path: Path, no_open: bool) -> int:
    """the same Forge again, from the files as they are now"""
    cmd = [sys.executable, "-I", str(FORGE_DIR / "forge.py"), "--port", str(port), "--config", str(cfg_path), "--no-update"] + (["--no-open"] if no_open else [])
    if os.name != "nt":
        sys.stdout.flush()
        os.execv(sys.executable, cmd)
    try:
        return subprocess.call(cmd)  # Windows: execv would leave the console window
    except KeyboardInterrupt:
        return 0


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Cinders Forge local web app")
    ap.add_argument("--port", type=int, default=0, help="Port on 127.0.0.1 (default: config or 8765)")
    ap.add_argument("--no-open", action="store_true", help="Do not open a browser tab automatically")
    ap.add_argument("--config", default="", help="Path to forge.json")
    ap.add_argument("--no-update", action="store_true", help="Do not look for a newer version before opening")
    args = ap.parse_args(argv)

    cfg_path = Path(args.config) if args.config else DEFAULT_CONFIG_PATH
    cfg = load_config(cfg_path)
    port = args.port if args.port else cfg.port
    lua_in_path(cfg)
    if not args.no_update:
        jobs = JobManager()
        if SyncStore(cfg, jobs, PublishStore(cfg, jobs), lambda _b, _p: None).at_start(lambda text: print(text, flush=True)):
            return relaunch(port, cfg_path, args.no_open)
    server, _app = create_server(port=port, config_path=cfg_path, cfg=cfg)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"
    print(f"Cinders Forge listening on {url} (Ctrl+C to stop)", flush=True)
    again = threading.Event()

    def restart() -> None:
        again.set()
        threading.Timer(0.5, server.shutdown).start()  # the answer to the page goes out first

    _app.restart = restart
    if not args.no_open and os.environ.get("DISPLAY"):
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.", flush=True)
    finally:
        server.server_close()
    return relaunch(actual_port, cfg_path, True) if again.is_set() else 0


if __name__ == "__main__":
    raise SystemExit(main())
