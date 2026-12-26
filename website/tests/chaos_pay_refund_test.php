<?php
// php website/tests/chaos_pay_refund_test.php : refunds in one tap (O918, plugins/chaos/pay/Refund.php) against an
// in-memory SQLite database and a fake HTTP transport; no network, no credentials. Covers the amount rules (whole, part,
// what is left, above it, zero), every refusal (unknown order, not paid, chargeback, refunded in full, mock on a live
// site, provider off), the idempotency key, the Mercado Pago and PayPal refund requests, the re-check right after (the
// reversal flagged for the game server), the search by order, account, character name and provider id, and that no
// secret or e-mail ever shows in the output or the log.
$GLOBALS['config'] = array('chaos' => array('server_data' => __DIR__ . '/../../server/data'));
require __DIR__ . '/../overlay/plugins/chaos/lib.php';
require __DIR__ . '/../overlay/plugins/chaos/pay/bootstrap.php';
require __DIR__ . '/chaos_pay_test_db.php';

$failed = 0;
function check(bool $ok, string $what): void {
	global $failed;
	if (!$ok) {
		$failed++;
		echo "FAIL: $what\n";
	}
}

final class RefundHttp {
	public array $requests = array();
	public array $answers = array();
	public function __invoke(string $method, string $url, array $headers, ?string $body): array {
		$this->requests[] = array('method' => $method, 'url' => $url, 'headers' => $headers, 'body' => $body);
		foreach ($this->answers as $i => $a) {
			if ($a[0] === $method && strpos($url, $a[1]) !== false) {
				if (empty($a[3])) {
					unset($this->answers[$i]);
				}
				return array($a[2][0], json_encode($a[2][1]));
			}
		}
		return array(500, '{"message":"no fake answer"}');
	}
	public function on(string $method, string $part, int $code, $body, bool $keep = false): void {
		array_unshift($this->answers, array($method, $part, array($code, $body), $keep));
	}
	public function header(array $req, string $name): string {
		foreach ($req['headers'] as $h) {
			if (stripos($h, $name . ':') === 0) {
				return trim(substr($h, strlen($name) + 1));
			}
		}
		return '';
	}
	public function find(string $method, string $part): array {
		foreach (array_reverse($this->requests) as $r) {
			if ($r['method'] === $method && strpos($r['url'], $part) !== false) {
				return $r;
			}
		}
		return array();
	}
	public function count(string $method, string $part): int {
		$n = 0;
		foreach ($this->requests as $r) {
			$n += ($r['method'] === $method && strpos($r['url'], $part) !== false) ? 1 : 0;
		}
		return $n;
	}
}

$now = 1800000000;
$clock = static function () use (&$now) { return $now; };
$logs = array();
$logger = static function (string $l) use (&$logs) { $logs[] = $l; };
$packs = chaos_pay_packs();
$pay = chaos_pay_config();
$MP_TOKEN = 'APP_USR-9999888877776666-120712-deadbeefdeadbeefdeadbeefdeadbeef-424242';
$PP_ID = 'PayPalClientIdSecretLooking0123456789';
$PP_SECRET = 'PayPalSecretValue0123456789abcdefABCDEF';

$db = chaos_pay_test_db();
$pdo = $db->pdo();
$pdo->exec("CREATE TABLE players (id INTEGER PRIMARY KEY, name TEXT NOT NULL, account_id INT NOT NULL)");
$pdo->exec("CREATE TABLE chaos_shop_coins (account_id INT PRIMARY KEY, coins INT NOT NULL DEFAULT 0)");
$pdo->exec("INSERT INTO players (id, name, account_id) VALUES (1, 'Ash Walker', 77), (2, 'Other', 78)");
$pdo->exec("INSERT INTO chaos_shop_coins (account_id, coins) VALUES (77, 300)");

/** A credited (or $status) order paid through $psp, written as the flow leaves it. */
function add_order(ChaosPayDb $db, int $id, int $account, string $method, string $psp, string $pspId, string $pspRef, int $cents,
		string $currency, string $status = 'credited', int $created = 1799990000): string {
	$token = sprintf('coc-%d-%d-%06x', $account, $created, $id);
	$db->exec("INSERT INTO chaos_coin_orders (id, account_id, pack_key, provider, provider_ref, status, coins, bonus, first_bonus, created) " .
		"VALUES (?, ?, 'coins500', ?, ?, ?, 500, 25, 500, ?)", array($id, $account, $method, $token, $status, $created));
	$db->exec('INSERT INTO chaos_coin_payments (order_id, method, token, amount_cents, currency, psp, psp_id, psp_ref, paid_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
		array($id, $method, $token, $cents, $currency, $psp, $pspId, $pspRef, $created + 60));
	return $token;
}
function prow(ChaosPayDb $db, int $id): array {
	return $db->rows('SELECT o.*, p.* FROM chaos_coin_orders o JOIN chaos_coin_payments p ON p.order_id = o.id WHERE o.id = ?', array($id))[0] ?? array();
}

