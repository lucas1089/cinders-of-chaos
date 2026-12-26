#!/usr/bin/env python3
"""Player data of the Forge (O1149): the pasted line, the lists read against the content of the repository, the readings kept, the offset of a
sent map, refusals. Synthetic numbers only. python3 -I tools/forge/players_test.py"""
import copy
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "server" / "tools")]
import forge_data as FD  # noqa: E402
from core import players_store as P  # noqa: E402

HOUR = 3600
BASE = {"v": 1, "days": 30, "now": 1791000000, "cell": 8, "world": {"name": "Cinders Campaign", "map": "campaign", "sha": ""}, "allSquares": 4,
        "squares": [[138, 137, 8, 9, 7200], [10, 10, 7, 2, 0], [11, 10, 7, 1, 600]],
        "hunts": [["Cave", 100 * HOUR, 90000, 10, [1100, 1101, 8]], ["Pit", 50 * HOUR, 40000, 6, None], ["Den", 10 * HOUR, 9000, 40, None], ["Lone", 0, 0, 0, [5, 6, 7]], ["High", 0, 0, 0, None]],
        "killers": [["Rat King", 30], ["a player", 4]], "bosses": [["Rat King", 9, 0, 30], ["Old Oak", 40, 12, 0], ["Copy Boss", 3, 1, 1]],
        "casts": [[4, "Slash", 900], [8, "Slash", 100]], "played": [["1-99", 4, 80 * HOUR], ["100-299", 8, 30 * HOUR]]}


class Players(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        mons = [{"id": f"m{i}", "name": n, "pt_name": "", "is_boss": b, "level": 50, "look_type": 1} for i, (n, b) in enumerate([("Rat King", True), ("Old Oak", True), ("Shy One", True), ("Rat", False)])]
        spells = [dict(id=i, source="player", name=n, level=lv, group="attack", vocations=v) for i, (n, lv, v) in enumerate([("Slash", 10, ["Warrior", "Juggernaut"]), ("Kick", 20, ["Warrior"]), ("Doom", 900, ["Warrior"]), ("Song", 1, ["Bard"])])]
        self.s = P.PlayersStore(HERE.parents[1], types.SimpleNamespace(list_summary=lambda: mons), types.SimpleNamespace(list_spells=lambda **_k: {"items": spells}),
                                types.SimpleNamespace(vocations=[{"id": 4, "name": "Warrior"}, {"id": 8, "name": "Juggernaut"}]),
                                types.SimpleNamespace(hunts=lambda: {"today": [{"name": "Lone", "level": [50, 80]}, {"name": "High", "level": [900, 950]}], "campaign": []}))
        self.s.dir = Path(self.tmp.name) / "players"

    def test_lists(self):
        self.assertEqual(self.s.report(), {"have": [], "at": ""})
        r = self.s.paste("Saúde do jogo\n" + FD.pack(BASE) + "\nfim")
        self.assertEqual((r["played"], r["left"], r["at"]), (110.0, 1, "1791000000-30"))
        self.assertEqual([(p["x"], p["y"], p["z"], p["deaths"], p["near"]) for p in r["places"]], [(1108, 1100, 8, 9, "Cave"), (84, 84, 7, 2, "")])
        self.assertEqual({h["name"]: h["flag"] for h in r["hunts"]}, {"Cave": "", "Pit": "", "Den": "deadly", "Lone": "empty", "High": "wait"})
        self.assertEqual([(b["name"], b["flag"]) for b in r["bosses"]], [("Rat King", "wall"), ("Old Oak", "soft"), ("Copy Boss", ""), ("Shy One", "absent")])
        self.assertEqual({s["name"]: (s["flag"], s["casts"]) for s in r["spells"]}, {"Slash": ("", 1000), "Kick": ("unused", 0), "Doom": ("wait", 0), "Song": ("wait", 0)})
        self.assertEqual([(k["name"], k["id"]) for k in r["killers"]], [("Rat King", "m0"), ("Outro jogador", "")])

    def test_levels_from_the_name_of_a_mark(self):
        marks = [["Hunting: Rats, Wolves (level 1-50)", 0, 0, 0, None], ["Hunting: Demons (level 480-580)", 0, 0, 0, None], ["Ash Road (120-140)", 0, 0, 0, None], ["Nameless", 0, 0, 0, None]]
        r = self.s.paste(FD.pack(dict(BASE, hunts=marks)))
        self.assertEqual([(h["level"], h["flag"]) for h in r["hunts"]], [([1, 50], "empty"), ([480, 580], "wait"), ([120, 140], "empty"), (None, "wait")])

    def test_readings(self):
        for n in range(P.KEEP + 3):
            self.s.paste(FD.pack(dict(BASE, now=BASE["now"] + n * 86400)))
        r = self.s.report()
        self.assertEqual((len(r["have"]), r["at"]), (P.KEEP, r["have"][0]["id"]))
        self.assertEqual(self.s.report(r["have"][3]["id"])["at"], r["have"][3]["id"])
        self.assertEqual(len(self.s.forget(r["at"])["have"]), P.KEEP - 1)
        self.assertEqual(len(self.s.forget("../x")["have"]), P.KEEP - 1, "an unknown reading deletes nothing")

    def test_refusals(self):
        line = FD.pack(BASE)
        for text, word in (("olá", "Não achei"), (None, "Não achei"), (line[:200], "cortado")):
            with self.assertRaises(P.PlayersError) as e:
                self.s.paste(text)
            self.assertIn(word, str(e.exception))
        for key, bad in (("squares", [[1, 2, 3]]), ("squares", [["1", 2, 3, 4, 5]]), ("hunts", [["a", 1, 1, 1]]), ("hunts", [["a", 1, 1, 1, ["<b>", 1, 1]]]), ("cell", 0), ("now", "../../x"), ("bosses", None), ("days", -1), ("world", 1)):
            d = copy.deepcopy(BASE)
            d[key] = bad
            with self.assertRaises(P.PlayersError, msg=key):
                self.s.paste(FD.pack(d))
        self.assertFalse(self.s.files())

    def test_sent_map(self):
        import world_extras as X
        f = Path(self.tmp.name) / "isle"
        f.mkdir()
        (f / "isle.json").write_text(json.dumps({"name": "Ilha", "slot": 1, "offset": [100, 200, 0]}), encoding="utf-8")
        was = X.folders
        X.folders = lambda root=None: [str(f)]
        try:
            got = self.s.paste(FD.pack(BASE))["sent"]
        finally:
            X.folders = was
        x, y = X.slot_origin(1)
        self.assertEqual(got, [{"name": "Ilha", "offset": [100, 200], "box": [x, y, x + 1023, y + 1023]}])

    def test_page(self):
        js = (HERE / "static" / "players.js").read_text(encoding="utf-8")
        for flag in ("empty", "deadly", "wait", "wall", "alone", "soft", "absent", "unused"):
            self.assertIn(f"{flag}: '", js)


if __name__ == "__main__":
    unittest.main()
