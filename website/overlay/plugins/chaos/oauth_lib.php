<?php
/**
 * Login with Google or Discord (O903, website/README.md "Login with Google or Discord", server/README.md "Login with
 * Google or Discord (O903)"). Entry points: chaos_oauth.php (site root: the client's JSON API, the redirect to the
 * provider, the provider's callback) and pages/sociallogin.php (page?plugin=chaos&p=sociallogin: the code check, a new
 * account, link / unlink, a password for an account the social login made).
 *
 * The flow for the game client (and the launcher, which starts the client into it):
 *   1. client: POST {action: "begin", provider} -> rid, a poll secret (only its SHA-256 is kept), a short code and the
 *      address of the code page. It opens that address in the SYSTEM browser (never an embedded view) and shows the code.
 *   2. browser: the code page asks "is this the code in your game?"; Continue is a POST with the session's CSRF token:
 *      it keeps a random state, a PKCE verifier (S256) and, for Google, a nonce in the session and sends the browser to
 *      the provider (fixed redirect URI: SITE/chaos_oauth.php, nothing of the request in it).
 *   3. callback: the state must equal the session's (once, at most 10 minutes old); the code is exchanged on the server
 *      with the client secret and the verifier; the provider's stable user id (Google `sub` from the id_token: issuer,
 *      audience, expiry and nonce checked; the token came straight from Google over TLS, OpenID Connect Core 3.1.3.7;
 *      Discord `id` from /users/@me) is looked up in chaos_account_oauth. A link -> the request is done. No link -> the
 *      sociallogin page offers a NEW account (POST, CSRF, Terms, the register limit per address) or tells the player to
 *      log in with the password and link from the account page. An account is never linked because its e-mail matches.
 *   4. client: POST {action: "poll", rid, poll} every few seconds -> while pending 202; when done (once): the account
 *      name, "chaos-sso1:" + a one-time login token (32 random bytes as hex; chaos_login_tokens keeps only its SHA-256,
 *      60 s to the account login, single use, src-patch 0099) and a token of the client account API (character select).
 * Why polling and not a loopback redirect: the client's Lua has an HTTPS client but no listening socket on any of its
 * platforms (Windows, Linux, Android); polling with a secret that never appears in a URL works on all three with no
 * engine change, and the token only ever travels in an HTTPS response body. The code page is the defence against a
 * stranger sending you his own request link (the device-code phishing case): the code is shown in your game, not his.
 *
 * Secrets: the client ids and secrets live in /etc/chaos/oauth.env (CHAOS_OAUTH_ENV; KEY=value lines, mode 640
 * root:www-data, written by chaos-ctl.sh oauth-set), never in the repository, the web root or the client. A provider
 * without both values is off: the API lists only the providers that are on, and the client shows only their buttons.
 */

