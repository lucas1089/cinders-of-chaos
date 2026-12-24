<?php
/**
 * Cinders of Chaos shell: the menu bar, the header scene, the three columns and the footer around theme_content().
 *
 * Replaces the parent's shell (layouts/void/shells/default.php, ZnoteX, MIT), whose account header, sidebars and footer
 * markup it keeps. What differs: the front page prints its hero (between the chaos-hero comments of views/index.php)
 * over the client's login scene; every other page gets a low band with the logo, the players online and the download;
 * the menu bar ends with the language link; no row of shortcut tabs above the page.
 */

$voidLogo    = function_exists('theme_image')
	? theme_image('logo_image', theme_asset('img/logo-mark.png'))
	: theme_asset('img/logo-mark.png');
$voidFavicon = function_exists('theme_image') ? theme_image('favicon', 'assets/img/znoteX.png') : 'assets/img/znoteX.png';
$voidDiscord = function_exists('theme_option') ? theme_option('discord_url') : '';
$voidFooter  = function_exists('theme_option') ? theme_option('footer_html') : '';
if (!function_exists('chaos_lang') && is_file(dirname(__DIR__, 3) . '/plugins/chaos/i18n_lib.php')) {
	require_once dirname(__DIR__, 3) . '/plugins/chaos/i18n_lib.php';
}
if (!function_exists('chaos_t')) {
	function chaos_t(string $en, ...$args): string { return $args ? vsprintf($en, $args) : $en; }
}
$chaosLang = function_exists('chaos_lang') ? chaos_lang() : 'en';
$chaosOnline = (int)(function_exists('user_count_online') ? user_count_online() : 0);

// the front page's hero goes from the page's content into the header
ob_start();
theme_content();
$chaosBody = (string)ob_get_clean();
$chaosHero = '';
if (preg_match('~<!--chaos-hero-->(.*?)<!--/chaos-hero-->~s', $chaosBody, $m)) {
	$chaosHero = $m[1];
	$chaosBody = str_replace($m[0], '', $chaosBody);
}

// Account cluster: myaccount + the pages reached from it get a profile header
// and a shared sub-nav so they read as one section.
$voidPage      = (string)($page_filename ?? 'index');
$voidLoggedIn  = function_exists('user_logged_in') && user_logged_in() === true;
$voidAccPages  = array('myaccount', 'createcharacter', 'changepassword', 'settings', 'twofa', 'accountsettings', 'paymentlog', 'changename', 'changesex');
$voidIsAccount = $voidLoggedIn && in_array($voidPage, $voidAccPages, true);
$voidAcc = $voidIsAccount && is_array($user_data ?? null) ? $user_data : array();
if ($voidIsAccount) {
	$voidAccId    = (int)($voidAcc['id'] ?? 0);
	$voidAccName  = (string)($voidAcc['name'] ?? '');
	$voidAccZ     = ($voidAccId && function_exists('user_znote_account_data'))
		? user_znote_account_data($voidAccId, 'points', 'created') : false;
	$voidAccPts   = is_array($voidAccZ) ? (int)($voidAccZ['points'] ?? 0) : 0;
	$voidAccSince = (is_array($voidAccZ) && !empty($voidAccZ['created']))
		? max(0, (int)floor((time() - (int)$voidAccZ['created']) / 86400)) : null;
	$voidAccPrem  = !empty($voidAcc['premdays']) ? (int)$voidAcc['premdays']
		: (!empty($voidAcc['premium_ends_at']) && $voidAcc['premium_ends_at'] > time()
			? (int)ceil(($voidAcc['premium_ends_at'] - time()) / 86400) : 0);
	$voidIsStaff  = function_exists('is_admin') && is_admin($voidAcc);
}
?>
<!DOCTYPE html>
<html lang="<?= $chaosLang ?>">
<head>
	<meta charset="UTF-8">
	<meta name="viewport" content="width=device-width, initial-scale=1">
	<meta http-equiv="X-UA-Compatible" content="IE=edge">
	<title><?= theme_title() ?></title>
	<?php if ($voidFavicon !== ''): ?><link rel="icon" href="<?= $voidFavicon ?>"><?php endif; ?>
	<link rel="stylesheet" href="<?= theme_asset('css/bootstrap.min.css') ?>">
	<link rel="stylesheet" href="assets/fontawesome/css/font-awesome.min.css">
	<link rel="stylesheet" href="<?= theme_asset('css/bootstrap-select.css') ?>">
	<link rel="stylesheet" href="<?= theme_asset('css/shadow-theme.css') ?>">
	<link rel="stylesheet" href="<?= theme_asset('css/shadow-ui.css') ?>">
	<link rel="stylesheet" href="<?= theme_asset('css/contract.css') ?>">
	<script>(function(){try{if(!window.matchMedia||!matchMedia('(prefers-reduced-motion: reduce)').matches)document.documentElement.classList.add('sn-anim');}catch(e){}})();</script>
