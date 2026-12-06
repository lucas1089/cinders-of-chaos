<?php
/**
 * Login with Google or Discord (page?plugin=chaos&p=sociallogin; oauth_lib.php, chaos_oauth.php, website/README.md
 * "Login with Google or Discord").
 *
 *  - ?rid=...: the code page of a game client's login. It shows the short code and asks the player to compare it with
 *    the code in the game; Continue (POST to chaos_oauth.php, CSRF) goes to the provider. A stranger's link shows a code
 *    that is not in your game: you stop there.
 *  - After the provider, with no game account for that provider user: a NEW account (Terms box, the register limit per
 *    address) or "log in with your password and link it from this page". Never a link because an e-mail matches.
 *  - Logged in: the links of the account, link (POST to chaos_oauth.php) and unlink (POST here), and a first password
 *    for an account the social login made.
 *  - Visitors: the site login buttons.
 * Every write is a POST with the session's CSRF token (chaos_oauth_csrf).
 */
if (!isset($config)) { http_response_code(403); die('Direct access denied.'); }
require_once __DIR__ . '/../i18n_lib.php';
require_once __DIR__ . '/../oauth_lib.php';
header('Referrer-Policy: no-referrer');
$GLOBALS['page_title'] = chaos_t('Login with Google or Discord');

