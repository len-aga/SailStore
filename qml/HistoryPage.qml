import QtQuick 2.6
import Sailfish.Silica 1.0

Page {
    property var store
    id: historyPage
    signal selected(string term)
    SilicaListView {
        anchors.fill: parent
        header: PageHeader { title: store.t("Suchverlauf","Search history") }
        model: store.saved.history
        PullDownMenu {
            MenuItem { text: store.t("Verlauf löschen","Clear history"); onClicked: store.save("clear","") }
        }
        delegate: BackgroundItem {
            width: ListView.view.width
            Label {
                anchors.verticalCenter: parent.verticalCenter
                x: Theme.horizontalPageMargin
                width: parent.width-2*x
                text: modelData
                textFormat: Text.PlainText
                elide: Text.ElideRight
            }
            onClicked: { historyPage.selected(modelData); pageStack.pop() }
        }
        ViewPlaceholder { enabled: !store.saved.history.length; text: store.t("Noch keine Suchen","No searches yet") }
    }
}
