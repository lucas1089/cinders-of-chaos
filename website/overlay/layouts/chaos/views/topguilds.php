<?php
/** The guilds with the most frags. The parent's view writes the place as an English word and links nowhere without script. */
?>
<div class="znx-acct">
<?php if (!empty($guilds)): ?>
	<div class="znx-acct-head"><?= t('topguilds.title') ?></div>
	<div class="znx-acct-table-wrap">
	<table class="znx-acct-table">
		<tr class="yellow"><th>#</th><th><?= t('online.label_name') ?></th><th><?= t('topguilds.frags') ?></th></tr>
		<?php foreach (array_values($guilds) as $i => $guild): ?>
			<tr>
				<td><?= $i + 1 ?></td>
				<td><a href="<?= htmlspecialchars(url('guilds.php?name=' . rawurlencode((string)$guild['name'])), ENT_QUOTES, 'UTF-8') ?>"><?= htmlspecialchars((string)$guild['name'], ENT_QUOTES, 'UTF-8', false) ?></a></td>
				<td><?= number_format((int)$guild['frags']) ?></td>
			</tr>
		<?php endforeach; ?>
	</table>
	</div>
<?php else: ?>
	<div class="znx-acct-head"><?= t('topguilds.no_frags') ?></div>
<?php endif; ?>
</div>
