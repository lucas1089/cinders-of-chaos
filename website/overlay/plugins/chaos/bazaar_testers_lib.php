<?php
/**
 * Closed test mode of the Character Bazaar (O815, server/README.md "Bots use the Character Bazaar and auctions (O815)"): the tester bots
 * (server/tools/testers.py, tester_auction.py) list a throwaway tester character, bid on it from other tester accounts, end the auction
 * early and settle it, through the same ChaosBazaar class the page and the worker use. The bots cannot log in to the website, so
 * bazaar_testers.php runs this on the server as a php CLI, like bazaar_worker.php.
 *
 * Every request is refused unless
 *   - the closed switch is on (the game server's data/chaos_testers_closed holds the word "on", testers_core.lua K.parseClosed), and
 *   - every account it names is a tester account: a "tstbot" + 10 hex digits account whose every character is a "Tester Xxx" with the
 *     tester storage 7102900 = 1 (testers.py cleanup_targets, the same three marks), and every character it names is such a character.
 * A tester listing is never in ChaosBazaar::open() (the public page) and never posted to Discord (discord_lib.php scanBazaar); a player
 * account never bids on one (ChaosBazaar::bid without the gate). The actions: state, list, bid, shorten, settle, cancel.
 */

if (!function_exists('chaos_bazaar_testers_run')) {

require_once __DIR__ . '/bazaar_lib.php';

function chaos_bazaar_tester_flag(string $text): bool {
	return preg_match('/^\s*([A-Za-z]+)\s*$/', $text, $m) === 1 && strtolower($m[1]) === 'on';
}

function chaos_bazaar_tester_account_name(string $name): bool {
	return preg_match('/^tstbot[0-9a-f]{10}$/', $name) === 1;
}

/** Tester marks of the database: accounts and characters by name. */
final class ChaosBazaarTesters {
	public const STORAGE = 7102900;   // Chaos.storage.tester (chaos_constants.lua), tester_core.py TESTER_STORAGE
	private ChaosPayDb $db;

	public function __construct(ChaosPayDb $db) { $this->db = $db; }

	/** account id of a tester account name, 0 when the name or any character on it is not a tester's */
	public function account(string $name): int {
		if (!chaos_bazaar_tester_account_name($name)) {
			return 0;
		}
		$r = $this->db->rows('SELECT `id` FROM `accounts` WHERE `name` = ?;', [$name]);
		if (!$r) {
			return 0;
		}
		$id = (int)$r[0]['id'];
		return $this->accountIdOk($id) ? $id : 0;
	}

	public function accountIdOk(int $id): bool {
		$a = $this->db->rows('SELECT `name` FROM `accounts` WHERE `id` = ?;', [$id]);
		if (!$a || !chaos_bazaar_tester_account_name((string)$a[0]['name'])) {
			return false;
		}
		foreach ($this->db->rows('SELECT `id`, `name` FROM `players` WHERE `account_id` = ?;', [$id]) as $p) {
			if (!$this->marked((int)$p['id'], (string)$p['name'])) {
				return false;
			}
		}
		return true;
	}

	private function marked(int $playerId, string $name): bool {
		if (!ChaosBazaar::isTesterName($name)) {
			return false;
		}
		$s = $this->db->rows('SELECT `value` FROM `player_storage` WHERE `player_id` = ? AND `key` = ?;', [$playerId, self::STORAGE]);
		return $s && (int)$s[0]['value'] === 1;
	}

	/** [id, account id] of a marked tester character on a tester account, or null */
	public function player(string $name): ?array {
		if (!ChaosBazaar::isTesterName($name)) {
			return null;
		}
		$r = $this->db->rows('SELECT `id`, `account_id` FROM `players` WHERE `name` = ?;', [$name]);
		if (!$r || !$this->marked((int)$r[0]['id'], $name) || !$this->accountIdOk((int)$r[0]['account_id'])) {
			return null;
		}
		return array((int)$r[0]['id'], (int)$r[0]['account_id']);
	}
}

/**
 * One request of the bots: $req = ['action' => ..., ...]. $closed: the switch. Returns the answer (JSON for the CLI).
 * Names, never ids, come in: an id of a player's row cannot be named.
 */
function chaos_bazaar_testers_run(ChaosBazaar $bz, ChaosPayDb $db, bool $closed, array $req): array {
	$t = new ChaosBazaarTesters($db);
	$action = (string)($req['action'] ?? '');
	if (!$closed) {
		return array('ok' => false, 'refused' => 'closed test mode is off (data/chaos_testers_closed)');
	}
	if (empty($bz->config()['enabled'])) {
		return array('ok' => false, 'refused' => 'the Character Bazaar is closed (bazaar_config.lua enabled = false, O868)');
	}
	$bz->setTesterGate(function (int $a, int $b) use ($t): bool {
		return $t->accountIdOk($a) && $t->accountIdOk($b);
	});
	$acc = function (string $key) use ($req, $t): int {
		return $t->account((string)($req[$key] ?? ''));
	};
	// a listing the run may touch: of a tester character, sold by a tester account
	$listing = function () use ($req, $bz, $t): ?array {
		$l = $bz->listing((int)($req['listing'] ?? 0));
		if (!$l || !ChaosBazaar::isTesterName((string)$l['player_name']) || !$t->accountIdOk((int)$l['seller_account_id'])) {
			return null;
		}
		return $l;
	};
	try {
		return chaos_bazaar_testers_action($bz, $db, $t, $action, $req, $acc, $listing);
	} finally {
		$bz->setTesterGate(null); // the gate holds for this request only
	}
}

function chaos_bazaar_testers_action(ChaosBazaar $bz, ChaosPayDb $db, ChaosBazaarTesters $t, string $action, array $req, callable $acc,
		callable $listing): array {
	switch ($action) {
		case 'state':
			$out = array('ok' => true, 'coins' => array(), 'players' => array());
			foreach ((array)($req['accounts'] ?? array()) as $name) {
				$id = $t->account((string)$name);
				if ($id === 0) {
					return array('ok' => false, 'refused' => 'not a tester account: ' . substr((string)$name, 0, 40));
				}
				$out['coins'][(string)$name] = $bz->coins($id);
			}
			foreach ((array)($req['players'] ?? array()) as $name) {
				$p = $t->player((string)$name);
				if ($p === null) {
					return array('ok' => false, 'refused' => 'not a tester character: ' . substr((string)$name, 0, 40));
				}
				$an = $db->rows('SELECT `name` FROM `accounts` WHERE `id` = ?;', [$p[1]]);
				$on = $db->rows('SELECT `player_id` FROM `players_online` WHERE `player_id` = ?;', [$p[0]]);
				$out['players'][(string)$name] = array('id' => $p[0], 'account' => (string)($an[0]['name'] ?? ''), 'online' => (bool)$on);
			}
			if (isset($req['listing'])) {
				$l = $listing();
				if ($l === null) {
					return array('ok' => false, 'refused' => 'not a tester listing');
				}
				$out['listing'] = array('id' => (int)$l['id'], 'status' => (string)$l['status'], 'min_price' => (int)$l['min_price'],
					'current_bid' => (int)$l['current_bid'], 'bids' => (int)$l['bids'], 'fee_pct' => (int)$l['fee_pct'], 'fee' => (int)$l['fee'],
					'ends_in' => (int)$l['ends_at'] - time(), 'seller' => (int)$l['seller_account_id'], 'bidder' => (int)$l['bidder_account_id'],
					'reason' => (string)$l['reason'], 'min_next' => $bz->minNextBid($l));
				$e =$db->rows('SELECT SUM(`escrow`) AS `e` FROM `chaos_bazaar_bids` WHERE `listing_id` = ?;', [(int)$l['id']]);
				$out['escrow'] = (int)($e[0]['e'] ?? 0);
				$out['log'] = array();
				foreach ($db->rows('SELECT `action` FROM `chaos_bazaar_log` WHERE `listing_id` = ? ORDER BY `id`;', [(int)$l['id']]) as $r) {
					$out['log'][] = (string)$r['action'];
				}
				$out['public'] = in_array((int)$l['id'], array_map(function ($r) { return (int)$r['id']; }, $bz->open(200)), true);
			}
			return $out;
		case 'list':
			$seller = $acc('seller');
			$p = $t->player((string)($req['player'] ?? ''));
			if ($seller === 0 || $p === null || $p[1] !== $seller) {
				return array('ok' => false, 'refused' => 'the seller and the character must be a tester account and its tester character');
			}
			[$ok, $text, $id] = $bz->listCharacter($seller, $p[0], (int)($req['min'] ?? 0), (int)($req['buyout'] ?? 0), (int)($req['days'] ?? 1));
			return array('ok' => $ok, 'text' => $text, 'id' => $id);
		case 'bid':
			$bidder = $acc('bidder');
			$l = $listing();
			if ($bidder === 0 || $l === null) {
				return array('ok' => false, 'refused' => 'the bidder must be a tester account and the listing a tester listing');
			}
			[$ok, $text] = $bz->bid($bidder, (int)$l['id'], (int)($req['amount'] ?? 0), 'tester');
			return array('ok' => $ok, 'text' => $text);
		case 'shorten':
			$l = $listing();
			return $l === null ? array('ok' => false, 'refused' => 'not a tester listing') : array('ok' => $bz->shortenForTest((int)$l['id']));
		case 'settle':
			$l = $listing();
			return $l === null ? array('ok' => false, 'refused' => 'not a tester listing') : array('ok' => $bz->settle((int)$l['id']));
		case 'cancel':
			$seller = $acc('seller');
			$l = $listing();
			if ($seller === 0 || $l === null) {
				return array('ok' => false, 'refused' => 'the seller must be a tester account and the listing a tester listing');
			}
			[$ok, $text] = $bz->cancel((int)$l['id'], $seller, false);
			return array('ok' => $ok, 'text' => $text);
	}
	return array('ok' => false, 'refused' => 'unknown action');
}

} // function_exists guard
