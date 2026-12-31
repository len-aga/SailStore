import QtQuick 2.6
import Sailfish.Silica 1.0

Column {
    id: picker
    property var store
    property var rows: []
    property bool expanded: false
    property bool loading: false
    property bool failed: false
    property bool loaded: false
    signal lookup()
    signal download(string code)
    function t(de,en) { return store.t(de,en) }
    width: parent.width
    spacing: Theme.paddingMedium
    Button {
        width: parent.width
        text: picker.expanded ? picker.t("Auswahl schließen","Close selection") : picker.t("Version auswählen","Choose version")
        onClicked: picker.expanded=!picker.expanded
    }
    Column {
        visible: picker.expanded
        width: parent.width
        spacing: Theme.paddingMedium
        Label {
            width: parent.width
            wrapMode: Text.Wrap
            font.pixelSize: Theme.fontSizeSmall
            text: picker.t("Die Liste fragt den Paketnamen bei Aurora (Exodus) ab. Das Datum stammt aus dem Bericht. Google Play liefert nicht alle Versionen. Android kann ältere Versionen ablehnen.",
                           "Loading the list shares the package name with Aurora (Exodus). Dates are report dates. Google Play may not supply every version. Android may reject older versions.")
        }
        Button {
            width: parent.width
            visible: !picker.loaded && !picker.loading
            text: picker.t("Versionsliste laden","Load version list")
            onClicked: { picker.loading=true; picker.lookup() }
        }
        BusyIndicator { running: picker.loading; visible: running; anchors.horizontalCenter: parent.horizontalCenter }
        Label {
            width: parent.width
            wrapMode: Text.Wrap
            visible: !picker.loading && (picker.failed || (picker.loaded && !picker.rows.length))
            text: picker.failed ? picker.t("Liste nicht erreichbar","List unavailable") : picker.t("Keine Einträge","No entries")
        }
        SilicaListView {
            width: parent.width
            height: Math.min(4, picker.rows.length)*Theme.itemSizeMedium
            clip: true
            model: picker.rows
            delegate: BackgroundItem {
                width: parent.width
                height: Theme.itemSizeMedium
                onClicked: { manual.text=modelData.code; manual.focus=false }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width
                    Label {
                        width: parent.width
                        text: modelData.version+" · "+modelData.date
                        textFormat: Text.PlainText
                        truncationMode: TruncationMode.Fade
                        color: manual.text===modelData.code ? Theme.highlightColor : Theme.primaryColor
                    }
                    Label { text: "Code "+modelData.code; font.pixelSize: Theme.fontSizeSmall; color: Theme.secondaryColor }
                }
            }
            VerticalScrollDecorator {}
        }
        TextField {
            id: manual
            width: parent.width
            inputMethodHints: Qt.ImhDigitsOnly
            maximumLength: 10
            label: picker.t("Versionscode","Version code")
            placeholderText: picker.t("Versionscode eingeben","Enter version code")
            EnterKey.onClicked: focus=false
        }
        Button {
            width: parent.width
            enabled: /^[1-9][0-9]{0,9}$/.test(manual.text) && Number(manual.text)<=2147483647 && !picker.loading
            text: picker.t("Diese Version laden","Download this version")
            onClicked: { manual.focus=false; picker.download(manual.text) }
        }
    }
}
