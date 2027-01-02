<?php
/**
 * The world map for players (worldmap_lib.php, O1351, website/README.md "World map (O1351)"): zoom, floors, search, and a marker with
 * a name and a line for the cities, hunts, dungeons, bosses, NPCs and portals. page?plugin=chaos&p=worldmap[&l=en|pt-BR]
 * #m=<place> opens at a place, #at=x,y,z,zoom at a view. The list of places is plain HTML: it is there without a map or a script.
 */
if (!isset($config)) { http_response_code(403); die('Direct access denied.'); }
require_once __DIR__ . '/../worldmap_lib.php';
$GLOBALS['page_title'] = chaos_t('World Map');

$self = 'page?plugin=chaos&p=worldmap';
$data = chaos_worldmap_data(isset($GLOBALS['chaos_worldmap_file']) ? (string)$GLOBALS['chaos_worldmap_file'] : null); // the tests set the file
if (!$data['enabled']) {
	?>
<div class="chaos-page" id="chaos-worldmap"><div class="chaos-box">
	<h1 class="chaos-heading"><?= chaos_h(chaos_t('World Map')) ?></h1>
	<p class="chaos-muted chaos-lang-row"><?= chaos_lang_link($self) ?></p>
	<p id="chaos-wm-off"><?= chaos_h(chaos_t('The world map is closed for now.')) ?></p>
</div></div>
	<?php
	return;
}
$view = chaos_worldmap_view($data, chaos_map_pointer_raw('chaos_worldmap.json'), chaos_lang());
$asset = static function (string $path): string {
	return chaos_h(function_exists('znote_plugin_asset') ? znote_plugin_asset('chaos', $path) : 'plugins/chaos/assets/' . $path);
};
$kinds = array(
	'city' => chaos_t('Cities'), 'hunt' => chaos_t('Hunts'), 'dungeon' => chaos_t('Dungeons and raid'),
	'boss' => chaos_t('Bosses'), 'npc' => chaos_t('NPCs'), 'portal' => chaos_t('Portals'),
);
$byKind = array();
foreach ($view['places'] as $p) {
	$byKind[$p['kind']][] = $p;
}
$json = static function ($v): string {
	return (string)json_encode($v, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_UNESCAPED_UNICODE);
};
$hasMap = $view['map'] !== null;
$texts = array(
	'copy' => chaos_t('Copy link to this place'), 'copied' => chaos_t('Link copied'), 'ground' => chaos_t('Ground'),
	'floor' => chaos_t('Floor'), 'found' => chaos_t('Places found: {n}'), 'none' => chaos_t('Nothing found. Try another name or a level.'),
	'noscript' => chaos_t('The map could not be loaded. The list of places still works.'),
);
if ($hasMap) {
	echo chaos_leaflet_css(), "\n";
}
?>
<link rel="stylesheet" href="<?= $asset('css/chaos-worldmap.css') ?>">
<div class="chaos-page" id="chaos-worldmap">
	<div class="chaos-box">
		<h1 class="chaos-heading"><?= chaos_h(chaos_t('World Map')) ?></h1>
		<p class="chaos-muted chaos-lang-row"><?= chaos_lang_link($self) ?></p>
		<p class="chaos-lead"><?= chaos_h(chaos_t('Cities, hunts by level, dungeons, bosses and the NPCs that matter. Click a place to see it on the map and share its link.')) ?></p>
		<?php if (!$hasMap): ?>
		<p class="chaos-wm__note" id="chaos-wm-nomap"><?= chaos_h(chaos_t('The map is still being drawn. Come back in a few minutes. The list of places is already here.')) ?></p>
		<?php else: ?>
		<div class="chaos-wm__bar">
			<div class="chaos-tabs" id="chaos-wm-regions" role="group" aria-label="<?= chaos_h(chaos_t('Regions')) ?>"></div>
			<div class="chaos-tabs" id="chaos-wm-floors" role="group" aria-label="<?= chaos_h(chaos_t('Floor')) ?>"></div>
		</div>
		<p class="chaos-wm__note" id="chaos-wm-error" role="alert" hidden></p>
		<?php endif; ?>
		<div class="chaos-wm__layout<?= $hasMap ? '' : ' is-list' ?>">
			<?php if ($hasMap): ?>
			<div class="chaos-wm__mapwrap">
				<div class="chaos-wm__map" id="chaos-wm-map" role="application" aria-label="<?= chaos_h(chaos_t('World Map')) ?>"></div>
				<button type="button" class="chaos-btn chaos-btn--ghost chaos-wm__share" id="chaos-wm-share"><?= chaos_h(chaos_t('Copy link to this view')) ?></button>
				<noscript><p class="chaos-muted"><?= chaos_h(chaos_t('The map needs JavaScript. The list of places works without it.')) ?></p></noscript>
			</div>
			<?php endif; ?>
			<div class="chaos-wm__side">
				<label class="chaos-wm__search"><span><?= chaos_h(chaos_t('Search by name or level')) ?></span>
					<input type="search" id="chaos-wm-search" autocomplete="off" maxlength="60" placeholder="<?= chaos_h(chaos_t('Ostenvale, bank, 120')) ?>"></label>
				<div class="chaos-tabs" id="chaos-wm-kinds" role="group" aria-label="<?= chaos_h(chaos_t('What to show')) ?>">
					<?php foreach ($kinds as $k => $label): if (empty($byKind[$k])) { continue; } ?>
					<button type="button" class="chaos-tab is-active chaos-wm-k chaos-wm-k--<?= $k ?>" data-kind="<?= $k ?>" aria-pressed="true"><?= chaos_h($label) ?></button>
					<?php endforeach; ?>
				</div>
				<p class="chaos-wm__status chaos-muted" id="chaos-wm-status" role="status" aria-live="polite"></p>
				<div class="chaos-wm__list" id="chaos-wm-list" tabindex="0" aria-label="<?= chaos_h(chaos_t('List of places')) ?>">
					<?php foreach ($kinds as $k => $label): if (empty($byKind[$k])) { continue; } ?>
					<section data-kind="<?= $k ?>">
						<h2 class="chaos-wm__kind chaos-wm-k--<?= $k ?>"><?= chaos_h($label) ?></h2>
						<ul>
						<?php foreach ($byKind[$k] as $p): ?>
							<li data-id="<?= chaos_h($p['id']) ?>"><?php $name = chaos_h($p['name']) . (isset($p['city']) ? ' <small>' . chaos_h($p['city']) . '</small>' : ''); ?>
								<?= isset($p['at']) ? '<a href="#m=' . chaos_h($p['id']) . '">' . $name . '</a>' : '<strong>' . $name . '</strong>' ?>
								<span><?= chaos_h($p['line']) ?></span></li>
						<?php endforeach; ?>
						</ul>
					</section>
					<?php endforeach; ?>
				</div>
			</div>
		</div>
		<p class="chaos-muted chaos-wm__foot"><?= chaos_h(chaos_t('Left out on purpose: the later bosses of the story, the clues of the quests and anything secret. The other dungeons have no place on the map: open them from the Dungeons window of the game.')) ?></p>
	</div>
</div>
<script type="application/json" id="chaos-wm-data"><?= $json(array('map' => $view['map'], 'regions' => $view['regions'], 'places' => $view['places'], 'texts' => $texts)) ?></script>
<?php if ($hasMap): ?>
<?= chaos_leaflet_js() ?>

<script src="<?= $asset('js/chaos-botmap-core.js') ?>"></script>
<?php endif; ?>
<script src="<?= $asset('js/chaos-worldmap-core.js') ?>"></script>
<script src="<?= $asset('js/chaos-worldmap.js') ?>"></script>
