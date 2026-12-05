<?php
// php website/tests/chaos_realmwar_page_test.php : the Realm War page (plugins/chaos/realmwar_lib.php, pages/realmwar.php,
// O864 phase 6) over an in-memory SQLite database with the game server's chaos_realmwar tables and a temp server data
// folder: closed (no file, enabled = false) says "not open yet" and reads no table; open: the week's score (points per
// active player, last week's loser bonus, testers left out by the row flag and by the tester storage), the top 10 of each
// zone from the zones column, other weeks left out, escaping, links, missing tables. No ZnoteX, no network.
// Exit status 0 when every check passes.
$data = sys_get_temp_dir() . '/chaos_realmwar_page_' . getmypid();
@mkdir($data . '/scripts/chaos', 0777, true);
$config = array('chaos' => array('server_data' => $data));
$GLOBALS['config'] = $config;
require __DIR__ . '/../overlay/plugins/chaos/lib.php';
require __DIR__ . '/../overlay/plugins/chaos/realmwar_lib.php';

$failed = 0;
function check(bool $ok, string $what): void {
	global $failed;
	if (!$ok) { $failed++; echo "FAIL: $what\n"; }
}

$pdo = new PDO('sqlite::memory:');
$pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
$TABLES = true;
$QUERIES = 0;
final class FakeZnoteDb {
	public PDO $pdo;
	public function __construct(PDO $pdo) { $this->pdo = $pdo; }
	private function run(string $sql, array $p): PDOStatement {
		$GLOBALS['QUERIES']++;
		$st = $this->pdo->prepare($sql);
		foreach (array_values($p) as $i => $v) {
			$st->bindValue($i + 1, $v, is_int($v) ? PDO::PARAM_INT : PDO::PARAM_STR);
		}
		$st->execute();
		return $st;
	}
	public function fetchOne(string $sql, array $p = array()) {
		$GLOBALS['QUERIES']++;
		if (strpos($sql, 'information_schema') !== false) { return array('n' => $GLOBALS['TABLES'] ? 1 : 0); }
		$r = $this->run($sql, $p)->fetch(PDO::FETCH_ASSOC);
		return $r === false ? false : $r;
	}
	public function fetchAll(string $sql, array $p = array()) { return $this->run($sql, $p)->fetchAll(PDO::FETCH_ASSOC); }
	public function execute(string $sql, array $p = array()) { $this->run($sql, $p); return true; }
}
$DB = new FakeZnoteDb($pdo);
function db() { return $GLOBALS['DB']; }

function render_page(): string {
	global $config;
	ob_start();
	include __DIR__ . '/../overlay/plugins/chaos/pages/realmwar.php';
	return (string)ob_get_clean();
}
function write_switch(string $data, ?string $value): void {
	$f = $data . '/scripts/chaos/realmwar_config.lua';
	if ($value === null) { @unlink($f); return; }
	file_put_contents($f, "ChaosRealmWarConfig = {\n\t-- the owner's switch\n\tenabled = $value,\n\tloserBonus = 0.10,\n}\n");
}

// ---------------------------------------------------------------- closed (as shipped)
write_switch($data, null);
check(!chaos_realmwar_open(), 'no config file: closed');
$s = chaos_realmwar_state(1791643020);
check(!$s['open'] && $QUERIES === 0, 'closed: no table read');
check(chaos_realmwar_html($s) === '', 'closed: no board');
$page = render_page();
check(strpos($page, 'The Realm War is not open yet.') !== false, 'closed: the page says not open yet');
write_switch($data, 'false');
check(!chaos_realmwar_open(), 'enabled = false: closed');
$page = render_page();
check(strpos($page, 'not open yet') !== false && strpos($page, 'chaos-realmwar') === false && $QUERIES === 0, 'enabled = false: not open, no query');
// the shipped config itself is off
$shipped = file_get_contents(__DIR__ . '/../../server/data/scripts/chaos/realmwar_config.lua');
check(preg_match('/^\s*enabled\s*=\s*false\b/m', $shipped) === 1, 'the shipped realmwar_config.lua is off');
// the page has no menu entry and is not in the sitemap while the war ships off
check(strpos(file_get_contents(__DIR__ . '/../setup/chaos_setup.php'), 'p=realmwar') === false, 'no menu entry');
check(strpos(file_get_contents(__DIR__ . '/../setup/write_seo_files.php'), "'realmwar'") === false, 'not in the sitemap');