$http = new RefundHttp();
$mp = new ChaosPayMercadoPago($MP_TOKEN, 'whsecret', '', 0, $http, $clock);
$pp = new ChaosPayPayPal($PP_ID, $PP_SECRET, 'WH-1', 'live', 'DONATION', '', $http, $clock);
$svc = new ChaosPayService($db, array('pix' => $mp, 'paypal' => $pp), $packs, $pay, array('site_url' => 'https://site.example.invalid'), $clock, $logger);
$ref = new ChaosPayRefund($svc, $db, false, $logger);

// ------------------------------------------------------------------ the amount rules, pure
$row = array('status' => 'credited', 'amount_cents' => 4990, 'reversal' => '', 'reversal_cents' => 0);
$ok = ChaosPayRefund::plan($row, array('status' => 'approved', 'refunded_cents' => 0), null);
check($ok['ok'] && $ok['cents'] === 4990 && $ok['full'] && $ok['already'] === 0, 'no amount: the whole donation, a full refund');
$p = ChaosPayRefund::plan($row, array('status' => 'approved', 'refunded_cents' => 0), 1000);
check($p['ok'] && $p['cents'] === 1000 && !$p['full'] && $p['left'] === 4990, 'a part');
$p = ChaosPayRefund::plan($row, array('status' => 'approved', 'refunded_cents' => 0), 4990);
check($p['ok'] && $p['full'], 'the whole amount typed is a full refund');
$p = ChaosPayRefund::plan($row, array('status' => 'refunded', 'refunded_cents' => 1000), null);
check($p['ok'] && $p['cents'] === 3990 && !$p['full'] && $p['already'] === 1000, 'what is left after a part');
$p = ChaosPayRefund::plan($row, array('status' => 'refunded', 'refunded_cents' => 1000), 3991);
check(!$p['ok'] && $p['error'] === 'amount-too-high' && $p['left'] === 3990, 'above what is left refused');
$p = ChaosPayRefund::plan($row, array('status' => 'approved', 'refunded_cents' => 0), 4991);
check(!$p['ok'] && $p['error'] === 'amount-too-high', 'above the donation refused');
check(ChaosPayRefund::plan($row, array('status' => 'approved', 'refunded_cents' => 0), 0)['error'] === 'bad-amount', 'zero refused');
// a part names what was refunded before when the owner confirmed it
$one = array('status' => 'refunded', 'refunded_cents' => 990);
$p = ChaosPayRefund::plan($row, $one, 990, 0);
check(!$p['ok'] && $p['error'] === 'already-changed' && $p['already'] === 990 && $p['left'] === 4000, 'a repeated part refused: ' . json_encode($p));
check((ChaosPayRefund::plan($row, $one, 990)['error'] ?? '') === 'already-changed', 'a part that does not say what it saw, after another part: refused');
$p = ChaosPayRefund::plan($row, $one, 990, 990);
check($p['ok'] && $p['already'] === 990 && $p['cents'] === 990, 'a deliberate second equal part goes');
check((ChaosPayRefund::plan($row, array('status' => 'approved', 'refunded_cents' => 0), 990, 990)['error'] ?? '') === 'already-changed', 'more seen than refunded: refused');
check(ChaosPayRefund::plan($row, array('status' => 'approved', 'refunded_cents' => 0), 990, 0)['ok'], 'a first part that saw nothing refunded');
check(ChaosPayRefund::plan($row, $one, null)['ok'] && !ChaosPayRefund::plan($row, $one, null, 0)['ok'], 'all that is left: checked only when it says what it saw');
check(ChaosPayRefund::plan($row, array('refund_pending' => true) + $one, 990, 990)['error'] === 'refund-pending', 'a refund under way: wait for it');
check(ChaosPayRefund::plan($row, array('status' => 'refunded', 'refunded_cents' => 4990), null)['error'] === 'fully-refunded', 'refunded in full');
check(ChaosPayRefund::plan($row, array('status' => 'refunded', 'refunded_cents' => 0), null)['error'] === 'fully-refunded', 'refunded without an amount = whole');
check(ChaosPayRefund::plan(array('reversal' => 'refunded', 'reversal_cents' => 4990) + $row, array('status' => 'approved', 'refunded_cents' => 0), null)['error']
	=== 'fully-refunded', 'the row knows a whole refund the provider does not show yet');
