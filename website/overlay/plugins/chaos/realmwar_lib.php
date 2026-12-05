<?php
/**
 * Realm War on the website (read only, O864 phase 6): the running week's score of Heaven and Hell and the top 10 of each
 * Frontier zone. The game server writes the tables (server/data/scripts/chaos/realmwar.lua, server/sql/chaos_realmwar.sql);
 * this file only reads them:
 *   chaos_realmwar_points  a character's war week: side, points, points per zone ("3:120,5:40"), the tester flag
 *   chaos_realmwar_weeks   one row per settled week: the winner (last week's loser scores x(1 + loserBonus))
 * The war ships off: while realmwar_config.lua (the server data folder, config chaos.server_data) does not say
 * `enabled = true`, the state is closed and no table is read. Tester bots never count: the tester flag of the row and
 * the tester storage of the character (chaos_tester_sql) both keep them off, the same rule as the in-game score.
 * Used by page?plugin=chaos&p=realmwar (pages/realmwar.php). Every query is a prepared statement; every value printed
 * goes through chaos_h().
 */

if (!function_exists('chaos_realmwar_state')) {

/** The war switch of the server's realmwar_config.lua: true only for `enabled = true` (a missing file is off). */
function chaos_realmwar_open(): bool {
	$text = chaos_read_server_file('scripts/chaos/realmwar_config.lua');
	if ($text === '' || !preg_match('/^\s*enabled\s*=\s*(true|false)\b/m', $text, $m)) {
		return false;
	}
	return $m[1] === 'true';
}

/** The loser bonus of realmwar_config.lua (0.10 when the file does not say). */
function chaos_realmwar_loser_bonus(): float {
	$text = chaos_read_server_file('scripts/chaos/realmwar_config.lua');
	if ($text !== '' && preg_match('/^\s*loserBonus\s*=\s*([0-9.]+)/m', $text, $m)) {
		return (float)$m[1];
	}
	return 0.10;
}

/** The 9 zone names in their order (realmwar_frontier_config.lua `zones`); zone N when the file is not there. */
function chaos_realmwar_zone_names(): array {
	$out = array();
	$text = chaos_read_server_file('scripts/chaos/realmwar_frontier_config.lua');
	if ($text !== '' && preg_match_all('/\{\s*id\s*=\s*"([a-z_]+)"\s*,\s*name\s*=\s*"([^"]+)"/', $text, $m)) {
		foreach ($m[2] as $i => $name) {
			$out[$i + 1] = $name;
		}
	}
	for ($i = 1; $i <= 9; $i++) {
		if (!isset($out[$i])) {
			$out[$i] = 'Zone ' . $i;
		}
	}
	return $out;
}

/** "3:120,5:40" -> [3 => 120, 5 => 40] (zones 1..9, positive points only). */
function chaos_realmwar_zones_decode(string $s): array {
	$out = array();
	foreach (explode(',', $s) as $part) {
		if (preg_match('/^\s*(\d+)\s*:\s*(\d+)\s*$/', $part, $m)) {
			$z = (int)$m[1];
			$p = (int)$m[2];
			if ($z >= 1 && $z <= 9 && $p > 0) {
				$out[$z] = ($out[$z] ?? 0) + $p;
			}
		}
	}
	return $out;
}

/** The weekly score as realmwar_core.lua K.score: points per active player, x(1 + bonus) for last week's loser. */
function chaos_realmwar_score(array $totals, string $loser, float $bonus): array {
	$out = array();
	foreach (array('sky', 'hell') as $s) {
		$pts = (int)($totals[$s]['points'] ?? 0);
		$act = (int)($totals[$s]['active'] ?? 0);
		$b = $s === $loser ? $bonus : 0.0;
		$avg = $act > 0 ? $pts / $act * (1 + $b) : 0.0;
		$out[$s] = array('points' => $pts, 'active' => $act, 'avg' => round($avg, 1), 'raw' => $avg, 'bonus' => (int)round($b * 100));
	}
	$out['leader'] = $out['sky']['raw'] > $out['hell']['raw'] ? 'sky' : ($out['hell']['raw'] > $out['sky']['raw'] ? 'hell' : '');
	return $out;
}

/**
 * The board at time $now: ['open' => bool, 'ok' => bool (tables there), 'week' => key, 'score' => K.score shape,
 * 'zones' => [zone => ['name', 'rows' => [[name, side, points]]]]]. Closed: nothing read.
 */
function chaos_realmwar_state(int $now, int $top = 10): array {
	$out = array('open' => false, 'ok' => false, 'week' => 0, 'score' => null, 'zones' => array());
	if (!chaos_realmwar_open()) {
		return $out;
	}
	$out['open'] = true;
	if (!chaos_table_exists('chaos_realmwar_points')) {
		return $out;
	}
	$out['ok'] = true;
	$top = max(1, min(25, $top));
	$week = chaos_week_key($now, 6);
	$out['week'] = $week;
	$notTester = chaos_tester_sql('`p`');
	$totals = array();
	foreach (chaos_rows('SELECT `r`.`side` AS `side`, SUM(`r`.`points`) AS `pts`, COUNT(*) AS `n` FROM `chaos_realmwar_points` `r` '
		. 'JOIN `players` `p` ON `p`.`id` = `r`.`player_id` WHERE `r`.`week` = ? AND `r`.`points` > 0 AND `r`.`tester` = 0'
		. $notTester . ' GROUP BY `r`.`side`;', array($week)) as $t) {
		$totals[(string)$t['side']] = array('points' => (int)$t['pts'], 'active' => (int)$t['n']);
	}
	$loser = '';
	if (chaos_table_exists('chaos_realmwar_weeks')) {
		$last = chaos_rows('SELECT `winner` FROM `chaos_realmwar_weeks` WHERE `week` < ? ORDER BY `week` DESC LIMIT 1;', array($week));
		$w = $last ? (string)$last[0]['winner'] : '';
		$loser = $w === 'sky' ? 'hell' : ($w === 'hell' ? 'sky' : '');
	}
	$out['score'] = chaos_realmwar_score($totals, $loser, chaos_realmwar_loser_bonus());
	$names = chaos_realmwar_zone_names();
	$per = array();
	foreach (chaos_rows('SELECT `p`.`name` AS `name`, `r`.`side` AS `side`, `r`.`zones` AS `zones` FROM `chaos_realmwar_points` `r` '
		. 'JOIN `players` `p` ON `p`.`id` = `r`.`player_id` WHERE `r`.`week` = ? AND `r`.`points` > 0 AND `r`.`tester` = 0'
		. $notTester . ';', array($week)) as $r) {
		foreach (chaos_realmwar_zones_decode((string)$r['zones']) as $z => $p) {
			$per[$z][] = array('name' => (string)$r['name'], 'side' => (string)$r['side'], 'points' => $p);
		}
	}
	foreach ($names as $z => $name) {
		$rows = $per[$z] ?? array();
		usort($rows, static function (array $a, array $b): int {
			return $b['points'] <=> $a['points'] ?: strcmp($a['name'], $b['name']);
		});
		$out['zones'][$z] = array('name' => $name, 'rows' => array_slice($rows, 0, $top));
	}
	return $out;
}

/** The side as the game names it. */
function chaos_realmwar_side_name(string $side): string {
	return $side === 'sky' ? 'Heaven' : ($side === 'hell' ? 'Hell' : 'no side');
}

/** The score box and the zone tables of the page; '' when closed or without tables. */
function chaos_realmwar_html(array $state): string {
	if (empty($state['open']) || empty($state['ok'])) {
		return '';
	}
	$sc = $state['score'];
	$h = '<h2 class="chaos-subheading">This week (from ' . chaos_h(chaos_week_label((int)$state['week'])) . ')</h2>';
	$h .= '<table class="chaos-table chaos-realmwar-score"><thead><tr><th>Side</th><th class="num">Points</th><th class="num">Active</th>'
		. '<th class="num">Score</th></tr></thead><tbody>';
	foreach (array('sky', 'hell') as $s) {
		$row = $sc[$s];
		$bonus = $row['bonus'] > 0 ? ' <span class="chaos-muted">(+' . (int)$row['bonus'] . '% last week\'s loser)</span>' : '';
		$lead = $sc['leader'] === $s ? ' <span class="chaos-gold">leads</span>' : '';
		$h .= '<tr><td>' . chaos_h(chaos_realmwar_side_name($s)) . $lead . '</td><td class="num">' . chaos_h(number_format((int)$row['points']))
			. '</td><td class="num">' . (int)$row['active'] . '</td><td class="num chaos-gold">' . chaos_h(number_format((float)$row['avg'], 1))
			. $bonus . '</td></tr>';
	}
	$h .= '</tbody></table>';
	foreach ($state['zones'] as $z => $zone) {
		$h .= '<h2 class="chaos-subheading">' . chaos_h($zone['name']) . '</h2>';
		if (!$zone['rows']) {
			$h .= '<p class="chaos-empty">No points in this zone yet this week.</p>';
			continue;
		}
		$h .= '<table class="chaos-table chaos-realmwar-zone"><thead><tr><th class="num">#</th><th>Character</th><th>Side</th>'
			. '<th class="num">Zone points</th></tr></thead><tbody>';
		foreach ($zone['rows'] as $i => $r) {
			$h .= '<tr><td class="num">' . ($i + 1) . '</td><td><a href="characterprofile?name=' . rawurlencode($r['name']) . '">'
				. chaos_h($r['name']) . '</a></td><td>' . chaos_h(chaos_realmwar_side_name($r['side'])) . '</td><td class="num">'
				. chaos_h(number_format((int)$r['points'])) . '</td></tr>';
		}
		$h .= '</tbody></table>';
	}
	return $h;
}

}