</head>
<body class="<?= theme_body_class() ?>">

<a class="chaos-skip" href="#sh-content"><?= htmlspecialchars(chaos_t('Skip to the page'), ENT_QUOTES, 'UTF-8') ?></a>
<nav class="sh-nav" aria-label="<?= htmlspecialchars(chaos_t('Main menu'), ENT_QUOTES, 'UTF-8') ?>">
	<div class="sh-nav-frame">
		<?php theme_menu(); ?>
		<?php if (function_exists('chaos_lang_link')): ?><div class="chaos-nav-lang"><?= chaos_lang_link((string)($_SERVER['REQUEST_URI'] ?? '')) ?></div><?php endif; ?>
	</div>
</nav>

<header class="sh-header<?= $chaosHero !== '' ? ' sh-header--home' : '' ?>" id="sh-header">
	<?php if ($chaosHero !== ''): ?><canvas id="sh-canvas" aria-hidden="true"></canvas><?php endif; ?>
	<div class="sh-header-inner">
		<a href="./" class="sh-logo-link"><img src="<?= $voidLogo ?>" alt="<?= theme_title() ?>" class="sh-logo-img"></a>
		<?= $chaosHero ?>
		<div class="sh-header-side">
			<a class="chaos-online" href="onlinelist"><span class="sh-online-dot"></span> <strong><?= $chaosOnline ?></strong> <span><span class="chaos-online__of"><?= htmlspecialchars(trim(str_replace('online', '', chaos_t('players online'))), ENT_QUOTES, 'UTF-8') ?> </span>online</span></a>
			<?php if ($voidDiscord !== ''): ?><a class="chaos-btn chaos-btn--ghost" href="<?= htmlspecialchars($voidDiscord, ENT_QUOTES, 'UTF-8') ?>" target="_blank" rel="noopener"><?php theme_include('parts/discord-icon.php'); ?> Discord</a><?php endif; ?>
			<?php if ($chaosHero === ''): ?><a class="chaos-btn" href="downloads"><?= t('void.header.download') ?></a><?php endif; ?>
		</div>
	</div>
</header>

