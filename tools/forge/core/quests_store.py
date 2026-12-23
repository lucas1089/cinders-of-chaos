"""Quest reader store for Cinders Forge Phase 4 (read-only across all 5 quest families)."""
from __future__ import annotations

import json
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any, Dict, List

from .config import ForgeConfig

LUA_DUMPER = r"""
local function esc(s)
  s = tostring(s)
  s = s:gsub('\\', '\\\\'):gsub('"', '\\"'):gsub('\n', '\\n'):gsub('\r', '\\r'):gsub('\t', '\\t')
  return '"' .. s .. '"'
end
local function is_array(t)
  local n = 0
  for k, _ in pairs(t) do
    if type(k) ~= 'number' or k < 1 or math.floor(k) ~= k then return false end
    n = n + 1
  end
  return n == #t
end
local function enc(v, depth)
  depth = depth or 0
  if depth > 12 then return 'null' end
  local tv = type(v)
  if tv == 'nil' then return 'null' end
  if tv == 'boolean' then return v and 'true' or 'false' end
  if tv == 'number' then
    if v ~= v or v == math.huge or v == -math.huge then return '0' end
    return tostring(v)
  end
  if tv == 'string' then return esc(v) end
  if tv == 'table' then
    if is_array(v) then
      local out = {}
      for i = 1, #v do out[i] = enc(v[i], depth + 1) end
      return '[' .. table.concat(out, ',') .. ']'
    else
      local out = {}
      local keys = {}
      for k, _ in pairs(v) do keys[#keys+1] = k end
      table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
      for _, k in ipairs(keys) do
        local vv = v[k]
        if type(vv) ~= 'function' and type(vv) ~= 'userdata' then
          out[#out+1] = esc(tostring(k)) .. ':' .. enc(vv, depth + 1)
        end
      end
      return '{' .. table.concat(out, ',') .. '}'
    end
  end
  return 'null'
end
local function load(p)
  local ok, t = pcall(dofile, p)
  if ok and type(t) == 'table' then return t end
  return nil
end
local tales = load('server/data/scripts/chaos/tales_config.lua')
local mq = load('server/data/scripts/chaos/mainquest_config.lua')
local camp = load('server/data/scripts/chaos/campaign_config.lua')
local sq = load('server/data/scripts/chaos/spellquest_config.lua')
local asc = load('server/data/scripts/chaos/ascension_quest_config.lua')
io.write(enc({
  tales = tales and {
    enabled = tales.enabled,
    storage = tales.storage,
    npc = tales.npc,
    tales = tales.tales,
  } or nil,
  mainquest = mq and {
    enabled = mq.enabled,
    storage = mq.storage,
    chapters = mq.chapters,
    steps = mq.steps,
    reward = mq.reward,
  } or nil,
  campaign = camp and {
    enabled = camp.enabled,
    storage = camp.storage,
    gateBlock = camp.gateBlock,
    aid = camp.aid,
    sealed = camp.sealed,
    quests = camp.quests,
  } or nil,
  spellquest = sq and {
    enabled = sq.enabled,
    lines = sq.lines,
    quests = sq.quests,
    npc = sq.npc,
    reward = sq.reward,
  } or nil,
  ascension = asc and {
    enabled = asc.enabled,
    storage = asc.storage,
    command = asc.command,
    guardians = asc.guardians,
    paths = asc.paths,
    trial = asc.trial,
  } or nil,
}))
"""


def _txt(val: Any) -> Dict[str, str]:
    if isinstance(val, dict):
        return {"en": str(val.get("en") or ""), "pt": str(val.get("pt") or "")}
    s = str(val or "")
    return {"en": s, "pt": ""}


