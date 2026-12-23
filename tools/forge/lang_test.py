#!/usr/bin/env python3
"""python3 -I tools/forge/lang_test.py : the Forge in English (O1105): every text of the pages and of core/ has its English in
static/lang_en.json (lang_scan.py), no value lost, the table stays free of Portuguese words, and static/lang.js puts the values back in
their place (node)."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.append(str(HERE.parent / "ci"))
import testskip  # noqa: E402
import lang_scan  # noqa: E402

TABLE = json.loads(lang_scan.EN.read_text(encoding="utf-8"))


class LangTest(unittest.TestCase):
    def test_every_text(self) -> None:
        missing = sorted(set(lang_scan.scan()) - set(TABLE))
        self.assertEqual(missing, [], "no English for these; add them to static/lang_en.json (lang_scan.py --missing)")

    def test_values(self) -> None:
        for pt, en in TABLE.items():
            self.assertTrue(en.strip(), pt)
            n = pt.count("{}")
            numbered = [int(q) for q in re.findall(r"\{(\d)\}", en)]
            self.assertTrue(en.count("{}") == n and not numbered or sorted(set(numbered)) == list(range(1, n + 1)) and "{}" not in en, (pt, en))

    def test_literals(self) -> None:
        got = lang_scan.literals("const a = `Nível ${x ? `${y} de ${z}` : 'Só fala'} e fim`; b = c / 2; d = /['\"`]/.test(e) ? \"Não\" : 'Ça\\'s';")
        self.assertEqual(sorted("".join("{}" if p is None else p for p in q) for q in got), sorted(["Nível {} e fim", "{} de {}", "Só fala", "Não", "Ça's"]))

    @unittest.skipUnless(testskip.which("node", part="the page in English"), "needs node")
    def test_reader(self) -> None:
        js = """
const { reader } = require(process.argv[1]); const assert = require('assert');
const read = reader({ 'Gravar': 'Save', 'Nível {}. Não nasce.': 'Level {}. Does not spawn.', '{} de {}': '{2} of {1}', 'Não {}': 'Not {}', 'Pronto.': 'Done.', '{} x {}': '{} by {}', 'Andar {}': 'Floor {}' });
assert.equal(read('Andar '), 'Floor '); assert.equal(read('Andar 7'), 'Floor 7'); assert.equal(read('Andar mais fluido'), 'Andar mais fluido');
assert.equal(read('Gravar'), 'Save'); assert.equal(read('  Gravar\\n'), '  Save\\n');
assert.equal(read('Nível 5. Não nasce.'), 'Level 5. Does not spawn.');
assert.equal(read('3 de 8'), '8 of 3'); assert.equal(read('Moedas de platina'), 'Moedas de platina'); assert.equal(read('x · Gravar'), 'x · Save'); assert.equal(read('Não Gravar'), 'Not Save'); assert.equal(read('Pronto. Gravar'), 'Done. Save');
assert.equal(read('3 x 4'), '3 x 4'); assert.equal(read('Dragão'), 'Dragão'); assert.equal(read('$& Gravar'), '$& Gravar');
const table = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8')), all = reader(table), t0 = Date.now();
for (const pt of Object.keys(table)) if (!pt.includes('{}')) assert.equal(all(pt), table[pt]);
for (let i = 0; i < 2000; i++) all('Um nome qualquer ' + i);
assert.ok(Date.now() - t0 < 4000, 'slow: ' + (Date.now() - t0));
"""
        r = subprocess.run(["node", "-e", js, str(HERE / "static/lang.js"), str(lang_scan.EN)], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == "__main__":
    ok = unittest.main(exit=False).result.wasSuccessful()
    print("lang OK" if ok else "lang FAILED")
    sys.exit(0 if ok else 1)