<div id="sh-content">
<div class="sh-page-wrap">

	<aside class="sh-sidebar sh-sidebar-left">
		<?php theme_sidebar(); ?>
	</aside>

	<main class="sh-main" role="main">
		<?php if ($voidIsAccount): ?>
			<?php
			$voidH = static function ($v): string { return htmlspecialchars((string)$v, ENT_QUOTES, 'UTF-8'); };
			$voidAccNav = array(
				'myaccount'      => array('fa-id-card-o',   t('nav.account')),
				'createcharacter'=> array('fa-plus-circle', t('account.create_character')),
				'changepassword' => array('fa-key',         t('account.change_password')),
				'settings'       => array('fa-cog',         t('settings.title')),
			);
			?>
			<div class="sh-panel void-acc-hero">
				<div class="sh-panel-body">
					<div class="void-acc-hero__id">
						<div class="void-acc-avatar"><?= $voidH(function_exists('mb_substr') ? mb_strtoupper(mb_substr($voidAccName, 0, 1, 'UTF-8'), 'UTF-8') : strtoupper(substr($voidAccName, 0, 1))) ?></div>
						<div>
							<div class="void-acc-name"><?= $voidH($voidAccName) ?> <span class="void-acc-tag">#<?= (int)$voidAccId ?></span></div>
							<div class="void-acc-badges">
								<span class="void-acc-badge<?= $voidIsStaff ? ' void-acc-badge--staff' : '' ?>"><?= $voidH($voidIsStaff ? t('void.user.staff') : t('void.user.member')) ?></span>
								<span class="void-acc-badge"><?= $voidAccPrem > 0 ? $voidH(t('acc.premium_days', ['days' => $voidAccPrem])) : $voidH(t('acc.free_account')) ?></span>
								<?php if ($voidAccSince !== null): ?><span class="void-acc-badge"><i class="fa fa-clock-o"></i> <?= (int)$voidAccSince ?>d</span><?php endif; ?>
							</div>
						</div>
					</div>
					<div class="void-acc-stats">
						<div class="void-acc-stat"><span><?= number_format($voidAccPts) ?></span><small><?= $voidH(t('common.points')) ?></small></div>
						<div class="void-acc-stat"><span><?= $voidAccPrem > 0 ? (int)$voidAccPrem : '&mdash;' ?></span><small><?= $voidH(t('void.user.member')) ?></small></div>
					</div>
				</div>
			</div>
			<div class="sh-tabs void-acc-tabs">
				<?php foreach ($voidAccNav as $vk => $vm): ?>
					<?php if (!is_file($vk . '.php')) continue; ?>
					<a href="<?= $voidH($vk) ?>" class="sh-tab-btn<?= $voidPage === $vk ? ' active' : '' ?>"><i class="fa <?= $voidH($vm[0]) ?>"></i> <?= $voidH($vm[1]) ?></a>
				<?php endforeach; ?>
				<a href="logout" class="sh-tab-btn void-acc-tabs__logout"><i class="fa fa-sign-out"></i> <?= $voidH(t('nav.logout')) ?></a>
			</div>
			<div class="bd-c void-acc-body">
				<?= $chaosBody ?>
			</div>
		<?php else: ?>
			<div class="bd-c">
				<?= $chaosBody ?>
			</div>
		<?php endif; ?>
	</main>

	<aside class="sh-sidebar sh-sidebar-right">
		<?php theme_include('parts/rankings.php'); ?>
	</aside>

</div>
</div>

<footer class="sh-footer">
	<div class="sh-footer-inner">
		<div class="sh-footer-brand">
			<div class="sh-footer-logo"><img src="<?= $voidLogo ?>" alt="<?= theme_title() ?>"></div>
			<?php if ($voidFooter !== ''): ?><p><?= chaos_t($voidFooter) ?></p><?php endif; ?>
		</div>
		<div class="sh-footer-col">
			<h4><?= t('void.footer.quick_links') ?></h4>
			<a href="register"><?= t('nav.register') ?></a>
			<a href="downloads"><?= t('void.header.download') ?></a>
			<a href="highscores"><?= t('nav.highscores') ?></a>
			<?php if ($voidDiscord !== ''): ?><a href="<?= htmlspecialchars($voidDiscord, ENT_QUOTES, 'UTF-8') ?>" target="_blank" rel="noopener"><?php theme_include('parts/discord-icon.php'); ?> Discord</a><?php endif; ?>
		</div>
		<div class="sh-footer-col">
			<h4><?= t('void.footer.information') ?></h4>
			<a href="serverinfo"><?= t('nav.serverinfo') ?></a>
			<a href="onlinelist"><?= t('nav.community') ?></a>
			<a href="credits"><?= t('void.footer.credits') ?></a>
		</div>
		<div class="sh-footer-clock">
			<h4><?= t('void.footer.server_time') ?></h4>
			<div class="sh-clock" id="sh-clock">00:00:00</div>
			<div class="sh-clock-date" id="sh-clock-date">-</div>
		</div>
	</div>
	<div class="sh-copyright">
		<?= t('void.footer.copyright', ['year' => date('Y'), 'site' => htmlspecialchars((string)($config['site_name'] ?? theme_title()), ENT_QUOTES, 'UTF-8')]) ?>
		&middot; <?= t('void.footer.powered_by') ?> <a href="credits">ZnoteX</a>
		&middot; <?= elapsedTime() ?>s
	</div>
