/*
 * The public world map (pages/worldmap.php, O1351; website/README.md "World map (O1351)"): Leaflet on the tiles of
 * server/tools/gen_public_map.py, the markers, the list with its search and filters, the links. All data is in the page itself: this
 * script asks the server for nothing but the tiles in view. Texts go to the screen with textContent only.
 */
(function () {
	'use strict';
	var W = window.ChaosWorldMapCore, C = window.ChaosBotMapCore;
	var $ = function (id) { return document.getElementById(id); };
	if (!W || !$('chaos-wm-data')) {
		return;
	}
	var data = JSON.parse($('chaos-wm-data').textContent), T = data.texts, meta = data.map;
	var byId = {};
	data.places.forEach(function (p) { byId[p.id] = p; });
	var off = {}, query = '', map = null, layer = null, floor = null, markers = {}, picked = null;

	function make(tag, cls, text) {
		var e = document.createElement(tag);
		e.className = cls || '';
		if (text !== undefined) {
			e.textContent = text;
		}
		return e;
	}

	function wanted(p) {
		return !off[p.kind] && (!query || W.matches(p, query));
	}

	// ------------------------------------------------------------------ the list
	var rows = Array.prototype.slice.call(document.querySelectorAll('#chaos-wm-list li'));
	var sections = Array.prototype.slice.call(document.querySelectorAll('#chaos-wm-list section'));

	function filterList() {
		var n = 0, left = {};
		rows.forEach(function (li) {
			var p = byId[li.getAttribute('data-id')], on = !!p && wanted(p);
			li.hidden = !on;
			if (on) {
				n++;
				left[p.kind] = true;
			}
		});
		sections.forEach(function (s) { s.hidden = !left[s.getAttribute('data-kind')]; });
		$('chaos-wm-status').textContent = n ? T.found.replace('{n}', n) : T.none;
		drawMarkers();
	}

	$('chaos-wm-search').addEventListener('input', function () {
		query = this.value.trim();
		filterList();
	});
	Array.prototype.forEach.call(document.querySelectorAll('#chaos-wm-kinds button'), function (b) {
		b.addEventListener('click', function () {
			var k = b.getAttribute('data-kind');
			off[k] = !off[k];
			b.classList.toggle('is-active', !off[k]);
			b.setAttribute('aria-pressed', off[k] ? 'false' : 'true');
			filterList();
		});
	});

	// ------------------------------------------------------------------ links
	Array.prototype.forEach.call(document.querySelectorAll('#chaos-worldmap .chaos-lang-switch'), function (a) {
		a.addEventListener('click', function () { a.hash = location.hash; });     // the other language opens at the same place
	});

	function copyLink(hash, button, label) {
		var url = location.href.split('#')[0] + hash;
		function done() {
			button.textContent = T.copied;
			setTimeout(function () { button.textContent = label; }, 2000);
		}
		function byHand() {
			window.prompt(label, url);
		}
		if (navigator.clipboard && navigator.clipboard.writeText) {
			navigator.clipboard.writeText(url).then(done, byHand);
		} else {
			byHand();
		}
	}

	// ------------------------------------------------------------------ the map
	function center() {
		return C.fromLatLng(meta, map.getCenter().lat, map.getCenter().lng);
	}

	function tabs(box, list, active, pick) {
		box.textContent = '';
		list.forEach(function (t) {
			var b = make('button', 'chaos-tab' + (t.id === active ? ' is-active' : ''), t.name);
			b.type = 'button';
			b.title = t.title || t.name;
			b.setAttribute('aria-pressed', t.id === active ? 'true' : 'false');
			b.addEventListener('click', function () { pick(t); });
			box.appendChild(b);
		});
	}

	function drawTabs() {
		var c = center(), here = W.regionAt(data.regions, c.x, c.y, floor);
		tabs($('chaos-wm-regions'), data.regions, here && here.id, function (r) { goRegion(r); });
		tabs($('chaos-wm-floors'), meta.floors.map(function (f) {
			return { id: f.z, name: W.floorName(f.z, T.ground), title: T.floor + ' ' + f.z };
		}).sort(function (a, b) { return a.id - b.id; }), floor, function (f) { setFloor(f.id); });
	}

	function setFloor(z) {
		if (z === floor || !meta.floors.some(function (f) { return f.z === z; })) {
			return;
		}
		floor = z;
		map.closePopup();
		layer.setUrl(C.tileUrl(meta, z));
		refresh();
	}

	function goRegion(r) {
		setFloor(r.box[4]);
		map.fitBounds([C.toLatLng(meta, r.box[0], r.box[3]), C.toLatLng(meta, r.box[2], r.box[1])]);
	}

	function popup(p) {
		var box = make('div', 'chaos-wm-pop');
		box.appendChild(make('strong', '', p.name));
		if (p.city) {
			box.appendChild(make('small', '', p.city));
		}
		box.appendChild(make('p', '', p.line));
		var b = make('button', 'chaos-btn chaos-btn--ghost', T.copy);
		b.type = 'button';
		b.addEventListener('click', function () { copyLink(W.placeHash(p.id), b, T.copy); });
		box.appendChild(b);
		return box;
	}

	function drawMarkers() {
		if (!map) {
			return;
		}
		var zoom = map.getZoom();
		data.places.forEach(function (p) {
			var on = p.id === picked ? p.at[2] === floor
				: p.at[2] === floor && wanted(p) && (query !== '' || W.shown(p.kind, zoom, meta.maxZoom));
			var m = markers[p.id];
			if (!on) {
				if (m) {
					m.remove();
					delete markers[p.id];
				}
				return;
			}
			if (!m) {
				var box = make('div', 'chaos-wm-mk chaos-wm-k--' + p.kind);
				box.appendChild(make('span', 'chaos-wm-mk__sig'));
				box.appendChild(make('span', 'chaos-wm-mk__lbl', p.name + (p.kind === 'hunt' ? ' ' + p.level.join('-') : '')));
				m = markers[p.id] = L.marker(C.toLatLng(meta, p.at[0], p.at[1]), {
					icon: L.divIcon({ className: 'chaos-wm-mk-icon', html: box, iconSize: [24, 24] }), title: p.name, alt: p.name,
					riseOnHover: true, zIndexOffset: p.kind === 'city' ? 500 : 0
				}).addTo(map);
				m.chaosBox = box;
				m.bindPopup(function () { return popup(p); }, { maxWidth: 260, autoPanPadding: [16, 16] });
				m.on('popupopen', function () { picked = p.id; mark(); });
				m.on('popupclose', function () { picked = null; mark(); });
			}
			m.chaosBox.classList.toggle('is-named', W.named(p.kind, zoom, meta.maxZoom));
		});
	}

	function mark() {
		Object.keys(markers).forEach(function (id) { markers[id].chaosBox.classList.toggle('is-selected', id === picked); });
		rows.forEach(function (li) { li.classList.toggle('is-selected', li.getAttribute('data-id') === picked); });
	}

	function refresh() {
		drawTabs();
		drawMarkers();
	}

	function openPlace(id) {
		var p = byId[id];
		if (!p || !p.at) {
			return false;
		}
		setFloor(p.at[2]);
		map.setView(C.toLatLng(meta, p.at[0], p.at[1]), Math.max(map.getZoom(), p.kind === 'city' || p.kind === 'hunt' ? meta.maxZoom - 1 : meta.maxZoom), { animate: false });
		picked = id;
		refresh();
		markers[id].openPopup();
		return true;
	}

	function openHash() {
		var h = W.parseHash(decodeURIComponent(location.hash));
		if (!h) {
			return false;
		}
		if (h.id) {
			return openPlace(h.id);
		}
		setFloor(h.z);
		map.setView(C.toLatLng(meta, h.x, h.y), h.zoom, { animate: false });
		return true;
	}

	function startMap() {
		var b = C.bounds(meta), all = L.latLngBounds(b[0], b[1]);
		map = L.map($('chaos-wm-map'), {
			crs: C.crs(L), minZoom: -1, maxZoom: meta.maxZoom + 2, zoomSnap: 0.5, attributionControl: false,
			maxBounds: all.pad(0.3), maxBoundsViscosity: 0.7
		});
		var first = data.places.filter(function (p) { return p.kind === 'city'; })[0];
		floor = data.regions.length ? data.regions[0].box[4] : meta.floors[0].z;
		if (first) {
			map.setView(C.toLatLng(meta, first.at[0], first.at[1]), meta.maxZoom - 2);
			floor = first.at[2];
		} else {
			map.fitBounds(all);
		}
		layer = L.tileLayer(C.tileUrl(meta, floor), {
			tileSize: C.TILE, minZoom: -1, maxZoom: meta.maxZoom + 2, minNativeZoom: 0, maxNativeZoom: meta.maxZoom, noWrap: true, bounds: all,
			errorTileUrl: 'data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==', className: 'chaos-wm__tile'
		}).addTo(map);
		refresh();
		openHash();
		map.on('moveend', refresh);
		window.addEventListener('hashchange', openHash);
		var share = $('chaos-wm-share'), label = share.textContent;
		share.addEventListener('click', function () {
			var c = center();
			copyLink(W.viewHash(Math.max(0, c.x), Math.max(0, c.y), floor, map.getZoom()), share, label);
		});
		$('chaos-wm-list').addEventListener('click', function (e) {
			var a = e.target.closest ? e.target.closest('a') : null;
			if (!a) {
				return;
			}
			e.preventDefault();
			var hash = a.getAttribute('href');
			history.replaceState(null, '', hash);
			openPlace(W.parseHash(hash).id);
			if (window.matchMedia && window.matchMedia('(max-width: 900px)').matches) {
				$('chaos-wm-map').scrollIntoView({ block: 'center' });
			}
		});
	}

	if (meta) {
		if (window.L && C) {
			startMap();
		} else {
			$('chaos-wm-error').textContent = T.noscript;
			$('chaos-wm-error').hidden = false;
		}
	}
	filterList();
}());