check(ChaosPayRefund::plan(array('reversal' => 'charged_back') + $row, array('status' => 'approved'), null)['error'] === 'charged-back', 'chargeback refused');
check(ChaosPayRefund::plan($row, array('status' => 'disputed'), null)['error'] === 'charged-back', 'dispute refused');
check(ChaosPayRefund::plan(array('status' => 'open') + $row, array('status' => 'approved'), null)['error'] === 'not-paid', 'open order refused');
check(ChaosPayRefund::plan($row, array('status' => 'pending'), null)['error'] === 'not-paid', 'provider not approved refused');
check(ChaosPayRefund::plan(array('status' => 'paid') + $row, array('status' => 'approved', 'refunded_cents' => 0), null)['ok'], 'paid, not credited yet: allowed');
check(ChaosPayRefund::plan(array('status' => 'paid') + $row, array('status' => 'approved', 'refunded_cents' => 0), 990, 0)['ok'],
	'a part before the coins are given: allowed, the game credits and takes the part back (O1169)');

// ------------------------------------------------------------------ the idempotency key
$k1 = ChaosPayRefund::idempotencyKey(12, 990, 0, 'coc-77-1-abc');
check($k1 === ChaosPayRefund::idempotencyKey(12, 990, 0, 'coc-77-1-abc'), 'same order and amount: same key');
check($k1 !== ChaosPayRefund::idempotencyKey(12, 991, 0, 'coc-77-1-abc'), 'another amount: another key');
check($k1 !== ChaosPayRefund::idempotencyKey(13, 990, 0, 'coc-77-1-abc'), 'another order: another key');
check($k1 !== ChaosPayRefund::idempotencyKey(12, 990, 990, 'coc-77-1-abc'), 'a second part of the same size after the first: another key');
check(strpos($k1, 'coc-rf-12-990-0-') === 0 && strlen($k1) <= 64 && preg_match('/^[a-z0-9-]+$/', $k1), 'key shape (fits both providers): ' . $k1);

// ------------------------------------------------------------------ Mercado Pago: full refund, then refusals
$tok1 = add_order($db, 101, 77, 'pix', 'mercadopago', '123456789', '', 4990, 'BRL');
$mpPayment = static function (string $status, float $refunded) use ($tok1): array {
	return array('id' => 123456789, 'status' => $status, 'status_detail' => '', 'transaction_amount' => 49.90, 'currency_id' => 'BRL',
		'external_reference' => $tok1, 'payment_method_id' => 'pix', 'transaction_amount_refunded' => $refunded,
		'payer' => array('email' => 'payer@example.invalid', 'identification' => array('type' => 'CPF', 'number' => '12345678909')));
};
$http->on('GET', '/v1/payments/123456789', 200, $mpPayment('approved', 0));
$http->on('POST', '/v1/payments/123456789/refunds', 201, array('id' => 9001, 'payment_id' => 123456789, 'amount' => 49.90, 'status' => 'approved'));
$http->on('GET', '/v1/payments/123456789', 200, $mpPayment('refunded', 49.90), true);
// in call order: the plan's fetch sees "approved", the refund, then the re-check sees "refunded"
$http->answers = array_reverse($http->answers);
$res = $ref->refund(101, null);
check($res['ok'] && $res['refund_id'] === '9001' && $res['cents'] === 4990 && $res['left'] === 0 && $res['refunded_total'] === 4990,
	'Mercado Pago full refund: ' . json_encode($res));
$req = $http->find('POST', '/refunds');
check($req['url'] === 'https://api.mercadopago.com/v1/payments/123456789/refunds', 'POST /v1/payments/{id}/refunds');
check($req['body'] === null, 'a full refund carries no body');
check($http->header($req, 'X-Idempotency-Key') === ChaosPayRefund::idempotencyKey(101, 4990, 0, $tok1), 'X-Idempotency-Key from order and amount');
check($http->header($req, 'Authorization') === 'Bearer ' . $MP_TOKEN, 'bearer token on the request header only');
check($res['sync'] === 'reversal', 'the re-check right after flags the reversal: ' . $res['sync']);
$o = prow($db, 101);
check($o['reversal'] === 'refunded' && (int)$o['reversal_cents'] === 4990 && (int)$o['reversal_done'] === 0 && $o['status'] === 'credited',
	'flagged for the game server (it takes the unspent coins back)');
$before = $http->count('POST', '/refunds');
$res = $ref->refund(101, null);
check(!$res['ok'] && $res['error'] === 'fully-refunded' && $http->count('POST', '/refunds') === $before, 'refunded in full: refused, no call');

