<?php
/**
 * The public calendar (pages/calendar.php, website/README.md "Calendar"): betas, wipe, launch, the seasons, the other
 * cycles, the patch note cadence and the wipe rules. The data is calendar/calendar_data.json, written by
 * website/tools/gen_calendar_data.py from the game server's files (season_config.lua and others), so the page cannot
 * drift from them. Times are server time, UTC-3 (no daylight saving). What is undecided shows as "a definir". While the launch
 * date is open (launch_config.lua, O463) the wipe, the launch, the Founder Pack sale, Season 1, PvP season 1, the Tower season and
 * Season 2 carry `soon: true` and no date: the page lists them as "Coming soon" ("Em breve"), never with a made-up date.
 */

if (!function_exists('chaos_calendar_data')) {

/** The generated data; empty lists when the file is missing or broken. */
function chaos_calendar_data(?string $file = null): array {
	$file = $file ?? __DIR__ . '/calendar/calendar_data.json';
	$text = is_file($file) ? file_get_contents($file) : false;
	$json = $text === false ? null : json_decode((string)$text, true);
	$out = array('events' => array(), 'seasons' => array(), 'cycles' => array(), 'nextSeason' => array(), 'patchnotes' => array(), 'wipe' => array(), 'open' => array(), 'launch' => array('open' => true, 'at' => null), 'miniEvents' => array());
	if (!is_array($json)) {
		return $out;
	}
	foreach (array_keys($out) as $k) {
		if (is_array($json[$k] ?? null)) {
			$out[$k] = $json[$k];
		}
	}
	return $out;
}

function chaos_calendar_dt(string $iso): ?DateTimeImmutable {
	try {
		return new DateTimeImmutable($iso);
	} catch (Throwable $e) {
		return null;
	}
}

/**
 * "20/11/2026 15:00 (UTC-3)" in Portuguese, "20 Nov 2026, 15:00 (UTC-3)" in English; the time is left out when !$hasTime.
 * An empty or missing date is not shown as a date: it reads "Em breve" / "Coming soon" (the launch is open, O463).
 */
function chaos_calendar_fmt(string $iso, ?string $lang = null, bool $hasTime = true): string {
	$lang = $lang ?? chaos_lang();
	$dt = $iso === '' ? null : chaos_calendar_dt($iso);
	if ($dt === null) {
		return $lang === 'pt-BR' ? 'Em breve' : 'Coming soon';
	}
	if ($lang === 'pt-BR') {
		return $dt->format($hasTime ? 'd/m/Y H:i' : 'd/m/Y') . ($hasTime ? ' (UTC-3)' : '');
	}
	return $dt->format($hasTime ? 'j M Y, H:i' : 'j M Y') . ($hasTime ? ' (UTC-3)' : '');
}

/**
 * The view of the data at the time $now (unix): the next event, each season with its state and what to show
 * (dates known, or "to be set" with the proposal), and for every cycle its running or next window.
 * A season with startsAtLaunch false and firstSeason true has no fixed dates yet.
 */
function chaos_calendar_view(array $data, int $now): array {
	$next = null;
	foreach ($data['events'] as $e) {
		$dt = empty($e['start']) ? null : chaos_calendar_dt((string)$e['start']);
		if ($dt !== null && $dt->getTimestamp() > $now && $next === null) {
			$next = $e;
		}
	}
	$seasons = array();
	foreach ($data['seasons'] as $s) {
		$soon = !empty($s['soon']); // no date yet: the launch is open
		$known = !$soon && (!empty($s['startsAtLaunch']) || empty($s['firstSeason']));
		$a = empty($s['start']) ? null : chaos_calendar_dt((string)$s['start']);
		$b = empty($s['finish']) ? null : chaos_calendar_dt((string)$s['finish']);
		$state = $soon ? 'soon' : 'tbd';
		if ($known && $a !== null && $b !== null) {
			$state = $now < $a->getTimestamp() ? 'coming' : ($now < $b->getTimestamp() ? 'running' : 'ended');
		}
		$seasons[] = array('season' => $s, 'known' => $known, 'soon' => $soon, 'state' => $state);
	}
	$cycles = array();
	foreach ($data['cycles'] as $c) {
		$show = null;
		foreach ($c['windows'] ?? array() as $w) {
			$end = chaos_calendar_dt((string)$w['end']);
			if ($end !== null && $end->getTimestamp() > $now) {
				$start = chaos_calendar_dt((string)$w['start']);
				$show = array('window' => $w, 'running' => $start !== null && $start->getTimestamp() <= $now);
				break;
			}
		}
		$cycles[] = array('cycle' => $c, 'show' => $show, 'soon' => !empty($c['soon']));
	}
	return array('next' => $next, 'seasons' => $seasons, 'cycles' => $cycles);
}

/**
 * The next $n scheduled mini-events (O829) after $now (unix) by the server's own rule (minievents_core.lua): slot i
 * (from 1) of Brasilia day d (days since 1970-01-01 there, UTC-3, no daylight saving) runs
 * rotation[(d x count(slots) + i - 1) % count(rotation)]. Each: {at (unix), iso, kind, name, minutes, text, running}.
 * An event that started less than its length ago is still listed (running). Empty when the schedule is off or missing.
 */
function chaos_calendar_minievents(array $mini, int $now, int $n = 6): array {
	$slots = array();
	foreach ($mini['slots'] ?? array() as $s) {
		if (preg_match('/^(\d\d):(\d\d)$/', (string)$s, $m)) {
			$slots[] = (int)$m[1] * 60 + (int)$m[2];
		}
	}
	sort($slots);
	$rot = array_values($mini['rotation'] ?? array());
	$kinds = array();
	foreach ($mini['kinds'] ?? array() as $k) {
		$kinds[(string)$k['id']] = $k;
	}
	if (empty($mini['enabled']) || !$slots || !$rot) {
		return array();
	}
	$off = (int)round((float)($mini['utcOffsetHours'] ?? -3) * 3600);
	$day = intdiv($now + $off - (($now + $off) % 86400 + 86400) % 86400, 86400);
	$out = array();
	$tz = new DateTimeZone(sprintf('%+03d:00', intdiv($off, 3600)));
	for ($d = $day - 1; $d <= $day + 3 && count($out) < $n; $d++) {
		foreach ($slots as $i => $minute) {
			$kind = $rot[($d * count($slots) + $i) % count($rot)];
			$k = $kinds[$kind] ?? null;
			if ($k === null) {
				continue;
			}
			$at = $d * 86400 + $minute * 60 - $off;
			$ends = $at + (int)$k['minutes'] * 60;
			if ($ends <= $now || count($out) >= $n) {
				continue;
			}
			$iso = (new DateTimeImmutable('@' . $at))->setTimezone($tz)->format('Y-m-d\TH:i:sP');
			$out[] = array('at' => $at, 'iso' => $iso, 'kind' => $kind, 'name' => (string)$k['name'], 'minutes' => (int)$k['minutes'],
				'text' => $k['text'] ?? '', 'running' => $at <= $now);
		}
	}
	return $out;
}

}
