<?php
// php website/tests/chaos_oauth_test.php : login with Google or Discord (O903; plugins/chaos/oauth_lib.php,
// chaos_oauth.php, pages/sociallogin.php; website/README.md "Login with Google or Discord"). The security review of
// the task as tests, one block a point:
//   settings (secrets only from the file outside the web root, a provider off without both valid values, https only),
//   the client API (begin and its limit per address, poll: pending, a wrong or missing secret answered as unknown,
//   expired, refused, banned, once only, the token's SHA-256 stored and never the token, 60 s, the marker),
//   state and PKCE (S256 challenge, a state of another session, a replay, a flow older than 10 minutes, the code
//   exchanged with the verifier), the Google id_token (issuer, audience, expiry, nonce), Discord /users/@me,
//   the open redirect guard (fixed redirect URI, no query; only our page or a provider's authorize address),
//   CSRF on go / create / unlink / password, the e-mail match takeover case (an account with the same e-mail is never
//   linked; the new account does not take a used e-mail), link / taken / one link per provider / unlink rules,
//   the register limit and the Terms box, the first password, constant-time compares (hash_equals in the code),
//   nothing of a request in a log line or a URL, and the Terms gate exemption of the endpoint.
// php-cli with pdo_sqlite; no network (the provider calls go through a fake).
$repo = realpath(__DIR__ . '/../..');
$config = array('site_url' => 'https://www.example.org', 'chaos_password_iterations' => 1000,
	'chaos_client_api' => array('per_ip_minute' => 100000), 'chaos_register_limit' => array('per_ip' => 2, 'window_seconds' => 3600));
$GLOBALS['config'] = $config;

$pdo = new PDO('sqlite::memory:');
$pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
final class ChaosOauthFakeDb {
	public PDO $pdo;
	public array $log = array();
	public function __construct(PDO $pdo) { $this->pdo = $pdo; }
	private function run(string $sql, array $p): PDOStatement {
		$this->log[] = array($sql, $p);
		$st = $this->pdo->prepare($sql);
		foreach (array_values($p) as $i => $v) {
			$st->bindValue($i + 1, $v, is_int($v) ? PDO::PARAM_INT : PDO::PARAM_STR);
		}
		$st->execute();
		return $st;
	}
	public function fetchOne(string $sql, array $p = array()) {
		if (strpos($sql, 'information_schema') !== false) { return array('n' => 1); }
		$r = $this->run($sql, $p)->fetch(PDO::FETCH_ASSOC);
		return $r === false ? false : $r;
	}
	public function fetchAll(string $sql, array $p = array()) { return $this->run($sql, $p)->fetchAll(PDO::FETCH_ASSOC); }
	public function execute(string $sql, array $p = array()) { $this->run($sql, $p); return true; }
}
$DB = new ChaosOauthFakeDb($pdo);
function db() { return $GLOBALS['DB']; }
foreach (array(
	"CREATE TABLE accounts (id INTEGER PRIMARY KEY, name TEXT NOT NULL, password TEXT NOT NULL, secret TEXT, type INT NOT NULL DEFAULT 1, premium_ends_at INT NOT NULL DEFAULT 0, email TEXT NOT NULL DEFAULT '')",
	'CREATE TABLE chaos_account_oauth (id INTEGER PRIMARY KEY AUTOINCREMENT, provider TEXT NOT NULL, provider_id TEXT NOT NULL, account_id INT NOT NULL, created_at INT NOT NULL, made_account INT NOT NULL DEFAULT 0, password_set INT NOT NULL DEFAULT 0, UNIQUE (provider, provider_id), UNIQUE (account_id, provider))',
	'CREATE TABLE chaos_login_tokens (id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INT NOT NULL, token_hash TEXT NOT NULL, created_at INT NOT NULL, expires_at INT NOT NULL, used_at INT NOT NULL DEFAULT 0, game_until INT NOT NULL DEFAULT 0, claim INT NOT NULL DEFAULT 0)',
	"CREATE TABLE chaos_oauth_requests (rid TEXT PRIMARY KEY, poll_hash TEXT NOT NULL, code TEXT NOT NULL, provider TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'new', account_id INT NOT NULL DEFAULT 0, ip TEXT NOT NULL DEFAULT '', created_at INT NOT NULL, expires_at INT NOT NULL)",
	'CREATE TABLE chaos_client_tokens (token_hash TEXT PRIMARY KEY, account_id INT NOT NULL, pass_mark TEXT NOT NULL, ip TEXT NOT NULL, created INT NOT NULL, expires INT NOT NULL)',
	'CREATE TABLE chaos_client_api_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ip TEXT NOT NULL, account_id INT NOT NULL DEFAULT 0, action TEXT NOT NULL, ok INT NOT NULL DEFAULT 0, created INT NOT NULL)',
	'CREATE TABLE account_bans (account_id INT PRIMARY KEY, reason TEXT NOT NULL DEFAULT \'\', banned_at INT NOT NULL DEFAULT 0, expires_at INT NOT NULL DEFAULT 0, banned_by INT NOT NULL DEFAULT 0)',
	'CREATE TABLE chaos_web_registrations (id INTEGER PRIMARY KEY AUTOINCREMENT, ip TEXT NOT NULL, created INT NOT NULL)',
	'CREATE TABLE chaos_legal_acceptance (id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INT NOT NULL, version TEXT NOT NULL, accepted_at INT NOT NULL)',
) as $sql) {
	$pdo->exec($sql);
}
function getSession(string $k) { return null; }
function config($k) { return $GLOBALS['config'][$k] ?? null; }
function znote_hook_register(string $name, callable $fn): void {}

