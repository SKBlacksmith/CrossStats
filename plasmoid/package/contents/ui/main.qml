import QtQuick
import QtQuick.Layouts
import QtCore
import Qt.labs.folderlistmodel

import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as Plasma5Support

PlasmoidItem {
	id: widget

	// Desktop-only. KDE has no metadata key that refuses a panel: an applet's
	// `FormFactors` is matched against KRuntimePlatform, and libplasma clears
	// that list on a desktop session ("for now desktop always lists everything",
	// pluginloader.cpp), so a panel placement can't be rejected up front. The
	// refusal therefore lives here: any form factor but Planar gets a notice and
	// no data feed (see compactRepresentation) — a panel slot shows why, instead
	// of a widget that was never laid out for a panel.
	readonly property bool onDesktop: plasmoid.formFactor === PlasmaCore.Types.Planar

	// https://github.com/KDE/plasma-workspace/blob/master/dataengines/executable/executable.h
	// https://github.com/KDE/plasma-workspace/blob/master/dataengines/executable/executable.cpp
	// https://github.com/KDE/plasma-framework/blob/master/src/declarativeimports/core/datasource.h
	// https://github.com/KDE/plasma-framework/blob/master/src/declarativeimports/core/datasource.cpp
	// https://github.com/KDE/plasma-framework/blob/master/src/plasma/scripting/dataenginescript.cpp
	Plasma5Support.DataSource {
		id: executable
		engine: "executable"
		connectedSources: []
		onNewData: (sourceName, data) => {
			var exitCode = data["exit code"]
			var exitStatus = data["exit status"]
			var stdout = data["stdout"]
			var stderr = data["stderr"]
			exited(sourceName, exitCode, exitStatus, stdout, stderr)
			disconnectSource(sourceName) // cmd finished
		}
		function exec(cmd) {
			if (cmd) {
				connectSource(cmd)
			}
		}
		signal exited(string cmd, int exitCode, int exitStatus, string stdout, string stderr)
	}

	// Force a unique source per invocation. The executable DataSource keys its
	// sources by the command string and silently drops connectSource() for a
	// string that is still connected; with a no-output command like
	// `pirostats page next` the engine can also suppress the (identical, empty)
	// data update, so the source never delivers newData, is never disconnected,
	// and every later same-direction scroll is a no-op — the "wheel goes dead
	// after a quick reverse" bug. A trailing shell comment (# n) makes each call
	// a distinct source that runs and disconnects cleanly. Safe: the engine runs
	// the command through a shell. Only fire-and-forget actions (paging) use
	// this; the tooltip cat keeps its stable source name, which onExited
	// matches on.
	property int execNonce: 0
	function execOnce(cmd) {
		if (cmd)
			executable.exec(cmd + " # " + (++execNonce))
	}

	function performMouseWheelUp() {
		execOnce(plasmoid.configuration.mousewheelUpCommand)
	}

	function performMouseWheelDown() {
		execOnce(plasmoid.configuration.mousewheelDownCommand)
	}

	// One wheel gesture, one page. A movement of the wheel emits a burst of events
	// (this device sends several per flick); we turn a page on the FIRST event of
	// a gesture, then stay quiet for the rest of it. A gesture is "in progress"
	// until the events stop for wheelGestureGapMs — every event pushes that idle
	// deadline out — so a long/continuous scroll is still ONE page, and paging
	// again needs a fresh gesture (a brief pause, then scroll). This is the leading
	// edge + idle-reset, not a fixed-window debounce, which re-fired every window
	// and paged continuously while you kept scrolling. Tune wheelGestureGapMs:
	// longer groups more into one gesture (and lengthens the pause needed to page
	// again); shorter splits a bursty flick sooner.
	readonly property int wheelGestureGapMs: 200
	property bool wheelInGesture: false
	function wheelStep(delta) {
		if (delta === 0)
			return
		if (!wheelInGesture) {
			wheelInGesture = true
			if (delta > 0)
				performMouseWheelUp()
			else
				performMouseWheelDown()
			// No catch-up needed: the notch bumps the daemon's page counter, the daemon
			// rewrites the tooltip, and the watcher brings it in on its own.
		}
		wheelGestureEnd.restart()   // any event extends the current gesture
	}
	// The gesture ends once the wheel has been idle this long; the next event then
	// starts a new gesture (and turns the next page).
	Timer {
		id: wheelGestureEnd
		interval: widget.wheelGestureGapMs
		onTriggered: widget.wheelInGesture = false
	}

	// The family every text here is drawn with: the configured one if it is
	// installed, otherwise the fixed-width font of the KDE font settings. Never the
	// proportional UI font: the layout pads columns with spaces, so it only holds
	// in a monospace font.
	readonly property string textFamily: {
		var f = plasmoid.configuration.fontFamily
		return (f && Qt.fontFamilies().indexOf(f) >= 0) ? f : Kirigami.Theme.fixedWidthFont.family
	}

	Item {
		id: config
		// The daemon publishes into a per-user runtime directory, and we resolve the
		// very same one it does: QStandardPaths' RuntimeLocation IS $XDG_RUNTIME_DIR
		// on Linux, which is what the daemon reads (see src/runtime.py). So the path
		// is written down in neither the kcfg nor the daemon's config — the two sides
		// derive it and cannot drift apart. It also can't be a kcfg default: /run/user/
		// <uid> isn't knowable when the package is built and installed system-wide.
		// writableLocation returns a url ("file:///run/user/1000"); the cats need a
		// plain path, the watcher needs the url.
		readonly property string runtimeDir:
			StandardPaths.writableLocation(StandardPaths.RuntimeLocation)
				.toString().replace(/^file:\/\//, "") + "/pirostats"
		readonly property url runtimeUrl: "file://" + runtimeDir
		// Not a knob: this cat and the geometry write below are the whole contract
		// with the daemon, not commands anyone is meant to swap out.
		readonly property string tooltipCommand: "cat " + runtimeDir + "/tooltip.html"
		// Written by the widget: the desktop's own usable width, glyph advance and
		// fit flag.
		readonly property string desktopGeomFile: runtimeDir + "/state/geom-desktop"
		readonly property color textColor: plasmoid.configuration.textColor || Kirigami.Theme.textColor

	}

	// https://stackoverflow.com/questions/4842424/list-of-ansi-color-escape-sequences
	property var ansiColors: ({
		30: '#000000', // Black
		31: '#aa0000', // Red
		32: '#00aa00', // Green
		33: '#aa6500', // Yellow
		34: '#0000aa', // Blue
		35: '#aa00aa', // Magenta
		36: '#00aaaa', // Cyan
		37: '#aaaaaa', // White
		90: '#656565', // Bright Black
		91: '#ff6565', // Bright Red
		92: '#65ff65', // Bright Green
		93: '#ffff65', // Bright Yellow
		94: '#6565ff', // Bright Blue
		95: '#ff65ff', // Bright Magenta
		96: '#65ffff', // Bright Cyan
		97: '#ffffff', // Bright White
	})
	function resetState(state) {
		var out = state.closeTags.join(' ')
		state.bold = false
		state.closeTags = []
		return out
	}
	function parseAnsiCode(n, i, tokens, state) {
		if (n == 0) { // Reset
			return resetState(state)
		} else if (n == 1) {
			state.closeTags.push('</b>')
			state.bold = true
			return '<b>'
		} else if (30 <= n && n <= 37 || 90 <= n && n <= 97) {
			if (state.bold && 30 <= n && n <= 37) {
				// Bold also intensifies the colors to "Bright".
				// 30 => 90
				n += 60
			}
			var hexColor = ansiColors[n]
			state.closeTags.push('</font>')
			return '<font color="' + hexColor + '">'
		} else {
			return ''
		}
	}
	// https://stackoverflow.com/questions/4745317/converting-integers-to-hex-string-in-javascript
	function formatHexInt(n) {
		var num = Number(n)
		if (isNaN(num)) {
			return "00"
		}
		num = Math.max(0, Math.min(num, 255))
		var str = num.toString(16)
		return str.length == 1 ? '0' + str : str
	}
	function rgbToHex(r, g, b) {
		return '#' + formatHexInt(r) + formatHexInt(g) + formatHexInt(b)
	}
	function parseColorMode(i, tokens) {
		var colorMode = parseInt(tokens[++i], 10)
		if (colorMode == 2) { // RGB
			var r = parseInt(tokens[++i], 10)
			var g = parseInt(tokens[++i], 10)
			var b = parseInt(tokens[++i], 10)
			return rgbToHex(r, g, b)
		} else if (colorMode == 5) { // Preset of 256 colors
			// Logic taken from Konsole
			// https://invent.kde.org/utilities/konsole/-/blob/master/src/autotests/CharacterColorTest.cpp#L159
			var n = parseInt(tokens[++i], 10)
			if (0 <= n && n <= 7) { // Normal
				var u = n + 30
				return ansiColors[u]
			} else if (8 <= n && n <= 15) { // Bright
				var u = n - 8 + 90
				return ansiColors[u]
			} else if (16 <= n && n <= 231) { // 212
				var u = n - 16
				var r = Math.floor(((u / 36) % 6) != 0 ? (40 * ((u / 36) % 6) + 55) : 0)
				var g = Math.floor(((u / 6) % 6) != 0 ? (40 * ((u / 6) % 6) + 55) : 0)
				var b = Math.floor(((u / 1) % 6) != 0 ? (40 * ((u / 1) % 6) + 55) : 0)
				return rgbToHex(r, g, b)
			} else if (232 <= n && n <= 255) {
				var gray = Math.floor((n - 232) * 10 + 8)
				return rgbToHex(gray, gray, gray)
			}
		}
		return null
	}
	function parseAnsiEscape(codes, state) {
		var tokens = codes.split(';')
		var out = ''
		for (var i = 0; i < tokens.length; i++) {
			tokens[i] = parseInt(tokens[i], 10)
		}
		for (var i = 0; i < tokens.length; i++) {
			var token = tokens[i]
			if (token == 38) { // Set FG
				var hexColor = parseColorMode(i, tokens)
				if (hexColor) {
					state.closeTags.push('</font>')
					out += '<font color="' + hexColor + '">'
				}
			} else if (token == 48) { // Set BG
				var hexColor = parseColorMode(i, tokens)
				// Ignore
			} else {
				out += parseAnsiCode(token, i, tokens, state)
			}
		}
		return out
	}

	// The daemon's full render: the whole widget body.
	property string tooltipText: ''

	// Desktop "no background" look: with the widget transparent on the wallpaper,
	// the daemon's own base colors (grey labels, cyan titles, dark "good"/"active"
	// values) lose contrast. Force those to one flat color — white or black, the
	// user's pick — by appending a CSS rule that overrides exactly those classes.
	// It lands last inside the daemon's <style>, so at equal specificity it wins.
	// Threshold classes (.warn/.crit/.deactive) and the colored bars are left out,
	// so alerts keep their meaning. Plain values carry no color class and inherit
	// the Text color instead (set on bodyText), so this rule need not name them.
	function desktopRecolor(html, color) {
		// The inactive pager dots (pages you haven't scrolled to) stay dimmer than
		// the active one: the chosen text color blended halfway to mid-grey. Kept a
		// solid 6-digit color on purpose — Qt's RichText CSS may not parse the
		// 8-digit alpha form — and it works for any picked color, not a fixed grey.
		var c = Qt.color(color)
		var dim = Qt.rgba((c.r + 0.5) / 2, (c.g + 0.5) / 2, (c.b + 0.5) / 2, 1).toString()
		// Each selector must be at least as specific as the base rule it overrides,
		// or the base wins despite ours coming later: .active is set by the base as
		// ".tooltip .active" (two classes), so a bare ".active" here would lose and
		// e.g. the SMART "OK" value would keep its default color.
		var rule = ".tooltip .title,.tooltip .label,.tooltip .aux,.good,.tooltip .active,"
			+ ".tooltip .pager .on,.tooltip .page{color:" + color + ";}"
			+ ".tooltip .pager .off{color:" + dim + ";}"
			// The rule under each section title is a thin block tinted with
			// background-color, not color, so recolor it separately to match.
			+ ".tooltip .title-rule{background-color:" + color + ";}"
		return html.replace("</style>", rule + "</style>")
	}

	function formatOutputText(stdout) {
		var formattedText = stdout
		if (formattedText.length >= 1 && formattedText[formattedText.length-1] == '\n') {
			formattedText = formattedText.substr(0, formattedText.length-1)
		}

		// Terminal Colors (Issue #7)
		var state = {
			html: false,
			bold: false,
			closeTags: [],
		}
		formattedText = formattedText.replace(/\033\[(\d+(;\d+)*)?m/g, function(match, p1, p2){
			state.html = true
			if (typeof p1 === 'string') {
				return parseAnsiEscape(p1, state)
			} else { // \033[m is Reset
				return parseAnsiEscape('0', state)
			}
		})
		formattedText += resetState(state)

		// Output is always rendered as rich text (see textFormat: Text.RichText
		// below), so newlines must always be encoded, and bold must be applied
		// as an explicit <b> tag: font.weight on the Text item does not reliably
		// propagate into nested <font> spans once the content contains HTML
		// (the color tags above) — same mechanism already used for the ANSI
		// bold escape (\033[1m) in parseAnsiCode().
		formattedText = formattedText.replace(/\n/g, '<br>')
		if (plasmoid.configuration.bold) {
			formattedText = '<b>' + formattedText + '</b>'
		}
		return formattedText
	}

	Connections {
		target: executable
		function onExited(cmd, exitCode, exitStatus, stdout, stderr) {
			// Match by prefix: the paging commands carry a " # <nonce>" suffix
			// (see execOnce) to dodge the DataSource's duplicate-source dropping.
			// The cat is the only source whose output we keep.
			if (config.tooltipCommand !== "" && cmd.indexOf(config.tooltipCommand) === 0) {
				widget.tooltipText = formatOutputText(stdout)
			}
		}
	}

	function readTooltip() {
		// Nothing to feed a panel slot: the refusal notice is the whole story there.
		if (!widget.onDesktop)
			return
		executable.exec(config.tooltipCommand)
	}

	// One clock, and it is not ours: the daemon's poll_interval. It rewrites
	// tooltip.html on every poll, and we read on the notification rather than on
	// a tick of our own — so a frame reaches the widget as soon as it exists,
	// instead of aging up to a poll first, and a poll_interval the applet never
	// hears about can no longer alias against our own rate.
	//
	// Watching the DIRECTORY, not the file, is load-bearing: the daemon publishes by
	// writing a tmp and renaming over the target, which swaps the inode out from under
	// any watch on the file itself. This is inotify (FolderListModel), not an mtime
	// poll — verified to catch every write at a 700ms cadence, faster than mtime's 1s
	// granularity could resolve. Nothing else may live in that directory; see
	// src/runtime.py.
	FolderListModel {
		id: outputWatcher
		folder: config.runtimeUrl
		nameFilters: ["*.html"]
		showDirs: false
		// nameFilters picks the model's ROWS, it does not filter notifications: every
		// write in the directory notifies every model watching it. That costs nothing
		// here — the daemon writes both files every poll anyway, so there is nothing
		// to tell apart. One poll emits a handful of signals (each file a rename-over
		// tmp); the debounce collapses them into exactly one read.
		onDataChanged: readDebounce.restart()
		onRowsInserted: readDebounce.restart()
	}

	// Not a clock: no rate of its own, only a coalescing window. Restarted by every
	// notification, so it fires once the directory has been quiet for 50ms — i.e.
	// once per poll, after the last rename, with the file complete on disk.
	Timer {
		id: readDebounce
		interval: 50
		onTriggered: widget.readTooltip()
	}

	// Boot-race recovery. The daemon's systemd unit is ordered After=graphical-
	// session.target, i.e. after plasmashell, so at login the runtime directory
	// usually does not exist yet when this applet loads. A FolderListModel pointed
	// at a missing directory never attaches its inotify watch and never notices the
	// directory being created and filled later — so the widget stays blank until it
	// is removed and re-added (reported as "blank on every reboot"). Until the
	// first frame arrives, re-point the watcher (re-assigning folder forces a fresh
	// scan and a fresh watch now that the directory may exist, exactly what remove/
	// re-add does by hand) and re-cat. The `running` binding stops it on its own the
	// moment the first non-empty read lands, so it costs nothing once we're up.
	Timer {
		id: bootstrap
		interval: 1000
		repeat: true
		running: widget.tooltipText === ""
		onTriggered: {
			outputWatcher.folder = ""
			outputWatcher.folder = config.runtimeUrl
			widget.readTooltip()
		}
	}

	Component.onCompleted: widget.readTooltip()

	// Plasma's own widget background, on when showBackground is set (the desktop
	// "with background" look); off leaves the widget transparent on the wallpaper
	// (the "conky" look, where legibility comes from the forced text color in
	// bodyText).
	Plasmoid.backgroundHints: plasmoid.configuration.showBackground ? PlasmaCore.Types.DefaultBackground : PlasmaCore.Types.NoBackground

	// The widget itself. On a Planar applet the full representation IS the widget:
	// there is no compact form and no popup, so this is the only view that renders.
	fullRepresentation: Item {
		id: body
		// Size to the content; "Fill the widget width" (desktopFit) keeps the width
		// Plasma gives the widget instead of snapping back to the text, and
		// publishes fit=1 so the daemon renders the pages to it (see
		// config._apply_desktop_width).
		readonly property int contentWidth: bodyMeasure.contentWidth + bodyText.leftPadding + bodyText.rightPadding

		readonly property bool fitWidth: widget.onDesktop && plasmoid.configuration.desktopFit

		// Plasma hands a desktop widget no resize handle, and a Layout-driven item
		// ignores the frame it is given, so the width is set here: "Width, px" in
		// the Appearance page (0 = fit the content as before).
		readonly property int wantedWidth: plasmoid.configuration.desktopWidth > 0
			? plasmoid.configuration.desktopWidth : contentWidth

		Layout.minimumWidth: fitWidth ? 1 : contentWidth
		Layout.maximumWidth: fitWidth ? 100000 : contentWidth
		Layout.preferredWidth: fitWidth ? wantedWidth : contentWidth
		Layout.minimumHeight: fitWidth ? 1 : bodyText.contentHeight + bodyText.topPadding + bodyText.bottomPadding
		Layout.maximumHeight: fitWidth ? 100000 : bodyText.contentHeight + bodyText.topPadding + bodyText.bottomPadding
		Layout.preferredHeight: fitWidth ? Math.max(bodyText.height, 1)
		                              : bodyText.contentHeight + bodyText.topPadding + bodyText.bottomPadding

		// The daemon's fit must follow the widget's real width, not the other way
		// round; this metric gives it the glyph advance at the widget's own font
		// (the one the text — and so the graphs page — is actually drawn with).
		TextMetrics {
			id: bodyGlyphMetrics
			font: bodyText.font
			text: "██████████"
			onAdvanceWidthChanged: body.publishGeometry()
		}
		// The widget publishes its own geometry to state/geom-desktop: usable is
		// the text area inside the padding, the advance is the real glyph advance
		// at the widget's own font, and the fit flag says whether the widget holds
		// that width ([display].desktop_fit) or sizes itself to the content.
		property string lastGeom: ""
		property int geomNonce: 0
		function publishGeometry() {
			// A panel slot never renders this item, but the guard costs nothing and
			// keeps a forced panel placement from publishing a bogus geometry.
			if (!widget.onDesktop)
				return
			var usable = bodyText.width - bodyText.leftPadding - bodyText.rightPadding
			if (usable <= 0 || bodyGlyphMetrics.advanceWidth <= 0)
				return
			var line = usable + " " + (bodyGlyphMetrics.advanceWidth / 10) + " "
				+ (body.fitWidth ? 1 : 0)
			if (line === lastGeom)
				return
			lastGeom = line
			// Unique comment per call: the executable DataSource keys sources by
			// command string and silently drops exact repeats, which is how a
			// re-publish of the same width could vanish.
			executable.exec(
				"sh -c 'mkdir -p " + config.runtimeDir + "/state && "
				+ "printf \"%s %s %s\\n\" " + line
				+ " > " + config.desktopGeomFile + "' # " + (++geomNonce))
		}
		// Best effort: if this does not run, the file goes away with the session —
		// a stale geometry must never keep driving the daemon after the widget
		// is gone.
		Component.onDestruction: {
			if (widget.onDesktop)
				executable.exec("rm -f " + config.desktopGeomFile)
		}
		// A drag is a resize too: remember where it ended, so the width survives
		// restarts and the layout stops re-deriving it from the text.
		Timer {
			id: widthSave
			interval: 800
			onTriggered: {
				if (body.fitWidth && body.width > 0)
					plasmoid.configuration.desktopWidth = Math.round(body.width)
			}
		}
		onWidthChanged: {
			publishGeometry()
			if (fitWidth)
				widthSave.restart()
		}
		onFitWidthChanged: publishGeometry()
		Component.onCompleted: publishGeometry()
		// The config object doesn't always notify a property change for a key that
		// was added after the applet was created, so re-publish on any config edit
		// and once a second while on the desktop (publishGeometry is a no-op when
		// nothing changed).
		Connections {
			target: plasmoid.configuration
			function onDesktopFitChanged() { body.publishGeometry() }
			function onTooltipFontSizeChanged() { body.publishGeometry() }
			function onFontFamilyChanged() { body.publishGeometry() }
			function onDesktopWidthChanged() { body.publishGeometry() }
		}
		// Safety net: the width can change without a signal reaching this item (a
		// container relayout, a font switch). publishGeometry is a no-op when the
		// line is unchanged, so a cheap poll costs nothing.
		Timer {
			interval: 1000
			running: widget.onDesktop
			repeat: true
			onTriggered: body.publishGeometry()
		}

		MouseArea {
			anchors.fill: parent
			acceptedButtons: Qt.NoButton
			// Paging: the wheel turns the daemon's page counter; the popup that used
			// to follow it is gone, so the widget regrows in place.
			onWheel: (wheel) => {
				wheel.accepted = true
				widget.wheelStep(wheel.angleDelta.y || wheel.angleDelta.x)
			}
		}

		Text {
			id: bodyMeasure
			visible: false
			width: 1
			text: widget.tooltipText
			textFormat: Text.RichText
			wrapMode: Text.NoWrap
			elide: Text.ElideNone
			font.pointSize: plasmoid.configuration.tooltipFontSize
			font.family: widget.textFamily
			font.weight: plasmoid.configuration.bold ? Font.Bold : Font.Normal
			font.italic: plasmoid.configuration.italic
			font.underline: plasmoid.configuration.underline
			fontSizeMode: Text.FixedSize
		}

		Text {
			id: bodyText
			anchors.fill: parent
			// In the transparent mode, force the base text color (plain values
			// inherit this Text color) and recolor the classed base text via the
			// injected CSS rule; thresholds stay untouched. With a background the
			// daemon's own colors stand.
			readonly property bool conkyMode: !plasmoid.configuration.showBackground
			// Empty config means "default" (ColorField stores "" for its default),
			// so fall back to the kcfg defaults here.
			readonly property string txtColor: plasmoid.configuration.desktopTextColor || "#ffffff"
			readonly property string outlineColor: plasmoid.configuration.desktopOutlineColor || "#000000"
			text: conkyMode ? widget.desktopRecolor(widget.tooltipText, txtColor)
			                : widget.tooltipText
			textFormat: Text.RichText
			color: conkyMode ? txtColor : config.textColor
			// Optional halo in conky mode so the text reads on a busy wallpaper; it
			// rings every glyph, threshold colors included. Color is the user's pick
			// (default black, which sits well under white text).
			style: (conkyMode && plasmoid.configuration.desktopOutline) ? Text.Outline : Text.Normal
			styleColor: outlineColor
			horizontalAlignment: Text.AlignLeft
			wrapMode: Text.NoWrap
			elide: Text.ElideNone
			font.pointSize: plasmoid.configuration.tooltipFontSize
			font.family: widget.textFamily
			font.weight: plasmoid.configuration.bold ? Font.Bold : Font.Normal
			font.italic: plasmoid.configuration.italic
			font.underline: plasmoid.configuration.underline
			fontSizeMode: Text.FixedSize
			leftPadding: 8
			rightPadding: 8
			topPadding: 8
			bottomPadding: 8
			lineHeight: plasmoid.configuration.tooltipLineHeight
			lineHeightMode: Text.ProportionalHeight
			linkColor: Kirigami.Theme.linkColor
			onLinkActivated: Qt.openUrlExternally(link)
		}
	}

	// Shown only where the widget has no business: a panel or the system tray.
	// The data feed is not started there (see readTooltip's callers, all gated on
	// the desktop), so this is the whole panel-side rendering: a plain refusal
	// instead of a widget that was designed for the desktop's room.
	compactRepresentation: Item {
		Layout.preferredWidth: notice.implicitWidth
		Layout.preferredHeight: notice.implicitHeight
		Layout.minimumWidth: notice.implicitWidth
		Layout.minimumHeight: notice.implicitHeight
		Text {
			id: notice
			anchors.centerIn: parent
			text: i18n("Desktop only")
			font.pointSize: Kirigami.Theme.defaultFont.pointSize
			color: Kirigami.Theme.textColor
		}
	}
}