</footer>

<script src="<?= theme_asset('js/jquery-2.2.4.min.js') ?>"></script>
<script src="<?= theme_asset('js/tether.min.js') ?>"></script>
<script src="<?= theme_asset('js/bootstrap.min.js') ?>"></script>
<script src="<?= theme_asset('js/shadow-particles.js') ?>" defer></script>
<script src="<?= theme_asset('js/shadow-cursor.js') ?>" defer></script>
<script>
(function(){
	var pt=document.documentElement.lang==='pt-BR';
	var d=pt?['dom','seg','ter','qua','qui','sex','sáb']:['Sun','Mon','Tue','Wed','Thu','Fri','Sat'],
	    m=pt?['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez']:['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
	function tick(){
		var n=new Date(Date.now()-3*3600*1000); // the game clock: UTC-3, read with getUTC*, never the visitor's zone
		var p=function(x){return String(x).padStart(2,'0');};
		var ct=document.getElementById('sh-clock'), cd=document.getElementById('sh-clock-date');
		if(ct) ct.textContent=p(n.getUTCHours())+':'+p(n.getUTCMinutes())+':'+p(n.getUTCSeconds());
		if(cd) cd.textContent=d[n.getUTCDay()]+', '+n.getUTCDate()+' '+m[n.getUTCMonth()]+' '+n.getUTCFullYear();
	}
	tick(); setInterval(tick,1000);
})();
(function(){
	function init(){
		var items=document.querySelectorAll('.sh-has-drop');
		if(!items.length) return;
		items.forEach(function(li){
			var link=li.querySelector(':scope > a');
			if(!link) return;
			link.addEventListener('click', function(e){
				e.preventDefault(); e.stopPropagation();
				var wasOpen=li.classList.contains('open');
				items.forEach(function(o){ o.classList.remove('open'); });
				if(!wasOpen) li.classList.add('open');
			});
		});
		document.addEventListener('click', function(e){
			if(!e.target.closest('.sh-has-drop')) items.forEach(function(o){ o.classList.remove('open'); });
		});
	}
	if(document.readyState!=='loading') init();
	else document.addEventListener('DOMContentLoaded', init);
})();
(function(){
	var de=document.documentElement;
	if(!de.classList.contains('sn-anim')) return;
	try{
		var items=[].slice.call(document.querySelectorAll('.sh-panel,.sh-feat,.sh-news-item'));
		if(!('IntersectionObserver' in window)){ items.forEach(function(e){ e.classList.add('sn-in'); }); return; }
		var io=new IntersectionObserver(function(en){
			en.forEach(function(x){ if(x.isIntersecting){ x.target.classList.add('sn-in'); io.unobserve(x.target); } });
		}, { rootMargin:'0px 0px -6% 0px', threshold:0.06 });
		items.forEach(function(e){ io.observe(e); });
		setTimeout(function(){ items.forEach(function(e){ e.classList.add('sn-in'); }); }, 1800);
	}catch(e){ de.classList.remove('sn-anim'); }
})();
</script>
</body>
</html>
