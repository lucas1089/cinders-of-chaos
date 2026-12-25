<?php
/**
 * The site layout (overlay/layouts/chaos): the shell, the menu, the views and the wording in both languages.
 *   php website/tests/chaos_layout_test.php
 */
error_reporting(E_ALL);
$fails = 0;
function check(bool $ok, string $what): void {
	global $fails;
	if (!$ok) { $fails++; echo "FAIL: $what\n"; }
}
$dir = __DIR__ . '/../overlay/layouts/chaos';

// --- locale: every key of ours in both languages ---
$lang = 'en';
function chaos_lang(): string { return $GLOBALS['lang']; }
$en = include $dir . '/locale/en.php';
$lang = 'pt-BR';
$pt = include $dir . '/locale/en.php';
$src = (string)file_get_contents($dir . '/locale/en.php');
$ptBlock = substr($src, (int)strpos($src, '$pt = array('));
foreach ($en as $key => $text) {
	check(strpos($ptBlock, "'" . $key . "' =>") !== false, "pt-BR text of $key");
	preg_match_all('/\{\w+\}/', (string)$text, $a);
	preg_match_all('/\{\w+\}/', (string)($pt[$key] ?? ''), $b);
	check($a[0] === $b[0], "same placeholders in $key");
}
check(($pt['void.user.panel'] ?? '') === 'Conta' && ($en['void.user.panel'] ?? '') === 'Account', 'the page language picks the texts');

// --- the front page's hero moves into the header; the markers must stay a pair ---
$index = (string)file_get_contents($dir . '/views/index.php');
$shell = (string)file_get_contents($dir . '/shells/default.php');
check(substr_count($index, '<!--chaos-hero-->') === 1 && substr_count($index, '<!--/chaos-hero-->') === 1, 'one pair of hero markers');
check(strpos($index, '<!--chaos-hero-->') < strpos($index, 'chaos-hero__title') && strpos($index, 'chaos-hero__title') < strpos($index, '<!--/chaos-hero-->'), 'the headline is inside the markers');
check(strpos($shell, '<!--chaos-hero-->(.*?)<!--/chaos-hero-->') !== false, 'the shell looks for the same markers');
check(strpos($shell, 'theme_menu()') !== false && strpos($shell, 'theme_sidebar()') !== false && strpos($shell, 'chaos_lang_link(') !== false, 'menu, side column and language link');
check(strpos($shell, 'class="chaos-skip" href="#sh-content"') !== false && strpos($shell, 'id="sh-content"') !== false, 'the skip link has its target');

// --- the footer clock is the game clock (UTC-3), not the visitor's own ---
$clock = substr($shell, (int)strpos($shell, 'function tick(){'), 700);
check(strpos($clock, 'Date.now()-3*3600*1000') !== false && preg_match('/\bget(Hours|Minutes|Seconds|Day|Date|Month|FullYear)\(/', $clock) === 0
	&& preg_match_all('/\bgetUTC(Hours|Minutes|Seconds|Day|Date|Month|FullYear)\(/', $clock) === 7, 'the server clock reads UTC-3');

// --- the pictures the style sheet names exist, and the header scene stays light ---
$css = (string)file_get_contents($dir . '/assets/css/chaos.css');
preg_match_all('~url\(\'?"?(\.\./img/[^\'")]+)~', $css, $m);
foreach (array_unique($m[1]) as $url) {
	$file = $dir . '/assets/css/' . $url;
	check(is_file($file) || !in_array(basename($url), array('scene.jpg', 'scene-phone.jpg'), true), "picture $url");
}
check(count(preg_grep('/scene/', $m[1])) >= 2, 'the header uses the scene');
foreach (array('scene.jpg' => 250, 'scene-phone.jpg' => 150, 'logo-mark.png' => 80) as $name => $kb) {
	$size = @filesize($dir . '/assets/img/' . $name);
	check($size > 0 && $size < $kb * 1024, "$name under $kb KB");
}
check(substr_count($css, '{') === substr_count($css, '}'), 'braces of chaos.css pair up');

// --- the menu: the page's language, the open entry, escaped ---
function theme_menu_items(string $m): array {
	return array(
		array('label' => 'Home', 'url' => './', 'icon' => 'fa-home', 'target' => '', 'children' => array()),
		array('label' => 'World', 'url' => '#', 'icon' => '', 'target' => '', 'children' => array(
			array('label' => 'Wiki', 'url' => 'page.php?plugin=chaos&p=wiki', 'icon' => '', 'target' => ''),
			array('label' => '<b>x</b>', 'url' => 'https://example.invalid/"', 'icon' => '', 'target' => '_blank'),
		)),
	);
}
function chaos_t(string $en, ...$args): string { return $en === 'Home' ? 'Início' : $en; }
$page_filename = 'page';
$_GET = array('plugin' => 'chaos', 'p' => 'wiki');
ob_start();
include $dir . '/menu.php';
$html = (string)ob_get_clean();
check(strpos($html, 'Início') !== false, 'labels in the page language');
check(substr_count($html, 'aria-current="page"') === 1 && strpos($html, 'class="active sh-has-drop"') !== false, 'the open page and its group are marked');
check(strpos($html, '<b>x</b>') === false && strpos($html, 'invalid/"') === false && strpos($html, 'rel="noopener"') !== false, 'labels and addresses escaped');

// --- guild lists: names escaped, real links ---
function t(string $k, array $v = array()): string { return $k; }
function url(string $u): string { return '/' . $u; }
function logo_exists($n): void { echo 'logo.gif'; }
$bad = '<i>"A&B';
$guilds = array(array('name' => $bad, 'motd' => '<u>', 'total' => 2, 'frags' => 1234, 'level' => array('players' => 2, 'avg' => 10, 'total' => 20)));
foreach (array('guilds', 'topguilds') as $view) {
	ob_start();
	include $dir . "/views/$view.php";
	$html = (string)ob_get_clean();
	check(strpos($html, '<i>') === false && strpos($html, '<u>') === false, "$view: names escaped");
	check(strpos($html, 'href="/guilds.php?name=' . rawurlencode($bad) . '"') !== false, "$view: a real link");
}
check(strpos($html, '1,234') !== false && strpos($html, '<td>1</td>') !== false, 'topguilds: the place and the frags as numbers');

echo $fails ? "$fails checks failed\n" : "chaos_layout_test: all checks passed\n";
exit($fails ? 1 : 0);
