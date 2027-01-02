import QtQuick 2.6
import Sailfish.Silica 1.0

Page {
    id: page
    property var store
    function t(de,en) { return store.t(de,en) }
    onStatusChanged: if (status===PageStatus.Active) store.checkHelper()
    backNavigation: !store.saving
    SilicaFlickable {
        anchors.fill: parent
        contentHeight: controls.height + Theme.paddingLarge
        Column {
            id: controls
            width: parent.width
            enabled: !store.saving
            PageHeader { title: page.t("Einstellungen","Settings"); description: "SailStore 0.1.0-26" }
            Label {
                visible: store.settingsError
                x: Theme.horizontalPageMargin
                width: parent.width-2*x
                wrapMode: Text.Wrap
                text: page.t("Einstellungen konnten nicht gespeichert werden.","Could not save settings.")
            }
            ComboBox {
                width: parent.width
                label: page.t("Sprache","Language")
                currentIndex: ["system","de","en"].indexOf(store.prefs.language)
                menu: ContextMenu {
                    MenuItem { text: page.t("Systemsprache","System language"); onClicked: store.setPref("language","system") }
                    MenuItem { text: "Deutsch"; onClicked: store.setPref("language","de") }
                    MenuItem { text: "English"; onClicked: store.setPref("language","en") }
                }
            }
            TextSwitch {
                text: page.t("System-Apps anzeigen","Show system apps")
                description: page.t("AppSupport und microG unter „Installiert“ einblenden.","Include AppSupport and microG under Installed.")
                checked: !!store.prefs.showSystem
                automaticCheck: false
                onClicked: store.setPref("showSystem",!checked)
            }
            SectionHeader { text: page.t("Android-Hilfsapp","Android helper") }
            Column {
                x: Theme.horizontalPageMargin
                width: parent.width-2*x
                spacing: Theme.paddingMedium
                Label {
                    width: parent.width
                    wrapMode: Text.Wrap
                    font.pixelSize: Theme.fontSizeSmall
                    text: !store.helperStatus ? page.t("Prüfe Installation …","Checking installation …")
                        : store.helperStatus==="unknown" ? page.t("AppSupport prüfen.","Check AppSupport.")
                        : store.helperStatus==="missing" ? page.t("Zum Installieren, Entfernen und Archivieren wird die Hilfsapp 0.3 benötigt.",
                            "Helper 0.3 is required to install, uninstall and archive apps.")
                        : page.t("Installiert","Installed")+(store.helperStatus==="installed" ? "" : " · "+store.helperStatus)
                }
                HelperButton {
                    store: page.store
                    visible: store.helperStatus==="missing" || store.helperStatus==="unknown"
                }
                Label {
                    visible: store.helperOpenError && store.helperStatus==="missing"
                    width: parent.width
                    wrapMode: Text.Wrap
                    text: page.t("Installationsdialog konnte nicht geöffnet werden.","Could not open the installer.")
                }
            }
            SectionHeader { text: "Google Play" }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width-2*x
                wrapMode: Text.Wrap
                font.pixelSize: Theme.fontSizeSmall
                text: page.t("SailStore nutzt Google Play anonym. SailStore erhält keinen Zugriff auf dein Konto.",
                             "SailStore uses Google Play anonymously. SailStore does not receive access to your account.")
            }
            SectionHeader { text: "Updates" }
            TextSwitch {
                text: page.t("Automatisch prüfen","Check automatically")
                description: page.t("Auch bei geschlossener App. Paketnamen werden an Google Play gesendet. Ausgeschlossene Apps und bekannte F-Droid-Installationen bleiben davon ausgenommen. Keine automatische Installation.",
                                    "Runs even when closed. Sends package names to Google Play except for excluded apps and known F-Droid installs. Never installs automatically.")
                checked: store.prefs.automatic
                automaticCheck: false
                onClicked: store.setPref("automatic",!checked)
            }
            ComboBox {
                width: parent.width
                visible: store.prefs.automatic
                label: page.t("Prüfintervall","Check interval")
                currentIndex: [6,12,24].indexOf(store.prefs.hours)
                menu: ContextMenu {
                    MenuItem { text: page.t("6 Stunden","6 hours"); onClicked: store.setPref("hours",6) }
                    MenuItem { text: page.t("12 Stunden","12 hours"); onClicked: store.setPref("hours",12) }
                    MenuItem { text: page.t("24 Stunden","24 hours"); onClicked: store.setPref("hours",24) }
                }
            }
            TextSwitch {
                enabled: store.prefs.automatic
                text: page.t("Benachrichtigungen","Notifications")
                description: page.t("Bei verfügbaren Updates nach der automatischen Prüfung.","When an automatic check finds updates.")
                checked: store.prefs.notify
                automaticCheck: false
                onClicked: store.setPref("notify",!checked)
            }
            SectionHeader { text: page.t("Downloads und Quellen","Downloads and sources") }
            TextSwitch {
                text: page.t("Downloads nur über WLAN","Download over Wi-Fi only")
                description: page.t("Gilt für APKs, den F-Droid-Katalog und automatische Prüfungen. Manuelle Play-Suchen und Bilder können mobile Daten nutzen.","Applies to APKs, the F-Droid index and automatic checks. Manual Play searches and images can use mobile data.")
                checked: store.prefs.wifi
                automaticCheck: false
                onClicked: store.setPref("wifi",!checked)
            }
            TextSwitch {
                text: page.t("APKs automatisch archivieren","Archive APKs automatically")
                description: page.t("Behält alle geprüften Downloads, auch bei abgebrochener Installation. Benötigt zusätzlichen Speicher.","Keeps verified downloads even if installation is cancelled. Uses additional storage.")
                checked: store.prefs.archive
                automaticCheck: false
                onClicked: store.setPref("archive",!checked)
            }
            TextSwitch {
                text: "F-Droid"
                description: page.t("Zusätzliche Quelle unter Suche. Die erste Suche lädt den signierten Katalog. Unterschiedliche Signaturen können einen Quellenwechsel verhindern.","Adds a source under Search. The first search downloads the signed index. Different signatures may prevent switching sources.")
                checked: store.prefs.fdroid
                automaticCheck: false
                onClicked: store.setPref("fdroid",!checked)
            }
        }
        VerticalScrollDecorator {}
    }
}