// a part, then the rest; a second tap with the same values sends the same key
$tok2 = add_order($db, 102, 77, 'pix', 'mercadopago', '222333', '', 2490, 'BRL');
$mp2 = static function (string $status, float $refunded) use ($tok2): array {
	return array('id' => 222333, 'status' => $status, 'transaction_amount' => 24.90, 'currency_id' => 'BRL', 'external_reference' => $tok2,
		'payment_method_id' => 'pix', 'transaction_amount_refunded' => $refunded);
};
$http->answers = array();
$http->on('GET', '/v1/payments/222333', 200, $mp2('approved', 10.00), true);
$http->on('GET', '/v1/payments/222333', 200, $mp2('approved', 0));
$http->on('POST', '/v1/payments/222333/refunds', 201, array('id' => 9002, 'amount' => 10.00, 'status' => 'approved'));
$res = $ref->refund(102, 1000);
$req = $http->find('POST', '/v1/payments/222333/refunds');
check($res['ok'] && $res['cents'] === 1000 && $res['left'] === 1490 && json_decode((string)$req['body'], true) == array('amount' => 10),
	'Mercado Pago part: {"amount": 10.00}: ' . json_encode($res) . ' ' . $req['body']);
check($http->header($req, 'X-Idempotency-Key') === ChaosPayRefund::idempotencyKey(102, 1000, 0, $tok2), 'the part has its own key');
check(prow($db, 102)['reversal'] === 'refunded' && (int)prow($db, 102)['reversal_cents'] === 1000, 'part flagged with its cents');
$res = $ref->refund(102, 1491);
check(!$res['ok'] && $res['error'] === 'amount-too-high' && $res['left'] === 1490, 'above what is left after the part');
$res = $ref->refund(102, 0);
check(!$res['ok'] && $res['error'] === 'bad-amount', 'zero cents refused');
$http->on('POST', '/v1/payments/222333/refunds', 201, array('id' => 9003, 'amount' => 14.90, 'status' => 'approved'));
$res = $ref->refund(102, null);
$req = $http->find('POST', '/v1/payments/222333/refunds');
check($res['ok'] && $res['cents'] === 1490 && json_decode((string)$req['body'], true) === array('amount' => 14.9)
	&& $http->header($req, 'X-Idempotency-Key') === ChaosPayRefund::idempotencyKey(102, 1490, 1000, $tok2), 'the rest: a part with the amount left');

// the answer of a part was lost and the owner sends it again: one payment, with and without the new argument
$tokL = add_order($db, 130, 79, 'pix', 'mercadopago', '130130', '', 4990, 'BRL');
$given = 0;
$fake = static function (string $method, string $url, array $headers, ?string $body) use (&$given, $tokL): array {
	if ($method === 'POST') {
		$given += (int)round(json_decode((string)$body, true)['amount'] * 100);
		return array(201, json_encode(array('id' => 9100 + $given, 'status' => 'approved')));
	}
	return array(200, json_encode(array('id' => 130130, 'status' => 'approved', 'transaction_amount' => 49.90, 'currency_id' => 'BRL',
		'external_reference' => $tokL, 'payment_method_id' => 'pix', 'transaction_amount_refunded' => $given / 100)));
};
$svcL = new ChaosPayService($db, array('pix' => new ChaosPayMercadoPago($MP_TOKEN, 'whsecret', '', 0, $fake, $clock)), $packs, $pay, array(), $clock, $logger);
$refL = new ChaosPayRefund($svcL, $db, false, $logger);
check($refL->refund(130, 990, 0)['ok'] && $given === 990, 'the first part');
$res = $refL->refund(130, 990, 0);
check(!$res['ok'] && $res['error'] === 'already-changed' && $given === 990, 'the same tap again pays nothing: ' . json_encode($res));
check($res['already'] === 990 && $res['left'] === 4000 && strpos($res['text'], 'R$ 9,90') !== false && strpos($res['text'], 'Nada foi devolvido agora') !== false,
	'the refusal says what was refunded, in Portuguese: ' . $res['text']);
$res = $refL->refund(130, 990);
check(!$res['ok'] && $res['error'] === 'already-changed' && $given === 990, 'an older app (no argument) never pays twice');
check($refL->refund(130, 990, 990)['ok'] && $given === 1980, 'a second equal part, confirmed on the new state');
check($refL->refund(130, null)['ok'] && $given === 4990 && $refL->refund(130, null)['error'] === 'fully-refunded', 'then the rest, once');
// refunded in the provider's panel with the webhook lost: the refusal brings the order up to date, so the next search shows it
$tokL = add_order($db, 131, 79, 'pix', 'mercadopago', '131131', '', 4990, 'BRL');
$http->on('GET', '/v1/payments/131131', 200, array('id' => 131131, 'status' => 'approved', 'transaction_amount' => 49.90, 'currency_id' => 'BRL',
	'external_reference' => $tokL, 'payment_method_id' => 'pix', 'transaction_amount_refunded' => 5.00), true);
