import QtQuick 2.6
import Sailfish.Silica 1.0

BackgroundItem {
    id: tab
    property string title
    property bool selected
    height: Theme.itemSizeSmall
    Rectangle {
        anchors.fill: parent
        radius: Theme.paddingSmall
        color: Theme.rgba(tab.selected ? Theme.highlightColor : Theme.primaryColor, tab.selected ? 0.24 : 0.07)
        Rectangle {
            visible: tab.selected
            color: Theme.highlightColor
            height: Math.max(3,Theme.paddingSmall/2)
            width: parent.width-2*Theme.paddingSmall
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
        }
    }
    Label {
        anchors.centerIn: parent
        width: parent.width-Theme.paddingSmall
        horizontalAlignment: Text.AlignHCenter
        font.pixelSize: Theme.fontSizeSmall
        font.bold: tab.selected
        color: tab.selected ? Theme.highlightColor : Theme.primaryColor
        text: tab.title
        elide: Text.ElideRight
    }
}
