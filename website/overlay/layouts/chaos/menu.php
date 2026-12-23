<?php
/**
 * Top menu. Entries come from Admin Panel > Menus (theme_menu_items('main')); this file only renders them: the label
 * in the page's language (plugins/chaos/i18n_lib.php), icons in the drop-downs only.
 */
$chaosMenu = function_exists('theme_menu_items') ? theme_menu_items('main') : array();
if (!$chaosMenu) {
	$in = user_logged_in();
	foreach (array('index' => 'nav.home', 'register' => 'nav.register', 'downloads' => 'void.header.download', 'highscores' => 'nav.highscores', 'guilds' => 'nav.guilds', ($in ? 'myaccount' : 'login') => ($in ? 'nav.account' : 'nav.login')) as $file => $key) {
		$chaosMenu[] = array('label' => t($key), 'url' => $file . '.php', 'icon' => '', 'target' => '', 'children' => array());
	}
}
$chaosMenuH = static function ($v): string { return htmlspecialchars((string)$v, ENT_QUOTES, 'UTF-8'); };
$chaosMenuT = static function ($v) use ($chaosMenuH): string {
	return $chaosMenuH(function_exists('chaos_t') ? chaos_t(trim((string)$v)) : $v);
};
$chaosMenuTarget = static function (array $i) use ($chaosMenuH): string {
	return ($i['target'] ?? '') !== '' ? ' target="' . $chaosMenuH($i['target']) . '" rel="noopener"' : '';
};
// the entry of the open page: the same file, and for a plugin page the same p=
$chaosMenuHere = static function (string $url) use ($page_filename): bool {
	$path = preg_replace('/\.php$/', '', (string)parse_url($url, PHP_URL_PATH));
	parse_str((string)parse_url($url, PHP_URL_QUERY), $q);
	return $path !== '' && $path === (string)($page_filename ?? 'index') && (string)($q['p'] ?? '') === (string)($_GET['p'] ?? '');
};
?>
<ul class="sh-nav-list">
	<?php foreach ($chaosMenu as $item):
		$children = (array)($item['children'] ?? array());
		$active = $chaosMenuHere((string)$item['url']);
		foreach ($children as $child) { $active = $active || $chaosMenuHere((string)$child['url']); }
		$class = trim(($active ? 'active ' : '') . ($children ? 'sh-has-drop' : '')); ?>
		<li<?= $class !== '' ? ' class="' . $class . '"' : '' ?>>
			<a href="<?= $chaosMenuH($item['url'] !== '' ? $item['url'] : '#') ?>" class="sh-nav-btn"<?= $chaosMenuTarget($item) ?><?= $children ? ' aria-haspopup="true"' : '' ?>>
				<span class="sh-nav-btn-text"><?= $chaosMenuT($item['label']) ?><?php if ($children): ?> <i class="fa fa-angle-down" aria-hidden="true"></i><?php endif; ?></span>
			</a>
			<?php if ($children): ?>
				<ul class="sh-dropdown">
					<?php foreach ($children as $child): ?>
						<li><a href="<?= $chaosMenuH($child['url']) ?>"<?= $chaosMenuTarget($child) ?><?= $chaosMenuHere((string)$child['url']) ? ' aria-current="page"' : '' ?>><i class="fa fa-fw <?= $chaosMenuH($child['icon'] !== '' ? $child['icon'] : 'fa-angle-right') ?>" aria-hidden="true"></i> <?= $chaosMenuT($child['label']) ?></a></li>
					<?php endforeach; ?>
				</ul>
			<?php endif; ?>
		</li>
	<?php endforeach; ?>
</ul>
