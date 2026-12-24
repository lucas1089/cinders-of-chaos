<?php
/**
 * Refunds in one tap (O918; docs/PAYMENTS.md "Reembolso em um toque", website/README.md "Donations"). Used by the CLI
 * refund_cli.php, which chaos-ctl.sh pay-find / pay-refund run (the admin app's card Pagamentos (doações): Buscar doação,
 * Reembolsar).
 *
 *  - find(QUERY): the donation orders of an order id, an account number, a character name or a provider payment id:
 *    ids and values only (no e-mail, no payer data, no secret).
 *  - refund(ORDER, CENTS|null, ALREADY|null): gives money back through the provider's API (Mercado Pago POST /v1/payments/{id}/refunds,
 *    PayPal POST /v2/payments/captures/{id}/refund), with an idempotency key made of the order, the amount and what was
 *    refunded before. A part names what was refunded when the owner confirmed it (ALREADY) and is refused when that moved,
 *    so a repeated tap (the first answer was lost) never pays twice; a caller that does not name it (an older admin app)
 *    is refused once something was refunded. Refused too: an unknown order, an order not paid or credited, a chargeback,
 *    one refunded in full, an amount above what is left, a refund still under way, the mock provider on a live site.
 *    Then the order is fetched again at once (ChaosPayService::sync, the webhook's own path): the reversal is flagged
 *    and the game server takes the unspent coins back within seconds (shop_payments.lua, removeCoinsOnReversal).
 *    Coins already spent leave the balance at 0, never below.
 */

require_once __DIR__ . '/Provider.php';
require_once __DIR__ . '/Db.php';
require_once __DIR__ . '/Service.php';

final class ChaosPayRefund {
	/** Refusal codes (the first word chaos-ctl.sh and the admin app read) and their text. */
	public const REFUSALS = array(
		'unknown-order' => 'no donation order with that id',
		'no-charge' => 'the order has no payment at a provider',
		'not-paid' => 'only a paid or credited donation can be refunded',
		'charged-back' => 'the donation was charged back or disputed: the bank or the provider settles it',
		'fully-refunded' => 'the donation was already refunded in full',
		'bad-amount' => 'the amount must be a whole number of cents above zero',
		'amount-too-high' => 'the amount is above what is left to refund',
		// shown to the owner as they are (an installed older admin app prints the text of a code it does not know)
		'already-changed' => 'Já foram devolvidos %s deste pedido. Nada foi devolvido agora. Para devolver mais uma parte, busque a doação de novo ' .
			'e confirme (se o app não oferecer, atualize em Config > Atualização do app).',
		'refund-pending' => 'O provedor ainda processa um reembolso deste pedido. Nada foi devolvido agora. Tente de novo mais tarde.',
		'not-credited' => 'O jogo ainda não entregou as moedas deste pedido. Nada foi devolvido agora. Espere a entrega para devolver só uma ' .
			'parte, ou devolva tudo.',
		'mock-live' => 'the mock provider moves no money and is refused on a live site',
		'no-provider' => 'the provider of this order is off in payments.env',
		'provider-error' => 'the provider refused or could not be reached',
		'provider-refused' => 'the provider did not accept the refund',
		'mismatch' => 'the provider answer does not match the order',
	);

	private ChaosPayService $svc;
	private ChaosPayDb $db;
	private bool $mockAllowed;
	/** @var callable */
	private $log;

	public function __construct(ChaosPayService $svc, ChaosPayDb $db, bool $mockAllowed, ?callable $log = null) {
		$this->svc = $svc;
		$this->db = $db;
		$this->mockAllowed = $mockAllowed;
		$this->log = $log ?? static function (string $line): void { error_log('[chaos pay] ' . $line); };
	}

