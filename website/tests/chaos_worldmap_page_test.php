<?php
// php website/tests/chaos_worldmap_page_test.php : the public world map (plugins/chaos/worldmap_lib.php, pages/worldmap.php, O1351): what the
// page takes from the server's pointer and what it refuses, the page with a map, without one and switched off, in both languages, and that
// nothing of the staff's bot map, of a player or of a place not in the committed list reaches it. php-cli only, no database.
require __DIR__ . '/chaos_pages_helper.php';
$failed = 0;
function check(bool $ok, string $what): void {
	global $failed;
	if (!$ok) {
		$failed++;
		echo "FAIL: $what\n";
	}
}
$plugin = CHAOS_TEST_REPO . '/website/overlay/plugins/chaos';
$tmp = sys_get_temp_dir() . '/chaos_worldmap_' . getmypid();
mkdir($tmp);
register_shutdown_function(static function () use ($tmp) {
	array_map('unlink', glob($tmp . '/*') ?: array());
	@rmdir($tmp);
});
$config = array('chaos' => array('server_data' => $tmp));
$GLOBALS['config'] = $config;
require $plugin . '/lib.php';
require $plugin . '/worldmap_lib.php';

$pointer = array('v' => 1, 'url' => 'worldmap-0123456789ab', 'maxZoom' => 4, 'span0' => 512, 'origin' => array(40000, 40000), 'bbox' => array(40000, 40014, 44662, 42327),
	'floors' => array(array('z' => 7, 'tiles' => 5)), 'built' => 1, 'regions' => array('terra' => array(40000, 41101, 41412, 42327, 7), 'limbo' => array(1, 1, 2, 2, 7), 'ceu' => array('x')),
	'places' => array('city.brenmoor' => array(40166, 41340, 7), 'city.ostenvale' => array(40700, 41500, 7), 'hunt.campos_de_varn' => array(40350, 41738, 7),
		'npc.cassian-auric@ostenvale' => array(40710, 41510, 7), 'npc.cassian-auric@limbo' => array(1, 1, 7), 'boss.trono_sem_rosto' => array(42500, 41000, 8),
		'tale.clue' => array(40001, 41200, 7), 'city.o_mirante' => array('a', 1, 2), 'city.ultimo_farol' => array(-4, 1, 2)));
$data = chaos_worldmap_data();
check($data['enabled'] && count($data['places']) > 80 && count($data['regions']) === 4, 'the committed data');

$v = chaos_worldmap_view($data, $pointer, 'pt-BR');
check(array_column($v['places'], 'id') === array('city.brenmoor', 'city.ostenvale', 'hunt.campos_de_varn', 'npc.cassian-auric@ostenvale'), 'only known places with a good position: ' . implode(' ', array_column($v['places'], 'id')));
check($v['places'][2]['name'] === 'Campos de Varn' && $v['places'][2]['level'] === array(15, 35) && $v['places'][2]['at'] === array(40350, 41738, 7), 'a hunt in Portuguese');
check($v['places'][3]['city'] === 'Ostenvale' && $v['places'][3]['name'] === 'Cassian Auric', 'an NPC and the city');
check(array_column($v['regions'], 'id') === array('terra'), 'only known regions with a good box');
check(chaos_worldmap_view($data, $pointer, 'en')['places'][2]['name'] === "Varn's Fields", 'the English name');
foreach (array('url' => '../x', 'v' => 2, 'origin' => array(1), 'span0' => 1, 'floors' => array()) as $k => $bad) {
	$b = chaos_worldmap_view($data, array($k => $bad) + $pointer, 'en');
	check($b['map'] === null && count($b['places']) === count($data['places']) && !isset($b['places'][0]['at']), "a bad $k is no map: the whole list without positions");
}
check(chaos_worldmap_view($data, null, 'en')['map'] === null, 'no pointer: no map');
$off = chaos_worldmap_data($tmp . '/none.json');
check($off['enabled'] === false && $off['places'] === array(), 'a missing data file is off');

