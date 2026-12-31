import QtQuick 2.6
import Sailfish.Silica 1.0

Page {
    property var shots
    property int startIndex
    allowedOrientations: Orientation.All
    SilicaListView {
        id: viewer
        anchors.fill: parent
        orientation: ListView.Horizontal
        snapMode: ListView.SnapOneItem
        highlightRangeMode: ListView.StrictlyEnforceRange
        model: shots
        Component.onCompleted: currentIndex=startIndex
        delegate: Image {
            width: viewer.width
            height: viewer.height
            fillMode: Image.PreserveAspectFit
            source: modelData
            asynchronous: true
            MouseArea { anchors.fill: parent; onClicked: pageStack.pop() }
        }
    }
}
