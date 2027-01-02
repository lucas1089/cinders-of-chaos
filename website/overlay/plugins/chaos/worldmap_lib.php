<?php
/**
 * The public world map (pages/worldmap.php, O1351; website/README.md "World map (O1351)"). Two files, read only:
 *   - worldmap/worldmap_data.json (in the repository, website/tools/gen_worldmap_data.py): the switch, the names and lines of the places;
 *   - data/chaos_worldmap.json of the game server (server/tools/gen_public_map.py, chaos-ctl.sh worldmap-build): where the tiles
 *     are and where each place stands in the installed world.
 * A place is shown only when the first file names it: whatever else stood in the second would not reach the page. No database, no
 * account, no player, and never the staff's bot map (its pointer, its folder or its endpoint).
 */

if (!function_exists('chaos_worldmap_data')) {

require_once __DIR__ . '/map_lib.php';
require_once __DIR__ . '/i18n_lib.php';

define('CHAOS_WORLDMAP_KINDS', array('city', 'hunt', 'dungeon', 'boss', 'npc', 'portal'));

/** The generated names; switched off when the file is missing or broken. */
function chaos_worldmap_data(?string $file = null): array {
	$file = $file ?? __DIR__ . '/worldmap/worldmap_data.json';
	$d = is_file($file) ? json_decode((string)file_get_contents($file), true) : null;
	return array(
		'enabled' => is_array($d) && ($d['enabled'] ?? false) === true,
		'regions' => is_array($d['regions'] ?? null) ? $d['regions'] : array(),
		'places' => is_array($d['places'] ?? null) ? $d['places'] : array(),
	);
}

/** [x, y, z] of whole numbers on the map, or null. */
function chaos_worldmap_ints($v, int $n): ?array {
	if (!is_array($v) || count($v) !== $n) {
		return null;
	}
	foreach ($v as $i) {
		if (!is_int($i) || $i < 0 || $i > 65535) {
			return null;
		}
	}
	return array_values($v);
}

/**
 * What the page shows in $lang: map (the tile build or null), regions [{id, name, box?}] and places [{id, kind, name, line, level?,
 * city?, at?}]. An NPC has one row a city. Without a map the places have no position; an NPC then has one row.
 */
function chaos_worldmap_view(array $data, ?array $raw, string $lang): array {
	$map = chaos_map_pointer($raw);
	if ($map !== null && !$map['floors']) {
		$map = null;
	}
	$at = array();
	foreach ($map !== null && is_array($raw['places'] ?? null) ? $raw['places'] : array() as $ref => $pos) {
		$pos = chaos_worldmap_ints($pos, 3);
		if ($pos !== null) {
			$at[(string)$ref] = $pos;
		}
	}
	$regions = array();
	foreach ($data['regions'] as $r) {
		$box = $map !== null ? chaos_worldmap_ints($raw['regions'][$r['id']] ?? null, 5) : null;
		if ($box !== null) {
			$regions[] = array('id' => $r['id'], 'name' => chaos_bi($r['name'], $lang), 'box' => $box);
		}
	}
	$cities = array();
	foreach ($data['places'] as $p) {
		if ($p['kind'] === 'city') {
			$cities[explode('.', $p['id'], 2)[1]] = chaos_bi($p['name'], $lang);
		}
	}
	$places = array();
	foreach ($data['places'] as $p) {
		if (!in_array($p['kind'], CHAOS_WORLDMAP_KINDS, true)) {
			continue;
		}
		$row = array('id' => $p['id'], 'kind' => $p['kind'], 'name' => chaos_bi($p['name'], $lang), 'line' => chaos_bi($p['line'], $lang));
		if (isset($p['level'])) {
			$row['level'] = $p['level'];
		}
		if ($p['kind'] === 'npc' && $map !== null) {
			foreach ($cities as $city => $name) {
				$ref = $p['id'] . '@' . $city;
				if (isset($at[$ref])) {
					$places[] = array('id' => $ref, 'city' => $name, 'at' => $at[$ref]) + $row;
				}
			}
			continue;
		}
		if ($map !== null) {
			if (!isset($at[$p['id']])) {
				continue; // not in the installed world
			}
			$row['at'] = $at[$p['id']];
		}
		$places[] = $row;
	}
	return array('map' => $map, 'regions' => $regions, 'places' => $places);
}

}
