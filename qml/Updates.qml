import QtQuick 2.6
import Sailfish.Silica 1.0
import io.thp.pyotherside 1.5

Page {
    id: page
    property var store
    property var entries: []
    property int available: 0
    property bool busy: true
    property bool stopping: false
    property string message: ""
    property string phase: ""
    property real fraction: 0
    backNavigation: !busy
    function t(de,en) { return store.t(de,en) }
    function label(key) {
        var labels = {
            unchecked:t("Noch nicht geprüft","Not checked"),
            current:t("Keine neuere Version","No newer version"),
            excluded:t("Ausgeschlossen","Excluded"),
            available:t("Update verfügbar","Update available"),
            unknown:t("Versionsnamen nicht vergleichbar","Version names cannot be compared"),
            missing:t("Kein Eintrag in der Quelle","No listing from source"),
            disabled:t("F-Droid deaktiviert","F-Droid disabled"),
            wifi:t("WLAN erforderlich","Wi-Fi required"),
            unsupported:t("Nicht unterstützt","Unsupported"),
            network:t("Verbindung fehlgeschlagen","Connection failed"),
            changed:t("Version geändert, erneut prüfen","Version changed, check again"),
            cancelled:t("Abgebrochen","Cancelled"),
            helper:t("Hilfsapp fehlt","Helper missing"),
            space:t("Zu wenig Speicher","Insufficient storage"),
            integrity:t("Prüfsumme ungültig","Integrity check failed"),
            permission:t("Installation nicht erlaubt","Installation not allowed"),
            timeout:t("Keine Bestätigung erhalten","No confirmation received"),
            updated:t("Aktualisiert","Updated"),
            next:t("Nächste App","Next app"),
            download:t("Download und Prüfung","Downloading and verifying"),
            stopping:t("Abbruch läuft","Stopping"),
            launch:t("Installation vorbereiten","Preparing installation"),
            confirm:t("Android-Bestätigung ausstehend","Waiting for Android confirmation")
        }
        return labels[key] || t("Installation fehlgeschlagen","Installation failed")
    }
    function show(result) {
        entries=result.rows
        available=result.count
        busy=false
    }
    function scan(check) {
        busy=true
        message=check?t("Prüfe Google Play …","Checking Google Play …"):""
        worker.call("updates.scan",[check,store.german],function(r) {
            show(r)
            var errors=0
            for (var i=0;i<entries.length;i++) if (entries[i].status==="network") errors++
            message=check?t("Verfügbare Updates","Available updates")+" · "+available:""
            if (errors) message+="\n"+t("Prüfung fehlgeschlagen","Check failed")+" · "+errors
        })
    }
    function run(pkg) {
        busy=true
        stopping=false
        message=t("Vorbereitung …","Preparing …")
        list.scrollToTop()
        worker.call("updates.start",[pkg,store.german],step)
    }
    function step(r) {
        if (phase==="confirm" && r.phase!=="confirm") store.returnToStore()
        if (phase==="launch" && r.phase==="next") store.returnPending=false
        phase=r.phase
        if (phase==="idle") {
            show(r)
            message=t("Aktualisiert","Updated")+" "+r.completed+"/"+r.total+" · "+
                    t("Fehlgeschlagen oder abgebrochen","Failed or cancelled")+" "+r.failed
            store.syncInstalled()
            return
        }
        if (phase==="launch" && !store.returnPending) store.beginReturn()
        fraction=r.progress
        message=Math.min(r.total,r.completed+r.failed+1)+"/"+r.total+"  "+r.title+"\n"+label(phase)
        timer.restart()
    }
    Python {
        id: worker
        Component.onCompleted: {
            addImportPath(Qt.resolvedUrl("../python"))
            importModule("updates",function(){ page.scan(false) })
        }
        onError: {
            page.busy=false
            page.message=page.t("Fehler beim Zugriff auf Apps oder Einstellungen.","Could not access apps or settings.")
            console.warn(traceback)
        }
    }
    Timer {
        id: timer
        interval: 500
        onTriggered: worker.call("updates.poll",[store.applicationActive,page.stopping],page.step)
    }
    SilicaListView {
        id: list
        anchors.fill: parent
        model: page.entries
        header: Column {
            width: list.width
            spacing: Theme.paddingMedium
            PageHeader { title: "Updates" }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width-2*x
                wrapMode: Text.Wrap
                font.pixelSize: Theme.fontSizeSmall
                text: page.t("Google Play erhält die Paketnamen der einbezogenen Play-Apps. F-Droid-Apps werden lokal geprüft. Android fragt vor der Installation jeder App nach.",
                             "Google Play receives included Play package names. F-Droid apps are checked locally. Android asks before installing each app.")
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: !page.busy
                text: page.t("Nach Updates suchen","Check for updates")
                onClicked: page.scan(true)
            }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width-2*x
                visible: text.length>0
                text: page.message || (!page.busy && !page.entries.length?page.t("Keine passenden Apps","No eligible apps"):"")
                textFormat: Text.PlainText
                color: Theme.highlightColor
                wrapMode: Text.Wrap
            }
            ProgressBar {
                width: parent.width
                visible: page.busy && page.phase==="download" && page.fraction>0
                value: page.fraction
                label: Math.round(value*100)+" %"
            }
            BusyIndicator { anchors.horizontalCenter: parent.horizontalCenter; running: page.busy; visible: running }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: page.available>0 && !page.busy
                text: page.t("Alle aktualisieren","Update all")+" ("+page.available+")"
                onClicked: page.run("")
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: page.busy && page.phase!=="" && page.phase!=="idle"
                enabled: !page.stopping
                text: page.phase==="confirm"?page.t("Weitere stoppen","Stop remaining"):page.t("Abbrechen","Cancel")
                onClicked: page.stopping=true
            }
        }
        delegate: Column {
            width: list.width
            spacing: Theme.paddingSmall
            Separator { width: parent.width; color: Theme.secondaryColor }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width-2*x
                text: modelData.title
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: Theme.highlightColor
            }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width-2*x
                font.pixelSize: Theme.fontSizeSmall
                text: modelData.pkg+"\n"+(modelData.info || "?")+(modelData.remote?" → "+modelData.remote:"")+" · "+page.label(modelData.status)
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: modelData.status==="available" && !page.busy
                text: page.t("Aktualisieren","Update")
                onClicked: page.run(modelData.pkg)
            }
            TextSwitch {
                enabled: !page.busy
                automaticCheck: false
                checked: modelData.status==="excluded"
                text: page.t("Von Updates ausschließen","Exclude from updates")
                onClicked: {
                    page.busy=true
                    page.message=""
                    worker.call("updates.exclude",[modelData.pkg,!checked],page.show)
                }
            }
        }
        VerticalScrollDecorator {}
    }
}
