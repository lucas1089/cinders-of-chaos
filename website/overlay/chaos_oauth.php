<?php
/**
 * Login with Google or Discord (website/README.md "Login with Google or Discord"; logic in plugins/chaos/oauth_lib.php):
 *   POST JSON {"action": "providers" | "begin" | "poll", ...}   the game client's API (JSON answers, never cached)
 *   GET  ?a=providers                                          the providers that are on (the launcher)
 *   POST a=go (form, CSRF)                                     to the provider (code page, link, site login)
 *   GET  ?code=...&state=...  (or ?error=...&state=...)        the provider's callback: this address, no query, is the
 *                                                              one redirect URI registered with Google and Discord
 * Every answer: no-store, no referrer (the callback's code never goes to another site in a Referer).
 */
header('Cache-Control: no-store');
header('Referrer-Policy: no-referrer');
header('X-Content-Type-Options: nosniff');
$chaosOauthMethod = (string)($_SERVER['REQUEST_METHOD'] ?? 'GET');
// a form (the browser's a=go) is url-encoded; anything else posted is the client's JSON (its HTTP layer may not name a type)
$chaosOauthJson = $chaosOauthMethod === 'POST'
	&& !preg_match('#^(application/x-www-form-urlencoded|multipart/form-data)#i', (string)($_SERVER['CONTENT_TYPE'] ?? ''));
$chaosOauthReq = null;
if ($chaosOauthJson) {
	$raw = (string)file_get_contents('php://input', false, null, 0, 4097);
	if (strlen($raw) > 4096) {
		header('Content-Type: application/json; charset=utf-8');
		http_response_code(413);
		exit('{"ok":false,"error":"size","message":"Request too large."}');
	}
	$chaosOauthReq = json_decode($raw, true);
	if (!is_array($chaosOauthReq)) {
		header('Content-Type: application/json; charset=utf-8');
		http_response_code(400);
		exit('{"ok":false,"error":"json","message":"Bad request."}');
	}
}

chdir(__DIR__);
require_once __DIR__ . '/engine/init.php';
require_once __DIR__ . '/plugins/chaos/client_api_lib.php';
require_once __DIR__ . '/plugins/chaos/oauth_lib.php';
while (ob_get_level() > 0) {
	ob_end_clean();
}
header('Cache-Control: no-store');
header('Referrer-Policy: no-referrer');
$chaosOauthIp = (string)($_SERVER['REMOTE_ADDR'] ?? '');
$chaosOauthNow = time();

if ($chaosOauthJson || ($chaosOauthMethod === 'GET' && ($_GET['a'] ?? '') === 'providers')) {
	header('Content-Type: application/json; charset=utf-8');
	try {
		[$code, $body] = chaos_oauth_api($chaosOauthJson ? $chaosOauthReq : array('action' => 'providers'), $chaosOauthIp, $chaosOauthNow);
	} catch (Throwable $e) {
		error_log('[chaos oauth api] ' . get_class($e)); // never the request (it may hold a poll secret)
		[$code, $body] = array(500, array('ok' => false, 'error' => 'server', 'message' => 'The website could not answer. Please try again later.'));
	}
	http_response_code($code);
	echo json_encode($body, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
	exit;
}

if (session_status() !== PHP_SESSION_ACTIVE) {
	@session_start();
}
$chaosOauthAccount = function_exists('getSession') ? (int)getSession('user_id') : 0;
$chaosOauthLogin = static function (int $accountId): void {
	session_regenerate_id(true);
	if (function_exists('setSession')) {
		setSession('user_id', $accountId);
	} else {
		$_SESSION['user_id'] = $accountId;
	}
};
try {
	if ($chaosOauthMethod === 'POST' && ($_POST['a'] ?? '') === 'go') {
		[$to] = chaos_oauth_go(chaos_oauth_settings(), $_SESSION, $_POST, $chaosOauthAccount, $chaosOauthNow);
	} elseif ($chaosOauthMethod === 'GET' && isset($_GET['state'])) {
		[$to] = chaos_oauth_callback(chaos_oauth_settings(), $_SESSION, $_GET, $chaosOauthNow, $chaosOauthLogin);
	} else {
		$to = chaos_oauth_page_url();
	}
} catch (Throwable $e) {
	error_log('[chaos oauth] ' . get_class($e) . ': ' . $e->getMessage());
	$to = chaos_oauth_page_url('&n=failed');
}
// only our own addresses or a provider's authorize address (built from the fixed table, never from the request)
header('Location: ' . (chaos_oauth_redirect_ok((string)$to) ? $to : chaos_oauth_page_url()), true, 303);
