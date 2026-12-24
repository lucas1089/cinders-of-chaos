<?php
// php website/tests/chaos_timezone_test.php : the website runs on the game clock (Brasilia, timezone_config.lua). PHP
// ignores the machine's zone and falls back to UTC, so lib.php sets it: the week and day keys the game writes, the
// season hours and the printed dates must be the game's whatever zone PHP started with. php-cli only, no database.
date_default_timezone_set('UTC'); // what PHP gives on the VPS
$config = array('chaos' => array('server_data' => __DIR__ . '/../../server/data'));
$GLOBALS['config'] = $config;
$overlay = realpath(__DIR__ . '/../overlay');
require $overlay . '/plugins/chaos/lib.php';
require $overlay . '/plugins/chaos/botreview_lib.php';

$failed = 0;
function check(bool $ok, string $what): void {
	global $failed;
	if (!$ok) {
		$failed++;
		echo "FAIL: $what\n";
	}
}
$at = static function (string $iso): int { return (new DateTimeImmutable($iso))->getTimestamp(); };

$cfg = (string)file_get_contents(__DIR__ . '/../../server/data/scripts/chaos/timezone_config.lua');
check(preg_match('/zone = "([^"]+)"/', $cfg, $z) === 1 && preg_match('/offsetMinutes = (-?\d+)/', $cfg, $o) === 1, 'timezone_config.lua read');
check(date_default_timezone_get() === ($z[1] ?? '') && (int)date('Z', $at('2027-01-15T15:00:00-03:00')) === (int)($o[1] ?? 0) * 60,
	'the zone and offset of the game: ' . date_default_timezone_get());

// the week turns on Monday 06:00 Brasilia, not 03:00
check(chaos_week_key($at('2026-12-28T04:00:00-03:00'), 6) === 20261221, 'Monday 04:00: still the old week');
check(chaos_week_key($at('2026-12-28T05:59:59-03:00'), 6) === 20261221, 'Monday 05:59: still the old week');
check(chaos_week_key($at('2026-12-28T06:00:00-03:00'), 6) === 20261228, 'Monday 06:00: the new week');
check(chaos_week_key($at('2027-01-03T23:00:00-03:00'), 6) === 20261228, 'Sunday night over the new year');
check(chaos_week_label(20261228) === '28 Dec 2026', 'the label is the Monday');
// the day key of the bot review
check(chaos_botreview_day($at('2026-12-25T23:00:00-03:00')) === 20261225, '23:00: still today');
check(chaos_botreview_day($at('2026-12-26T00:00:00-03:00')) === 20261226, 'midnight: the next day');
// the quarter of the records, and a season date at its hour
check(chaos_season_time(20270115, 15) === $at('2027-01-15T15:00:00-03:00'), 'a season date starts at its Brasilia hour');
check(date('j M Y, H:i', $at('2027-01-15T15:00:00-03:00')) === '15 Jan 2027, 15:00', 'the seasons page prints the launch hour');
function chaos_test_quarter(int $t): string { return 'q' . date('Y', $t) . (intdiv((int)date('n', $t) - 1, 3) + 1); }
check(chaos_test_quarter($at('2026-12-31T22:00:00-03:00')) === 'q20264', 'the quarter does not turn at 21:00');

// every entry point loads lib.php: the plugin (all pages and the endpoints on engine/init.php), the webhook and the CLIs
$loads = array('plugins/chaos/plugin.php', 'chaos_pay_webhook.php', 'plugins/chaos/bazaar_worker.php', 'plugins/chaos/bazaar_testers.php',
	'plugins/chaos/discord_worker.php', 'plugins/chaos/pay/worker.php', 'plugins/chaos/pay/refund_cli.php', 'plugins/chaos/pay/menu_sync_cli.php');
foreach ($loads as $f) {
	check(preg_match('~require_once [^;]*/lib\.php\'~', (string)file_get_contents($overlay . '/' . $f)) === 1, "$f loads lib.php");
}
foreach (array('chaos_botmap.php', 'chaos_client_api.php', 'chaos_launcher_feed.php', 'chaos_oauth.php') as $f) {
	check(strpos((string)file_get_contents($overlay . '/' . $f), "/engine/init.php'") !== false, "$f runs on engine/init.php (the plugin)");
}

echo $failed === 0 ? "chaos_timezone_test: all checks passed\n" : "chaos_timezone_test: $failed failed\n";
exit($failed === 0 ? 0 : 1);
