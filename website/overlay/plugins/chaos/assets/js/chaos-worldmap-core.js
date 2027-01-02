/*
 * The pure parts of the public world map (pages/worldmap.php, O1351): the search, the link of a place or a view, what shows at a zoom.
 * No DOM, no Leaflet; website/tests/chaos_worldmap_core_test.js runs it with node. The tile maths is chaos-botmap-core.js.
 */
(function (root, factory) {
	if (typeof module === 'object' && module.exports) {
		module.exports = factory();
	} else {
		root.ChaosWorldMapCore = factory();
	}
}(typeof self !== 'undefined' ? self : this, function () {
	'use strict';

	/** lower case without accents: "Céu" and "ceu" are the same */
	function fold(s) {
		return String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim();
	}

	/** every word of the query is in the place's name, line or city; a number also finds the hunts of that level */
	function matches(place, query) {
		var text = fold(place.name + ' ' + place.line + ' ' + (place.city || ''));
		return fold(query).split(' ').every(function (w) {
			if (/^\d+$/.test(w)) {
				if (place.kind === 'hunt') {
					return +w >= place.level[0] && +w <= place.level[1];
				}
				return (' ' + text.replace(/[^0-9]+/g, ' ') + ' ').indexOf(' ' + w + ' ') >= 0;
			}
			return text.indexOf(w) >= 0;
		});
	}

	/** "#m=<place id>" -> {id}, "#at=x,y,z,zoom" -> {x, y, z, zoom}, anything else null */
	function parseHash(hash) {
		var m = /^#m=([a-z0-9_.@-]{1,120})$/.exec(hash);
		if (m) {
			return { id: m[1] };
		}
		m = /^#at=(\d{1,5}),(\d{1,5}),(\d{1,2}),(-?\d(?:\.5)?)$/.exec(hash);
		return m ? { x: +m[1], y: +m[2], z: +m[3], zoom: +m[4] } : null;
	}

	function placeHash(id) {
		return '#m=' + id;
	}

	function viewHash(x, y, z, zoom) {
		return '#at=' + [x, y, z, Math.round(zoom * 2) / 2].join(',');
	}

	/** whether a marker shows at a zoom, and its name: a city's people and portals stand close together, so they wait for a near view */
	function shown(kind, zoom, maxZoom) {
		return (kind !== 'npc' && kind !== 'portal' && kind !== 'dungeon') || zoom >= maxZoom - 1;
	}

	function named(kind, zoom, maxZoom) {
		if (kind === 'city') {
			return true;
		}
		return kind === 'hunt' || kind === 'boss' ? zoom >= maxZoom - 2 : zoom >= maxZoom + 1;
	}

	/** "Ground", "+1", "-2" from the ground floor 7 */
	function floorName(z, ground) {
		return z === 7 ? ground : (z < 7 ? '+' : '-') + Math.abs(7 - z);
	}

	/** the region a tile stands in (where two overlap, the one whose own floor is nearest), or null */
	function regionAt(regions, x, y, floor) {
		return regions.filter(function (r) {
			return x >= r.box[0] && x <= r.box[2] && y >= r.box[1] && y <= r.box[3];
		}).sort(function (a, b) { return Math.abs(a.box[4] - floor) - Math.abs(b.box[4] - floor); })[0] || null;
	}

	return { fold: fold, matches: matches, parseHash: parseHash, placeHash: placeHash, viewHash: viewHash, shown: shown, named: named,
		floorName: floorName, regionAt: regionAt };
}));
