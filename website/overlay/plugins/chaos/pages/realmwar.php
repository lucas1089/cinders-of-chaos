<?php
/**
 * Realm War (O864): the running week's score of Heaven and Hell (points per active player, last week's loser bonus) and
 * the top 10 of each Frontier zone, read from the game server's chaos_realmwar tables (realmwar_lib.php). Tester bots
 * never appear. While the war is off (realmwar_config.lua enabled = false) the page only says it is not open yet; it has
 * no menu entry.
 * page?plugin=chaos&p=realmwar
 */
if (!isset($config)) { http_response_code(403); die('Direct access denied.'); }
require_once dirname(__DIR__) . '/realmwar_lib.php';
$GLOBALS['page_title'] = 'Realm War';

$state = chaos_realmwar_state(time(), 10);
$html = chaos_realmwar_html($state);
?>
<div class="chaos-page">
	<div class="chaos-box">
		<h1 class="chaos-heading">Realm War</h1>
		<?php if (empty($state['open'])): ?>
			<p class="chaos-empty">The Realm War is not open yet.</p>
		<?php else: ?>
			<p class="chaos-lead">Heaven and Hell fight for the nine zones of the Frontier. Every week the side with more points per active player wins; the side that lost last week scores a tenth more. The tables show the week so far and the ten characters with the most points in each zone.</p>
			<?php if ($html === ''): ?>
				<p class="chaos-empty">No war week has started yet.</p>
			<?php else: ?>
				<?= $html ?>
			<?php endif; ?>
		<?php endif; ?>
	</div>
</div>