$self = 'page?plugin=chaos&p=sociallogin';
$s = chaos_oauth_settings();
$providers = chaos_oauth_enabled($s);
$names = array();
foreach (chaos_oauth_meta() as $key => $m) {
	$names[$key] = $m['name'];
}
$accountId = function_exists('getSession') ? (int)getSession('user_id') : 0;
if (session_status() !== PHP_SESSION_ACTIVE) {
	@session_start();
}
$csrf = chaos_oauth_csrf($_SESSION);
$now = time();
$ip = (string)($_SERVER['REMOTE_ADDR'] ?? '');
$notices = chaos_oauth_notices();
$notice = (string)($_GET['n'] ?? '');
$madeName = '';

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'POST') {
	$do = (string)($_POST['do'] ?? '');
	if ($do === 'create') {
		$create = static function (string $name, string $password, string $email, string $ip, int $now): int {
			if (!function_exists('user_create_account')) {
				return 0;
			}
			user_create_account(array('name' => $name, 'password' => $password, 'email' => $email, 'created' => $now,
				'ip' => function_exists('getIPLong') ? getIPLong() : (int)ip2long($ip), 'flag' => ''), false);
			$row = db()->fetchOne('SELECT `id` FROM `accounts` WHERE `name` = ? LIMIT 1;', [$name]);
			return is_array($row) ? (int)$row['id'] : 0;
		};
		$login = static function (int $id): void {
			session_regenerate_id(true);
			if (function_exists('setSession')) {
				setSession('user_id', $id);
			}
		};
		[, $notice, $madeName] = chaos_oauth_create($_SESSION, $_POST, $ip, $now, $create, $login);
		$accountId = function_exists('getSession') ? (int)getSession('user_id') : $accountId;
	} elseif ($do === 'unlink') {
		[, $notice] = chaos_oauth_unlink($_SESSION, $_POST, $accountId);
	} elseif ($do === 'password') {
		[, $notice] = chaos_oauth_set_password($_SESSION, $_POST, $accountId);
	}
}
$request = isset($_GET['rid']) ? chaos_oauth_request($_GET['rid']) : null;
$requestOpen = $request !== null && (string)$request['status'] === 'new' && (int)$request['expires_at'] >= $now;
$pending = $_SESSION['chaos_oauth_pending'] ?? null;
$pendingOpen = is_array($pending) && (int)$pending['at'] >= $now - chaos_oauth_limits()['flow_seconds'];
$links = $accountId > 0 ? chaos_oauth_links($accountId) : array();
$needsPassword = $accountId > 0 && chaos_oauth_needs_password($accountId);
$time = static function (int $t): string { return $t > 0 ? gmdate('Y-m-d', $t) : '-'; };
?>
<div class="chaos-page" id="chaos-sociallogin">
	<div class="chaos-box">
		<h1 class="chaos-heading"><?= chaos_h(chaos_t('Login with Google or Discord')) ?></h1>
		<p class="chaos-muted chaos-lang-row"><?= chaos_lang_link($self) ?></p>
		<?php if (isset($notices[$notice])): ?>
			<p class="<?= in_array($notice, array('linked', 'unlinked', 'done', 'created', 'created_game', 'pw_saved'), true) ? 'chaos-gold' : 'chaos-error' ?>" id="chaos-sociallogin-notice"><?= chaos_h(chaos_t($notices[$notice])) ?></p>
		<?php endif; ?>
		<?php if ($madeName !== ''): ?>
			<p id="chaos-sociallogin-made"><?= chaos_h(chaos_t('Your account name is %s. Choose a password below to log in without Google or Discord too.', $madeName)) ?></p>
		<?php endif; ?>

		<?php if (!$providers): ?>
			<p class="chaos-muted"><?= chaos_h(chaos_t('Login with Google or Discord is not switched on yet.')) ?></p>
		<?php endif; ?>

		<?php if ($requestOpen): ?>
			<h2><?= chaos_h(chaos_t('Log in to the game')) ?></h2>
			<p><?= chaos_h(chaos_t('Is this the code your game shows?')) ?></p>
			<p class="chaos-gold" id="chaos-sociallogin-code" style="font-size:2em;letter-spacing:0.15em;"><strong><?= chaos_h((string)$request['code']) ?></strong></p>
			<p class="chaos-muted chaos-small"><?= chaos_h(chaos_t('Continue only when the code is the same. If someone sent you this link, stop here: it would log their game in to your account.')) ?></p>
			<form method="post" action="chaos_oauth.php">
				<input type="hidden" name="csrf" value="<?= chaos_h($csrf) ?>">
				<input type="hidden" name="a" value="go"><input type="hidden" name="mode" value="login">
				<input type="hidden" name="rid" value="<?= chaos_h((string)$request['rid']) ?>">
				<button type="submit" class="chaos-button"><?= chaos_h(chaos_t('Yes, continue with %s', $names[(string)$request['provider']] ?? '')) ?></button>
			</form>
		<?php elseif (isset($_GET['rid']) && $notice === ''): ?>
			<p class="chaos-error"><?= chaos_h(chaos_t($notices['gone'])) ?></p>
		<?php endif; ?>

		<?php if ($pendingOpen): ?>
			<h2><?= chaos_h(chaos_t('A new account')) ?></h2>
			<p><?= chaos_h(chaos_t('Your %s account is not linked to a game account yet.', $names[(string)$pending['provider']] ?? '')) ?></p>
			<form method="post" action="<?= chaos_h($self) ?>" id="chaos-sociallogin-create">
				<input type="hidden" name="csrf" value="<?= chaos_h($csrf) ?>">
				<label><input type="checkbox" name="terms" value="1"> <?= chaos_h(chaos_t('I have read and accept the Terms of Use and the Privacy Policy.')) ?></label>
				<p><button type="submit" name="do" value="create" class="chaos-button"><?= chaos_h(chaos_t('Create a new account')) ?></button></p>
			</form>
			<p class="chaos-muted chaos-small"><?= chaos_h(chaos_t('Already have an account? Log in with your account name and password, then link it on this page. We never link an account just because the e-mail is the same.')) ?></p>
		<?php endif; ?>

		<?php if ($accountId > 0): ?>
			<h2><?= chaos_h(chaos_t('Your links')) ?></h2>
			<table class="chaos-table" id="chaos-sociallogin-links">
				<thead><tr><th><?= chaos_h(chaos_t('Login')) ?></th><th><?= chaos_h(chaos_t('Linked on')) ?></th><th></th></tr></thead>
				<tbody>
				<?php foreach ($names as $key => $name): ?>
					<tr><td><?= chaos_h($name) ?></td>
						<?php if (isset($links[$key])): ?>
							<td><?= chaos_h($time((int)$links[$key]['created_at'])) ?></td>
							<td><form method="post" action="<?= chaos_h($self) ?>">
								<input type="hidden" name="csrf" value="<?= chaos_h($csrf) ?>"><input type="hidden" name="provider" value="<?= chaos_h($key) ?>">
								<button type="submit" name="do" value="unlink" class="chaos-button"><?= chaos_h(chaos_t('Unlink')) ?></button>
							</form></td>
						<?php else: ?>
							<td class="chaos-muted"><?= chaos_h(chaos_t('Not linked')) ?></td>
							<td><?php if (in_array($key, array_column($providers, 'key'), true)): ?><form method="post" action="chaos_oauth.php">
								<input type="hidden" name="csrf" value="<?= chaos_h($csrf) ?>"><input type="hidden" name="a" value="go">
								<input type="hidden" name="mode" value="link"><input type="hidden" name="provider" value="<?= chaos_h($key) ?>">
								<button type="submit" class="chaos-button"><?= chaos_h(chaos_t('Link')) ?></button>
							</form><?php endif; ?></td>
						<?php endif; ?>
					</tr>
				<?php endforeach; ?>
				</tbody>
			</table>
			<?php if ($needsPassword): ?>
				<h2><?= chaos_h(chaos_t('Choose a password')) ?></h2>
				<p class="chaos-muted"><?= chaos_h(chaos_t('Your account was made by the Google or Discord login. With a password you can also log in with your account name.')) ?></p>
				<form method="post" action="<?= chaos_h($self) ?>" id="chaos-sociallogin-password">
					<input type="hidden" name="csrf" value="<?= chaos_h($csrf) ?>">
					<label><?= chaos_h(chaos_t('Password')) ?> <input type="password" name="password" maxlength="29" autocomplete="new-password"></label>
					<label><?= chaos_h(chaos_t('Password again')) ?> <input type="password" name="again" maxlength="29" autocomplete="new-password"></label>
					<button type="submit" name="do" value="password" class="chaos-button"><?= chaos_h(chaos_t('Save password')) ?></button>
				</form>
			<?php endif; ?>
		<?php elseif ($providers && !$requestOpen && !$pendingOpen): ?>
			<h2><?= chaos_h(chaos_t('Log in to the website')) ?></h2>
			<?php foreach ($providers as $p): ?>
				<form method="post" action="chaos_oauth.php" style="display:inline-block;margin-right:8px;">
					<input type="hidden" name="csrf" value="<?= chaos_h($csrf) ?>"><input type="hidden" name="a" value="go">
					<input type="hidden" name="mode" value="site"><input type="hidden" name="provider" value="<?= chaos_h($p['key']) ?>">
					<button type="submit" class="chaos-button"><?= chaos_h(chaos_t('Log in with %s', $p['name'])) ?></button>
				</form>
			<?php endforeach; ?>
			<p class="chaos-muted chaos-small"><?= chaos_h(chaos_t('In the game, use the Google or Discord button on the login screen.')) ?></p>
		<?php endif; ?>
	</div>
</div>