// ---------------------------------------------------------------- helpers
check(chaos_realmwar_zones_decode('3:120,5:40,bad,12:9,4:0, 3:5') === array(3 => 125, 5 => 40), 'zones column decoded');
$sc = chaos_realmwar_score(array('sky' => array('points' => 1000, 'active' => 4), 'hell' => array('points' => 900, 'active' => 4)), 'hell', 0.10);
check($sc['sky']['avg'] == 250.0 && $sc['hell']['avg'] == 247.5 && $sc['leader'] === 'sky' && $sc['hell']['bonus'] === 10, 'score with the loser bonus');
$sc = chaos_realmwar_score(array(), '', 0.10);
check($sc['leader'] === '' && $sc['sky']['avg'] == 0, 'empty week: no leader');

// ---------------------------------------------------------------- open
write_switch($data, 'true');
copy(__DIR__ . '/../../server/data/scripts/chaos/realmwar_frontier_config.lua', $data . '/scripts/chaos/realmwar_frontier_config.lua');
check(chaos_realmwar_open(), 'enabled = true: open');
$names = chaos_realmwar_zone_names();
check(count($names) === 9 && $names[1] === 'The Broken Bridge' && $names[5] === 'The Sundered Heart', 'zone names from the frontier config');

$pdo->exec("CREATE TABLE players (id INTEGER PRIMARY KEY, name TEXT NOT NULL)");
$pdo->exec("CREATE TABLE player_storage (player_id INT NOT NULL, key INT NOT NULL, value INT NOT NULL)");
$pdo->exec("CREATE TABLE chaos_realmwar_points (player_id INT NOT NULL, week INT NOT NULL, side TEXT NOT NULL DEFAULT '', points INT NOT NULL DEFAULT 0,
	cap_pts INT NOT NULL DEFAULT 0, day INT NOT NULL DEFAULT 0, day_act INT NOT NULL DEFAULT 0, carry INT NOT NULL DEFAULT 0,
	field_wins INT NOT NULL DEFAULT 0, zones TEXT NOT NULL DEFAULT '', prog TEXT NOT NULL DEFAULT '', done INT NOT NULL DEFAULT 0,
	support INT NOT NULL DEFAULT 0, reward TEXT NOT NULL DEFAULT '', claimed INT NOT NULL DEFAULT 0, tester INT NOT NULL DEFAULT 0,
	PRIMARY KEY (player_id, week))");
$pdo->exec("CREATE TABLE chaos_realmwar_weeks (week INT PRIMARY KEY, season INT NOT NULL DEFAULT 1, winner TEXT NOT NULL DEFAULT '')");

$now = mktime(12, 0, 0, 12, 16, 2026); // a Wednesday
$week = chaos_week_key($now, 6);
check($week === 20261214, 'the week key of the running week');
$pdo->exec("INSERT INTO chaos_realmwar_weeks (week, winner) VALUES (20261207, 'sky'), (20261130, 'hell')");
$ip = $pdo->prepare('INSERT INTO players (id, name) VALUES (?, ?)');
$rp = $pdo->prepare('INSERT INTO chaos_realmwar_points (player_id, week, side, points, zones, tester) VALUES (?, ?, ?, ?, ?, ?)');
// twelve Heaven characters in zone 1 (for the top 10), two Hell characters, a tester row, a tester by storage, last week's
// row, a row without points and a name to escape
for ($i = 1; $i <= 12; $i++) {
	$ip->execute(array($i, 'Seraph ' . $i));
	$rp->execute(array($i, $week, 'sky', 100 * $i, '1:' . (10 * $i) . ',5:' . $i, 0));
}
$ip->execute(array(20, '<b>Imp</b>'));
$rp->execute(array(20, $week, 'hell', 3000, '1:500,9:40', 0));
$ip->execute(array(21, 'Brimstone'));
$rp->execute(array(21, $week, 'hell', 1000, '9:60', 0));
$ip->execute(array(30, 'Tester Ash'));
$rp->execute(array(30, $week, 'hell', 99999, '1:99999', 1));
$ip->execute(array(31, 'Tester Ember'));
$rp->execute(array(31, $week, 'sky', 88888, '1:88888', 0));
$pdo->exec('INSERT INTO player_storage (player_id, key, value) VALUES (31, 7102900, 1)');
$ip->execute(array(40, 'Old Week'));
$rp->execute(array(40, 20261207, 'sky', 7777, '1:7777', 0));
$ip->execute(array(41, 'Idle'));
$rp->execute(array(41, $week, 'sky', 0, '', 0));

