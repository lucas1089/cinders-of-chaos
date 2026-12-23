<?php
/** The login page: the parent's form with a title and the two ways on, a new account and a lost password. */
?>
<h1><?= t('nav.login') ?></h1>
<?php if (!empty($errors)): ?>
	<h2><?= t('login.failed_title') ?></h2>
	<?= output_errors($errors) ?>
<?php endif; ?>
<form class="loginForm" action="login" method="post">
	<ul>
		<li>
			<label for="login_username"><?= t('widget.login.username') ?></label>
			<input type="text" name="username" id="login_username" autocomplete="username">
		</li>
		<li>
			<label for="login_password"><?= t('widget.login.password') ?></label>
			<input type="password" name="password" id="login_password" autocomplete="current-password">
		</li>
		<?php if ($config['twoFactorAuthenticator']): ?>
			<li>
				<label for="login_authcode"><?= t('widget.login.token') ?></label>
				<input type="password" name="authcode" id="login_authcode" autocomplete="one-time-code">
			</li>
		<?php endif; ?>
		<?php Token::create(); ?>
		<li>
			<input type="submit" value="<?= t('widget.login.submit') ?>">
		</li>
	</ul>
</form>
<p class="chaos-cta-links">
	<a href="register"><?= t('nav.register') ?></a>
	<span><?= t('widget.login.lost') ?></span>
</p>
