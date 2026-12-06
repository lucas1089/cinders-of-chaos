<?php
// php website/tests/chaos_bazaar_testers_test.php : the closed test mode of the Character Bazaar (O815, plugins/chaos/bazaar_testers_lib.php,
// bazaar_testers.php) over an in-memory SQLite database: every request refused while the switch is off, a player account or character
// never named, a tester listing never listed or bid on without the gate (the page's path), the whole tester auction (list, bid under the
// minimum refused, a bid war with the escrow back to the outbid one, the test end, a bid after the end refused, the settle with the fee,
// a second settle that moves nothing, the character on the winner's account), a tester listing never in open(), an expiry, the CLI's
// php -l. Invented names only, no network. Exit status 0 when every check passes.
$config = array('chaos' => array('server_data' => __DIR__ . '/../../server/data'));
$GLOBALS['config'] = $config;
require __DIR__ . '/../overlay/plugins/chaos/lib.php';
require __DIR__ . '/../overlay/plugins/chaos/bazaar_testers_lib.php';

$failed = 0;
$checks = 0;
function check(bool $ok, string $what): void {
	global $failed, $checks;
	$checks++;
	if (!$ok) { $failed++; echo "FAIL: $what\n"; }
}

$pdo = new PDO('sqlite::memory:');
$db = new ChaosPayPdo($pdo);
foreach (array(
	"CREATE TABLE accounts (id INTEGER PRIMARY KEY, name TEXT, email TEXT NOT NULL DEFAULT '')",
	"CREATE TABLE players (id INTEGER PRIMARY KEY, name TEXT, account_id INT, level INT, vocation INT DEFAULT 4, group_id INT DEFAULT 1, deletion INT DEFAULT 0)",
	"CREATE TABLE player_storage (player_id INT, key INT, value INT)",
	"CREATE TABLE players_online (player_id INT PRIMARY KEY)",
	"CREATE TABLE account_bans (account_id INT PRIMARY KEY, expires_at INT)",
	"CREATE TABLE chaos_shop_coins (account_id INT PRIMARY KEY, coins INT NOT NULL DEFAULT 0)",
	"CREATE TABLE chaos_bazaar_listings (id INTEGER PRIMARY KEY AUTOINCREMENT, player_id INT, seller_account_id INT, min_price INT, buyout INT DEFAULT 0,
		current_bid INT DEFAULT 0, current_bid_id INT DEFAULT 0, bidder_account_id INT DEFAULT 0, bids INT DEFAULT 0, fee_pct INT DEFAULT 0, fee INT DEFAULT 0,
		status TEXT DEFAULT 'active', reason TEXT DEFAULT '', created_at INT, ends_at INT, settled_at INT DEFAULT 0, player_name TEXT DEFAULT '',
		level INT DEFAULT 0, vocation INT DEFAULT 0,
		active_player_id INT GENERATED ALWAYS AS (CASE WHEN status IN ('active', 'settling') THEN player_id ELSE NULL END) STORED,
		seller_slot INT DEFAULT NULL,
		active_seller_id INT GENERATED ALWAYS AS (CASE WHEN status IN ('active', 'settling') THEN seller_account_id ELSE NULL END) STORED)",
	"CREATE UNIQUE INDEX chaos_bazaar_listings_active ON chaos_bazaar_listings (active_player_id)",
	"CREATE TABLE chaos_bazaar_bids (id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id INT, account_id INT, amount INT, escrow INT DEFAULT 0,
		buyout INT DEFAULT 0, state TEXT DEFAULT 'leading', created_at INT, ip TEXT DEFAULT '')",
	"CREATE TABLE chaos_bazaar_log (id INTEGER PRIMARY KEY AUTOINCREMENT, at INT, listing_id INT, account_id INT, player_id INT, action TEXT, detail TEXT)",
) as $sql) {
	$pdo->exec($sql);
}
// three tester accounts (a throwaway seller and two bidders), one player account, one account named like a tester's with a player on it
$pdo->exec("INSERT INTO accounts (id, name) VALUES (1, 'tstbot0000000a01'), (2, 'tstbot0000000b02'), (3, 'tstbot0000000c03'), (4, 'playerone'),
	(5, 'tstbot0000000d04')");
$pdo->exec("INSERT INTO players (id, name, account_id, level) VALUES (10, 'Tester Zzz', 1, 60), (20, 'Tester Zzy', 2, 60), (30, 'Tester Zzx', 3, 60),
	(40, 'Ashen Vale', 4, 200), (50, 'Tester Zzw', 5, 60), (51, 'Sneaky Sam', 5, 80), (41, 'Tester Qqq', 4, 90)");
$pdo->exec("INSERT INTO player_storage (player_id, key, value) VALUES (10, 7102900, 1), (20, 7102900, 1), (30, 7102900, 1), (50, 7102900, 1)");
$pdo->exec("INSERT INTO chaos_shop_coins VALUES (1, 0), (2, 5000), (3, 5000), (4, 5000), (5, 5000)");

$now = 1800000000;
$cfg = chaos_bazaar_config();
$closedBz = new ChaosBazaar($db, $cfg, function () use (&$now) { return $now; }, static function (): bool { return true; });
$closedRun = chaos_bazaar_testers_run($closedBz, $db, true, array('action' => 'state'));
check($cfg['enabled'] === false && !$closedRun['ok'] && strpos((string)$closedRun['refused'], 'closed') !== false,
	'O868: the shipped bazaar is closed and the bots\' door refuses');
$cfg['enabled'] = true; // the bots' runs below test the code that stays for a bazaar that opens again
$bz = new ChaosBazaar($db, $cfg, function () use (&$now) { return $now; }, static function (): bool { return true; });
$run = function (array $req, bool $closed = true) use ($bz, $db) { return chaos_bazaar_testers_run($bz, $db, $closed, $req); };
$coins = function (int $acc) use ($bz) { return $bz->coins($acc); };
$total = function () use ($pdo) { return (int)$pdo->query('SELECT SUM(coins) FROM chaos_shop_coins')->fetchColumn(); };
$start = $total();

check(chaos_bazaar_tester_flag("on\n") && chaos_bazaar_tester_flag(' ON ') && !chaos_bazaar_tester_flag('off') && !chaos_bazaar_tester_flag('on on')
	&& !chaos_bazaar_tester_flag(''), 'the switch reads the word on only');

// ---------------------------------------------------------------- refusals
$r = $run(array('action' => 'state', 'accounts' => array('tstbot0000000a01')), false);
check(!$r['ok'] && strpos($r['refused'], 'closed test mode is off') !== false, 'every request is refused while the switch is off');
$r = $run(array('action' => 'list', 'seller' => 'tstbot0000000a01', 'player' => 'Tester Zzz', 'min' => 200, 'days' => 1), false);
check(!$r['ok'] && $pdo->query('SELECT COUNT(*) FROM chaos_bazaar_listings')->fetchColumn() == 0, 'no listing while the switch is off');
$r = $run(array('action' => 'state', 'accounts' => array('playerone')));
check(!$r['ok'] && strpos($r['refused'], 'not a tester account') !== false, 'a player account is refused');
$r = $run(array('action' => 'state', 'accounts' => array('tstbot0000000d04')));
check(!$r['ok'], 'a tester-named account with a player character on it is refused');
$r = $run(array('action' => 'state', 'players' => array('Tester Qqq')));
check(!$r['ok'], 'a "Tester" name on a player account without the mark is refused');
$r = $run(array('action' => 'list', 'seller' => 'tstbot0000000a01', 'player' => 'Ashen Vale', 'min' => 200, 'days' => 1));
check(!$r['ok'], 'a player character is never listed');
$r = $run(array('action' => 'list', 'seller' => 'tstbot0000000b02', 'player' => 'Tester Zzz', 'min' => 200, 'days' => 1));
check(!$r['ok'], 'a tester character is listed by its own account only');
// the page's path (no gate): a tester character is never listed, and never bid on
[$ok, $msg] = $bz->listCharacter(1, 10, 200, 0, 1);
check(!$ok && strpos($msg, 'Tester characters cannot be listed') !== false, 'without the gate a tester character cannot be listed');
$r = $run(array('action' => 'nonsense'));
check(!$r['ok'] && $r['refused'] === 'unknown action', 'an unknown action is refused');

// ---------------------------------------------------------------- a whole tester auction
$bz2 = new ChaosBazaar($db, $cfg, function () use (&$now) { return $now; }, static function (): bool { return true; });
$runA = function (array $req) use ($bz2, $db) { return chaos_bazaar_testers_run($bz2, $db, true, $req); };
$r = $runA(array('action' => 'list', 'seller' => 'tstbot0000000a01', 'player' => 'Tester Zzz', 'min' => 200, 'buyout' => 0, 'days' => 1));
check($r['ok'] && $r['id'] > 0, 'a tester lists its throwaway character: ' . ($r['text'] ?? ''));
$lid = (int)$r['id'];
$bzPlain = new ChaosBazaar($db, $cfg, function () use (&$now) { return $now; }, static function (): bool { return true; });
check(!in_array($lid, array_map(function ($x) { return (int)$x['id']; }, $bzPlain->open()), true), 'a tester listing is not on the public page');
[$ok] = $bzPlain->bid(4, $lid, 300, '1.1.1.1');
check(!$ok && $coins(4) === 5000, 'a player account never bids on a tester listing');
$r = $runA(array('action' => 'bid', 'bidder' => 'playerone', 'listing' => $lid, 'amount' => 300));
check(!$r['ok'] && isset($r['refused']), 'the CLI never takes a player account as bidder');
$r = $runA(array('action' => 'bid', 'bidder' => 'tstbot0000000b02', 'listing' => $lid, 'amount' => 150));
check(!$r['ok'] && $coins(2) === 5000, 'a bid under the minimum is refused, nothing held');
$r = $runA(array('action' => 'bid', 'bidder' => 'tstbot0000000b02', 'listing' => $lid, 'amount' => 200));
check($r['ok'] && $coins(2) === 4800, 'a bid at the minimum holds the coins');
$st = $runA(array('action' => 'state', 'listing' => $lid, 'accounts' => array('tstbot0000000b02')));
check($st['ok'] && $st['listing']['min_next'] === 210 && $st['escrow'] === 200 && $st['public'] === false, 'state: the next minimum, the escrow, not public');
$r = $runA(array('action' => 'bid', 'bidder' => 'tstbot0000000c03', 'listing' => $lid, 'amount' => 205));
check(!$r['ok'], 'a bid under the step is refused');
$r = $runA(array('action' => 'bid', 'bidder' => 'tstbot0000000c03', 'listing' => $lid, 'amount' => 260));
check($r['ok'] && $coins(2) === 5000 && $coins(3) === 4740, 'outbid: the coins come back at once');
$r = $runA(array('action' => 'bid', 'bidder' => 'tstbot0000000b02', 'listing' => $lid, 'amount' => 400));
check($r['ok'] && $coins(3) === 5000 && $coins(2) === 4600, 'the bid war goes on');
$r = $runA(array('action' => 'shorten', 'listing' => $lid));
check($r['ok'], 'the test end moves the end to now');
$r = $runA(array('action' => 'bid', 'bidder' => 'tstbot0000000c03', 'listing' => $lid, 'amount' => 500));
check(!$r['ok'] && $coins(3) === 5000, 'a bid after the end is refused');
$r = $runA(array('action' => 'shorten', 'listing' => $lid));
check(!$r['ok'], 'the end moves once');
$pdo->exec('INSERT INTO players_online VALUES (10)');
$r = $runA(array('action' => 'state', 'players' => array('Tester Zzz')));
check($r['ok'] && $r['players']['Tester Zzz']['online'] === true && $r['players']['Tester Zzz']['account'] === 'tstbot0000000a01', 'state: online and the account');
$pdo->exec('DELETE FROM players_online');
$r = $runA(array('action' => 'settle', 'listing' => $lid));
check($r['ok'], 'the settle sells');
$fee = (int)floor(400 * (int)$cfg['feePct'] / 100);
$st = $runA(array('action' => 'state', 'listing' => $lid, 'accounts' => array('tstbot0000000a01', 'tstbot0000000b02', 'tstbot0000000c03'),
	'players' => array('Tester Zzz')));
check($st['listing']['status'] === 'sold' && $st['listing']['fee'] === $fee, 'sold with the fee of bazaar_config.lua');
check($st['coins']['tstbot0000000a01'] === 400 - $fee && $st['coins']['tstbot0000000b02'] === 4600 && $st['coins']['tstbot0000000c03'] === 5000,
	'the seller gets the price less the fee, the winner paid, the loser whole');
check($st['players']['Tester Zzz']['account'] === 'tstbot0000000b02', 'the character is on the winner\'s account');
check($st['escrow'] === 0 && in_array('sold', $st['log'], true) && in_array('test_end', $st['log'], true), 'no escrow left; the log names the test end');
$r = $runA(array('action' => 'settle', 'listing' => $lid));
check(!$r['ok'] && $coins(1) === 400 - $fee, 'a second settle moves nothing');
check($total() === $start - $fee, 'coins whole but the fee');

// ---------------------------------------------------------------- an expiry and a cancel
$r = $runA(array('action' => 'list', 'seller' => 'tstbot0000000c03', 'player' => 'Tester Zzx', 'min' => 300, 'days' => 1));
$lid2 = (int)$r['id'];
check($r['ok'] && $runA(array('action' => 'shorten', 'listing' => $lid2))['ok'] && $runA(array('action' => 'settle', 'listing' => $lid2))['ok'], 'no bid: the test end, the settle');
$st = $runA(array('action' => 'state', 'listing' => $lid2, 'players' => array('Tester Zzx')));
check($st['listing']['status'] === 'expired' && $st['players']['Tester Zzx']['account'] === 'tstbot0000000c03', 'expired: the character stays');
$r = $runA(array('action' => 'list', 'seller' => 'tstbot0000000c03', 'player' => 'Tester Zzx', 'min' => 300, 'days' => 1));
$lid3 = (int)$r['id'];
$r = $runA(array('action' => 'cancel', 'seller' => 'tstbot0000000b02', 'listing' => $lid3));
check(!$r['ok'], 'only the seller cancels');
$r = $runA(array('action' => 'cancel', 'seller' => 'tstbot0000000c03', 'listing' => $lid3));
check($r['ok'] && $bz2->listing($lid3)['status'] === 'cancelled', 'the seller cancels before a bid');
// a player's listing is never touched by the CLI
$pdo->exec("INSERT INTO chaos_bazaar_listings (player_id, seller_account_id, min_price, status, created_at, ends_at, player_name) VALUES
	(40, 4, 500, 'active', $now, " . ($now + 86400) . ", 'Ashen Vale')");
$pl = (int)$pdo->query("SELECT id FROM chaos_bazaar_listings WHERE player_id = 40")->fetchColumn();
foreach (array('shorten', 'settle', 'state') as $a) {
	$r = $runA(array('action' => $a, 'listing' => $pl));
	check(!$r['ok'] && isset($r['refused']), "a player's listing is refused by $a");
}
check($bz2->listing($pl)['ends_at'] == $now + 86400 && $bz2->listing($pl)['status'] === 'active', 'the player listing is untouched');

foreach (array('bazaar_testers_lib.php', 'bazaar_testers.php', 'bazaar_lib.php', 'discord_lib.php') as $f) {
	$out = array();
	exec('php -l ' . escapeshellarg(__DIR__ . '/../overlay/plugins/chaos/' . $f) . ' 2>&1', $out, $rc);
	check($rc === 0, "php -l $f");
}
$cli = (string)file_get_contents(__DIR__ . '/../overlay/plugins/chaos/bazaar_testers.php');
check(strpos($cli, "PHP_SAPI !== 'cli'") !== false && strpos($cli, 'chaos_testers_closed') !== false, 'the CLI is CLI only and reads the switch');

echo $failed === 0 ? "chaos_bazaar_testers_test: $checks checks OK\n" : "chaos_bazaar_testers_test: $failed of $checks checks FAILED\n";
exit($failed === 0 ? 0 : 1);