function render(string $lang, string $server, string $file = ''): string {
	$code = '$config = array("chaos" => array("server_data" => ' . var_export($server, true) . ')); $GLOBALS["config"] = $config; $_GET = array("l" => ' . var_export($lang, true) . ');'
		. ($file !== '' ? '$GLOBALS["chaos_worldmap_file"] = ' . var_export($file, true) . ';' : '')
		. 'ob_start(); error_reporting(E_ALL); ini_set("display_errors", "1"); require ' . var_export(CHAOS_TEST_REPO . '/website/overlay/plugins/chaos/lib.php', true) . ';'
		. 'include ' . var_export(CHAOS_TEST_REPO . '/website/overlay/plugins/chaos/pages/worldmap.php', true) . '; echo ob_get_clean();';
	return (string)shell_exec(escapeshellarg(PHP_BINARY) . ' -r ' . escapeshellarg($code) . ' 2>&1');
}
$none = render('pt-BR', $tmp);
check(strpos($none, 'id="chaos-wm-nomap"') !== false && strpos($none, 'O mapa ainda está sendo desenhado') !== false && strpos($none, 'leaflet') === false, 'no tiles yet: said kindly, no map script');
check(strpos($none, 'Campos de Varn') !== false && strpos($none, 'href="#m=') === false, 'no tiles yet: the list is there, without links');

file_put_contents($tmp . '/chaos_worldmap.json', json_encode($pointer));
file_put_contents($tmp . '/chaos_botmap.json', json_encode(array('url' => 'botmap-secret') + $pointer));
$pt = render('pt-BR', $tmp);
$en = render('en', $tmp);
foreach (array('pt' => $pt, 'en' => $en) as $l => $html) {
	check(strpos($html, 'Warning') === false && strpos($html, 'Notice') === false && strpos($html, 'Fatal') === false, "$l: no PHP message");
	check(substr_count($html, 'integrity="sha512-') === 2 && strpos($html, 'chaos-botmap-core.js') !== false && strpos($html, 'href="#m=npc.cassian-auric@ostenvale"') !== false, "$l: the map, its scripts and a link a place");
	foreach (array('botmap-secret', 'chaos_botmap.php', 'Tester', 'trono_sem_rosto', 'tale.clue', 'Caelith', 'limbo', $tmp) as $secret) {
		check(strpos($html, $secret) === false, "$l: '$secret' is not on the page");
	}
	check(preg_match('#<script type="application/json" id="chaos-wm-data">(.*?)</script>#s', $html, $m) === 1 && count(json_decode($m[1], true)['places'] ?? array()) === 4, "$l: the data block is whole JSON");
	check(chaos_no_dashes($html), "$l: no long dash");
}
check(strpos($pt, 'Mapa do mundo') !== false && strpos($pt, 'Caçadas') !== false && strpos($pt, 'missão') === false && strpos($en, 'Hunt for levels 15 to 35. Act I.') !== false, 'both languages');

file_put_contents($tmp . '/off.json', json_encode(array('enabled' => false) + json_decode((string)file_get_contents($plugin . '/worldmap/worldmap_data.json'), true)));
$html = render('en', $tmp, $tmp . '/off.json');
check(strpos($html, 'closed for now') !== false && strpos($html, 'Brenmoor') === false && strpos($html, 'worldmap-0123') === false, 'switched off: only the note');

foreach (array('setup/chaos_setup.php' => "'page?plugin=chaos&p=worldmap'", 'setup/write_seo_files.php' => "'worldmap' =>", 'overlay/plugins/chaos/seo_lib.php' => "'page_chaos_worldmap' =>",
	'overlay/.htaccess' => '^(worldmap|botmap)-') as $f => $has) {
	check(strpos((string)file_get_contents(CHAOS_TEST_REPO . '/website/' . $f), $has) !== false, "$f knows the page");
}
echo 'chaos_worldmap_page_test: ' . ($failed ? "$failed FAILED" : 'OK') . "\n";
exit($failed ? 1 : 0);
