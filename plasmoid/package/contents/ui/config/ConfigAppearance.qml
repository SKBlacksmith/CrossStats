import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami

import "../libconfig" as LibConfig

// The widget is desktop-only (a panel placement is refused in main.qml), so the
// page has no panel section and no "shown only in a panel" branches: everything
// below applies to the widget as it actually renders.
LibConfig.FormKCM {
	id: root

	// ── Font ─────────────────────────────────────────────────
	LibConfig.Heading {
		text: i18n("Font")
	}
	LibConfig.FontFamily {
		Kirigami.FormData.label: i18n("Font Family:")
		configKey: 'fontFamily'
		monospaceOnly: true
	}
	LibConfig.TextFormat {
		boldConfigKey: 'bold'
		italicConfigKey: 'italic'
		underlineConfigKey: 'underline'
	}
	LibConfig.SpinBox {
		Kirigami.FormData.label: i18n("Font Size:")
		configKey: 'tooltipFontSize'
		suffix: i18n("px")
	}
	LibConfig.SpinBox {
		Kirigami.FormData.label: i18n("Line Height:")
		configKey: 'tooltipLineHeight'
		decimals: 2
		minimumValue: 0.5
		maximumValue: 3.0
		stepSize: 5
	}

	// ── Look ─────────────────────────────────────────────────
	// Two looks for the widget on the desktop. With a background it's a solid
	// panel; without, it's transparent on the wallpaper and the text is forced to
	// one flat color for legibility — white or black — with threshold colors kept.
	LibConfig.Heading {
		text: i18n("Look")
	}
	LibConfig.CheckBox {
		Kirigami.FormData.label: i18n("Background:")
		configKey: 'showBackground'
		text: i18n("Solid panel behind the widget")
	}
	// Text color and halo exist for the transparent look only: with a solid panel
	// the daemon's own colors stand and the halo is not drawn.
	LibConfig.ColorField {
		visible: !plasmoid.configuration.showBackground
		Kirigami.FormData.label: i18n("Text color:")
		configKey: 'desktopTextColor'
		defaultColor: '#ffffff'
		showAlphaChannel: false
	}
	LibConfig.CheckBox {
		visible: !plasmoid.configuration.showBackground
		Kirigami.FormData.label: i18n("Outline:")
		configKey: 'desktopOutline'
		text: i18n("Halo around the text")
	}
	LibConfig.ColorField {
		visible: !plasmoid.configuration.showBackground && plasmoid.configuration.desktopOutline
		Kirigami.FormData.label: i18n("Outline color:")
		configKey: 'desktopOutlineColor'
		defaultColor: '#000000'
		showAlphaChannel: false
	}

	// ── Width ────────────────────────────────────────────────
	LibConfig.CheckBox {
		Kirigami.FormData.label: i18n("Width:")
		configKey: 'desktopFit'
		text: i18n("Fill the widget width")
	}
	LibConfig.SpinBox {
		visible: plasmoid.configuration.desktopFit
		Kirigami.FormData.label: i18n("Width, px (0 = fit text):")
		configKey: 'desktopWidth'
		minimumValue: 0
		maximumValue: 2000
	}

}
