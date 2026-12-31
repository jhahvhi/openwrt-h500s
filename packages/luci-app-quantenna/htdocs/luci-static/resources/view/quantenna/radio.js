'use strict';
'require view';
'require form';
'require rpc';
'require poll';
'require uci';
'require network';
'require ui';
'require dom';

var callStatus = rpc.declare({ object: 'quantenna', method: 'status', expect: { '': {} } });
var callChannels = rpc.declare({ object: 'quantenna', method: 'channels', params: ['bw'], expect: { channels: [] } });
var callRestart = rpc.declare({ object: 'quantenna', method: 'restart', expect: { '': {} } });
var callApply = rpc.declare({ object: 'quantenna', method: 'apply', expect: { '': {} } });

function fmtTime(s) {
	s = +s || 0;
	var d = Math.floor(s / 86400), h = Math.floor(s / 3600) % 24, m = Math.floor(s / 60) % 60;
	return (d ? d + 'd ' : '') + (h ? h + 'h ' : '') + m + 'm ' + (s % 60) + 's';
}

function fmtBytes(b) {
	b = +b || 0;
	var u = ['B', 'KB', 'MB', 'GB', 'TB'], i = 0;
	while (b >= 1024 && i < u.length - 1) { b /= 1024; i++; }
	return b.toFixed(i ? 1 : 0) + ' ' + u[i];
}

function signalIcon(rssi) {
	var q = rssi >= -55 ? '75-100' : rssi >= -65 ? '50-75' : rssi >= -75 ? '25-50' : rssi >= -85 ? '0-25' : '0';
	return E('img', { src: L.resource('icons/signal-' + q + '.png'), style: 'vertical-align:middle;margin-right:4px' });
}