$s = chaos_realmwar_state($now);
check($s['open'] && $s['ok'] && $s['week'] === $week, 'open: tables found');
check($s['score']['sky']['points'] === 7800 && $s['score']['sky']['active'] === 12, 'Heaven: points and active (testers and idle out)');
check($s['score']['hell']['points'] === 4000 && $s['score']['hell']['active'] === 2, 'Hell: points and active (the tester row out)');
check($s['score']['hell']['bonus'] === 10 && $s['score']['sky']['bonus'] === 0, 'the loser bonus for last week\'s loser');
check($s['score']['hell']['avg'] == 2200.0 && $s['score']['sky']['avg'] == 650.0 && $s['score']['leader'] === 'hell', 'the score per active player');
$z1 = $s['zones'][1]['rows'];
check(count($z1) === 10, 'zone 1: the top 10');
check($z1[0]['name'] === '<b>Imp</b>' && $z1[0]['points'] === 500 && $z1[1]['name'] === 'Seraph 12', 'zone 1: by zone points');
check(!in_array('Seraph 1', array_column($z1, 'name'), true) && !in_array('Seraph 2', array_column($z1, 'name'), true), 'zone 1: the lowest left out');
$all = json_encode($s);
check(strpos($all, 'Tester') === false && strpos($all, 'Old Week') === false && strpos($all, 'Idle') === false, 'testers, other weeks and idle rows never listed');
check(array_column($s['zones'][9]['rows'], 'name') === array('Brimstone', '<b>Imp</b>'), 'zone 9: Hell only');
check($s['zones'][2]['rows'] === array(), 'zone 2: empty');

$html = chaos_realmwar_html($s);
check(strpos($html, 'Heaven') !== false && strpos($html, 'Hell') !== false && strpos($html, 'leads') !== false, 'score table');
check(strpos($html, '+10% last week') !== false, 'the bonus shown');
check(strpos($html, '&lt;b&gt;Imp&lt;/b&gt;') !== false && strpos($html, '<b>Imp</b>') === false, 'names escaped');
check(strpos($html, 'characterprofile?name=Seraph%2012') !== false, 'character links');
check(strpos($html, 'The Weeping Field') !== false && strpos($html, 'No points in this zone yet this week.') !== false, 'every zone, empty ones say so');
check(strpos($html, '14 Dec 2026') !== false, 'the week label');
$page = render_page();
check(strpos($page, 'Realm War') !== false && strpos($page, 'not open yet') === false, 'open: the page renders');

// open but no tables (chaos_table_exists caches per request: a fresh process)
$cmd = escapeshellarg(PHP_BINARY) . ' -r ' . escapeshellarg('$GLOBALS["config"] = array("chaos" => array("server_data" => "' . $data . '")); require "'
	. __DIR__ . '/../overlay/plugins/chaos/lib.php"; require "' . __DIR__ . '/../overlay/plugins/chaos/realmwar_lib.php"; '
	. 'final class D { function fetchOne($s, $p = array()) { return array("n" => 0); } function fetchAll($s, $p = array()) { return array(); } } '
	. 'function db() { return new D(); } $s = chaos_realmwar_state(1); echo ($s["open"] ? "open" : "closed") . "|" . ($s["ok"] ? "ok" : "no") . "|" . chaos_realmwar_html($s);');
check(trim((string)shell_exec($cmd)) === 'open|no|', 'open, no tables: nothing');

// clean up
foreach (glob($data . '/scripts/chaos/*') as $f) { unlink($f); }
@rmdir($data . '/scripts/chaos'); @rmdir($data . '/scripts'); @rmdir($data);

echo $failed === 0 ? "chaos_realmwar_page_test: OK\n" : "chaos_realmwar_page_test: $failed failed\n";
exit($failed === 0 ? 0 : 1);
