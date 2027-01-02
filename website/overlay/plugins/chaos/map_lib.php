<?php
/**
 * What the two maps of the site share: the staff's bot map (botmap_lib.php, O727) and the public world map (worldmap_lib.php,
 * O1351). The checked pointer of a tile build (server/tools/gen_bot_map_tiles.py) and the tags of Leaflet.
 */

if (!function_exists('chaos_map_pointer')) {

// Leaflet 1.9.4 from cdnjs, the sha512 of the files as cdnjs publishes them (api.cdnjs.com/libraries/leaflet/1.9.4?fields=sri)
define('CHAOS_LEAFLET', 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/');

function chaos_leaflet_css(): string {
	return '<link rel="stylesheet" href="' . CHAOS_LEAFLET . 'leaflet.min.css" integrity="sha512-h9FcoyWjHcOcmEVkxOfTLnmZFWIH0iZhZT1H2TbOq55xssQGEJHEaIm+PgoUaZbRvQTNTluNOEfb1ZRy6D3BOw==" crossorigin="anonymous" referrerpolicy="no-referrer">';
}

function chaos_leaflet_js(): string {
	return '<script src="' . CHAOS_LEAFLET . 'leaflet.min.js" integrity="sha512-puJW3E/qXDqYp9IfhAI54BJEaWIfloJ7JWs7OeD5i6ruC9JZL1gERT1wjtwXFlh7CjE7ZJ+/vcRZRkIYIb6p4g==" crossorigin="anonymous" referrerpolicy="no-referrer"></script>';
}

/** The file of a pointer in the game server's data folder as an array, or null. */
function chaos_map_pointer_raw(string $file): ?array {
	$text = chaos_read_server_file($file);
	$d = $text === '' ? null : json_decode($text, true);
	return is_array($d) ? $d : null;
}

/** A tile build's pointer, checked: the url is a plain relative path, the numbers are numbers. null when it is no map. */
function chaos_map_pointer(?array $d): ?array {
	if (!is_array($d) || ($d['v'] ?? 0) !== 1 || !isset($d['url']) || !is_string($d['url'])
		|| !preg_match('#^[A-Za-z0-9._/-]{1,200}$#', $d['url']) || strpos($d['url'], '..') !== false || $d['url'][0] === '/') {
		return null;
	}
	$origin = $d['origin'] ?? null;
	$bbox = $d['bbox'] ?? null;
	if (!is_array($origin) || count($origin) !== 2 || !is_int($origin[0]) || !is_int($origin[1])
		|| !is_array($bbox) || count($bbox) !== 4 || !isset($d['span0'], $d['maxZoom']) || !is_int($d['span0']) || !is_int($d['maxZoom'])
		|| $d['span0'] < 32 || $d['maxZoom'] < 0 || $d['maxZoom'] > 8) {
		return null;
	}
	$floors = array();
	foreach (is_array($d['floors'] ?? null) ? $d['floors'] : array() as $f) {
		if (is_array($f) && is_int($f['z'] ?? null) && $f['z'] >= 0 && $f['z'] <= 15) {
			$floors[] = array('z' => $f['z'], 'tiles' => (int)($f['tiles'] ?? 0));
		}
	}
	return array(
		'url' => $d['url'], 'tile' => 256, 'minZoom' => 0, 'maxZoom' => $d['maxZoom'], 'span0' => $d['span0'],
		'origin' => array((int)$origin[0], (int)$origin[1]), 'bbox' => array_map('intval', array_values($bbox)),
		'floors' => $floors, 'built' => (int)($d['built'] ?? 0),
	);
}

}