require $repo . '/website/overlay/engine/function/chaos_password.php';
require $repo . '/website/overlay/plugins/chaos/plugin.php';
require $repo . '/website/overlay/plugins/chaos/client_api_lib.php';
require $repo . '/website/overlay/plugins/chaos/session_guard.php';
require_once $repo . '/website/overlay/plugins/chaos/oauth_lib.php';

$failed = 0;
$checks = 0;
function check(bool $ok, string $what): void {
	global $failed, $checks;
	$checks++;
	if (!$ok) {
		$failed++;
		echo "FAIL: $what\n";
	}
}
function q(string $url): array {
	parse_str((string)parse_url($url, PHP_URL_QUERY), $out);
	return $out;
}

$GID = '123456789012-abcdefghijklmnop.apps.googleusercontent.com';
$GSECRET = 'GOCSPX-abcdefghijklmnopqrstuv';
$DID = '112233445566778899';
$DSECRET = 'abcdefghijklmnopqrstuvwxyz012345';
$env = array('CHAOS_OAUTH_SITE_URL' => 'https://www.example.org/', 'CHAOS_OAUTH_GOOGLE_CLIENT_ID' => $GID,
	'CHAOS_OAUTH_GOOGLE_CLIENT_SECRET' => $GSECRET, 'CHAOS_OAUTH_DISCORD_CLIENT_ID' => $DID, 'CHAOS_OAUTH_DISCORD_CLIENT_SECRET' => $DSECRET);
$S = chaos_oauth_settings($env);
$T = 1900000000;

// ---------------------------------------------------------------- settings: secrets only from the file
check(array_column(chaos_oauth_enabled($S), 'key') === array('google', 'discord'), 'both providers on with valid values');
check(chaos_oauth_redirect_uri($S) === 'https://www.example.org/chaos_oauth.php', 'one fixed redirect URI, no query');
$half = $env;
unset($half['CHAOS_OAUTH_DISCORD_CLIENT_SECRET']);
check(array_column(chaos_oauth_enabled(chaos_oauth_settings($half)), 'key') === array('google'), 'a provider without its secret is off');
$bad = $env;
$bad['CHAOS_OAUTH_GOOGLE_CLIENT_ID'] = 'evil.example.com';
check(array_column(chaos_oauth_enabled(chaos_oauth_settings($bad)), 'key') === array('discord'), 'a malformed client id is off');
$http = $env;
$http['CHAOS_OAUTH_SITE_URL'] = 'http://www.example.org';
check(chaos_oauth_enabled(chaos_oauth_settings($http)) === array(), 'no provider without an https site');
$tmp = tempnam(sys_get_temp_dir(), 'oauthenv');
file_put_contents($tmp, "# comment\nCHAOS_OAUTH_GOOGLE_CLIENT_ID=\"$GID\"\nexport CHAOS_OAUTH_GOOGLE_CLIENT_SECRET=$GSECRET # trailing\nnot a line\n");
$read = chaos_oauth_read_env_file($tmp);
unlink($tmp);
check(($read['CHAOS_OAUTH_GOOGLE_CLIENT_ID'] ?? '') === $GID && ($read['CHAOS_OAUTH_GOOGLE_CLIENT_SECRET'] ?? '') === $GSECRET, 'the settings file is read (quotes, export, comments)');
[$st, $body] = chaos_oauth_api(array('action' => 'providers'), '1.2.3.4', $T, $S);
$json = json_encode($body);
check($st === 200 && strpos($json, $GSECRET) === false && strpos($json, $DSECRET) === false && strpos($json, $GID) === false,
	'the providers answer names no client id or secret');
$lib = file_get_contents($repo . '/website/overlay/plugins/chaos/oauth_lib.php');
$end = file_get_contents($repo . '/website/overlay/chaos_oauth.php');
$page = file_get_contents($repo . '/website/overlay/plugins/chaos/pages/sociallogin.php');
check(strpos($lib, "'/etc/chaos/oauth.env'") !== false, 'the default settings file is outside the web root');
check(!preg_match('/GOCSPX-|apps\.googleusercontent\.com[\'"]/', $lib . $end . $page), 'no real looking client id or secret in the code');

