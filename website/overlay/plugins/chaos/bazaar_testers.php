<?php
/**
 * Closed test mode of the Character Bazaar (O815): the tester bots' door to the bazaar, a php CLI on the server like bazaar_worker.php
 * (the bots cannot log in to the website). testers.py runs it with one JSON request on stdin and reads one JSON line:
 *
 *   php <site>/plugins/chaos/bazaar_testers.php --site <site> [--server-dir <game server folder>]  < {"action": "state", ...}
 *
 * Every rule is in bazaar_testers_lib.php: the closed switch on, tester accounts and tester characters only. The switch is read from the
 * site's server_data folder (chaos_read_server_file), else from --server-dir/data.
 */
if (PHP_SAPI !== 'cli') {
	http_response_code(404);
	exit;
}
$opts = getopt('', array('site:', 'server-dir:'));
$site = rtrim((string)($opts['site'] ?? dirname(__DIR__, 2)), '/');
if (!is_file($site . '/config.local.php')) {
	fwrite(STDERR, "No config.local.php in $site (pass --site <the website folder>).\n");
	exit(2);
}
$config = array();
require $site . '/config.local.php';
$GLOBALS['config'] = $config;
require_once __DIR__ . '/lib.php';
require_once __DIR__ . '/bazaar_testers_lib.php';
$flag = function_exists('chaos_read_server_file') ? chaos_read_server_file('chaos_testers_closed') : '';
if ($flag === '' && isset($opts['server-dir'])) {
	$path = rtrim((string)$opts['server-dir'], '/') . '/data/chaos_testers_closed';
	$flag = is_file($path) ? (string)file_get_contents($path, false, null, 0, 64) : '';
}
$req = json_decode((string)stream_get_contents(STDIN, 65536), true);
if (!is_array($req)) {
	echo json_encode(array('ok' => false, 'refused' => 'no JSON request on stdin')) . "\n";
	exit(1);
}
try {
	$db = ChaosPayMysqli::fromConfig($config);
	$bz = new ChaosBazaar($db, chaos_bazaar_config(), null, static function (): bool { return true; }); // no mail to a tester account
	echo json_encode(chaos_bazaar_testers_run($bz, $db, chaos_bazaar_tester_flag($flag), $req)) . "\n";
} catch (Throwable $e) {
	echo json_encode(array('ok' => false, 'error' => substr($e->getMessage(), 0, 200))) . "\n";
	exit(1);
}
