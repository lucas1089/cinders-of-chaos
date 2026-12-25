<?php
/**
 * Find a donation and refund it (O918; Refund.php). Run by chaos-ctl.sh pay-find / pay-refund, from the installed site:
 *
 *   php <site>/plugins/chaos/pay/refund_cli.php --site <site> --find QUERY
 *   php <site>/plugins/chaos/pay/refund_cli.php --site <site> --refund ORDER_ID [--cents N [--already N]] --yes
 *
 * The keys come from the settings file only (CHAOS_PAY_ENV, default /etc/chaos/payments.env; bootstrap.php), never from
 * the command line, and are never printed. Output: key=value words, ids and values only.
 *   --find: "found=N", then one "order=... date=... account=... provider=... method=... pack=... amount_cents=...
 *           currency=... status=... coins=... taken=... refunded_cents=... reversal=... balance=... holds=yes|no|?|-
 *           psp_id=..." line per order (newest first, at most 20).
 *   --refund: "refund=ok order=... provider=... refund_id=... refund_status=... cents=... currency=... refunded_total=...
 *           left=... sync=..." (exit 0), or "refund=refused reason=CODE" and a "text=" line (exit 1). Exit 2: usage.
 *           --already: the refunded_cents of --find the owner saw. A part is refused (already-changed, with "already=")
 *           when it moved, or when it is not given and something was refunded before: a repeated call never pays twice.
 */
if (PHP_SAPI !== 'cli') {
	http_response_code(404);
	exit;
}

$opts = getopt('', array('site:', 'find:', 'refund:', 'cents:', 'already:', 'yes'));
$site = rtrim((string)($opts['site'] ?? dirname(__DIR__, 3)), '/');
$usage = "usage: refund_cli.php --site DIR --find QUERY | --refund ORDER_ID [--cents N [--already N]] --yes\n";
if (!isset($opts['find']) && !isset($opts['refund'])) {
	fwrite(STDERR, $usage);
	exit(2);
}
if (!is_file($site . '/config.local.php')) {
	fwrite(STDERR, "No config.local.php in $site (pass --site <the website folder>).\n");
	exit(2);
}
$config = array();
require $site . '/config.local.php';
$GLOBALS['config'] = $config;
require_once dirname(__DIR__) . '/lib.php';
require_once __DIR__ . '/bootstrap.php';

$settings = chaos_pay_settings();
$db = ChaosPayMysqli::fromConfig($config);
$service = chaos_pay_service($config, $settings, $db);
$refund = new ChaosPayRefund($service, $db, chaos_pay_mock_allowed($settings, chaos_pay_site_url($settings, $config)), chaos_pay_logger($settings));

if (isset($opts['find'])) {
	$q = trim((string)$opts['find']);
	if (!ChaosPayRefund::queryOk($q)) {
		fwrite(STDERR, "QUERY: an order id, an account number, a character name or a provider payment id (letters, digits, space . _ -)\n");
		exit(2);
	}
	$rows = $refund->find($q);
	echo 'found=' . count($rows) . "\n";
	foreach ($rows as $r) {
		echo ChaosPayRefund::line($r) . "\n";
	}
	exit(0);
}

$order = (string)$opts['refund'];
$cents = isset($opts['cents']) ? (string)$opts['cents'] : null;
$already = isset($opts['already']) ? (string)$opts['already'] : null;
if (!preg_match('/^[0-9]{1,10}$/', $order) || ($cents !== null && !preg_match('/^[0-9]{1,9}$/', $cents))
		|| ($already !== null && !preg_match('/^[0-9]{1,9}$/', $already))) {
	fwrite(STDERR, $usage);
	exit(2);
}
if (!isset($opts['yes'])) {
	fwrite(STDERR, "refund_cli.php --refund needs --yes (the money goes back to the payer)\n");
	exit(2);
}
$res = $refund->refund((int)$order, $cents === null ? null : (int)$cents, $already === null ? null : (int)$already);
if (!$res['ok']) {
	echo ChaosPayRefund::line(array('refund' => 'refused', 'reason' => $res['error'], 'order' => (int)$order) +
		(isset($res['already']) ? array('already' => $res['already']) : array()) +
		(isset($res['left']) ? array('left' => $res['left']) : array())) . "\n";
	echo 'text=' . $res['text'] . (isset($res['detail']) ? ' (' . $res['detail'] . ')' : '') . "\n";
	exit(1);
}
echo ChaosPayRefund::line(array('refund' => 'ok') + array_diff_key($res, array('ok' => 1))) . "\n";
exit(0);