	/**
	 * The idempotency key of a refund (Mercado Pago X-Idempotency-Key, PayPal PayPal-Request-Id): from the order, the
	 * amount and what was refunded before, salted with the order's own token. Two calls at the same moment send the same key.
	 */
	public static function idempotencyKey(int $orderId, int $cents, int $already, string $token): string {
		return sprintf('coc-rf-%d-%d-%d-%s', $orderId, $cents, $already,
			substr(hash('sha256', $token . '|' . $orderId . '|' . $cents . '|' . $already), 0, 16));
	}

	/**
	 * The amount rules, pure: $row (status, amount_cents, reversal, reversal_cents), $state (the provider's fetch:
	 * status, refunded_cents, refund_pending), $cents (null = all that is left), $seen (what was refunded when the owner
	 * confirmed; null: the caller did not say, then a part goes only while nothing was refunded). Returns ['ok' => true, 'cents', 'already', 'left',
	 * 'full'] or ['ok' => false, 'error' => code].
	 */
	public static function plan(array $row, array $state, ?int $cents, ?int $seen = null): array {
		if (!in_array((string)$row['status'], array('paid', 'credited'), true)) {
			return array('ok' => false, 'error' => 'not-paid');
		}
		if (in_array((string)($row['reversal'] ?? ''), array('charged_back', 'disputed'), true)
				|| in_array((string)($state['status'] ?? ''), array('charged_back', 'disputed'), true)) {
			return array('ok' => false, 'error' => 'charged-back');
		}
		if (!empty($state['refund_pending'])) {
			return array('ok' => false, 'error' => 'refund-pending');
		}
		if (!in_array((string)($state['status'] ?? ''), array('approved', 'refunded'), true)) {
			return array('ok' => false, 'error' => 'not-paid');
		}
		$amount = (int)$row['amount_cents'];
		$already = max(0, (int)($state['refunded_cents'] ?? 0),
			(string)($row['reversal'] ?? '') === 'refunded' ? (int)($row['reversal_cents'] ?? 0) : 0);
		if (($state['status'] ?? '') === 'refunded' && $already === 0) {
			$already = $amount; // a refund without an amount is a whole refund
		}
		$left = $amount - $already;
		if ($left <= 0) {
			return array('ok' => false, 'error' => 'fully-refunded');
		}
		$moved = $seen !== null ? $seen !== $already : ($cents !== null && $already > 0);
		if ($cents === null) {
			$cents = $left;
		}
		if ($cents <= 0) {
			return array('ok' => false, 'error' => 'bad-amount');
		}
		if ($cents > $left) {
			return array('ok' => false, 'error' => 'amount-too-high', 'left' => $left);
		}
		if ($moved) {
			return array('ok' => false, 'error' => 'already-changed', 'already' => $already, 'left' => $left);
		}
		if ((string)$row['status'] === 'paid' && $cents < $amount) {
			// any refund before the game server credits closes the order (ChaosPayService::apply): a part would cost every coin
			return array('ok' => false, 'error' => 'not-credited');
		}
		return array('ok' => true, 'cents' => $cents, 'already' => $already, 'left' => $left,
			'full' => $already === 0 && $cents === $amount);
	}

	private const COLUMNS = 'o.id, o.account_id, o.pack_key, o.status, o.created, o.coins, o.bonus, o.first_bonus, p.method, p.token, ' .
		'p.amount_cents, p.currency, p.psp, p.psp_id, p.psp_ref, p.paid_at, p.reversal, p.reversal_cents, p.reversal_done, p.reversal_coins';

	private function order(int $orderId): ?array {
		$r = $this->db->rows('SELECT ' . self::COLUMNS . ' FROM chaos_coin_orders o JOIN chaos_coin_payments p ON p.order_id = o.id WHERE o.id = ?',
			array($orderId));
		return $r[0] ?? null;
	}

	/** The account's Chaos Coins now (chaos_shop_coins), null when the table cannot be read. */
	private function balance(int $accountId): ?int {
		try {
			$r = $this->db->rows('SELECT coins FROM chaos_shop_coins WHERE account_id = ?', array($accountId));
			return (int)($r[0]['coins'] ?? 0);
		} catch (Throwable $e) {
			return null;
		}
	}

