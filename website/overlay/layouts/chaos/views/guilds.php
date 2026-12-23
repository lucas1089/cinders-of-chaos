<?php
/** The guild list: the parent's three columns with its figures as columns of their own, in the page's language. */
?>
<div class="znx-acct">
<div class="znx-acct-head"><?= t('nav.guilds') ?></div>
<div class="znx-acct-table-wrap">
<table id="guildsTable" class="znx-acct-table">
	<tr class="yellow">
		<th><?= t('guild.logo_label') ?></th>
		<th><?= t('online.label_guild') ?></th>
		<th><?= t('chaos.guild.members') ?></th>
		<th><?= t('chaos.guild.average') ?></th>
		<th><?= t('chaos.guild.total') ?></th>
	</tr>
	<?php foreach ($guilds as $guild): if ($guild['total'] < 1) { continue; } ?>
		<tr>
			<td class="chaos-guild-logo"><img src="<?php logo_exists($guild['name']); ?>" alt="" loading="lazy"></td>
			<td>
				<a href="<?= htmlspecialchars(url('guilds.php?name=' . rawurlencode((string)$guild['name'])), ENT_QUOTES, 'UTF-8') ?>"><?= htmlspecialchars((string)$guild['name'], ENT_QUOTES, 'UTF-8', false) ?></a>
				<?php if ((string)$guild['motd'] !== ''): ?><br><?= htmlspecialchars((string)$guild['motd'], ENT_QUOTES, 'UTF-8', false) ?><?php endif; ?>
			</td>
			<td><?= (int)$guild['level']['players'] ?></td>
			<td><?= (int)$guild['level']['avg'] ?></td>
			<td><?= number_format((int)$guild['level']['total']) ?></td>
		</tr>
	<?php endforeach; ?>
</table>
</div>
</div>