return view.extend({
	load: function() {
		return Promise.all([
			callStatus().catch(function() { return {}; }),
			callChannels(80).catch(function() { return []; }),
			callChannels(40).catch(function() { return []; }),
			callChannels(20).catch(function() { return []; }),
			uci.load('quantenna'),
			network.getNetworks()
		]);
	},

	renderStatus: function(st) {
		if (!st || !st.reachable)
			return E('em', {}, _('The Quantenna module is not responding (it may still be booting; it takes about a minute after power-on).'));

		var rows = [
			[_('Firmware'), st.firmware],
			[_('Radio'), st.started ? (st.rfstatus == 'On' ? _('On') : st.rfstatus) : _('Not started')]
		];
		if (st.started) {
			rows.push([_('Channel'), '%d (%d MHz)'.format(st.channel, st.bw)]);
			rows.push([_('Mode'), st.mode]);
			rows.push([_('Region'), (st.region || '').toUpperCase()]);
			rows.push([_('Noise'), '%d dBm'.format(st.noise)]);
			if (st.txpower) rows.push([_('Tx power'), '%d dBm'.format(st.txpower)]);
			rows.push([_('BSSID'), st.bssid]);
			(st.interfaces || []).forEach(function(i) { rows.push([_('SSID') + ' (' + i.ifname + ')', i.ssid]); });
		}

		var t = E('table', { 'class': 'table' }, rows.map(function(r) {
			return E('tr', { 'class': 'tr' }, [
				E('td', { 'class': 'td left', 'width': '33%' }, r[0]),
				E('td', { 'class': 'td left' }, r[1] != null ? String(r[1]) : '-')
			]);
		}));

		var clients = st.clients || [];
		var ct = E('table', { 'class': 'table' }, [
			E('tr', { 'class': 'tr table-titles' }, [
				E('th', { 'class': 'th' }, _('MAC address')),
				E('th', { 'class': 'th' }, _('SSID')),
				E('th', { 'class': 'th' }, _('Signal / SNR')),
				E('th', { 'class': 'th' }, _('Rate (tx / rx)')),
				E('th', { 'class': 'th' }, _('Traffic (tx / rx)')),
				E('th', { 'class': 'th' }, _('Connected'))
			])
		].concat(clients.length ? clients.map(function(c) {
			var ssid = (st.interfaces || []).filter(function(i) { return i.ifname == c.ifname; })[0];
			return E('tr', { 'class': 'tr' }, [
				E('td', { 'class': 'td' }, c.mac),
				E('td', { 'class': 'td' }, ssid ? ssid.ssid : c.ifname),
				E('td', { 'class': 'td' }, [signalIcon(c.rssi), '%d dBm / %d dB'.format(c.rssi, c.snr)]),
				E('td', { 'class': 'td' }, '%d / %d Mbit/s'.format(c.tx_rate, c.rx_rate)),
				E('td', { 'class': 'td' }, fmtBytes(c.tx_bytes) + ' / ' + fmtBytes(c.rx_bytes)),
				E('td', { 'class': 'td' }, fmtTime(c.connected))
			]);
		}) : [E('tr', { 'class': 'tr placeholder' }, [E('td', { 'class': 'td', 'colspan': 6 }, E('em', {}, _('No clients connected')))])]));

		return E('div', {}, [t, E('h3', {}, _('Associated stations')), ct]);
	},

	render: function(data) {
		var self = this, st = data[0];
		var chans = { '80': data[1], '40': data[2], '20': data[3] };
		var networks = data[5];
		var m, s, o;

		var statusBox = E('div', { 'id': 'qtn-status' }, this.renderStatus(st));

		m = new form.Map('quantenna', _('5 GHz Wi-Fi (Quantenna)'),
			_('The 5 GHz radio of the H500-s is a separate Quantenna QT3740 module that boots from this router over TFTP and is configured through QCSAPI. Changes are applied to the module when you press "Save & Apply".'));

		s = m.section(form.NamedSection, 'radio', 'radio', _('Radio'));
		s.anonymous = true;

		o = s.option(form.Flag, 'enabled', _('Enable radio'));
		o.default = '1';
		o.rmempty = false;

		o = s.option(form.ListValue, 'region', _('Country / region'),
			_('Changing the region requires restarting the module.'));
		o.value('eu', _('Europe (EU)'));
		o.value('es', _('Spain (ES)'));
		o.value('us', _('United States (US)'));
		o.default = 'eu';

		o = s.option(form.ListValue, 'bw', _('Channel width'));
		o.value('20', '20 MHz');
		o.value('40', '40 MHz');
		o.value('80', '80 MHz');
		o.default = '80';

		o = s.option(form.ListValue, 'channel', _('Channel'),
			_('Channels 52-140 are DFS: the radio must listen for radar for at least one minute before transmitting.'));
		o.value('auto', _('auto'));
		var all = {};
		['20', '40', '80'].forEach(function(bw) { (chans[bw] || []).forEach(function(c) { all[c] = all[c] || []; all[c].push(bw); }); });
		Object.keys(all).map(Number).sort(function(a, b) { return a - b; }).forEach(function(c) {
			o.value(String(c), c + (c >= 52 ? ' (DFS)' : ''));
		});
		o.default = 'auto';
		o.validate = function(section_id, value) {
			if (value == 'auto') return true;
			var bwSel = this.section.formvalue(section_id, 'bw') || '80';
			if ((chans[bwSel] || []).length && chans[bwSel].indexOf(+value) < 0)
				return _('Channel %s cannot be used with %s MHz width').format(value, bwSel);
			return true;
		};

		o = s.option(form.Flag, 'beamforming', _('Beamforming'));
		o.default = '1';
		o.rmempty = false;

		o = s.option(form.Value, 'macaddr', _('MAC address'),
			_('Leave empty to derive it from the router MAC. Takes effect after restarting the module.'));
		o.datatype = 'macaddr';
		o.optional = true;

		o = s.option(form.Button, '_restart', _('Restart module'),
			_('Power-cycles the Quantenna module; it reloads its firmware and is reconfigured automatically (about 1-2 minutes).'));
		o.inputtitle = _('Restart');
		o.inputstyle = 'reset';
		o.onclick = function() {
			return callRestart().then(function() {
				ui.addNotification(null, E('p', _('The module is restarting. It will be back in 1-2 minutes.')), 'info');
			});
		};

		s = m.section(form.TypedSection, 'ssid', _('Wireless networks'),
			_('The main network uses interface wifi0. Extra networks (wifi1, wifi2, …) are carried to the router on their own VLAN; pick a different VLAN and a target network for each one.'));
		s.anonymous = false;
		s.addremove = true;
		s.addbtntitle = _('Add network');

		s.handleAdd = function(ev, name) {
			var used = {}, n = 1;
			uci.sections('quantenna', 'ssid').forEach(function(x) { used[x.ifname] = true; });
			while (used['wifi' + n]) n++;
			var sid = name || ('ssid' + n);
			uci.add('quantenna', 'ssid', sid);
			uci.set('quantenna', sid, 'ifname', 'wifi' + n);
			uci.set('quantenna', sid, 'vlan', String(100 + n * 100));
			uci.set('quantenna', sid, 'encryption', 'psk2');
			uci.set('quantenna', sid, 'enabled', '1');
			return this.map.save(null, true);
		};

		o = s.option(form.Flag, 'enabled', _('Enabled'));
		o.default = '1';
		o.rmempty = false;

		o = s.option(form.DummyValue, 'ifname', _('Interface'));

		o = s.option(form.Value, 'ssid', _('ESSID'));
		o.datatype = 'maxlength(32)';
		o.rmempty = false;

		o = s.option(form.ListValue, 'encryption', _('Encryption'));
		o.value('psk2', _('WPA2-PSK (AES)'));
		o.value('psk-mixed', _('WPA/WPA2-PSK mixed (TKIP+AES)'));
		o.value('none', _('No encryption (open network)'));
		o.default = 'psk2';

		o = s.option(form.Value, 'key', _('Key'));
		o.password = true;
		o.depends('encryption', 'psk2');
		o.depends('encryption', 'psk-mixed');
		o.datatype = 'wpakey';
		o.rmempty = false;

		o = s.option(form.Flag, 'hidden', _('Hide ESSID'));
		o.default = '0';

		o = s.option(form.Flag, 'isolate', _('Isolate clients'),
			_('Prevents clients of this network from talking to each other.'));
		o.default = '0';

		o = s.option(form.Value, 'vlan', _('VLAN'),
			_('VLAN used between the module and the router for this network. It appears on the router as interface wifi.<VLAN>.'));
		o.datatype = 'range(2,4094)';
		o.rmempty = false;

		o = s.option(form.ListValue, 'network', _('Network'),
			_('The router network (bridge) this wireless network joins. wifi.<VLAN> is added to it automatically.'));
		networks.forEach(function(n) {
			var name = n.getName();
			if (name != 'loopback' && n.getProtocol() == 'static') o.value(name, name);
		});
		o.default = 'lan';

		return m.render().then(function(mapEl) {
			poll.add(function() {
				return callStatus().then(function(st) {
					var box = document.getElementById('qtn-status');
					if (box) dom.content(box, self.renderStatus(st));
				});
			}, 5);
			var sec = E('div', { 'class': 'cbi-section' }, [E('h3', {}, _('Status')), statusBox]);
			var first = mapEl.querySelector('.cbi-section');
			if (first) first.parentNode.insertBefore(sec, first); else mapEl.appendChild(sec);
			return mapEl;
		});
	}
});