check($ref->find('131')[0]['refunded_cents'] === 0 && $ref->refund(131, 990, 0)['error'] === 'already-changed'
	&& $ref->find('131')[0]['refunded_cents'] === 500 && $http->count('POST', '/v1/payments/131131/refunds') === 0, 'the search shows the new amount after the refusal');

// Mercado Pago still works on a part (nothing in transaction_amount_refunded yet): another one waits, no call
$tokP = add_order($db, 132, 79, 'pix', 'mercadopago', '132132', '', 4990, 'BRL');
$payP = array('id' => 132132, 'status' => 'approved', 'transaction_amount' => 49.90, 'currency_id' => 'BRL', 'external_reference' => $tokP,
	'payment_method_id' => 'pix', 'transaction_amount_refunded' => 0);
$http->on('GET', '/v1/payments/132132', 200, array('refunds' => array(array('id' => 1, 'amount' => 9.90, 'status' => 'in_process'))) + $payP, true);
check($ref->refund(132, 1000, 0)['error'] === 'refund-pending' && $ref->refund(132, null)['error'] === 'refund-pending'
	&& $http->count('POST', '/v1/payments/132132/refunds') === 0 && prow($db, 132)['reversal'] === '', 'a Pix refund in process: refused, nothing flagged');
check(!ChaosPayMercadoPago::normalize(array('refunds' => array(array('status' => 'rejected'), array('status' => 'approved'))) + $payP)['refund_pending'],
	'a finished or refused refund holds nothing back');
// paid, the coins not given yet: a part goes back, the order stays paid with the part noted for the game (O1169)
$tokN = add_order($db, 133, 79, 'pix', 'mercadopago', '133133', '', 4990, 'BRL', 'paid');
$http->on('GET', '/v1/payments/133133', 200, array('id' => 133133, 'external_reference' => $tokN, 'transaction_amount_refunded' => 9.90) + $payP, true);
$http->on('GET', '/v1/payments/133133', 200, array('id' => 133133, 'external_reference' => $tokN) + $payP);
$http->on('POST', '/v1/payments/133133/refunds', 201, array('id' => 7133, 'status' => 'approved', 'amount' => 9.90));
$res = $ref->refund(133, 990, 0);
$o = prow($db, 133);
check($res['ok'] && $res['sync'] === 'reversal' && $o['status'] === 'paid' && $o['reversal'] === 'refunded' && (int)$o['reversal_cents'] === 990
	&& (int)$o['reversal_done'] === 0, 'a part before the credit: sent, the order still gives its coins and the part is noted: ' . json_encode($res));

// refusals before any call
$before = count($http->requests);
check($ref->refund(999, null)['error'] === 'unknown-order', 'unknown order');
add_order($db, 103, 77, 'pix', 'mercadopago', '444', '', 990, 'BRL', 'open');
check($ref->refund(103, null)['error'] === 'not-paid', 'an open order');
add_order($db, 104, 77, 'pix', 'mercadopago', '555', '', 990, 'BRL', 'expired');
check($ref->refund(104, null)['error'] === 'not-paid', 'an expired order');
add_order($db, 105, 77, 'pix', '', '', '', 990, 'BRL', 'credited');
check($ref->refund(105, null)['error'] === 'no-charge', 'a credited order without a provider payment (admin panel)');
add_order($db, 106, 77, 'pix', 'mock-pix', 'MOCK-PIX-106-x', '', 990, 'BRL');
check($ref->refund(106, null)['error'] === 'mock-live', 'the mock provider on a live site');
check(count($http->requests) === $before, 'no provider call for a refused order');
// a chargeback: the provider says so
$tok7 = add_order($db, 107, 77, 'pix', 'mercadopago', '777', '', 990, 'BRL');
$http->on('GET', '/v1/payments/777', 200, array('id' => 777, 'status' => 'charged_back', 'transaction_amount' => 9.90, 'currency_id' => 'BRL',
	'external_reference' => $tok7, 'payment_method_id' => 'pix'));