// ---------------------------------------------------------------- PKCE and the code
[$v, $c] = chaos_oauth_pkce();
check(strlen($v) === 43 && preg_match('/^[A-Za-z0-9_-]+$/', $v) === 1, 'a 43 character verifier');
check(chaos_oauth_challenge('dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk') === 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM', 'S256 challenge (RFC 7636 appendix B)');
check(preg_match('/^[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}$/', chaos_oauth_user_code()) === 1, 'the short code XXXX-XXXX without look-alikes');

// ---------------------------------------------------------------- begin, its limit
$pdo->exec("INSERT INTO accounts (id, name, password, email) VALUES (1, 'oldhand', '" . chaos_password_hash('secret1') . "', 'victim@example.org')");
[$st, $b] = chaos_oauth_api(array('action' => 'begin', 'provider' => 'google'), '1.2.3.4', $T, $S);
check($st === 200 && preg_match('/^[0-9a-f]{32}$/', $b['rid']) && preg_match('/^[0-9a-f]{64}$/', $b['poll']), 'begin: rid and poll secret');
check($b['url'] === 'https://www.example.org/page?plugin=chaos&p=sociallogin&rid=' . $b['rid'] && strpos($b['url'], $b['poll']) === false,
	'begin: the browser address carries the rid only, never the poll secret');
$row = chaos_oauth_request($b['rid']);
check($row['poll_hash'] === hash('sha256', $b['poll']) && strpos(json_encode($row), $b['poll']) === false, 'only the SHA-256 of the poll secret is stored');
[$st] = chaos_oauth_api(array('action' => 'begin', 'provider' => 'myspace'), '1.2.3.4', $T, $S);
check($st === 404, 'begin: an unknown provider is refused');
for ($i = 0; $i < 9; $i++) {
	chaos_oauth_api(array('action' => 'begin', 'provider' => 'discord'), '5.6.7.8', $T, $S);
}
[$st] = chaos_oauth_api(array('action' => 'begin', 'provider' => 'discord'), '5.6.7.8', $T, $S);
[$st2] = chaos_oauth_api(array('action' => 'begin', 'provider' => 'discord'), '5.6.7.8', $T, $S);
check($st === 200 && $st2 === 429, 'begin: 10 per address in 10 minutes, then 429');
[$st] = chaos_oauth_api(array('action' => 'begin', 'provider' => 'discord'), '5.6.7.8', $T + 601, $S);
check($st === 200, 'begin: the limit ends after 10 minutes');

// ---------------------------------------------------------------- poll while pending, wrong secret
[$st, $p] = chaos_oauth_api(array('action' => 'poll', 'rid' => $b['rid'], 'poll' => $b['poll']), '1.2.3.4', $T + 2, $S);
check($st === 202 && $p['error'] === 'pending', 'poll: 202 while the browser has not finished');
[$st, $p] = chaos_oauth_api(array('action' => 'poll', 'rid' => $b['rid'], 'poll' => str_repeat('0', 64)), '1.2.3.4', $T + 2, $S);
[$st2, $p2] = chaos_oauth_api(array('action' => 'poll', 'rid' => str_repeat('a', 32), 'poll' => $b['poll']), '1.2.3.4', $T + 2, $S);
check($st === 404 && $st2 === 404 && $p === $p2, 'poll: a wrong secret and an unknown request get the same answer');
[$st] = chaos_oauth_api(array('action' => 'poll', 'rid' => $b['rid'], 'poll' => array('x')), '1.2.3.4', $T + 2, $S);
check($st === 404, 'poll: a secret of the wrong type');
check(strpos($lib, "hash_equals((string)\$row['poll_hash']") !== false, 'the poll secret is compared in constant time');

// ---------------------------------------------------------------- the code page: CSRF, state, replay
$sessA = array();
$csrfA = chaos_oauth_csrf($sessA);
[$to, $err] = chaos_oauth_go($S, $sessA, array('a' => 'go', 'mode' => 'login', 'rid' => $b['rid'], 'csrf' => 'forged'), 0, $T + 5);
check($err === 'expired' && !isset($sessA['chaos_oauth_flow']), 'go: a forged CSRF token starts nothing');
check(chaos_oauth_request($b['rid'])['status'] === 'new', 'go: a forged CSRF token leaves the request untouched');
[$to, $err] = chaos_oauth_go($S, $sessA, array('a' => 'go', 'mode' => 'login', 'rid' => $b['rid'], 'csrf' => $csrfA), 0, $T + 5);
$qs = q($to);
check($err === '' && strncmp($to, 'https://accounts.google.com/o/oauth2/v2/auth?', 45) === 0, 'go: to the Google authorize address');
check($qs['redirect_uri'] === 'https://www.example.org/chaos_oauth.php' && $qs['client_id'] === $GID && $qs['response_type'] === 'code'
	&& $qs['scope'] === 'openid email' && $qs['code_challenge_method'] === 'S256', 'go: fixed redirect URI, scopes, S256');
$flowA = $sessA['chaos_oauth_flow'];
check($qs['state'] === $flowA['state'] && strlen($flowA['state']) >= 32 && $qs['code_challenge'] === chaos_oauth_challenge($flowA['verifier'])
	&& $qs['nonce'] === $flowA['nonce'], 'go: state, challenge of the kept verifier, nonce');
check(strpos($to, $flowA['verifier']) === false, 'go: the verifier never leaves the server');
check(chaos_oauth_request($b['rid'])['status'] === 'started', 'go: the request is started');
$sessB = array();
$csrfB = chaos_oauth_csrf($sessB);
[, $err] = chaos_oauth_go($S, $sessB, array('a' => 'go', 'mode' => 'login', 'rid' => $b['rid'], 'csrf' => $csrfB), 0, $T + 6);
check($err === 'gone', 'go: a second browser cannot take a started request');

// fake providers
$calls = array();
$jwt = static function (array $claims): string {
	return chaos_oauth_b64url('{"alg":"RS256"}') . '.' . chaos_oauth_b64url(json_encode($claims)) . '.sig';
};
$claims = array('iss' => 'https://accounts.google.com', 'aud' => $GID, 'exp' => $T + 3600, 'sub' => '1098765432109876543',
	'email' => 'victim@example.org', 'email_verified' => true, 'nonce' => $flowA['nonce']);
$GLOBALS['chaos_oauth_http'] = static function ($m, $url, $h, $body) use (&$calls, &$claims, $jwt, $T) {
	$calls[] = array($m, $url, $h, $body);
	if ($url === 'https://oauth2.googleapis.com/token') {
		parse_str((string)$body, $f);
		return ($f['code'] ?? '') === 'good-code' ? array(200, json_encode(array('id_token' => $jwt($claims), 'access_token' => 'ya29.x')))
			: array(400, '{"error":"invalid_grant"}');
	}
	if ($url === 'https://discord.com/api/oauth2/token') {
		return array(200, json_encode(array('access_token' => 'discordaccesstoken123')));
	}
	if ($url === 'https://discord.com/api/users/@me') {
		return array(200, json_encode(array('id' => '445566778899001122', 'email' => 'victim@example.org', 'verified' => true)));
	}
	return array(404, '');
};
$logins = array();
$login = static function (int $id) use (&$logins) { $logins[] = $id; };

// a state of another session, or none
$other = $sessA;
$other['chaos_oauth_flow']['state'] = 'something-else';
[$to, $what] = chaos_oauth_callback($S, $other, array('state' => $flowA['state'], 'code' => 'good-code'), $T + 10, $login);
check($what === 'state' && $calls === array(), 'callback: a state that is not this session\'s is refused before any exchange');
$none = array();
[, $what] = chaos_oauth_callback($S, $none, array('state' => $flowA['state'], 'code' => 'good-code'), $T + 10, $login);
check($what === 'state', 'callback: no flow in the session (CSRF login) is refused');
$old = $sessA;
[, $what] = chaos_oauth_callback($S, $old, array('state' => $flowA['state'], 'code' => 'good-code'), $T + 5 + 601, $login);
check($what === 'state', 'callback: a flow older than 10 minutes is refused');
check(strpos($lib, "hash_equals((string)\$flow['state'], \$state)") !== false, 'the state is compared in constant time');

// a bad nonce, issuer, audience, expiry: the identity is refused, the request fails
foreach (array('nonce' => 'other', 'iss' => 'https://evil.example', 'aud' => '999-zzzzzzzzzz.apps.googleusercontent.com', 'exp' => $T - 1) as $k => $bad) {
	$keep = $claims[$k];
	$claims[$k] = $bad;
	$sess = $sessA;
	check(chaos_oauth_identity($S, 'google', 'good-code', $sess['chaos_oauth_flow'], $T + 10) === null, "id_token: a wrong $k is refused");
	$claims[$k] = $keep;
}
$sess = $sessA;
check(chaos_oauth_identity($S, 'google', 'bad-code', $sess['chaos_oauth_flow'], $T + 10) === null, 'a refused code gives no identity');
$calls = array();
$who = chaos_oauth_identity($S, 'google', 'good-code', $flowA, $T + 10);
parse_str((string)$calls[0][3], $form);
check($who === array('1098765432109876543', 'victim@example.org'), 'id_token: the stable sub and the verified e-mail');
check($form['code_verifier'] === $flowA['verifier'] && $form['redirect_uri'] === 'https://www.example.org/chaos_oauth.php'
	&& $form['client_secret'] === $GSECRET && $form['grant_type'] === 'authorization_code', 'the code is exchanged on the server with the verifier');
$claims['email_verified'] = false;
check(chaos_oauth_identity($S, 'google', 'good-code', $flowA, $T + 10)[1] === '', 'an unverified e-mail is not kept');
$claims['email_verified'] = true;

// ---------------------------------------------------------------- the takeover case: same e-mail, no link
$sess = $sessA;
[$to, $what] = chaos_oauth_callback($S, $sess, array('state' => $flowA['state'], 'code' => 'good-code'), $T + 10, $login);
check($what === 'new' && $to === 'page?plugin=chaos&p=sociallogin&n=new', 'callback: no link -> the new account choice');
check(!isset($sess['chaos_oauth_flow']), 'callback: the flow leaves the session (single use)');
check((int)$pdo->query('SELECT COUNT(*) FROM chaos_account_oauth')->fetchColumn() === 0 && $logins === array(),
	'TAKEOVER: an account with the same verified e-mail is NOT linked and nobody is logged in');
check(chaos_oauth_request($b['rid'])['status'] === 'started', 'the client request is not done for the e-mail owner');
[, $what] = chaos_oauth_callback($S, $sess, array('state' => $flowA['state'], 'code' => 'good-code'), $T + 11, $login);
check($what === 'state', 'callback: a replay of the same state is refused');

// create: CSRF, Terms, register limit, the used e-mail
$created = array();
$create = static function (string $name, string $pw, string $email, string $ip, int $now) use (&$created, $pdo) {
	$pdo->prepare('INSERT INTO accounts (name, password, email) VALUES (?, ?, ?)')->execute(array($name, chaos_password_hash($pw), $email));
	$created[] = array($name, $email);
	return (int)$pdo->lastInsertId();
};
$keep = $sess;
[$ok, $n] = chaos_oauth_create($sess, array('csrf' => 'forged', 'terms' => '1'), '9.9.9.9', $T + 20, $create, $login);
check(!$ok && $n === 'expired' && isset($sess['chaos_oauth_pending']), 'create: a forged CSRF token creates nothing');
[$ok, $n] = chaos_oauth_create($sess, array('csrf' => $csrfA), '9.9.9.9', $T + 20, $create, $login);
check(!$ok && $n === 'terms', 'create: the Terms box is needed');
$pdo->exec("INSERT INTO chaos_web_registrations (ip, created) VALUES ('9.9.9.9', " . ($T + 1) . "), ('9.9.9.9', " . ($T + 2) . ')');
[$ok, $n] = chaos_oauth_create($sess, array('csrf' => $csrfA, 'terms' => '1'), '9.9.9.9', $T + 20, $create, $login);
check(!$ok && $n === 'register_limit' && $created === array(), 'create: the register limit per address holds');
[$ok, $n, $name] = chaos_oauth_create($sess, array('csrf' => $csrfA, 'terms' => '1'), '1.2.3.4', $T + 20, $create, $login);
check($ok && $n === 'created_game' && preg_match('/^cc[a-z2-9]{10}$/', $name), 'create: a new account with a random name');
check($created[0][1] === '', 'TAKEOVER: the new account does not take the e-mail that another account uses');
$newId = (int)$pdo->query("SELECT id FROM accounts WHERE name = '$name'")->fetchColumn();
check(chaos_oauth_linked_account('google', '1098765432109876543') === $newId && $newId !== 1, 'create: the link goes to the NEW account, not to the e-mail owner');
check($logins === array($newId) && !isset($sess['chaos_oauth_pending']), 'create: logged in, the pending identity is gone');
check((int)$pdo->query("SELECT COUNT(*) FROM chaos_legal_acceptance WHERE account_id = $newId")->fetchColumn() === 1, 'create: the Terms acceptance is recorded');
check((int)$pdo->query("SELECT COUNT(*) FROM chaos_web_registrations WHERE ip = '1.2.3.4'")->fetchColumn() === 1, 'create: counted in the register limit');
[$ok, $n] = chaos_oauth_create($sess, array('csrf' => $csrfA, 'terms' => '1'), '1.2.3.4', $T + 21, $create, $login);
check(!$ok && $n === 'gone', 'create: twice from one callback -> nothing');
[$ok, $n] = chaos_oauth_create($keep, array('csrf' => $csrfA, 'terms' => '1'), '1.2.3.4', $T + 21, $create, $login);
check(!$ok && $n === 'taken', 'create: a copy of the pending identity cannot make a second account');
check(chaos_oauth_request($b['rid'])['status'] === 'done' && (int)chaos_oauth_request($b['rid'])['account_id'] === $newId, 'create: the client request is done');

// ---------------------------------------------------------------- poll: once, token stored as a hash, 60 s
[$st, $p] = chaos_oauth_api(array('action' => 'poll', 'rid' => $b['rid'], 'poll' => $b['poll']), '1.2.3.4', $T + 30, $S);
check($st === 200 && $p['account'] === $name && strncmp($p['password'], 'chaos-sso1:', 11) === 0 && $p['expiresIn'] === 60, 'poll: the account and the marked token');
$token = substr($p['password'], 11);
check(preg_match('/^[0-9a-f]{64}$/', $token) === 1, 'the token is 32 random bytes as hex');
$trow = $pdo->query('SELECT * FROM chaos_login_tokens')->fetch(PDO::FETCH_ASSOC);
check($trow['token_hash'] === hash('sha256', $token) && (int)$trow['expires_at'] === $T + 90 && (int)$trow['used_at'] === 0
	&& (int)$trow['account_id'] === $newId, 'only the SHA-256 of the token is stored, 60 s, unused');
check(strpos(json_encode($DB->log), $token) === false, 'the token itself never reaches the database');
check(isset($p['apiToken']) && preg_match('/^[0-9a-f]{64}$/', $p['apiToken']), 'poll: a client account API token for character select');
check(hash('sha256', '000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f') === '6c86c6aac5fb24bcf5d9939cb7d7d5645ce39418f449e03b262dd4fa14b4b92b'
	&& hash('sha256', hex2bin('000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f')) !== '6c86c6aac5fb24bcf5d9939cb7d7d5645ce39418f449e03b262dd4fa14b4b92b',
	'the engine vector: SHA-256 of the hex text, as chaosoauthlogin_test.cpp');
[$st] = chaos_oauth_api(array('action' => 'poll', 'rid' => $b['rid'], 'poll' => $b['poll']), '1.2.3.4', $T + 31, $S);
check($st === 404, 'poll: once only, the second poll gets nothing');
check((int)$pdo->query('SELECT COUNT(*) FROM chaos_login_tokens')->fetchColumn() === 1, 'poll: one token per request');

// expired and refused requests
[, $b2] = chaos_oauth_api(array('action' => 'begin', 'provider' => 'google'), '2.2.2.2', $T, $S);
[$st] = chaos_oauth_api(array('action' => 'poll', 'rid' => $b2['rid'], 'poll' => $b2['poll']), '2.2.2.2', $T + 601, $S);
check($st === 410, 'poll: an expired request');
chaos_oauth_fail_request($b2['rid']);
[$st] = chaos_oauth_api(array('action' => 'poll', 'rid' => $b2['rid'], 'poll' => $b2['poll']), '2.2.2.2', $T + 5, $S);
check($st === 403, 'poll: cancelled in the browser');

// ---------------------------------------------------------------- an existing link: the game login, ban
[, $b3] = chaos_oauth_api(array('action' => 'begin', 'provider' => 'google'), '3.3.3.3', $T + 100, $S);
$s3 = array();
$c3 = chaos_oauth_csrf($s3);
chaos_oauth_go($S, $s3, array('mode' => 'login', 'rid' => $b3['rid'], 'csrf' => $c3), 0, $T + 101);
$claims['nonce'] = $s3['chaos_oauth_flow']['nonce'];
[$to, $what] = chaos_oauth_callback($S, $s3, array('state' => $s3['chaos_oauth_flow']['state'], 'code' => 'good-code'), $T + 102, $login);
check($what === 'done' && $to === 'page?plugin=chaos&p=sociallogin&n=done', 'callback: a linked provider user finishes the request');
$pdo->exec("INSERT INTO account_bans (account_id, reason, expires_at) VALUES ($newId, 'test', 0)");
[$st, $p] = chaos_oauth_api(array('action' => 'poll', 'rid' => $b3['rid'], 'poll' => $b3['poll']), '3.3.3.3', $T + 103, $S);
check($st === 403 && $p['error'] === 'banned' && (int)$pdo->query('SELECT COUNT(*) FROM chaos_login_tokens')->fetchColumn() === 1,
	'poll: a banned account gets no token');
$pdo->exec('DELETE FROM account_bans');

// the poll limit per address
$GLOBALS['config']['chaos_oauth'] = array('poll_per_ip_minute' => 10);
for ($i = 0; $i < 10; $i++) {
	chaos_oauth_api(array('action' => 'poll', 'rid' => $b3['rid'], 'poll' => 'x'), '4.4.4.4', $T + 200, $S);
}
[$st] = chaos_oauth_api(array('action' => 'poll', 'rid' => $b3['rid'], 'poll' => 'x'), '4.4.4.4', $T + 200, $S);
check($st === 429, 'poll: rate limited per address');
unset($GLOBALS['config']['chaos_oauth']);

// audit P1 2026-12-19: a minute of social login polls (every 2 s) with the production limits (client API 30 a minute,
// poll 90) never refuses the client's own state / create calls of the same address
$GLOBALS['config']['chaos_client_api'] = array('per_ip_minute' => 30);
for ($i = 0; $i < 30; $i++) {
	[$st] = chaos_oauth_api(array('action' => 'poll', 'rid' => $b3['rid'], 'poll' => 'x'), '5.5.5.5', $T + 400 + 2 * $i, $S);
}
check($st === 404, 'poll: 30 polls in a minute stay under the poll limit');
[$st] = chaos_client_api_handle(array('action' => 'state', 'token' => 'nope'), '5.5.5.5', $T + 459);
check($st === 401, 'client API: the polls do not count toward its 30 a minute (no 429)');
for ($i = 0; $i < 29; $i++) {
	chaos_client_api_handle(array('action' => 'state', 'token' => 'nope'), '5.5.5.5', $T + 459);
}
[$st] = chaos_client_api_handle(array('action' => 'state', 'token' => 'nope'), '5.5.5.5', $T + 459);
check($st === 429, 'client API: its own 30 a minute still hold');
$GLOBALS['config']['chaos_client_api'] = $config['chaos_client_api'];

// ---------------------------------------------------------------- link / unlink / password (logged in)
$sL = array();
$cL = chaos_oauth_csrf($sL);
[, $err] = chaos_oauth_go($S, $sL, array('mode' => 'link', 'provider' => 'discord', 'csrf' => $cL), 0, $T + 300);
check($err === 'login', 'link: only when logged in');
[, $err] = chaos_oauth_go($S, $sL, array('mode' => 'link', 'provider' => 'discord', 'csrf' => 'x'), 1, $T + 300);
check($err === 'expired', 'link: CSRF');
[$to, $err] = chaos_oauth_go($S, $sL, array('mode' => 'link', 'provider' => 'discord', 'csrf' => $cL), 1, $T + 300);
$qs = q($to);
check($err === '' && strncmp($to, 'https://discord.com/oauth2/authorize?', 37) === 0 && $qs['scope'] === 'identify email'
	&& $qs['code_challenge_method'] === 'S256' && !isset($qs['nonce']), 'link: to Discord with PKCE');
[$to, $what] = chaos_oauth_callback($S, $sL, array('state' => $qs['state'], 'code' => 'dcode'), $T + 301, $login);
check($what === 'linked' && chaos_oauth_linked_account('discord', '445566778899001122') === 1, 'link: Discord linked to the logged in account 1');
$discordCall = end($calls);
check($discordCall[1] === 'https://discord.com/api/users/@me' && $discordCall[2][0] === 'Authorization: Bearer discordaccesstoken123', 'Discord: the id from /users/@me');
// the same Discord user from another account: taken
$sX = array();
$cX = chaos_oauth_csrf($sX);
[$to] = chaos_oauth_go($S, $sX, array('mode' => 'link', 'provider' => 'discord', 'csrf' => $cX), $newId, $T + 302);
[, $what] = chaos_oauth_callback($S, $sX, array('state' => q($to)['state'], 'code' => 'dcode'), $T + 303, $login);
check($what === 'taken' && chaos_oauth_linked_account('discord', '445566778899001122') === 1, 'link: a provider user linked elsewhere is not moved');
// account 1 links Google of another person: one link per provider
$sY = array();
$cY = chaos_oauth_csrf($sY);
[$to] = chaos_oauth_go($S, $sY, array('mode' => 'link', 'provider' => 'discord', 'csrf' => $cY), 1, $T + 304);
$GLOBALS['chaos_oauth_http_save'] = $GLOBALS['chaos_oauth_http'];
$GLOBALS['chaos_oauth_http'] = static function ($m, $url) {
	return $url === 'https://discord.com/api/users/@me' ? array(200, '{"id":"999999999999999999"}') : array(200, '{"access_token":"discordaccesstoken456"}');
};
[, $what] = chaos_oauth_callback($S, $sY, array('state' => q($to)['state'], 'code' => 'dcode'), $T + 305, $login);
check($what === 'onelink', 'link: one link per provider and account');
$GLOBALS['chaos_oauth_http'] = $GLOBALS['chaos_oauth_http_save'];
// unlink
[$ok, $n] = chaos_oauth_unlink($sL, array('provider' => 'discord', 'csrf' => 'forged'), 1);
check(!$ok && $n === 'expired' && chaos_oauth_linked_account('discord', '445566778899001122') === 1, 'unlink: CSRF');
[$ok, $n] = chaos_oauth_unlink($sL, array('provider' => 'discord', 'csrf' => $cL), 0);
check(!$ok && $n === 'login', 'unlink: only when logged in');
[$ok, $n] = chaos_oauth_unlink($sL, array('provider' => 'discord', 'csrf' => $cL), 1);
check($ok && chaos_oauth_linked_account('discord', '445566778899001122') === 0, 'unlink: done');
$sN = array();
$cN = chaos_oauth_csrf($sN);
[$ok, $n] = chaos_oauth_unlink($sN, array('provider' => 'google', 'csrf' => $cN), $newId);
check(!$ok && $n === 'needpassword', 'unlink: not the last way into an account without a password');
// a password set another way (the recovery mail): the first-password form closes and the link may go
$pdo->exec('SAVEPOINT recovered');
chaos_oauth_mark_password(1);
check(chaos_oauth_needs_password($newId), 'recovery of another account changes nothing here');
chaos_oauth_mark_password($newId);
[$ok, $n] = chaos_oauth_set_password($sN, array('password' => 'zzzzzz9', 'again' => 'zzzzzz9', 'csrf' => $cN), $newId);
check(!$ok && $n === 'gone', 'recovered password: never replaced without the old one');
[$ok] = chaos_oauth_unlink($sN, array('provider' => 'google', 'csrf' => $cN), $newId);
check($ok, 'recovered password: unlink allowed');
$pdo->exec('ROLLBACK TO recovered');
$pdo->exec('RELEASE recovered');
[$ok, $n] = chaos_oauth_set_password($sN, array('password' => 'abcdef1', 'again' => 'abcdef1', 'csrf' => 'forged'), $newId);
check(!$ok && $n === 'expired', 'password: CSRF');
[$ok, $n] = chaos_oauth_set_password($sN, array('password' => 'abcdef1', 'again' => 'abcdef2', 'csrf' => $cN), $newId);
check(!$ok && $n === 'pw_same', 'password: the two must match');
[$ok, $n] = chaos_oauth_set_password($sN, array('password' => 'abc', 'again' => 'abc', 'csrf' => $cN), $newId);
check(!$ok && $n === 'pw_length', 'password: 6 to 29');
[$ok, $n] = chaos_oauth_set_password($sN, array('password' => 'abcdef1', 'again' => 'abcdef1', 'csrf' => $cN), $newId);
$hash = (string)$pdo->query("SELECT password FROM accounts WHERE id = $newId")->fetchColumn();
check($ok && chaos_password_verify('abcdef1', $hash) && isset($sN['chaos_pw']), 'password: saved, this session stays logged in');
[$ok, $n] = chaos_oauth_set_password($sN, array('password' => 'zzzzzz9', 'again' => 'zzzzzz9', 'csrf' => $cN), $newId);
check(!$ok && $n === 'gone', 'password: only once (later through the normal password change)');
[$ok] = chaos_oauth_set_password($sN, array('password' => 'zzzzzz9', 'again' => 'zzzzzz9', 'csrf' => $cN), 1);
check(!$ok, 'password: never for an account the social login did not make (it has a password)');
[$ok] = chaos_oauth_unlink($sN, array('provider' => 'google', 'csrf' => $cN), $newId);
check($ok, 'unlink: allowed once a password exists');

// an account the social login made, with a second link: the link that made it goes, "no password yet" stays
$pdo->exec("INSERT INTO accounts (id, name, password) VALUES (900, 'made', 'x')");
$pdo->exec("INSERT INTO chaos_account_oauth (provider, provider_id, account_id, created_at, made_account) VALUES ('google', '900001', 900, $T, 1), ('discord', '900002', 900, $T, 0)");
$sM = array();
$cM = chaos_oauth_csrf($sM);
[$ok, $n] = chaos_oauth_unlink($sM, array('provider' => 'google', 'csrf' => $cM), 900);
check($ok && $n === 'unlinked' && chaos_oauth_needs_password(900), 'unlink: the account still has no password of its own');
[$ok, $n] = chaos_oauth_unlink($sM, array('provider' => 'discord', 'csrf' => $cM), 900);
check(!$ok && $n === 'needpassword' && count(chaos_oauth_links(900)) === 1, 'unlink: the last link stays');
// two unlinks at the same time: the other one ran after this one counted two links
$pdo->exec("INSERT INTO chaos_account_oauth (provider, provider_id, account_id, created_at, made_account) VALUES ('google', '900001', 900, $T, 0)");
$real = $GLOBALS['DB'];
$GLOBALS['DB'] = new class($real) {
	private bool $done = false;
	public function __construct(private object $db) {}
	public function fetchOne(string $s, array $p = array()) { return $this->db->fetchOne($s, $p); }
	public function fetchAll(string $s, array $p = array()) { return $this->db->fetchAll($s, $p); }
	public function execute(string $s, array $p = array()) {
		if (!$this->done && strpos($s, 'DELETE') === 0) {
			$this->done = true;
			$this->db->pdo->exec("DELETE FROM chaos_account_oauth WHERE account_id = 900 AND provider = 'google'");
		}
		return $this->db->execute($s, $p);
	}
};
[$ok, $n] = chaos_oauth_unlink($sM, array('provider' => 'discord', 'csrf' => $cM), 900);
$GLOBALS['DB'] = $real;
check(!$ok && $n === 'needpassword' && count(chaos_oauth_links(900)) === 1, 'unlink: two at once leave one link');
[$ok] = chaos_oauth_set_password($sM, array('password' => 'abcdef1', 'again' => 'abcdef1', 'csrf' => $cM), 900);
check($ok, 'the first password can still be chosen');
[$ok] = chaos_oauth_unlink($sM, array('provider' => 'discord', 'csrf' => $cM), 900);
check($ok && chaos_oauth_links(900) === array(), 'then the last link may go');

// ---------------------------------------------------------------- site login: the authenticator case
$pdo->exec("INSERT INTO chaos_account_oauth (provider, provider_id, account_id, created_at) VALUES ('google', '1098765432109876543', 1, $T)");
$pdo->exec("UPDATE accounts SET secret = 'ABCDEFGHIJKLMNOP' WHERE id = 1");
$sS = array();
$cS = chaos_oauth_csrf($sS);
[$to] = chaos_oauth_go($S, $sS, array('mode' => 'site', 'provider' => 'google', 'csrf' => $cS), 0, $T + 400);
$claims['nonce'] = $sS['chaos_oauth_flow']['nonce'];
$logins = array();
[, $what] = chaos_oauth_callback($S, $sS, array('state' => q($to)['state'], 'code' => 'good-code'), $T + 401, $login);
check($what === 'authenticator' && $logins === array(), 'site login: refused for an account with an authenticator');
$pdo->exec("UPDATE accounts SET secret = NULL WHERE id = 1");
[$to] = chaos_oauth_go($S, $sS, array('mode' => 'site', 'provider' => 'google', 'csrf' => $cS), 0, $T + 402);
$claims['nonce'] = $sS['chaos_oauth_flow']['nonce'];
[$to, $what] = chaos_oauth_callback($S, $sS, array('state' => q($to)['state'], 'code' => 'good-code'), $T + 403, $login);
check($what === 'site' && $to === 'myaccount.php' && $logins === array(1), 'site login: a linked account logs in');
[$to, $what] = chaos_oauth_callback($S, $sS, array('state' => 'x', 'error' => 'access_denied'), $T + 404, $login);
check($what === 'state', 'callback: an error without the session\'s state changes nothing');

// ---------------------------------------------------------------- open redirect guard
foreach (array('page?plugin=chaos&p=sociallogin', 'page?plugin=chaos&p=sociallogin&n=done', 'myaccount.php',
	'https://accounts.google.com/o/oauth2/v2/auth?client_id=1', 'https://discord.com/oauth2/authorize?x=1') as $good) {
	check(chaos_oauth_redirect_ok($good), "redirect allowed: $good");
}
foreach (array('', 'https://evil.example/', '//evil.example', 'page?plugin=chaos&p=sociallogin.evil', 'myaccount.php?x',
	'https://accounts.google.com.evil.example/o/oauth2/v2/auth?x', "page?plugin=chaos&p=sociallogin&n=x\r\nLocation: https://evil.example",
	'https://discord.com/oauth2/authorize', 'javascript:alert(1)', 'https://discord.com/oauth2/authorize/..\\evil?x') as $badTo) {
	check(!chaos_oauth_redirect_ok($badTo), 'redirect refused: ' . json_encode($badTo));
}
check(strpos($end, 'chaos_oauth_redirect_ok(') !== false && strpos($end, "header('Location: ' . (chaos_oauth_redirect_ok(") !== false,
	'chaos_oauth.php redirects only through the guard');
check(strpos($end, "Referrer-Policy: no-referrer") !== false && strpos($end, 'Cache-Control: no-store') !== false, 'no referrer, no cache');
check(preg_match('/error_log\([^;]*(\$_GET|\$_POST|\$raw|\$chaosOauthReq|\$_SERVER)/', $end) === 0, 'no request data in a log line');
check(strpos($page, 'Referrer-Policy: no-referrer') !== false, 'the page sends no referrer');
check(preg_match('/<form method="post" action="chaos_oauth\.php">/', $page) === 1 && strpos($page, 'href=') === false, 'the page posts the flow, nothing secret in a link');

// ---------------------------------------------------------------- the Terms gate lets the endpoint and page pass
check(chaos_legal_gate_exempt('/var/www/html/chaos_oauth.php', array()), 'Terms gate: chaos_oauth.php passes');
check(chaos_legal_gate_exempt('/var/www/html/page.php', array('plugin' => 'chaos', 'p' => 'sociallogin')), 'Terms gate: the sociallogin page passes');
check(!chaos_legal_gate_exempt('/var/www/html/page.php', array('plugin' => 'chaos', 'p' => 'coins')), 'Terms gate: other pages still stop');

// ---------------------------------------------------------------- notices: every key has its pt-BR text
$table = require $repo . '/website/overlay/plugins/chaos/i18n/pt-BR.php';
foreach (chaos_oauth_notices() as $k => $en) {
	check(isset($table[$en]), "notice $k has a pt-BR text");
}

echo $failed === 0 ? "chaos_oauth_test: $checks checks OK\n" : "chaos_oauth_test: $failed of $checks checks FAILED\n";
exit($failed === 0 ? 0 : 1);