class QuestsStore:
    def __init__(self, cfg: ForgeConfig):
        self.cfg = cfg
        self._lock = threading.RLock()
        self.items: List[Dict[str, Any]] = []
        self.by_key: Dict[str, Dict[str, Any]] = {}
        self.raw_summary: Dict[str, Any] = {}
        self.reload()

    def _repo(self) -> Path:
        return self.cfg.resolved_repo_dir()

    def reload(self) -> None:
        with self._lock:
            self.items = []
            self.by_key = {}
            self.raw_summary = {}
            data = self._run_luajit_dump()
            if not data:
                return
            self._index_mainquest(data.get("mainquest") or {})
            self._index_tales(data.get("tales") or {})
            self._index_campaign(data.get("campaign") or {})
            self._index_spellquest(data.get("spellquest") or {})
            self._index_ascension(data.get("ascension") or {})

    def _run_luajit_dump(self) -> Dict[str, Any]:
        luajit = shutil.which("luajit")
        if not luajit:
            return {}
        try:
            res = subprocess.run(
                [luajit, "-e", LUA_DUMPER],
                cwd=str(self._repo()),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
            if res.returncode != 0 or not res.stdout.strip():
                return {}
            return json.loads(res.stdout)
        except Exception:
            return {}

    def _add(self, q: Dict[str, Any]) -> None:
        full_key = f"{q['group']}:{q['key']}"
        q["id"] = full_key
        self.items.append(q)
        self.by_key[full_key] = q

    def _index_mainquest(self, mq: Dict[str, Any]) -> None:
        chapters = mq.get("chapters") or []
        steps = mq.get("steps") or []
        st = mq.get("storage") or {}
        if not chapters and not steps:
            return
        ch_map = {c.get("n"): c for c in chapters if isinstance(c, dict)}
        steps_out: List[Dict[str, Any]] = []
        for idx, s in enumerate(steps, 1):
            if not isinstance(s, dict):
                continue
            title = _txt(s.get("title"))
            hint = _txt(s.get("hint"))
            ch = ch_map.get(s.get("ch")) or {}
            steps_out.append({
                "index": idx,
                "key": str(s.get("key") or f"step_{idx}"),
                "chapter": s.get("ch"),
                "chapter_name": _txt(ch.get("name"))["pt"] or _txt(ch.get("name"))["en"],
                "level": s.get("level") or 0,
                "title": title,
                "text": hint,
                "storage": f"{st.get('base', 7101110)} +1={idx}",
            })
        self._add({
            "group": "mainquest",
            "key": "ember_oath",
            "name": "The Ember Oath (Quest Principal)",
            "file": "server/data/scripts/chaos/mainquest_config.lua",
            "storage_block": f"{st.get('base', 7101110)} – {st.get('last', 7101139)}",
            "min_level": 8,
            "steps_count": len(steps_out),
            "never_reorder": True,
            "warning": "NUNCA reordene ou insira passos no meio em produção: o passo salvo do jogador é um índice numérico.",
            "rewards": mq.get("reward") or {},
            "steps": steps_out,
        })

    def _index_tales(self, tl: Dict[str, Any]) -> None:
        st = tl.get("storage") or {}
        base = int(st.get("base") or 7101500)
        ext = st.get("ext") or {}
        ext_base = int(ext.get("base") or 7101560)
        slots = int(st.get("slots") or 19)
        for t in tl.get("tales") or []:
            if not isinstance(t, dict):
                continue
            slot = int(t.get("slot") or 0)
            if slot <= slots:
                sk = f"state={base + 1 + slot}, count={base + 21 + slot}"
            else:
                off = slot - slots - 1
                sk = f"state={ext_base + off}, count={ext_base + int(ext.get('count') or 20) + off}"
            nm = _txt(t.get("name"))
            steps_out = []
            for idx, s in enumerate(t.get("steps") or [], 1):
                if not isinstance(s, dict):
                    continue
                steps_out.append({
                    "index": idx,
                    "key": str(s.get("kind") or f"step_{idx}"),
                    "level": t.get("minLevel") or 0,
                    "title": {"en": f"{s.get('kind', '')} ({s.get('count', '')})", "pt": f"{s.get('kind', '')} ({s.get('count', '')})"},
                    "text": _txt(s.get("text")),
                    "storage": sk,
                })
            self._add({
                "group": "tales",
                "key": str(t.get("key") or f"tale_{slot}"),
                "name": nm["pt"] or nm["en"] or str(t.get("key")),
                "name_en": nm["en"],
                "faction": str(t.get("faction") or ""),
                "file": "server/data/scripts/chaos/tales_config.lua",
                "storage_block": sk,
                "min_level": int(t.get("minLevel") or 0),
                "steps_count": len(steps_out),
                "never_reorder": False,
                "warning": "Um slot de Tale nunca deve ser reutilizado.",
                "rewards": t.get("rewards") or {},
                "steps": steps_out,
            })

    def _index_campaign(self, camp: Dict[str, Any]) -> None:
        st = camp.get("storage") or {}
        if not st:
            return
        gb = camp.get("gateBlock") or [47110, 47129]
        quests = camp.get("quests") or {}
        steps_out = []
        for idx, (k, v) in enumerate(sorted(quests.items()), 1):
            steps_out.append({
                "index": idx,
                "key": str(k),
                "level": 0,
                "title": {"en": str(k), "pt": str(k)},
                "text": {"en": json.dumps(v, ensure_ascii=False)[:180], "pt": ""},
                "storage": f"{st.get('base', 7101030)} (+5 bosses, +6 step, +7 kills)",
            })
        self._add({
            "group": "campaign",
            "key": "campaign_acts",
            "name": "Campanha (Atos, Portões e Waypoints)",
            "file": "server/data/scripts/chaos/campaign_config.lua",
            "storage_block": f"{st.get('base', 7101030)} – {st.get('last', 7101039)} · gateBlock {gb[0]}-{gb[-1]}",
            "min_level": 1,
            "steps_count": len(steps_out),
            "never_reorder": False,
            "warning": f"sealed={bool(camp.get('sealed'))} (regiões conectadas a pé no beta).",
            "rewards": {"aid": camp.get("aid") or {}},
            "steps": steps_out,
        })

    def _index_spellquest(self, sq: Dict[str, Any]) -> None:
        quests = sq.get("quests") or []
        for idx, q in enumerate(quests, 1):
            if not isinstance(q, dict):
                continue
            self._add({
                "group": "spellquest",
                "key": f"q{idx}",
                "name": f"Spell Quest #{idx} (Trial {q.get('trial', idx)})",
                "file": "server/data/scripts/chaos/spellquest_config.lua",
                "storage_block": f"{7101040 + (idx - 1) * 10} – {7101049 + (idx - 1) * 10}",
                "min_level": int(q.get("level") or 0),
                "steps_count": 3,
                "never_reorder": False,
                "warning": "",
                "rewards": sq.get("reward") or {},
                "steps": [
                    {"index": 1, "key": "hunt", "level": q.get("level", 0), "title": {"en": "Hunt kills", "pt": "Abates"}, "text": {"en": f"{q.get('kills', 0)} kills", "pt": f"{q.get('kills', 0)} abates"}, "storage": "+1 kills"},
                    {"index": 2, "key": "fragments", "level": q.get("level", 0), "title": {"en": "Fragments", "pt": "Fragmentos"}, "text": {"en": f"{q.get('fragments', 0)} fragments", "pt": f"{q.get('fragments', 0)} fragmentos"}, "storage": "+2 fragments"},
                    {"index": 3, "key": "trial", "level": q.get("level", 0), "title": {"en": "Trial", "pt": "Provação"}, "text": {"en": f"Trial {q.get('trial', '')}", "pt": f"Provação {q.get('trial', '')}"}, "storage": "+4/+5 trial"},
                ],
            })

    def _index_ascension(self, asc: Dict[str, Any]) -> None:
        if not asc:
            return
        st = asc.get("storage") or {}
        paths = asc.get("paths") or {}
        steps_out = []
        for idx, (k, v) in enumerate(sorted(paths.items()), 1):
            steps_out.append({
                "index": idx,
                "key": str(k),
                "level": 0,
                "title": {"en": str(k), "pt": str(k)},
                "text": {"en": json.dumps(v, ensure_ascii=False)[:180], "pt": ""},
                "storage": str(st.get("base", "")),
            })
        self._add({
            "group": "ascension",
            "key": "ascension_quest",
            "name": "Ascensão de Classe",
            "file": "server/data/scripts/chaos/ascension_quest_config.lua",
            "storage_block": f"{st.get('base', '—')} – {st.get('last', '—')}",
            "min_level": 0,
            "steps_count": len(steps_out),
            "never_reorder": False,
            "warning": f"Comando: {asc.get('command', '!ascend')}",
            "rewards": {},
            "steps": steps_out,
        })

    def overview(self) -> Dict[str, Any]:
        with self._lock:
            counts: Dict[str, int] = {"all": len(self.items)}
            for g in ("mainquest", "tales", "campaign", "spellquest", "ascension"):
                counts[g] = sum(1 for x in self.items if x["group"] == g)
            return {"counts": counts}

    def list_quests(self, group: str = "all", query: str = "") -> Dict[str, Any]:
        g = (group or "all").strip().lower()
        q = (query or "").strip().lower()
        with self._lock:
            counts: Dict[str, int] = {"all": len(self.items)}
            for k in ("mainquest", "tales", "campaign", "spellquest", "ascension"):
                counts[k] = sum(1 for x in self.items if x["group"] == k)
            out = []
            for item in self.items:
                if g != "all" and item["group"] != g:
                    continue
                if q:
                    hay = f"{item['name']} {item.get('name_en', '')} {item['key']} {item.get('faction', '')} {item['storage_block']}".lower()
                    if q not in hay:
                        continue
                out.append({
                    "id": item["id"],
                    "group": item["group"],
                    "key": item["key"],
                    "name": item["name"],
                    "min_level": item["min_level"],
                    "steps_count": item["steps_count"],
                    "storage_block": item["storage_block"],
                    "never_reorder": item["never_reorder"],
                })
        return {"items": out, "total": len(out), "counts": counts}

    def detail(self, group: str, key: str) -> Dict[str, Any]:
        full = f"{group}:{key}"
        with self._lock:
            rec = self.by_key.get(full)
            if not rec:
                raise KeyError(f"Missão não encontrada: {full}")
            return rec
