<?php
// Cinders of Chaos wording for the strings of the parent layout (the rest falls back to it).
// ZnoteX has one language switched on (English); on a Portuguese page (chaos_lang(), plugins/chaos/i18n_lib.php) this
// file answers with the Portuguese texts of ZnoteX and the parent layout, ours first.
$en = array(
	'void.header.download_meta' => 'The Cinders of Chaos client - free to play',
	'void.header.discord_meta' => 'Join the community',
	'void.rank.players' => 'Mightiest',
	'void.rank.guilds' => 'Guilds',
	'guild.create_heading' => 'Create a guild',
	'chaos.guild.members' => 'Members',
	'chaos.guild.average' => 'Average level',
	'chaos.guild.total' => 'Total level',
	'void.user.panel' => 'Account',
	// the copyright line of every page's footer also links the player wiki (plugins/chaos/pages/wiki.php), the legal
	// texts (plugins/chaos/pages/legal.php) and the credits (plugins/chaos/pages/credits.php), so the links stay when the owner edits the theme's footer text
	'void.footer.copyright' => '&copy; {year} {site} &middot; <span class="chaos-legal-links">'
		. '<a href="page?plugin=chaos&amp;p=wiki">Wiki</a> &middot; '
		. '<a href="page?plugin=chaos&amp;p=legal&amp;doc=terms">Termos de Uso / Terms of Use</a> &middot; '
		. '<a href="page?plugin=chaos&amp;p=legal&amp;doc=privacy">Privacidade / Privacy</a> &middot; '
		. '<a href="page?plugin=chaos&amp;p=legal&amp;doc=donations">Doações / Donations</a> &middot; '
		. '<a href="page?plugin=chaos&amp;p=credits">Créditos / Credits</a></span>',
	// the stock download texts name another game's client; ours is the Cinders of Chaos client
	'downloads.win' => 'Cinders of Chaos client for Windows',
	'downloads.linux' => 'Cinders of Chaos client for Linux',
	'downloads.intro' => 'In order to play, you need the Cinders of Chaos client.',
	'downloads.step1' => 'and unpack the Cinders of Chaos client into a folder of your choice.',
	'downloads.step3' => 'Start the client from that folder.',
	'downloads.step5' => 'Now you can log in with your account and play by clicking',
	'downloads.os_step_settings' => 'Start the Cinders of Chaos client.',
	'downloads.os_step_browse' => 'Log in with your account name and password.',
	'downloads.os_step_apply' => 'Pick your character and enter the world.',
	// no premium accounts here: the stock "You have a free account." line of the account page says nothing
	'acc.free_account' => '',
	// account creation: the same answer for a malformed and a taken e-mail address, never "already in use"
	'reg.email_invalid' => 'Please use another e-mail address.',
	'reg.email_taken' => 'Please use another e-mail address.',
	'createchar.vocation' => 'Class',
	'createchar.male' => 'Male',
	'createchar.female' => 'Female',
);

if (!function_exists('chaos_lang') && is_file(dirname(__DIR__, 3) . '/plugins/chaos/i18n_lib.php')) {
	require_once dirname(__DIR__, 3) . '/plugins/chaos/i18n_lib.php';
}
if (!function_exists('chaos_lang') || chaos_lang() !== 'pt-BR') {
	return $en;
}
// every key of $en is here too (website/tests/chaos_layout_test.php): the stock Portuguese texts of the download keys
// name another game's client
$pt = array(
	'void.header.download' => 'Baixar o jogo',
	'void.header.download_meta' => 'O cliente do Cinders of Chaos, grátis',
	'void.header.discord_meta' => 'Entre na comunidade',
	'void.rank.players' => 'Mais fortes',
	'void.rank.guilds' => 'Guildas',
	'guild.create_heading' => 'Criar guilda',
	'chaos.guild.members' => 'Membros',
	'chaos.guild.average' => 'Nível médio',
	'chaos.guild.total' => 'Nível total',
	'void.user.panel' => 'Conta',
	'void.footer.copyright' => $en['void.footer.copyright'],
	'downloads.win' => 'Cliente do Cinders of Chaos para Windows',
	'downloads.linux' => 'Cliente do Cinders of Chaos para Linux',
	'downloads.tibia_intro' => 'Baixe o cliente do {site} abaixo e comece a jogar.',
	'downloads.intro' => 'Para jogar, você precisa do cliente do Cinders of Chaos.',
	'downloads.step1' => 'e descompacte o cliente do Cinders of Chaos na pasta que quiser.',
	'downloads.step3' => 'Abra o cliente a partir dessa pasta.',
	'downloads.step5' => 'Agora você pode entrar com a sua conta e jogar clicando em',
	'downloads.os_step_settings' => 'Abra o cliente do Cinders of Chaos.',
	'downloads.os_step_browse' => 'Entre com o nome da conta e a senha.',
	'downloads.os_step_apply' => 'Escolha o seu personagem e entre no mundo.',
	'acc.free_account' => '',
	'reg.email_invalid' => 'Use outro endereço de e-mail.',
	'reg.email_taken' => 'Use outro endereço de e-mail.',
	'createchar.vocation' => 'Classe',
	'createchar.male' => 'Masculino',
	'createchar.female' => 'Feminino',
);
foreach (array(dirname(__DIR__, 2) . '/void/locale/pt_br.php', dirname(__DIR__, 3) . '/locale/pt_br.php') as $file) {
	$stock = is_file($file) ? include $file : null;
	$pt += is_array($stock) ? $stock : array();
}
return $pt + $en;
