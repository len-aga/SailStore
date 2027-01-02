import QtQuick 2.6
import Sailfish.Silica 1.0

Button {
    property var store
    width: parent.width
    height: Math.max(implicitHeight, Theme.itemSizeMedium)
    backgroundColor: "#ffbf54"
    highlightBackgroundColor: "#ffe0a6"
    color: "#182230"
    highlightColor: color
    text: store.t("Hilfsapp installieren", "Install helper")
    onClicked: store.installHelper()
}