if (!function_exists('chaos_oauth_meta')) {

define('CHAOS_OAUTH_MARKER', 'chaos-sso1:');
define('CHAOS_OAUTH_KEYS', array('CHAOS_OAUTH_SITE_URL', 'CHAOS_OAUTH_GOOGLE_CLIENT_ID', 'CHAOS_OAUTH_GOOGLE_CLIENT_SECRET',
	'CHAOS_OAUTH_DISCORD_CLIENT_ID', 'CHAOS_OAUTH_DISCORD_CLIENT_SECRET'));

/** The providers: endpoints, scopes and the settings keys of their client id and secret. */
function chaos_oauth_meta(): array {
	return array(
		'google' => array(
			'name' => 'Google',
			'authorize' => 'https://accounts.google.com/o/oauth2/v2/auth',
			'token' => 'https://oauth2.googleapis.com/token',
			'scope' => 'openid email',
			'issuers' => array('https://accounts.google.com', 'accounts.google.com'),
			'id' => 'CHAOS_OAUTH_GOOGLE_CLIENT_ID',
			'secret' => 'CHAOS_OAUTH_GOOGLE_CLIENT_SECRET',
			'idPattern' => '/^[0-9]{4,30}-[a-z0-9]{8,64}\.apps\.googleusercontent\.com$/',
			'secretPattern' => '/^[A-Za-z0-9_-]{20,100}$/',
			'userPattern' => '/^[0-9]{1,64}$/',
		),
		'discord' => array(
			'name' => 'Discord',
			'authorize' => 'https://discord.com/oauth2/authorize',
			'token' => 'https://discord.com/api/oauth2/token',
			'me' => 'https://discord.com/api/users/@me',
			'scope' => 'identify email',
			'id' => 'CHAOS_OAUTH_DISCORD_CLIENT_ID',
			'secret' => 'CHAOS_OAUTH_DISCORD_CLIENT_SECRET',
			'idPattern' => '/^[0-9]{15,22}$/',
			'secretPattern' => '/^[A-Za-z0-9_-]{24,64}$/',
			'userPattern' => '/^[0-9]{15,22}$/',
		),
	);
}

/** Limits and lifetimes. $config['chaos_oauth'] (config.local.php) may change the numbers. */
function chaos_oauth_limits(): array {
	$cfg = (array)($GLOBALS['config']['chaos_oauth'] ?? array());
	return array(
		'request_seconds' => 600,                                        // a client request lives 10 minutes
		'flow_seconds' => 600,                                           // the browser has 10 minutes at the provider
		'token_seconds' => max(30, min(300, (int)($cfg['token_seconds'] ?? 60))), // the login token, unused
		'begin_per_ip' => max(1, (int)($cfg['begin_per_ip'] ?? 10)),     // client requests per address in 10 minutes
		'poll_per_ip_minute' => max(10, (int)($cfg['poll_per_ip_minute'] ?? 90)),
	);
}

/** KEY=value lines of the settings file (quotes around a value removed, # comments). */
function chaos_oauth_read_env_file(string $path): array {
	$out = array();
	if ($path === '' || !is_file($path) || !is_readable($path)) {
		return $out;
	}
	foreach ((array)file($path, FILE_IGNORE_NEW_LINES) as $line) {
		$line = trim((string)$line);
		if ($line === '' || $line[0] === '#' || !preg_match('/^(?:export\s+)?([A-Z0-9_]+)\s*=\s*(.*)$/', $line, $m)) {
			continue;
		}
		$v = trim($m[2]);
		if (strlen($v) >= 2 && ($v[0] === '"' || $v[0] === "'") && substr($v, -1) === $v[0]) {
			$v = substr($v, 1, -1);
		} else {
			$v = (string)preg_replace('/\s+#.*$/', '', $v);
		}
		$out[$m[1]] = $v;
	}
	return $out;
}

/**
 * The settings: the file (CHAOS_OAUTH_ENV, default /etc/chaos/oauth.env), a real environment variable wins. $env: a
 * ready array (tests).
 */
function chaos_oauth_settings(?array $env = null): array {
	if ($env === null) {
		$path = getenv('CHAOS_OAUTH_ENV');
		$env = chaos_oauth_read_env_file($path !== false && $path !== '' ? $path : '/etc/chaos/oauth.env');
		foreach (CHAOS_OAUTH_KEYS as $k) {
			$v = getenv($k);
			if ($v !== false && $v !== '') {
				$env[$k] = $v;
			}
		}
	}
	$site = (string)($env['CHAOS_OAUTH_SITE_URL'] ?? '');
	if ($site === '') {
		$site = (string)($GLOBALS['config']['site_url'] ?? '');
	}
	$out = array('site' => rtrim($site, '/'), 'providers' => array());
	foreach (chaos_oauth_meta() as $key => $m) {
		$id = trim((string)($env[$m['id']] ?? ''));
		$secret = trim((string)($env[$m['secret']] ?? ''));
		if (preg_match($m['idPattern'], $id) && preg_match($m['secretPattern'], $secret)) {
			$out['providers'][$key] = array('id' => $id, 'secret' => $secret);
		}
	}
	return $out;
}

/** The one redirect URI to register with both providers: the site's chaos_oauth.php, no query. */
function chaos_oauth_redirect_uri(array $s): string {
	return $s['site'] . '/chaos_oauth.php';
}

/** The providers that are on: [{key, name}], Google first. */
function chaos_oauth_enabled(array $s): array {
	$out = array();
	foreach (chaos_oauth_meta() as $key => $m) {
		if (isset($s['providers'][$key]) && preg_match('#^https://#', $s['site'])) {
			$out[] = array('key' => $key, 'name' => $m['name']);
		}
	}
	return $out;
}

function chaos_oauth_b64url(string $bin): string {
	return rtrim(strtr(base64_encode($bin), '+/', '-_'), '=');
}

function chaos_oauth_b64url_decode(string $text): ?string {
	if (!preg_match('/^[A-Za-z0-9_-]*$/', $text)) {
		return null;
	}
	$bin = base64_decode(strtr($text, '-_', '+/') . str_repeat('=', (4 - strlen($text) % 4) % 4), true);
	return $bin === false ? null : $bin;
}

/** PKCE (RFC 7636): a 43 character verifier and its S256 challenge. */
function chaos_oauth_pkce(): array {
	$verifier = chaos_oauth_b64url(random_bytes(32));
	return array($verifier, chaos_oauth_challenge($verifier));
}

function chaos_oauth_challenge(string $verifier): string {
	return chaos_oauth_b64url(hash('sha256', $verifier, true));
}

/** The short code the client shows and the code page repeats: 8 letters and digits without look-alikes, XXXX-XXXX. */
function chaos_oauth_user_code(): string {
	$abc = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';
	$c = '';
	for ($i = 0; $i < 8; $i++) {
		$c .= $abc[random_int(0, strlen($abc) - 1)];
	}
	return substr($c, 0, 4) . '-' . substr($c, 4);
}

/**
 * One HTTP call to a provider: [status, body]. $GLOBALS['chaos_oauth_http'] (a callable with the same arguments)
 * replaces it in the tests. Only https:// addresses; 10 s; the answer is capped at 64 KB.
 */
function chaos_oauth_http(string $method, string $url, array $headers, ?string $body): array {
	if (isset($GLOBALS['chaos_oauth_http']) && is_callable($GLOBALS['chaos_oauth_http'])) {
		return ($GLOBALS['chaos_oauth_http'])($method, $url, $headers, $body);
	}
	if (strncmp($url, 'https://', 8) !== 0 || !function_exists('curl_init')) {
		return array(0, '');
	}
	$ch = curl_init($url);
	curl_setopt_array($ch, array(
		CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 10, CURLOPT_CONNECTTIMEOUT => 5,
		CURLOPT_FOLLOWLOCATION => false, CURLOPT_PROTOCOLS => CURLPROTO_HTTPS, CURLOPT_HTTPHEADER => $headers,
		CURLOPT_SSL_VERIFYPEER => true, CURLOPT_SSL_VERIFYHOST => 2, CURLOPT_USERAGENT => 'CindersOfChaos-Site/1',
	));
	if ($method === 'POST') {
		curl_setopt($ch, CURLOPT_POST, true);
		curl_setopt($ch, CURLOPT_POSTFIELDS, (string)$body);
	}
	$out = curl_exec($ch);
	$status = (int)curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
	curl_close($ch);
	return array($status, is_string($out) ? substr($out, 0, 65536) : '');
}

function chaos_oauth_ip_key(string $ip): string {
	return function_exists('chaos_register_ip_key') ? chaos_register_ip_key($ip) : substr($ip, 0, 45);
}

// ---------------------------------------------------------------- the client's JSON API

function chaos_oauth_fail(int $status, string $error, string $message): array {
	return array($status, array('ok' => false, 'error' => $error, 'message' => $message));
}

/** POST {action: providers | begin | poll}: [HTTP status, answer]. */
function chaos_oauth_api(array $req, string $ip, int $now, ?array $s = null): array {
	$s = $s ?? chaos_oauth_settings();
	$action = is_string($req['action'] ?? null) ? $req['action'] : '';
	if ($action === 'providers') {
		return array(200, array('ok' => true, 'providers' => chaos_oauth_enabled($s)));
	}
	if ($action === 'begin') {
		return chaos_oauth_begin($s, (string)($req['provider'] ?? ''), $ip, $now);
	}
	if ($action === 'poll') {
		return chaos_oauth_poll($req['rid'] ?? null, $req['poll'] ?? null, $ip, $now);
	}
	return chaos_oauth_fail(400, 'action', 'Unknown action.');
}

function chaos_oauth_begin(array $s, string $provider, string $ip, int $now): array {
	$on = array_column(chaos_oauth_enabled($s), 'key');
	if (!in_array($provider, $on, true)) {
		return chaos_oauth_fail(404, 'off', 'This login is not available.');
	}
	$lim = chaos_oauth_limits();
	$ipKey = chaos_oauth_ip_key($ip);
	db()->execute('DELETE FROM `chaos_oauth_requests` WHERE `expires_at` < ?;', [$now - 3600]);
	$n = db()->fetchOne('SELECT COUNT(*) AS `n` FROM `chaos_oauth_requests` WHERE `ip` = ? AND `created_at` >= ?;', [$ipKey, $now - 600]);
	if (is_array($n) && (int)$n['n'] >= $lim['begin_per_ip']) {
		return chaos_oauth_fail(429, 'busy', 'Too many logins started. Wait a few minutes.');
	}
	$rid = bin2hex(random_bytes(16));
	$poll = bin2hex(random_bytes(32));
	$code = chaos_oauth_user_code();
	db()->execute('INSERT INTO `chaos_oauth_requests` (`rid`, `poll_hash`, `code`, `provider`, `status`, `account_id`, `ip`, `created_at`, `expires_at`) VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?);',
		[$rid, hash('sha256', $poll), $code, $provider, 'new', $ipKey, $now, $now + $lim['request_seconds']]);
	return array(200, array('ok' => true, 'rid' => $rid, 'poll' => $poll, 'code' => $code, 'provider' => $provider,
		'url' => $s['site'] . '/page?plugin=chaos&p=sociallogin&rid=' . $rid, 'interval' => 2,
		'expiresIn' => $lim['request_seconds']));
}

/** A request by its rid (32 hex digits), or null. */
function chaos_oauth_request($rid): ?array {
	if (!is_string($rid) || !preg_match('/^[0-9a-f]{32}$/', $rid)) {
		return null;
	}
	$row = db()->fetchOne('SELECT * FROM `chaos_oauth_requests` WHERE `rid` = ? LIMIT 1;', [$rid]);
	return is_array($row) ? $row : null;
}

/** Mints a one-time game login token for the account: the token (only its SHA-256 is stored). */
function chaos_oauth_mint_login_token(int $accountId, int $now): string {
	$token = bin2hex(random_bytes(32));
	db()->execute('DELETE FROM `chaos_login_tokens` WHERE `expires_at` < ? AND `game_until` < ?;', [$now - 86400, $now - 86400]);
	db()->execute('INSERT INTO `chaos_login_tokens` (`account_id`, `token_hash`, `created_at`, `expires_at`, `used_at`, `game_until`, `claim`) VALUES (?, ?, ?, ?, 0, 0, 0);',
		[$accountId, hash('sha256', $token), $now, $now + chaos_oauth_limits()['token_seconds']]);
	return $token;
}

function chaos_oauth_poll($rid, $poll, string $ip, int $now): array {
	$ipKey = chaos_oauth_ip_key($ip);
	if (function_exists('chaos_client_api_flooded') && chaos_table_exists('chaos_client_api_log')) {
		$n = db()->fetchOne("SELECT COUNT(*) AS `n` FROM `chaos_client_api_log` WHERE `ip` = ? AND `action` = 'sso_poll' AND `created` >= ?;", [$ipKey, $now - 60]);
		if (is_array($n) && (int)$n['n'] >= chaos_oauth_limits()['poll_per_ip_minute']) {
			return chaos_oauth_fail(429, 'busy', 'Too many requests. Please wait a minute.');
		}
		db()->execute('INSERT INTO `chaos_client_api_log` (`ip`, `account_id`, `action`, `ok`, `created`) VALUES (?, 0, ?, 0, ?);', [$ipKey, 'sso_poll', $now]);
	}
	$row = chaos_oauth_request($rid);
	// an unknown request and a wrong secret get the same answer
	if ($row === null || !is_string($poll) || !preg_match('/^[0-9a-f]{64}$/', $poll)
		|| !hash_equals((string)$row['poll_hash'], hash('sha256', $poll))) {
		return chaos_oauth_fail(404, 'unknown', 'This login was not found. Start again.');
	}
	$status = (string)$row['status'];
	if ($status === 'failed') {
		return chaos_oauth_fail(403, 'denied', 'The login was cancelled or refused in the browser.');
	}
	if ((int)$row['expires_at'] < $now) {
		return chaos_oauth_fail(410, 'expired', 'The login took too long. Start again.');
	}
	if ($status !== 'done') {
		return array(202, array('ok' => false, 'error' => 'pending', 'message' => 'Waiting for the browser.'));
	}
	$accountId = (int)$row['account_id'];
	if (function_exists('chaos_client_api_ban')) {
		$ban = chaos_client_api_ban($accountId, $now);
		if ($ban !== null) {
			db()->execute("UPDATE `chaos_oauth_requests` SET `status` = 'failed' WHERE `rid` = ?;", [(string)$row['rid']]);
			return $ban;
		}
	}
	// once: the poll hash is swapped for a random marker only while the status is still done
	$marker = hash('sha256', 'redeemed:' . random_bytes(32));
	db()->execute("UPDATE `chaos_oauth_requests` SET `status` = 'redeemed', `poll_hash` = ? WHERE `rid` = ? AND `status` = 'done' AND `poll_hash` = ?;",
		[$marker, (string)$row['rid'], (string)$row['poll_hash']]);
	$won = db()->fetchOne('SELECT `rid` FROM `chaos_oauth_requests` WHERE `rid` = ? AND `poll_hash` = ? LIMIT 1;', [(string)$row['rid'], $marker]);
	if (!is_array($won)) {
		return chaos_oauth_fail(404, 'unknown', 'This login was not found. Start again.');
	}
	$acc = db()->fetchOne('SELECT `name` FROM `accounts` WHERE `id` = ? LIMIT 1;', [$accountId]);
	if (!is_array($acc)) {
		return chaos_oauth_fail(404, 'unknown', 'This login was not found. Start again.');
	}
	$token = chaos_oauth_mint_login_token($accountId, $now);
	$out = array('ok' => true, 'account' => (string)$acc['name'], 'password' => CHAOS_OAUTH_MARKER . $token,
		'expiresIn' => chaos_oauth_limits()['token_seconds']);
	if (function_exists('chaos_client_api_issue_token')) {
		[$api, $expires] = chaos_client_api_issue_token($accountId, $ipKey, $now);
		$out['apiToken'] = $api;
		$out['apiExpiresIn'] = $expires - $now;
	}
	return array(200, $out);
}

// ---------------------------------------------------------------- the browser side

/** The session's CSRF token for every form of the social login (made once per session). */
function chaos_oauth_csrf(array &$session): string {
	if (empty($session['chaos_oauth_csrf']) || !is_string($session['chaos_oauth_csrf'])) {
		$session['chaos_oauth_csrf'] = bin2hex(random_bytes(16));
	}
	return $session['chaos_oauth_csrf'];
}

function chaos_oauth_csrf_ok(array $session, array $post): bool {
	$have = $session['chaos_oauth_csrf'] ?? '';
	return is_string($have) && $have !== '' && hash_equals($have, (string)($post['csrf'] ?? ''));
}

/** The relative address of the social login page, with a notice key when given (only known keys are shown). */
function chaos_oauth_page_url(string $extra = ''): string {
	return 'page?plugin=chaos&p=sociallogin' . $extra;
}

/**
 * The open redirect guard of chaos_oauth.php: only the social login page, the account page, or a provider's authorize
 * address of the fixed table (no other host, no scheme trick, no line break).
 */
function chaos_oauth_redirect_ok(string $to): bool {
	if ($to === '' || preg_match('/[\x00-\x20\\\\]/', $to)) {
		return false;
	}
	if ($to === 'myaccount.php' || $to === chaos_oauth_page_url() || strncmp($to, chaos_oauth_page_url() . '&', 32) === 0) {
		return true;
	}
	foreach (chaos_oauth_meta() as $m) {
		if (strncmp($to, $m['authorize'] . '?', strlen($m['authorize']) + 1) === 0) {
			return true;
		}
	}
	return false;
}

/**
 * POST a=go: the code page's Continue (mode login, with rid), the account page's link button (mode link, logged in) or
 * the site login button (mode site). Returns [redirect address, error key or ''] and keeps the flow in $session.
 */
function chaos_oauth_go(array $s, array &$session, array $post, int $accountId, int $now): array {
	if (!chaos_oauth_csrf_ok($session, $post)) {
		return array(chaos_oauth_page_url('&n=expired'), 'expired');
	}
	$mode = (string)($post['mode'] ?? '');
	$provider = (string)($post['provider'] ?? '');
	$rid = '';
	if ($mode === 'login') {
		$row = chaos_oauth_request($post['rid'] ?? null);
		if ($row === null || (string)$row['status'] !== 'new' || (int)$row['expires_at'] < $now) {
			return array(chaos_oauth_page_url('&n=gone'), 'gone');
		}
		$provider = (string)$row['provider'];
		$rid = (string)$row['rid'];
		// one browser per request: the second Continue finds it started
		db()->execute("UPDATE `chaos_oauth_requests` SET `status` = 'started' WHERE `rid` = ? AND `status` = 'new';", [$rid]);
	} elseif ($mode === 'link') {
		if ($accountId <= 0) {
			return array(chaos_oauth_page_url('&n=login'), 'login');
		}
	} elseif ($mode !== 'site') {
		return array(chaos_oauth_page_url('&n=gone'), 'gone');
	}
	if (!in_array($provider, array_column(chaos_oauth_enabled($s), 'key'), true)) {
		return array(chaos_oauth_page_url('&n=off'), 'off');
	}
	[$verifier, $challenge] = chaos_oauth_pkce();
	$state = chaos_oauth_b64url(random_bytes(24));
	$nonce = chaos_oauth_b64url(random_bytes(16));
	$session['chaos_oauth_flow'] = array('state' => $state, 'verifier' => $verifier, 'nonce' => $nonce,
		'provider' => $provider, 'mode' => $mode, 'rid' => $rid, 'account' => $mode === 'link' ? $accountId : 0, 'at' => $now);
	$m = chaos_oauth_meta()[$provider];
	$q = array('client_id' => $s['providers'][$provider]['id'], 'redirect_uri' => chaos_oauth_redirect_uri($s),
		'response_type' => 'code', 'scope' => $m['scope'], 'state' => $state, 'code_challenge' => $challenge,
		'code_challenge_method' => 'S256');
	if ($provider === 'google') {
		$q['nonce'] = $nonce;
		$q['prompt'] = 'select_account';
	}
	return array($m['authorize'] . '?' . http_build_query($q, '', '&', PHP_QUERY_RFC3986), '');
}

/** The provider's user from the code: [user id, e-mail ('' unless verified)] or null. */
function chaos_oauth_identity(array $s, string $provider, string $code, array $flow, int $now): ?array {
	$m = chaos_oauth_meta()[$provider] ?? null;
	$cred = $s['providers'][$provider] ?? null;
	if ($m === null || $cred === null || $code === '' || strlen($code) > 2048) {
		return null;
	}
	$form = http_build_query(array('grant_type' => 'authorization_code', 'code' => $code,
		'redirect_uri' => chaos_oauth_redirect_uri($s), 'client_id' => $cred['id'], 'client_secret' => $cred['secret'],
		'code_verifier' => (string)$flow['verifier']), '', '&');
	[$st, $body] = chaos_oauth_http('POST', $m['token'], array('Content-Type: application/x-www-form-urlencoded', 'Accept: application/json'), $form);
	$tok = json_decode((string)$body, true);
	if ($st !== 200 || !is_array($tok)) {
		return null;
	}
	if ($provider === 'google') {
		$parts = explode('.', (string)($tok['id_token'] ?? ''));
		$claims = count($parts) === 3 ? json_decode((string)chaos_oauth_b64url_decode($parts[1]), true) : null;
		if (!is_array($claims)) {
			return null;
		}
		$aud = $claims['aud'] ?? null;
		$audOk = $aud === $cred['id'] || (is_array($aud) && in_array($cred['id'], $aud, true) && ($claims['azp'] ?? '') === $cred['id']);
		if (!in_array($claims['iss'] ?? '', $m['issuers'], true) || !$audOk || (int)($claims['exp'] ?? 0) < $now
			|| !is_string($claims['nonce'] ?? null) || !hash_equals((string)$flow['nonce'], $claims['nonce'])) {
			return null;
		}
		$sub = (string)($claims['sub'] ?? '');
		if (!preg_match($m['userPattern'], $sub)) {
			return null;
		}
		$verified = ($claims['email_verified'] ?? false) === true || ($claims['email_verified'] ?? '') === 'true';
		return array($sub, $verified ? substr((string)($claims['email'] ?? ''), 0, 255) : '');
	}
	$access = (string)($tok['access_token'] ?? '');
	if ($access === '' || !preg_match('/^[A-Za-z0-9._~+\/=-]{10,512}$/', $access)) {
		return null;
	}
	[$st, $body] = chaos_oauth_http('GET', $m['me'], array('Authorization: Bearer ' . $access, 'Accept: application/json'), null);
	$me = json_decode((string)$body, true);
	if ($st !== 200 || !is_array($me) || !preg_match($m['userPattern'], (string)($me['id'] ?? ''))) {
		return null;
	}
	return array((string)$me['id'], ($me['verified'] ?? false) === true ? substr((string)($me['email'] ?? ''), 0, 255) : '');
}

/** The account linked to a provider user, or 0. */
function chaos_oauth_linked_account(string $provider, string $userId): int {
	$row = db()->fetchOne('SELECT `account_id` FROM `chaos_account_oauth` WHERE `provider` = ? AND `provider_id` = ? LIMIT 1;', [$provider, $userId]);
	return is_array($row) ? (int)$row['account_id'] : 0;
}

/** The links of an account: provider => row. */
function chaos_oauth_links(int $accountId): array {
	$out = array();
	foreach (chaos_rows('SELECT `provider`, `provider_id`, `created_at`, `made_account`, `password_set` FROM `chaos_account_oauth` WHERE `account_id` = ?;', [$accountId]) as $r) {
		$out[(string)$r['provider']] = $r;
	}
	return $out;
}

/** True while the account was made by the social login and the player has not set a password yet. */
function chaos_oauth_needs_password(int $accountId): bool {
	foreach (chaos_oauth_links($accountId) as $r) {
		if ((int)$r['made_account'] === 1 && (int)$r['password_set'] === 0) {
			return true;
		}
	}
	return false;
}

/** The player has a password of his own now (first password of the page, recovery mail). */
function chaos_oauth_mark_password(int $accountId): void {
	if (chaos_table_exists('chaos_account_oauth')) {
		db()->execute('UPDATE `chaos_account_oauth` SET `password_set` = 1 WHERE `account_id` = ?;', [$accountId]);
	}
}

/** A request is done for the account (the client's next poll collects it). */
function chaos_oauth_finish_request(string $rid, int $accountId, int $now): void {
	if ($rid === '') {
		return;
	}
	db()->execute("UPDATE `chaos_oauth_requests` SET `status` = 'done', `account_id` = ? WHERE `rid` = ? AND `status` = 'started' AND `expires_at` >= ?;",
		[$accountId, $rid, $now]);
}

function chaos_oauth_fail_request(string $rid): void {
	if ($rid !== '') {
		db()->execute("UPDATE `chaos_oauth_requests` SET `status` = 'failed' WHERE `rid` = ? AND `status` IN ('new', 'started');", [$rid]);
	}
}

/** The account has an authenticator (accounts.secret): the site login by provider is not offered for it. */
function chaos_oauth_has_authenticator(int $accountId): bool {
	$row = db()->fetchOne('SELECT `secret` FROM `accounts` WHERE `id` = ? LIMIT 1;', [$accountId]);
	return is_array($row) && trim((string)($row['secret'] ?? '')) !== '';
}

/**
 * GET callback (code / error and state): returns [redirect address, what happened]. $login(int accountId) logs the
 * browser in (mode site, and after a new account). The flow leaves the session here whatever happens (single use).
 */
function chaos_oauth_callback(array $s, array &$session, array $get, int $now, callable $login): array {
	$flow = $session['chaos_oauth_flow'] ?? null;
	unset($session['chaos_oauth_flow']);
	$state = (string)($get['state'] ?? '');
	if (!is_array($flow) || $state === '' || !hash_equals((string)$flow['state'], $state)
		|| (int)$flow['at'] < $now - chaos_oauth_limits()['flow_seconds']) {
		return array(chaos_oauth_page_url('&n=expired'), 'state');
	}
	$rid = (string)$flow['rid'];
	if (isset($get['error']) || !isset($get['code'])) {
		chaos_oauth_fail_request($rid);
		return array(chaos_oauth_page_url('&n=cancelled'), 'cancelled');
	}
	$who = chaos_oauth_identity($s, (string)$flow['provider'], (string)$get['code'], $flow, $now);
	if ($who === null) {
		chaos_oauth_fail_request($rid);
		return array(chaos_oauth_page_url('&n=failed'), 'failed');
	}
	[$userId, $email] = $who;
	$provider = (string)$flow['provider'];
	$linked = chaos_oauth_linked_account($provider, $userId);
	if ($flow['mode'] === 'link') {
		$accountId = (int)$flow['account'];
		if ($linked === $accountId) {
			return array(chaos_oauth_page_url('&n=linked'), 'linked');
		}
		if ($linked > 0) {
			return array(chaos_oauth_page_url('&n=taken'), 'taken');
		}
		if (isset(chaos_oauth_links($accountId)[$provider])) {
			return array(chaos_oauth_page_url('&n=onelink'), 'onelink');
		}
		db()->execute('INSERT INTO `chaos_account_oauth` (`provider`, `provider_id`, `account_id`, `created_at`, `made_account`, `password_set`) VALUES (?, ?, ?, ?, 0, 0);',
			[$provider, $userId, $accountId, $now]);
		return array(chaos_oauth_page_url('&n=linked'), 'linked');
	}
	if ($linked > 0) {
		if ($flow['mode'] === 'site') {
			if (chaos_oauth_has_authenticator($linked)) {
				return array(chaos_oauth_page_url('&n=authenticator'), 'authenticator');
			}
			$login($linked);
			return array('myaccount.php', 'site');
		}
		chaos_oauth_finish_request($rid, $linked, $now);
		return array(chaos_oauth_page_url('&n=done'), 'done');
	}
	// no account for this provider user: the page offers a new account; never a match by e-mail
	$session['chaos_oauth_pending'] = array('provider' => $provider, 'user' => $userId, 'email' => $email, 'rid' => $rid,
		'mode' => (string)$flow['mode'], 'at' => $now);
	return array(chaos_oauth_page_url('&n=new'), 'new');
}

/** A free account name for a new account: "cc" and 10 random lower-case letters and digits. */
function chaos_oauth_new_account_name(): string {
	$abc = 'abcdefghijkmnpqrstuvwxyz23456789';
	for ($try = 0; $try < 20; $try++) {
		$name = 'cc';
		for ($i = 0; $i < 10; $i++) {
			$name .= $abc[random_int(0, strlen($abc) - 1)];
		}
		if (!is_array(db()->fetchOne('SELECT `id` FROM `accounts` WHERE `name` = ? LIMIT 1;', [$name]))) {
			return $name;
		}
	}
	throw new RuntimeException('no free account name');
}

/**
 * POST create on the page (pending identity in the session): a new account linked to the provider user. Returns
 * [ok, notice key, account name]. $create(name, password, email, ip, now): account id, the site's own account creation
 * (ZnoteX's user_create_account; a stand-in in the tests).
 */
function chaos_oauth_create(array &$session, array $post, string $ip, int $now, callable $create, callable $login): array {
	$p = $session['chaos_oauth_pending'] ?? null;
	if (!chaos_oauth_csrf_ok($session, $post)) {
		return array(false, 'expired', '');
	}
	if (!is_array($p) || (int)$p['at'] < $now - chaos_oauth_limits()['flow_seconds']) {
		unset($session['chaos_oauth_pending']);
		return array(false, 'gone', '');
	}
	if (empty($post['terms'])) {
		return array(false, 'terms', '');
	}
	if (function_exists('chaos_register_allowed') && !chaos_register_allowed($ip, $now, 'chaos_register_count')) {
		return array(false, 'register_limit', '');
	}
	if (chaos_oauth_linked_account((string)$p['provider'], (string)$p['user']) > 0) {
		unset($session['chaos_oauth_pending']);
		return array(false, 'taken', '');
	}
	unset($session['chaos_oauth_pending']);
	$email = (string)$p['email'];
	if ($email !== '' && is_array(db()->fetchOne('SELECT `id` FROM `accounts` WHERE `email` = ? LIMIT 1;', [$email]))) {
		$email = ''; // never two accounts with one e-mail, and never a link by e-mail
	}
	$name = chaos_oauth_new_account_name();
	$accountId = (int)$create($name, bin2hex(random_bytes(24)), $email, $ip, $now);
	if ($accountId <= 0) {
		return array(false, 'failed', '');
	}
	db()->execute('INSERT INTO `chaos_account_oauth` (`provider`, `provider_id`, `account_id`, `created_at`, `made_account`, `password_set`) VALUES (?, ?, ?, ?, 1, 0);',
		[(string)$p['provider'], (string)$p['user'], $accountId, $now]);
	if (function_exists('chaos_register_log')) {
		chaos_register_log($ip, $now);
	}
	if (function_exists('chaos_legal_insert') && chaos_table_exists('chaos_legal_acceptance')) {
		chaos_legal_insert($accountId, $now);
	}
	chaos_oauth_finish_request((string)$p['rid'], $accountId, $now);
	$login($accountId);
	return array(true, $p['rid'] !== '' ? 'created_game' : 'created', $name);
}

/** POST unlink on the page (logged in). Returns [ok, notice key]. */
function chaos_oauth_unlink(array $session, array $post, int $accountId): array {
	if ($accountId <= 0) {
		return array(false, 'login');
	}
	if (!chaos_oauth_csrf_ok($session, $post)) {
		return array(false, 'expired');
	}
	$provider = (string)($post['provider'] ?? '');
	$links = chaos_oauth_links($accountId);
	if (!isset($links[$provider])) {
		return array(false, 'gone');
	}
	// the last way into an account the social login made, before the player chose a password
	if (count($links) === 1 && chaos_oauth_needs_password($accountId)) {
		return array(false, 'needpassword');
	}
	// "no password of its own" stands on the link that made the account: the links that stay take it over first
	if ((int)$links[$provider]['made_account'] === 1 && (int)$links[$provider]['password_set'] === 0) {
		db()->execute('UPDATE `chaos_account_oauth` SET `made_account` = 1 WHERE `account_id` = ? AND `provider` <> ?;', [$accountId, $provider]);
	}
	// the rule once more inside the statement: two unlinks at the same time both counted two links above
	db()->execute('DELETE FROM `chaos_account_oauth` WHERE `account_id` = ? AND `provider` = ? AND (`made_account` = 0 OR `password_set` = 1 '
		. 'OR (SELECT `n` FROM (SELECT COUNT(*) AS `n` FROM `chaos_account_oauth` WHERE `account_id` = ?) AS `x`) > 1);', [$accountId, $provider, $accountId]);
	if (isset(chaos_oauth_links($accountId)[$provider])) {
		return array(false, 'needpassword');
	}
	return array(true, 'unlinked');
}

/**
 * POST password on the page: the first password of an account the social login made (no old password exists to ask
 * for). Only while chaos_oauth_needs_password. Returns [ok, notice key].
 */
function chaos_oauth_set_password(array &$session, array $post, int $accountId): array {
	if ($accountId <= 0) {
		return array(false, 'login');
	}
	if (!chaos_oauth_csrf_ok($session, $post)) {
		return array(false, 'expired');
	}
	if (!chaos_oauth_needs_password($accountId)) {
		return array(false, 'gone');
	}
	$pw = (string)($post['password'] ?? '');
	if ($pw !== (string)($post['again'] ?? '')) {
		return array(false, 'pw_same');
	}
	if (strlen($pw) < 6 || strlen($pw) > 29) {
		return array(false, 'pw_length');
	}
	$hash = chaos_password_hash($pw);
	db()->execute('UPDATE `accounts` SET `password` = ? WHERE `id` = ?;', [$hash, $accountId]);
	chaos_oauth_mark_password($accountId);
	if (function_exists('chaos_session_password_mark')) {
		$session['chaos_pw'] = chaos_session_password_mark($accountId, $hash); // this session stays logged in
	}
	return array(true, 'pw_saved');
}

/** The notice texts of the page (English keys of chaos_t; i18n/pt-BR.php has each). */
function chaos_oauth_notices(): array {
	return array(
		'expired' => 'The form or the login expired. Please try again.',
		'gone' => 'This login is no longer open. Start it again in the game.',
		'off' => 'This login is not available.',
		'login' => 'Log in to the website first.',
		'cancelled' => 'The login was cancelled.',
		'failed' => 'The login could not be checked. Please try again.',
		'taken' => 'That account is already linked to another game account.',
		'onelink' => 'Your account already has a link of this kind. Unlink it first.',
		'linked' => 'Linked. You can now log in to the game with it.',
		'unlinked' => 'Unlinked.',
		'done' => 'Done! Go back to the game: it logs in by itself.',
		'new' => 'This account is not linked to any game account yet.',
		'created' => 'Your new account is ready.',
		'created_game' => 'Your new account is ready. Go back to the game: it logs in by itself.',
		'terms' => 'Please tick the box to accept the Terms of Use and the Privacy Policy.',
		'register_limit' => 'Too many accounts were created from your address. Please try again later.',
		'needpassword' => 'Choose a password first: this is the only way into your account.',
		'authenticator' => 'This account uses an authenticator: log in with your password and code.',
		'pw_same' => 'The two passwords are not the same.',
		'pw_length' => 'The password must have 6 to 29 characters.',
		'pw_saved' => 'Password saved. You can now also log in with your account name and password.',
	);
}

} // function_exists guard
