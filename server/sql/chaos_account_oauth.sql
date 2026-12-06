-- Login with Google or Discord (O903, server/README.md "Login with Google or Discord (O903)"; website
-- plugins/chaos/oauth_lib.php, engine src-patches/0099-oauth-login-token.patch). The website installer
-- (website/overlay/plugins/chaos/install.sql) creates the same tables. Idempotent.

-- A provider's account linked to a game account: the provider's stable user id (Google `sub`, Discord `id`), never the
-- e-mail. made_account = 1 when this link created the account (it has no password the player knows until
-- password_set = 1).
CREATE TABLE IF NOT EXISTS `chaos_account_oauth` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `provider` varchar(16) NOT NULL,
  `provider_id` varchar(64) NOT NULL,
  `account_id` int(11) NOT NULL,
  `created_at` int(10) unsigned NOT NULL,
  `made_account` tinyint(1) NOT NULL DEFAULT 0,
  `password_set` tinyint(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `chaos_account_oauth_provider` (`provider`, `provider_id`),
  UNIQUE KEY `chaos_account_oauth_account` (`account_id`, `provider`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- One-time game login tokens: only the SHA-256 (hex) of the random token. expires_at about 60 s after it is made;
-- the account login sets used_at, game_until and claim once (the game entry then works until game_until).
CREATE TABLE IF NOT EXISTS `chaos_login_tokens` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `account_id` int(11) NOT NULL,
  `token_hash` char(64) NOT NULL,
  `created_at` int(10) unsigned NOT NULL,
  `expires_at` int(10) unsigned NOT NULL,
  `used_at` int(10) unsigned NOT NULL DEFAULT 0,
  `game_until` int(10) unsigned NOT NULL DEFAULT 0,
  `claim` bigint(20) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `chaos_login_tokens_account` (`account_id`, `used_at`),
  KEY `chaos_login_tokens_expires` (`expires_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- The client's social login requests: the client starts one (rid), the browser finishes it, the client collects the
-- token with its poll secret (only its SHA-256 here). code is the short code the client shows and the site repeats.
CREATE TABLE IF NOT EXISTS `chaos_oauth_requests` (
  `rid` char(32) NOT NULL,
  `poll_hash` char(64) NOT NULL,
  `code` varchar(16) NOT NULL,
  `provider` varchar(16) NOT NULL,
  `status` varchar(12) NOT NULL DEFAULT 'new',
  `account_id` int(11) NOT NULL DEFAULT 0,
  `ip` varchar(64) NOT NULL DEFAULT '',
  `created_at` int(10) unsigned NOT NULL,
  `expires_at` int(10) unsigned NOT NULL,
  PRIMARY KEY (`rid`),
  KEY `chaos_oauth_requests_ip` (`ip`, `created_at`),
  KEY `chaos_oauth_requests_expires` (`expires_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