	/** A search word fits: an id, a character name or a provider id (letters, digits, space . _ -), 1 to 64 long. */
	public static function queryOk(string $q): bool {
		return (bool)preg_match('/^[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}$/', $q);
	}

	/** The orders of a search word, newest first (at most $limit), as find lines' fields. */
	public function find(string $query, int $limit = 20): array {
		$q = trim($query);
		if (!self::queryOk($q)) {
			return array();
		}
		$where = array('p.psp_id = ?', 'p.psp_ref = ?', 'p.token = ?');
		$args = array($q, $q, $q);
		if (ctype_digit($q) && strlen($q) <= 10) {
			$where[] = 'o.id = ?';
			$where[] = 'o.account_id = ?';
			$args[] = (int)$q;
			$args[] = (int)$q;
		}
		$accounts = array();
		try {
			foreach ($this->db->rows('SELECT account_id FROM players WHERE LOWER(name) = LOWER(?)', array($q)) as $p) {
				$accounts[] = (int)$p['account_id'];
			}
		} catch (Throwable $e) {
			// no players table (tests of another schema): the other ways still work
		}
		foreach (array_unique($accounts) as $a) {
			$where[] = 'o.account_id = ?';
			$args[] = $a;
		}
		$rows = $this->db->rows('SELECT ' . self::COLUMNS . ' FROM chaos_coin_orders o JOIN chaos_coin_payments p ON p.order_id = o.id WHERE ' .
			implode(' OR ', $where) . ' ORDER BY o.id DESC LIMIT ' . max(1, min(50, $limit)), $args);
		$out = array();
		$balances = array();
		foreach ($rows as $r) {
			$acc = (int)$r['account_id'];
			if (!array_key_exists($acc, $balances)) {
				$balances[$acc] = $this->balance($acc);
			}
			$out[] = self::view($r, $balances[$acc]);
		}
		return $out;
	}

	/** The fields of one order (ids and values only). $balance: the account's coins now, null when unknown. */
	public static function view(array $r, ?int $balance): array {
		$credited = (int)$r['coins'] + (int)$r['bonus'] + (int)$r['first_bonus'];
		$taken = (int)$r['reversal_coins'];
		$holds = '-';
		if ($r['status'] === 'credited') {
			$holds = $balance === null ? '?' : ($balance >= max(0, $credited - $taken) ? 'yes' : 'no');
		}
		return array(
			'order' => (int)$r['id'],
			'date' => gmdate('Y-m-d\TH:i\Z', (int)$r['created']),
			'account' => (int)$r['account_id'],
			'provider' => (string)$r['psp'] !== '' ? (string)$r['psp'] : '-',
			'method' => (string)$r['method'],
			'pack' => (string)$r['pack_key'],
			'amount_cents' => (int)$r['amount_cents'],
			'currency' => (string)$r['currency'],
			'status' => (string)$r['status'],
			'coins' => $credited,
			'taken' => $taken,
			'refunded_cents' => (int)$r['reversal_cents'],
			'reversal' => (string)$r['reversal'] !== '' ? (string)$r['reversal'] : '-',
			'balance' => $balance === null ? '?' : (string)$balance,
			'holds' => $holds,
			'psp_id' => (string)$r['psp_id'] !== '' ? (string)$r['psp_id'] : '-',
		);
	}

	/** One line of key=value words (no value holds a space). */
	public static function line(array $fields): string {
		$out = array();
		foreach ($fields as $k => $v) {
			$v = preg_replace('/[^A-Za-z0-9._:+?-]/', '_', (string)$v);
			$out[] = $k . '=' . ($v === '' ? '-' : $v);
		}
		return implode(' ', $out);
	}

	private function refused(string $code, array $extra = array()): array {
		return array('ok' => false, 'error' => $code, 'text' => self::REFUSALS[$code] ?? $code) + $extra;
	}

