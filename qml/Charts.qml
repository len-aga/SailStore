import QtQuick 2.6
import Sailfish.Silica 1.0

Column {
    id: charts
    property var store
    function t(de,en) { return store.t(de,en) }
    property var categories: [
        ["APPLICATION","Alle Apps","All apps"],["GAME","Spiele","Games"],
        ["AUTO_AND_VEHICLES","Autos & Fahrzeuge","Auto & vehicles"],["EDUCATION","Bildung","Education"],
        ["BOOKS_AND_REFERENCE","Bücher & Nachschlagewerke","Books & reference"],
        ["BUSINESS","Business","Business"],["DATING","Dating","Dating"],
        ["SHOPPING","Einkaufen","Shopping"],["PARENTING","Eltern","Parenting"],
        ["FOOD_AND_DRINK","Essen & Trinken","Food & drink"],["EVENTS","Events","Events"],
        ["FINANCE","Finanzen","Finance"],["PHOTOGRAPHY","Fotografie","Photography"],
        ["HEALTH_AND_FITNESS","Gesundheit & Fitness","Health & fitness"],
        ["HOUSE_AND_HOME","Haus & Garten","House & home"],["MAPS_AND_NAVIGATION","Karten & Navigation","Maps & navigation"],
        ["COMMUNICATION","Kommunikation","Communication"],["ART_AND_DESIGN","Kunst & Design","Art & design"],
        ["LIFESTYLE","Lifestyle","Lifestyle"],["MEDICAL","Medizin","Medical"],
        ["MUSIC_AND_AUDIO","Musik & Audio","Music & audio"],["NEWS_AND_MAGAZINES","Nachrichten","News & magazines"],
        ["PERSONALIZATION","Personalisierung","Personalization"],["PRODUCTIVITY","Produktivität","Productivity"],
        ["TRAVEL_AND_LOCAL","Reisen & Lokales","Travel & local"],["SOCIAL","Soziales","Social"],
        ["SPORTS","Sport","Sports"],["ENTERTAINMENT","Unterhaltung","Entertainment"],
        ["VIDEO_PLAYERS","Videoplayer","Video players"],["TOOLS","Werkzeuge","Tools"],["WEATHER","Wetter","Weather"]]
    property var types: ["TOP_SELLING_FREE","TOP_SELLING_PAID","TOP_GROSSING"]
    property int categoryIndex: 0
    property int typeIndex: 0
    property int dateIndex: 0
    function reload() {
        store.loadChart(categories[categoryIndex][0],types[typeIndex],dateIndex)
    }
    function chooseCategory(i) { categoryIndex=i; reload() }
    function chooseType(i) { typeIndex=i; reload() }
    enabled: !store.busy
    ComboBox {
        width: parent.width
        visible: !charts.store.useFdroid
        label: charts.t("Kategorie","Category")
        currentIndex: charts.categoryIndex
        menu: ContextMenu {
            Repeater {
                model: charts.categories
                MenuItem {
                    text: charts.t(modelData[1],modelData[2])
                    onClicked: charts.chooseCategory(index)
                }
            }
        }
    }
    ComboBox {
        width: parent.width
        visible: !charts.store.useFdroid
        label: "Charts"
        currentIndex: charts.typeIndex
        menu: ContextMenu {
            MenuItem { text: charts.t("Top kostenlos","Top free"); onClicked: charts.chooseType(0) }
            MenuItem { text: charts.t("Top kostenpflichtig","Top paid"); onClicked: charts.chooseType(1) }
            MenuItem { text: charts.t("Umsatzstärkste","Top grossing"); onClicked: charts.chooseType(2) }
        }
    }
    ComboBox {
        width: parent.width
        visible: charts.store.useFdroid && charts.store.mode===4
        label: charts.t("Sortierung","Sort by")
        currentIndex: charts.dateIndex
        menu: ContextMenu {
            MenuItem { text: charts.t("Neu hinzugefügt","Recently added"); onClicked: { charts.dateIndex=0; charts.reload() } }
            MenuItem { text: charts.t("Zuletzt aktualisiert","Recently updated"); onClicked: { charts.dateIndex=1; charts.reload() } }
        }
    }
}