check($ref->refund(107, null)['error'] === 'charged-back' && $http->count('POST', '/v1/payments/777/refunds') === 0, 'charged back: refused');
// the provider says no
$tok8 = add_order($db, 108, 77, 'pix', 'mercadopago', '888', '', 990, 'BRL');
$http->on('GET', '/v1/payments/888', 200, array('id' => 888, 'status' => 'approved', 'transaction_amount' => 9.90, 'currency_id' => 'BRL',
	'external_reference' => $tok8, 'payment_method_id' => 'pix'), true);
$http->on('POST', '/v1/payments/888/refunds', 400, array('message' => 'insufficient balance'));
$res = $ref->refund(108, null);
check(!$res['ok'] && $res['error'] === 'provider-error' && strpos($res['detail'], 'HTTP 400') !== false, 'provider HTTP error');
$http->on('POST', '/v1/payments/888/refunds', 201, array('id' => 9008, 'status' => 'rejected'));
check($ref->refund(108, null)['error'] === 'provider-refused', 'a rejected refund is no refund');
check(prow($db, 108)['reversal'] === '', 'nothing flagged after a refusal');
// an answer for another reference
add_order($db, 109, 77, 'pix', 'mercadopago', '999', '', 990, 'BRL');
$http->on('GET', '/v1/payments/999', 200, array('id' => 999, 'status' => 'approved', 'transaction_amount' => 9.90, 'currency_id' => 'BRL',
	'external_reference' => 'coc-other', 'payment_method_id' => 'pix'));
check($ref->refund(109, null)['error'] === 'mismatch', 'the provider answer must be our order');
// provider off in payments.env
$svcOff = new ChaosPayService($db, array(), $packs, $pay, array(), $clock, $logger);
check((new ChaosPayRefund($svcOff, $db, false, $logger))->refund(108, null)['error'] === 'no-provider', 'provider off');

// ------------------------------------------------------------------ PayPal: capture refund
$tokP = add_order($db, 110, 78, 'paypal', 'paypal', '5O190127TN364715T', '3C679366HH908993F', 998, 'USD');
$ppOrder = static function (string $cap, array $refunds = array()) use ($tokP): array {
	return array('id' => '5O190127TN364715T', 'status' => 'COMPLETED', 'payer' => array('payer_id' => 'PAYERX', 'email_address' => 'payer@example.invalid'),
		'purchase_units' => array(array('custom_id' => $tokP, 'payments' => array(
			'captures' => array(array('id' => '3C679366HH908993F', 'status' => $cap, 'custom_id' => $tokP, 'amount' => array('value' => '9.98', 'currency_code' => 'USD'))),
			'refunds' => $refunds))));
};
$http->answers = array();
$http->on('POST', '/v1/oauth2/token', 200, array('access_token' => 'A21AAppToken', 'expires_in' => 32000), true);
$http->on('GET', '/v2/checkout/orders/5O190127TN364715T', 200, $ppOrder('PARTIALLY_REFUNDED', array(array('status' => 'COMPLETED', 'amount' => array('value' => '2.00')))), true);
$http->on('GET', '/v2/checkout/orders/5O190127TN364715T', 200, $ppOrder('COMPLETED'));
$http->on('POST', '/v2/payments/captures/3C679366HH908993F/refund', 201, array('id' => '1JU08902781691411', 'status' => 'COMPLETED',
	'amount' => array('value' => '2.00', 'currency_code' => 'USD')));
$res = $ref->refund(110, 200);
$req = $http->find('POST', '/v2/payments/captures/');
check($res['ok'] && $res['refund_id'] === '1JU08902781691411' && $res['refund_status'] === 'completed' && $res['left'] === 798, 'PayPal part: ' . json_encode($res));
check($req['url'] === 'https://api-m.paypal.com/v2/payments/captures/3C679366HH908993F/refund', 'POST /v2/payments/captures/{capture}/refund (live host)');
check(json_decode((string)$req['body'], true) === array('amount' => array('value' => '2.00', 'currency_code' => 'USD')), 'PayPal part body');
check($http->header($req, 'PayPal-Request-Id') === ChaosPayRefund::idempotencyKey(110, 200, 0, $tokP), 'PayPal-Request-Id from order and amount');
check($http->header($req, 'Authorization') === 'Bearer A21AAppToken', 'PayPal bearer token');
check($res['sync'] === 'reversal' && (int)prow($db, 110)['reversal_cents'] === 200, 'PayPal part flagged');
$http->answers = array();
$http->on('GET', '/v2/checkout/orders/5O190127TN364715T', 200, $ppOrder('REFUNDED', array(array('status' => 'COMPLETED', 'amount' => array('value' => '9.98')))), true);
$http->on('GET', '/v2/checkout/orders/5O190127TN364715T', 200, $ppOrder('COMPLETED'));
$http->on('POST', '/v2/payments/captures/3C679366HH908993F/refund', 201, array('id' => '2JU0', 'status' => 'COMPLETED'));
$db->exec("UPDATE chaos_coin_payments SET reversal = '', reversal_cents = 0 WHERE order_id = 110");
$res = $ref->refund(110, null);
$req = $http->find('POST', '/v2/payments/captures/');
check($res['ok'] && $req['body'] === '{}' && $res['cents'] === 998, 'PayPal full refund sends {}: ' . json_encode($res));
// PayPal still works on a part: another one waits, no call
$tokW = add_order($db, 113, 78, 'paypal', 'paypal', '8AB12345CD', '9C679366HH908993F', 998, 'USD');
$http->on('GET', '/v2/checkout/orders/8AB12345CD', 200, array('id' => '8AB12345CD', 'status' => 'COMPLETED', 'purchase_units' => array(array('custom_id' => $tokW, 'payments' => array(
	'captures' => array(array('id' => '9C679366HH908993F', 'status' => 'PARTIALLY_REFUNDED', 'custom_id' => $tokW, 'amount' => array('value' => '9.98', 'currency_code' => 'USD'))),
	'refunds' => array(array('status' => 'PENDING', 'amount' => array('value' => '2.00'))))))), true);