	/**
	 * Refunds $cents of an order (null: all that is left); $seen: what was refunded when the owner confirmed (plan). Returns ['ok' => true, 'order', 'provider', 'refund_id',
	 * 'refund_status', 'cents', 'currency', 'refunded_total', 'left', 'sync'] or ['ok' => false, 'error', 'text'].
	 */
	public function refund(int $orderId, ?int $cents, ?int $seen = null): array {
		$row = $orderId > 0 ? $this->order($orderId) : null;
		if (!$row) {
			return $this->refused('unknown-order');
		}
		if (!in_array((string)$row['status'], array('paid', 'credited'), true)) {
			return $this->refused('not-paid', array('status' => (string)$row['status']));
		}
		if ((string)$row['psp_id'] === '' || (string)$row['psp'] === '') {
			return $this->refused('no-charge');
		}
		if (strpos((string)$row['psp'], 'mock') === 0 && !$this->mockAllowed) {
			return $this->refused('mock-live');
		}
		if ($cents !== null && $cents <= 0) {
			return $this->refused('bad-amount');
		}
		$provider = $this->svc->providerByName((string)$row['psp']);
		if (!$provider instanceof ChaosPayRefunder) {
			return $this->refused('no-provider');
		}
		try {
			$state = $provider->fetch($row);
		} catch (Throwable $e) {
			($this->log)("refund of order $orderId: fetch failed (" . substr($e->getMessage(), 0, 160) . ')');
			return $this->refused('provider-error', array('detail' => substr($e->getMessage(), 0, 160)));
		}
		if ((string)$state['psp_id'] !== (string)$row['psp_id'] || (string)$state['reference'] !== (string)$row['token']) {
			return $this->refused('mismatch');
		}
		if ($state['psp_ref'] !== '' && (string)$row['psp_ref'] === '') {
			$row['psp_ref'] = (string)$state['psp_ref'];
		}
		$plan = self::plan($row, $state, $cents, $seen);
		if (!$plan['ok'] && $plan['error'] === 'already-changed') {
			// a refund made elsewhere, or one whose answer was lost: the order is brought up to date, so the next search shows it
			$this->svc->sync($orderId);
			return array('text' => sprintf(self::REFUSALS['already-changed'], ChaosPayService::money($plan['already'], (string)$row['currency'])))
				+ $this->refused('already-changed', array('already' => $plan['already'], 'left' => $plan['left']));
		}
		if (!$plan['ok']) {
			return $this->refused($plan['error'], isset($plan['left']) ? array('left' => (int)$plan['left']) : array());
		}
		$key = self::idempotencyKey($orderId, $plan['cents'], $plan['already'], (string)$row['token']);
		try {
			$res = $provider->refund($row, $plan['cents'], $plan['full'], $key);
		} catch (Throwable $e) {
			($this->log)("refund of order $orderId: refused by " . $row['psp'] . ' (' . substr($e->getMessage(), 0, 160) . ')');
			return $this->refused('provider-error', array('detail' => substr($e->getMessage(), 0, 160)));
		}
		if (in_array($res['status'], array('rejected', 'cancelled', 'failed'), true)) {
			($this->log)("refund of order $orderId: " . $row['psp'] . ' answered ' . $res['status']);
			return $this->refused('provider-refused', array('refund_status' => $res['status']));
		}
		($this->log)(sprintf('order %d: refund of %s sent (%s %s, %s)', $orderId, ChaosPayService::money($plan['cents'], (string)$row['currency']),
			$row['psp'], $res['refund_id'], $res['status']));
		// the webhook's own path at once: the reversal is flagged and the game server takes the unspent coins back
		$sync = $this->svc->sync($orderId);
		return array('ok' => true, 'order' => $orderId, 'provider' => (string)$row['psp'], 'refund_id' => (string)$res['refund_id'],
			'refund_status' => (string)$res['status'] !== '' ? (string)$res['status'] : '-', 'cents' => $plan['cents'],
			'currency' => (string)$row['currency'], 'refunded_total' => $plan['already'] + $plan['cents'],
			'left' => $plan['left'] - $plan['cents'], 'sync' => $sync);
	}
}
