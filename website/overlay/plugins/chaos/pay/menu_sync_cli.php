<?php
/**
 * B9: puts the site's Donate menu entry in step with the payment methods on (bootstrap.php chaos_pay_sync_donate_menu).
 * Run by chaos-ctl.sh pay-set CHAOS_PAY_PIX_PROVIDER / CHAOS_PAY_PAYPAL_PROVIDER, from the installed site:
 *
 *   php <site>/plugins/chaos/pay/menu_sync_cli.php --site <site>
 *
 * The settings come from the file only (CHAOS_PAY_ENV, default /etc/chaos/payments.env). Output: "donate_menu=on
 * methods=pix,paypal" or "donate_menu=hidden methods=" (exit 0); a database error goes to stderr (exit 1). Exit 2: usage.
 */
if (PHP_SAPI !== 'cli') {
	http_response_code(404);
	exit;
}

$opts = getopt('', array('site:'));
$site = rtrim((string)($opts['site'] ?? dirname(__DIR__, 3)), '/');
if (!is_file($site . '/config.local.php')) {
	fwrite(STDERR, "No config.local.php in $site (pass --site <the website folder>).\n");
	exit(2);
}
$config = array();
require $site . '/config.local.php';
$GLOBALS['config'] = $config;
require_once dirname(__DIR__) . '/lib.php';
require_once __DIR__ . '/bootstrap.php';

try {
	$db = ChaosPayMysqli::fromConfig($config);
	$on = chaos_pay_sync_donate_menu(array($db, 'exec'));
} catch (Throwable $e) {
	fwrite(STDERR, 'donate_menu=error ' . get_class($e) . "\n");
	exit(1);
}
echo 'donate_menu=' . ($on ? 'on' : 'hidden') . ' methods=' . implode(',', $on) . "\n";
exit(0);