$before = $http->count('POST', '/refund');
check($ref->refund(113, 200, 0)['error'] === 'refund-pending' && $ref->refund(113, null)['error'] === 'refund-pending'
	&& $http->count('POST', '/refund') === $before && prow($db, 113)['reversal'] === '', 'a pending PayPal refund: refused, nothing flagged');
// a second order on the same ids does not match its token: the fetch shows the first order's custom_id
$tokQ = add_order($db, 111, 78, 'paypal', 'paypal', '5O190127TN364715T', '3C679366HH908993F', 998, 'USD');
check($ref->refund(111, null)['error'] === 'mismatch', 'PayPal: the token must match');
// PayPal without a capture
$tokR = add_order($db, 112, 78, 'paypal', 'paypal', '7AB12345CD', '', 998, 'USD');
$http->on('GET', '/v2/checkout/orders/7AB12345CD', 200, array('id' => '7AB12345CD', 'status' => 'COMPLETED',
	'purchase_units' => array(array('custom_id' => $tokR, 'amount' => array('value' => '9.98', 'currency_code' => 'USD')))));
check($ref->refund(112, null)['error'] === 'not-paid', 'PayPal order with no capture is not paid');

// ------------------------------------------------------------------ the mock provider where it may run (a local site)
$state = sys_get_temp_dir() . '/chaos_refund_mock_' . getmypid() . '.json';
@unlink($state);
$mock = new ChaosPayMock('pix', 0, $state, '', 'https://x.invalid/', $clock);
$c = $mock->create(array('order_id' => 120, 'token' => 'coc-77-9-mock', 'amount_cents' => 990, 'currency' => 'BRL', 'expires' => $now + 1800));
$mock->fetch(array('psp_id' => $c['psp_id']));
$db->exec("INSERT INTO chaos_coin_orders (id, account_id, pack_key, provider, provider_ref, status, coins, created) VALUES (120, 77, 'coins100', 'pix', 'coc-77-9-mock', 'credited', 100, ?)", array($now));
$db->exec("INSERT INTO chaos_coin_payments (order_id, method, token, amount_cents, currency, psp, psp_id) VALUES (120, 'pix', 'coc-77-9-mock', 990, 'BRL', 'mock-pix', ?)", array($c['psp_id']));
$svcM = new ChaosPayService($db, array('pix' => $mock), $packs, $pay, array(), $clock, $logger);
check((new ChaosPayRefund($svcM, $db, false, $logger))->refund(120, null)['error'] === 'mock-live', 'mock refused when not allowed');
$res = (new ChaosPayRefund($svcM, $db, true, $logger))->refund(120, 500);
check($res['ok'] && $res['sync'] === 'reversal' && (int)prow($db, 120)['reversal_cents'] === 500, 'mock part on a local site: ' . json_encode($res));
check($mock->refund(array('psp_id' => $c['psp_id']), 400, false, 'k1')['refund_id'] === $mock->refund(array('psp_id' => $c['psp_id']), 400, false, 'k1')['refund_id'],
	'mock: the same key refunds once');
@unlink($state);

// ------------------------------------------------------------------ search
$f = $ref->find('101');
check(count($f) === 1 && $f[0]['order'] === 101 && $f[0]['provider'] === 'mercadopago' && $f[0]['amount_cents'] === 4990 && $f[0]['currency'] === 'BRL'
	&& $f[0]['coins'] === 1025 && $f[0]['status'] === 'credited' && $f[0]['refunded_cents'] === 4990, 'find by order id: ' . json_encode($f));
$f = $ref->find('77');
$ids = array_map(static function ($r) { return $r['order']; }, $f);
$want = array(120, 109, 108, 107, 106, 105, 104, 103, 102, 101);
check($ids === $want, 'find by account, newest first: ' . json_encode($ids));
check(array_column($ref->find('ash walker'), 'order') === array_column($f, 'order'), 'find by character name (any case)');
check(array_column($ref->find('3C679366HH908993F'), 'order') === array(111, 110), 'find by PayPal capture id');
check(array_column($ref->find('222333'), 'order') === array(102), 'find by Mercado Pago payment id');
check($ref->find('nobody here') === array() && $ref->find("x'; DROP TABLE players; --") === array(), 'no match, a bad word finds nothing');
check(!ChaosPayRefund::queryOk('') && !ChaosPayRefund::queryOk(str_repeat('a', 65)) && !ChaosPayRefund::queryOk('a@b.c') && ChaosPayRefund::queryOk('Ash Walker'),
	'query rules');
// balance: 300 coins, order 101 credited 1025 and took back nothing yet -> no
$v = $ref->find('101')[0];
check($v['balance'] === '300' && $v['holds'] === 'no' && $v['taken'] === 0, 'the account does not hold the coins any more');
$db->exec('UPDATE chaos_coin_payments SET reversal_coins = 800 WHERE order_id = 101');
check($ref->find('101')[0]['holds'] === 'yes', 'holds what is left to take back');
check($ref->find('103')[0]['holds'] === '-', 'holds only for a credited order');
check(ChaosPayRefund::view(prow($db, 101), null)['holds'] === '?', 'no coin table: ?');
$line = ChaosPayRefund::line($ref->find('101')[0]);
check(strpos($line, 'order=101 date=20') === 0 && substr_count($line, '=') === 16 && substr_count($line, ' ') === 15,
	'one line of key=value words: ' . $line);
check(ChaosPayRefund::line(array('a' => 'x y', 'b' => '')) === 'a=x_y b=-', 'no space and no empty value in a line');

// ------------------------------------------------------------------ nothing secret anywhere
$all = json_encode(array($ref->find('77'), $ref->find('78'), $logs)) . implode("\n", $logs);
foreach (array($MP_TOKEN, $PP_ID, $PP_SECRET, 'A21AAppToken', 'payer@example.invalid', 'player@example.invalid', '12345678909', 'PAYERX', 'whsecret') as $s) {
	check(strpos($all, $s) === false, 'never in the output or the log: ' . substr($s, 0, 6));
}
foreach ($http->requests as $r) {
	check(strpos($r['url'], $MP_TOKEN) === false && strpos($r['url'], $PP_SECRET) === false, 'no secret in a URL');
}

// the CLI refuses without --yes and without a site, before reading any setting
$cli = __DIR__ . '/../overlay/plugins/chaos/pay/refund_cli.php';
exec('php ' . escapeshellarg($cli) . ' --site /nonexistent --refund 1 2>&1', $out, $rc);
check($rc === 2, 'CLI: no site, exit 2');
exec('php ' . escapeshellarg($cli) . ' 2>&1', $out2, $rc2);
check($rc2 === 2 && strpos(implode("\n", $out2), 'usage') !== false, 'CLI: usage');
$cliSrc = (string)file_get_contents($cli);
check(strpos($cliSrc, "'already:'") !== false && strpos($cliSrc, '$already === null ? null : (int)$already') !== false, 'CLI: --already reaches refund()');

// audit regression: capture status REVERSED normalizes to 'charged_back'
$normRev = ChaosPayPayPal::normalize(array(
	'id' => 'ORDREV1',
	'status' => 'COMPLETED',
	'purchase_units' => array(array(
		'payments' => array(
			'captures' => array(array(
				'id' => 'CAPREV1',
				'custom_id' => 'coc-rev-1',
				'status' => 'REVERSED',
				'amount' => array('value' => '9.98', 'currency_code' => 'USD'),
			)),
		),
	)),
));
check($normRev['status'] === 'charged_back', 'PayPal REVERSED capture normalizes to charged_back');
check($normRev['raw'] === 'COMPLETED/REVERSED', 'PayPal REVERSED raw status recorded');

echo $failed === 0 ? "chaos_pay_refund_test: all checks passed\n" : "chaos_pay_refund_test: $failed failed\n";
exit($failed === 0 ? 0 : 1);
