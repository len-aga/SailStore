import QtQuick 2.6
import Sailfish.Pickers 1.0
import QtQuick.Window 2.2
import Nemo.DBus 2.0
import Sailfish.Silica 1.0
import io.thp.pyotherside 1.5

ApplicationWindow {
    id: app
    property var prefs: ({language:"en", automatic:false, notify:true, wifi:false, archive:false, fdroid:false, showSystem:false, hours:24})
    property var lastCheck: ({})
    property bool saving: false
    property bool settingsError: false
    property bool useFdroid: false
    property bool localComponent: false
    property bool repoDetail: false
    property bool german: prefs.language==="de" || (prefs.language==="system" && Qt.locale().name.indexOf("de")===0)
    function setPref(key,value) {
        if (saving || prefs[key]===value) return
        var next=JSON.parse(JSON.stringify(prefs))
        next[key]=value
        saving=true
        backend.call("preferences.save",[next],function(r) {
            app.saving=false
            app.settingsError=!!r.error
            if (r.error) return
            app.prefs=r.settings
            if (!app.prefs.fdroid) app.useFdroid=false
            if (key==="language" || key==="fdroid") {
                app.results=[]
                app.ranked=[]
                app.notice=""
            }
        })
    }
    function t(de,en) { return german ? de : en }
    property bool busy: true
    property var transferInfo: ({stage:"idle"})
    property bool downloading: false
    property bool installing: false
    property bool removing: false
    property int mode: 0
    readonly property bool online: mode!==0
    property var saved: ({history:[],favorites:[]})
    property var ranked: []
    function save(action,value) {
        backend.call("catalog.library",[action,value],function(data){app.saved=data})
    }
    function favorite(pkg) {
        for (var i=0;i<saved.favorites.length;i++) if (saved.favorites[i].pkg===pkg) return true
        return false
    }
    readonly property bool discovering: mode===2 || mode===4
    function loadChart(category,type,dateIndex) {
        var newest=mode===4
        var fd=useFdroid
        busy=true
        ranked=[]
        notice=t("Liste wird geladen …","Loading list …")
        var kind=newest?(dateIndex===1?"updated":"added"):"charts"
        backend.call(fd?"fdroid.discover":"catalog.charts",fd?[kind,german]:[category,type,german,newest],function(r){
            app.busy=false
            app.ranked=r.rows
            if (r.wifi) app.notice=app.t("WLAN erforderlich.","Wi-Fi required.")
            else if (r.error || !r.rows.length) app.notice=app.t("Keine Liste verfügbar. Bitte erneut versuchen.","List unavailable. Please try again.")
            else if (fd) app.notice="F-Droid · "+(r.label || (dateIndex===1?app.t("Zuletzt aktualisiert","Recently updated"):app.t("Neu hinzugefügt","Recently added")))
            else app.notice=newest?app.t("Neueste der gewählten Charts","Newest in selected chart"):""
        })
    }
    readonly property bool apkReady: transferInfo.stage==="ready"
    readonly property int minimumSdk: apkReady ? (transferInfo.minimum || 0) : (detail.min || 0)
    function sdkLabel(sdk) {
        if (!minimumSdk) return t("unbekannt","unknown")
        return minimumSdk<=sdk?t("erfüllt","met"):t("zu niedrig","too old")
    }
    property var installed: []
    function isSystem(row) { return row.source==="system" || row.source==="microg" }
    readonly property var visibleInstalled: prefs.showSystem ? installed : installed.filter(function(row) {
        return !app.isSystem(row)
    })
    property var results: []
    property string systemInfo: "Android AppSupport"
    property string notice: ""
    property string previous: ""
    property var detail: ({})
    property string currentPackage: ""
    function version(pkg) {
        for (var i=0;i<installed.length;i++) if (installed[i].pkg===pkg) return installed[i].info
        return ""
    }
    property bool initialized: false
    property int attempts: 0
    readonly property string currentVersion: version(currentPackage)
    readonly property bool sameVersion: !!currentVersion && currentVersion===transferInfo.version
    property bool needsHelper: false
    property string helperStatus: ""
    property bool helperOpenError: false
    function checkHelper() {
        backend.call("catalog.helper_status", [], function(status) {
            app.helperStatus=status
            if (app.needsHelper && status!=="unknown" && status!=="missing") {
                app.needsHelper=false
                app.notice=app.t("Hilfsapp installiert. Bitte erneut versuchen.",
                                 "Helper installed. Please retry the action.")
            }
        })
    }
    function installHelper() {
        helperOpenError=!Qt.openUrlExternally(Qt.resolvedUrl("../assets/removal.apk"))
    }
    function beginReturn() {
        retryFocus.stop()
        returnChecks=0
        dialogPid=0
        dialogClosed=0
        returnPending=true
    }
    function checkResult() {
        if (!installing) { syncInstalled(); return }
        backend.call("transfer.status",[],function(result) {
            if (!app.installing) return
            if (result==="error" || result==="cancelled" || result==="permission") {
                app.installing=false
                app.busy=false
                checkTimer.stop()
                app.notice=result==="permission" ? app.t("Installation durch SailStore in Android erlauben.","Allow SailStore to install apps in Android.") :
                    result==="cancelled" ? app.t("Installation abgebrochen.","Installation cancelled.") :
                    app.t("Android konnte die App nicht installieren.","Android could not install this app.")
                backend.call("transfer.clear_stage",[],function(){})
                app.returnToStore()
            } else app.syncInstalled()
        })
    }
    // Only return from the helper to the initiating page, never over another app.
    property bool returnPending: false
    property int returnChecks: 0
    property int dialogPid: 0
    property double dialogClosed: 0
    DBusInterface {
        id: compositor
        bus: DBus.SessionBus
        service: "org.nemomobile.lipstick"
        path: "/"
        iface: "org.nemomobile.compositor"
        signalsEnabled: app.returnPending
        function privateTopmostWindowProcessIdChanged(pid) {
            if (!app.returnPending || app.applicationActive) return
            if (pid>0) {
                if (app.dialogPid && app.dialogPid!==pid) app.returnPending=false
                else app.dialogPid=pid
            } else if (app.dialogPid && !app.dialogClosed) {
                app.dialogClosed=Date.now()
                if (app.removing) app.attempts=Math.min(app.attempts,6)
                if (app.backingUp) app.returnToStore()
                else if (app.installing || app.removing) checkTimer.restart()
            }
        }
    }
    function returnToStore() {
        if (!returnPending) return
        compositor.call("privateTopmostWindowProcessId",[],function(pid) {
            if (!app.returnPending) return
            if (pid>0 && pid===app.dialogPid && ++app.returnChecks<9) {
                retryFocus.restart()
                return
            }
            app.returnPending=false
            if (!app.applicationActive && pid<=0 && (!app.dialogClosed || Date.now()-app.dialogClosed<5000))
                app.activate()
        })
    }
    Timer { id: retryFocus; interval: 200; onTriggered: app.returnToStore() }
    DBusInterface {
        bus: DBus.SessionBus
        service: "com.jolla.apkd"
        path: "/com/jolla/apkd"
        iface: "com.jolla.apkd"
        signalsEnabled: app.removing || app.installing
        function appInstalled(info) {
            if (app.installing && info && info[0]===app.currentPackage) app.syncInstalled()
        }
        function appUninstalled(info) {
            if (app.removing && info && info[0]===app.currentPackage) app.syncInstalled()
        }
    }
    Timer { id: checkTimer; interval: app.removing ? 650 : 1000; onTriggered: app.checkResult() }
    onApplicationActiveChanged: if (applicationActive && initialized) {
        returnPending=false
        if (needsHelper || helperStatus) checkHelper()
        if (prefs.automatic) backend.call("preferences.load",[],function(r){app.lastCheck=r.last})
        if (removing) attempts=4
        syncInstalled()
    }
    function removeApp(pkg) {
        if (pkg!==currentPackage || busy || !currentVersion) return
        busy=true
        removing=true
        attempts=140
        beginReturn()
        notice=t("Bitte in Android bestätigen.","Confirm in Android.")
        backend.call("catalog.uninstall",[pkg],function(result) {
            if (result==="requested") {
                app.syncInstalled()
                return
            }
            app.busy=false
            app.removing=false
            app.returnPending=false
            app.needsHelper=result==="helper"
            app.notice=result==="helper" ? app.t("Bitte zuerst die SailStore-Hilfsapp installieren.","Install the SailStore helper first.") :
                    app.t("AppSupport oder App-Eintrag nicht verfügbar.","AppSupport or app entry unavailable.")
        })
    }
    function syncInstalled() {
        backend.call("catalog.local",[],function(reply) {
            if (!reply.error) app.installed=reply.rows
            if (app.removing) {
                if (!reply.error && !app.currentVersion) {
                    app.returnToStore()
                    app.notice=app.t("App deinstalliert.","App uninstalled.")
                } else if (--app.attempts>0) {
                    checkTimer.restart()
                    return
                } else {
                    if (app.dialogClosed) app.returnToStore()
                    else app.returnPending=false
                    app.notice=app.t("Deinstallation nicht bestätigt.","Uninstall not confirmed.")
                }
                app.busy=false
                app.removing=false
                checkTimer.stop()
                return
            }
            if (app.transferInfo.stage!=="ready") return
            if (!reply.error && app.sameVersion) {
                if (typeof app.transferInfo.repo==="boolean") backend.call("fdroid.record",[app.currentPackage,app.transferInfo.repo],function(){})
                app.installing=false
                app.busy=false
                checkTimer.stop()
                app.returnToStore()
                app.offer=app.offer.remote===app.currentVersion ? {status:"current",remote:app.currentVersion} : {}
                app.notice=app.t("Installation bestätigt.","Installation verified.")
                app.transferInfo={stage:"idle"}
                backend.call("transfer.discard",[],function(){})
            } else if (app.installing) {
                if (--app.attempts>0) checkTimer.restart()
                else {
                    app.installing=false
                    app.busy=false
                    app.returnPending=false
                    app.notice=app.t("Installation nicht bestätigt. Bitte Systemmeldung prüfen.","Installation not confirmed. Check the system notification.")
                }
            }
        })
    }
    function refresh() {
        busy=true
        notice=""
        backend.call("catalog.local",[],function(reply) {
            busy=false
            systemInfo="Android "+reply.android+"  ·  API "+reply.sdk
            installed=reply.rows
            if (reply.error) notice=t("Android AppSupport prüfen.","Check Android AppSupport.")
        })
    }
    function search(text, preview) {
        if (busy || !text.trim()) return
        var term=text.trim()
        if (!preview) { previous=term; save("search",term) }
        results=[]
        notice=""
        busy=true
        if (useFdroid) notice=t("F-Droid-Katalog wird geprüft …","Checking F-Droid index …")
        backend.call(useFdroid?"fdroid.search":"catalog.search",[term,german],function(reply) {
            busy=false
            results=reply.rows
            notice=""
            if (reply.wifi) notice=t("WLAN erforderlich.","Wi-Fi required.")
            else if (reply.error && useFdroid) notice=t("F-Droid-Katalog konnte nicht geladen oder geprüft werden.","Could not load or verify F-Droid index.")
            else if (reply.error) notice=t("Google Play konnte nicht geladen werden.","Could not load Google Play.")
            else if (!results.length) notice=useFdroid?t("Keine Treffer im F-Droid-Katalog","No matches in F-Droid"):t("Keine Treffer","No results")
            else if (useFdroid) notice=(reply.total>results.length ? results.length+"/"+reply.total : results.length)+t(" Treffer in F-Droid"," results in F-Droid")
        })
    }
    property var offer: ({})
    property int detailRequest: 0
    property bool backingUp: false
    Timer {
        id: backupTimer
        interval: 600
        onTriggered: backend.call("transfer.backup_poll",[],function(result){
            if (result==="waiting") { backupTimer.restart(); return }
            app.returnToStore()
            app.backingUp=false
            app.busy=false
            app.notice=result==="success" ? app.t("Installierte Version archiviert.","Installed version archived.") :
                result==="cancelled" ? app.t("Abgebrochen.","Cancelled.") : app.t("Sicherung fehlgeschlagen.","Backup failed.")
            if (result==="success") backend.call("catalog.local",[],function(r){ if (!r.error) app.installed=r.rows })
        })
    }
    property bool fromArchive: false
    property string assignedSource: ""
    function assignSource(repo) {
        busy=true
        var pkg=currentPackage
        backend.call("fdroid.record",[pkg,repo],function(ok) {
            app.busy=false
            if (!ok) return
            app.assignedSource=repo?"fdroid":"play"
            app.refresh()
            app.notice=app.t("Quelle gespeichert. App erneut öffnen.","Source saved. Reopen this app.")
        })
    }
    function show(row) {
        fromArchive=false
        assignedSource=row.source || ""
        var request=++detailRequest
        offer={}
        transferInfo={stage:"idle"}
        needsHelper=false
        for (var i=0;i<installed.length;i++) {
            if (installed[i].pkg===row.pkg && isSystem(installed[i])) { row=installed[i]; break }
        }
        localComponent=isSystem(row)
        repoDetail=row.source==="fdroid"
        if (repoDetail && !prefs.fdroid && !version(row.pkg)) { notice=t("F-Droid in den Einstellungen aktivieren.","Enable F-Droid in settings."); return }
        currentPackage=row.pkg
        detail={title:row.title,icon:row.icon,info:online?row.info:""}
        busy=true
        notice=""
        pageStack.push(detailPage)
        if (!localComponent) backend.call("apk_archive.remember_title",[row.pkg,row.title],function(){})
        if (localComponent) {
            busy=false
            notice=row.source==="system" ? t("System-App von Android AppSupport.","Android AppSupport system app.") : t("Lokale microG-Komponente. Keine Prüfung über Google Play.","Local microG component. Excluded from Google Play checks.")
            return
        }
        if (repoDetail && !prefs.fdroid) { busy=false; notice=t("F-Droid deaktiviert.","F-Droid disabled."); return }
        if (currentVersion) {
            offer={status:"checking"}
            backend.call("catalog.detail_update",[row.pkg,currentVersion,german,repoDetail],function(result) {
                if (request===app.detailRequest) app.offer=result
            })
        }
        backend.call(repoDetail?"fdroid.details":"catalog.app_info",[row.pkg,german],function(data) {
            if (request!==app.detailRequest) return
            busy=false
            if (data.title) { if (row.icon && row.icon.indexOf("file:")===0) {data.playIcon=data.icon;data.icon=row.icon} detail=data }
            else if (repoDetail) notice=t("F-Droid nicht verfügbar.","F-Droid unavailable.")
            else notice=t("Keine Details von Google Play verfügbar.","No details available from Google Play.")
        })
    }
    function poll() {
        backend.call("transfer.state",[],function(reply) {
            app.transferInfo=reply
            if (reply.stage==="resolving" || reply.stage==="loading") {
                tick.restart()
                return
            }
            app.downloading=false
            app.busy=false
            var messages={
                wifi:t("Download nur über WLAN möglich.","Wi-Fi required for downloads."),
                cancelled:t("Download abgebrochen.","Download cancelled."),
                network:t("Download nicht verfügbar. Verbindung und AppSupport prüfen.","Download unavailable. Check connection and AppSupport."),
                integrity:t("Dateiprüfung fehlgeschlagen.","File verification failed."),
                space:t("Zu wenig Speicherplatz.","Not enough storage."),
                changed:t("Gelieferte Version stimmt nicht überein.","Delivered version does not match."),
                unavailable:t("Version nicht verfügbar oder Google Play nicht erreichbar.","Version unavailable or Google Play unreachable."),
                unsupported:t("Diese App wird für den Direktdownload nicht unterstützt.","Direct download is unavailable for this app.")
            }
            app.notice=reply.archiveFailed ? app.t("Archivierung fehlgeschlagen.","Archiving failed.") : messages[reply.stage] || ""
        })
    }
    Timer { id: tick; interval: 300; onTriggered: app.poll() }
    Python {
        id: backend
        Component.onCompleted: {
            addImportPath(Qt.resolvedUrl("../python"))
            importModule("apk_archive",function(){})
            importModule("catalog",function(){backend.importModule("transfer",function(){backend.importModule("fdroid",function(){
                backend.importModule("preferences",function(){
                    backend.call("preferences.load",[],function(r){
                        app.prefs=r.settings; app.lastCheck=r.last; app.initialized=true; app.save("",""); app.refresh()
                    })
                })
            })})})
        }
        onError: { app.saving=false; app.removing=false; app.downloading=false; app.installing=false; app.busy=false; app.notice=app.t("Fehler beim Laden.","Could not load data.") }
    }
    initialPage: Component {
        Page {
            id: home
            readonly property var sections: [app.t("Installiert","Installed"),app.t("Suche","Search"),"Charts",app.t("Favoriten","Favorites"),app.t("Neu","New"),"Updates"]
            Item {
                id: bar
                width: parent.width
                height: Math.max(Theme.itemSizeMedium,brand.y+brand.implicitHeight+Theme.paddingSmall)
                Label {
                    id: brand
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: Math.round(4.5 * Screen.pixelDensity)
                    text: "SailStore"
                    font.pixelSize: Theme.fontSizeSmall
                    color: Theme.highlightColor
                }
                Label {
                    x: Theme.horizontalPageMargin
                    width: brand.x-x-Theme.paddingMedium
                    anchors.verticalCenter: parent.verticalCenter
                    text: home.sections[app.mode]
                    font.pixelSize: Theme.fontSizeMedium
                    font.bold: true
                    fontSizeMode: Text.HorizontalFit
                    minimumPixelSize: Theme.fontSizeExtraSmall
                    color: Theme.highlightColor
                    elide: Text.ElideRight
                }
                Label {
                    anchors.left: brand.right
                    anchors.leftMargin: Theme.paddingMedium
                    anchors.right: parent.right
                    anchors.rightMargin: Theme.horizontalPageMargin
                    anchors.verticalCenter: parent.verticalCenter
                    horizontalAlignment: Text.AlignRight
                    visible: app.mode===1 || app.discovering
                    text: app.useFdroid ? "F-Droid" : "Google Play"
                    font.pixelSize: app.useFdroid ? Theme.fontSizeMedium : Theme.fontSizeSmall
                    fontSizeMode: Text.HorizontalFit
                    minimumPixelSize: Theme.fontSizeExtraSmall
                    color: Theme.primaryColor
                    elide: Text.ElideRight
                }
            }
            SilicaListView {
                id: list
                anchors.top: bar.bottom
                anchors.bottom: parent.bottom
                width: parent.width
                clip: true
                model: app.discovering ? app.ranked : app.mode===3 ? app.saved.favorites : app.mode===1 ? app.results : app.visibleInstalled
                PullDownMenu {
                    MenuItem {
                        text: app.t("APK-Archiv","APK archive")
                        enabled: app.initialized && !app.busy
                        onClicked: pageStack.push(archivePage)
                    }
                    MenuItem {
                        text: app.t("Einstellungen","Settings")
                        enabled: app.initialized && !app.busy
                        onClicked: pageStack.push(Qt.resolvedUrl("SettingsPage.qml"),{store:app})
                    }
                    MenuItem {
                        text: app.t("Aktualisieren","Refresh")
                        enabled: !app.busy
                        visible: app.mode!==3
                        onClicked: if (app.discovering) list.headerItem.reloadCharts(); else if (app.online) list.headerItem.submitQuery(); else app.refresh()
                    }
                }
                header: Column {
                    function reloadCharts() { charts.reload() }
                    function submitQuery() {
                        liveSearch.stop()
                        query.focus=false
                        app.search(query.text)
                    }
                    function selectSource(fd) {
                        liveSearch.stop()
                        app.useFdroid=fd
                        app.results=[]
                        app.notice=""
                        if (app.discovering) charts.reload()
                        else if (query.text.trim()) app.search(query.text)
                        else query.forceActiveFocus()
                    }
                    Timer {
                        id: liveSearch
                        interval: 400
                        onTriggered: {
                            if (!app.useFdroid || app.mode!==1) return
                            if (app.busy) { restart(); return }
                            if (query.text.trim()) app.search(query.text,true)
                            else { app.results=[]; app.notice="" }
                        }
                    }
                    width: list.width
                    spacing: Theme.paddingSmall
                    Grid {
                        width: parent.width-2*Theme.horizontalPageMargin
                        anchors.horizontalCenter: parent.horizontalCenter
                        columns: 3
                        spacing: Theme.paddingSmall
                        Repeater {
                            model: home.sections
                            SectionTab {
                                width: Math.floor((parent.width-2*parent.spacing)/3)
                                title: modelData+(index===5 && app.prefs.automatic && app.lastCheck.count?" ("+app.lastCheck.count+")":"")
                                selected: app.mode===index
                                enabled: !app.busy
                                onClicked: {
                                    if (index===5) {
                                        app.transferInfo={stage:"idle"}
                                        pageStack.push(Qt.resolvedUrl("Updates.qml"), {store:app})
                                        return
                                    }
                                    liveSearch.stop()
                                    app.mode=index
                                    app.notice=""
                                    if (!index) app.refresh()
                                    if (app.discovering) charts.reload()
                                    if (index===1 && app.useFdroid && query.text.trim()) liveSearch.restart()
                                }
                            }
                        }
                    }
                    Row {
                        visible: (app.mode===1 || app.discovering) && app.prefs.fdroid
                        width: parent.width-2*Theme.horizontalPageMargin
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: Theme.paddingSmall
                        Repeater {
                            model: ["Google Play","F-Droid"]
                            SectionTab {
                                width: (parent.width-parent.spacing)/2
                                title: modelData
                                selected: app.useFdroid===(index===1)
                                enabled: !app.busy
                                onClicked: list.headerItem.selectSource(index===1)
                            }
                        }
                    }
                    Charts { id: charts; width: parent.width; store: app; visible: app.discovering }
                    Rectangle {
                        visible: app.mode===1
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: parent.width-2*Theme.horizontalPageMargin
                        height: Theme.itemSizeMedium
                        radius: Theme.paddingMedium
                        color: Theme.rgba(Theme.highlightColor,query.activeFocus?0.23:0.11)
                        border.color: query.activeFocus?Theme.highlightColor:Theme.rgba(Theme.highlightColor,0.75)
                        border.width: query.activeFocus?4:2
                        SearchField {
                            id: query
                            anchors.left: parent.left
                            anchors.right: submit.left
                            height: parent.height
                            textMargin: Theme.paddingMedium
                            leftItem: null
                            font.pixelSize: Theme.fontSizeSmall
                            placeholderText: app.useFdroid ? app.t("F-Droid durchsuchen","Search F-Droid") : app.t("Google Play durchsuchen","Search Google Play")
                            text: app.previous
                            EnterKey.iconSource: "image://theme/icon-m-enter-search"
                            onTextChanged: if (activeFocus && app.useFdroid && app.mode===1) liveSearch.restart()
                            EnterKey.onClicked: list.headerItem.submitQuery()
                        }
                        IconButton {
                            id: submit
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            icon.source: "image://theme/icon-m-search"
                            icon.color: Theme.highlightColor
                            enabled: !app.busy
                            onClicked: {
                                if (query.text.trim()) list.headerItem.submitQuery()
                                else query.forceActiveFocus()
                            }
                        }
                    }
                    BackgroundItem {
                        visible: app.mode===1 && app.saved.history.length>0
                        enabled: !app.busy
                        width: parent.width
                        height: Theme.itemSizeSmall
                        Label {
                            anchors.centerIn: parent
                            text: app.t("Suchverlauf","Search history")
                            color: Theme.highlightColor
                            font.pixelSize: Theme.fontSizeSmall
                        }
                        onClicked: {
                            var history=pageStack.push(Qt.resolvedUrl("HistoryPage.qml"), {store:app})
                            history.selected.connect(function(term){query.text=term; app.search(term)})
                        }
                    }
                    BusyIndicator { anchors.horizontalCenter: parent.horizontalCenter; running: app.busy; visible: running }
                    Label {
                        x: Theme.horizontalPageMargin
                        width: parent.width-2*x
                        wrapMode: Text.Wrap
                        font.pixelSize: Theme.fontSizeSmall
                        color: Theme.secondaryColor
                        visible: !!text
                        text: app.notice || (app.mode===0 ? app.systemInfo+" · "+app.visibleInstalled.length+" Apps" :
                              app.mode===3 && !app.saved.favorites.length ? app.t("Öffne eine App und füge sie zu den Favoriten hinzu.","Open an app to add it to favorites.") : "")
                    }
                }
                delegate: BackgroundItem {
                    width: list.width
                    height: Theme.itemSizeLarge
                    enabled: !app.busy
                    onClicked: app.show(modelData)
                    Rectangle {
                        id: tile
                        x: Theme.horizontalPageMargin
                        anchors.verticalCenter: parent.verticalCenter
                        width: Theme.iconSizeLarge
                        height: width
                        radius: width*0.24
                        color: Theme.rgba(Theme.highlightColor,0.18)
                        Label { anchors.centerIn: parent; visible: logo.status!==Image.Ready; text: modelData.title.charAt(0).toUpperCase(); color: Theme.highlightColor }
                        Image { id: logo; anchors.fill: parent; source: modelData.icon; asynchronous: true }
                    }
                    Column {
                        x: tile.x+tile.width+Theme.paddingLarge
                        width: parent.width-x-Theme.horizontalPageMargin
                        anchors.verticalCenter: parent.verticalCenter
                        Item {
                            width: parent.width
                            height: Math.max(nameLabel.implicitHeight, systemBadge.height)
                            Label {
                                id: nameLabel
                                anchors.verticalCenter: parent.verticalCenter
                                width: parent.width-(systemBadge.visible ? systemBadge.width+Theme.paddingSmall : 0)
                                text: (app.mode===2 ? (index+1)+". " : "")+modelData.title
                                textFormat: Text.PlainText
                                elide: Text.ElideRight
                            }
                            Rectangle {
                                id: systemBadge
                                visible: app.isSystem(modelData)
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                width: badgeText.implicitWidth+2*Theme.paddingSmall
                                height: badgeText.implicitHeight+Theme.paddingSmall
                                radius: Theme.paddingSmall
                                color: Theme.rgba(Theme.highlightColor,0.2)
                                Label {
                                    id: badgeText
                                    anchors.centerIn: parent
                                    text: app.t("System-App","System app")
                                    font.pixelSize: Theme.fontSizeExtraSmall
                                    font.bold: true
                                    color: Theme.highlightColor
                                }
                            }
                        }
                        Label {
                            width: parent.width
                            text: (modelData.source==="microg" ? "microG · " : modelData.source==="system" ? "AppSupport · " : "")+(app.online && app.version(modelData.pkg) ? "✓ "+app.version(modelData.pkg)+" · " : "")+(modelData.info || modelData.pkg)
                            textFormat: Text.PlainText
                            elide: Text.ElideRight
                            color: Theme.secondaryColor
                            font.pixelSize: Theme.fontSizeSmall
                        }
                    }
                }
                VerticalScrollDecorator {}
            }
        }
    }
    Component {
        id: archivePage
        Page {
            id: archive
            property var entries: []
            property string error: ""
            backNavigation: !app.busy
            function reload() {
                backend.call("apk_archive.listing",[],function(rows){archive.entries=rows})
            }
            onStatusChanged: if (status===PageStatus.Active) reload()
            SilicaListView {
                anchors.fill: parent
                model: archive.entries
                PullDownMenu {
                    MenuItem {
                        enabled: !app.busy
                        text: app.t("APK oder APKS importieren","Import APK or APKS")
                        onClicked: pageStack.push(filePicker)
                    }
                }
                Component {
                    id: filePicker
                    FilePickerPage {
                        nameFilters: ["*.apk","*.apks"]
                        onSelectedContentPropertiesChanged: {
                            if (!selectedContentProperties || !selectedContentProperties.filePath) return
                            app.busy=true
                            backend.call("apk_archive.import_file",[selectedContentProperties.filePath],function(ok){
                                app.busy=false
                                archive.error=ok ? app.t("Importiert. Nur vertrauenswürdige APKs installieren.","Imported. Install only trusted APKs.") :
                                    app.t("Import fehlgeschlagen. APK oder SailStore-APKS auswählen.","Import failed. Select an APK or SailStore APKS.")
                                archive.reload()
                            })
                        }
                    }
                }
                header: Column {
                    width: parent.width
                    PageHeader { title: app.t("APK-Archiv","APK archive") }
                    Column {
                        x: Theme.horizontalPageMargin
                        width: parent.width-2*x
                        spacing: Theme.paddingSmall
                        Row {
                            width: parent.width
                            spacing: Theme.paddingMedium
                            Image {
                                id: toolIcon
                                source: "../assets/icon.png"
                                width: Theme.iconSizeMedium
                                height: width
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            Column {
                                width: parent.width-toolIcon.width-Theme.paddingMedium
                                Label { text: "SailStore Exporter"; font.bold: true; width: parent.width; wrapMode: Text.Wrap }
                                Label {
                                    text: app.t("Mitgeliefert · Android ab 8.0","Included · Android 8.0 or later")
                                    font.pixelSize: Theme.fontSizeExtraSmall
                                    color: Theme.secondaryColor
                                    width: parent.width
                                    wrapMode: Text.Wrap
                                }
                            }
                        }
                        Button {
                            width: parent.width
                            enabled: !app.busy
                            text: app.t("Exporter in Downloads speichern","Save exporter to Downloads")
                            onClicked: {
                                app.busy=true
                                backend.call("apk_archive.export_tool",[],function(name){
                                    app.busy=false
                                    archive.error=name ? "Downloads/"+name : app.t("Export fehlgeschlagen.","Export failed.")
                                })
                            }
                        }
                        Button {
                            id: toolHelp
                            property bool expanded: false
                            width: parent.width
                            text: expanded ? app.t("Hilfe ausblenden","Hide help") : app.t("Hilfe zur Übertragung","Transfer help")
                            onClicked: expanded=!expanded
                        }
                        Label {
                            visible: toolHelp.expanded
                            width: parent.width
                            wrapMode: Text.Wrap
                            font.pixelSize: Theme.fontSizeSmall
                            text: app.t("1. Exporter in Downloads speichern. SailStore-Exporter.apk auf das Android-Handy übertragen, dort öffnen und installieren.\n\n2. Im Exporter eine App antippen und den Speicherort wählen. Die APK oder APKS auf das Sailfish-Gerät übertragen. APKS enthält mehrere APKs und bleibt ungeöffnet.\n\n3. Hier im Ziehmenü „APK oder APKS importieren“ wählen. Den neuen Eintrag antippen und die Installation bestätigen.\n\nApp-Daten werden nicht kopiert. Gerätevarianten und Lizenzprüfungen können die Nutzung einschränken.",
                                "1. Save the exporter to Downloads. Transfer SailStore-Exporter.apk to your Android phone, open it and install it.\n\n2. Tap an app in the exporter and choose a destination. Transfer the APK or APKS to your Sailfish device. APKS contains multiple APKs. Keep it intact.\n\n3. Select “Import APK or APKS” in the pull-down menu here. Tap the new entry and confirm installation.\n\nApp data is not copied. Device variants and licence checks may limit use.")
                        }
                    }
                    SectionHeader { text: app.t("Meine Sicherungen","My backups") }
                    Label {
                        x: Theme.horizontalPageMargin
                        width: parent.width-2*x
                        wrapMode: Text.Wrap
                        font.pixelSize: Theme.fontSizeSmall
                        text: archive.error || app.t("Antippen zum Installieren, gedrückt halten zum Löschen. Android kann ältere Versionen ablehnen. Beim Deinstallieren können App-Daten verloren gehen.",
                            "Tap to install, hold to delete. Android may reject older versions. Uninstalling can erase app data.")
                    }
                    BusyIndicator { anchors.horizontalCenter: parent.horizontalCenter; running: app.busy; visible: running }
                }
                footer: Label {
                    width: archive.width
                    horizontalAlignment: Text.AlignHCenter
                    visible: !archive.entries.length
                    text: app.t("Noch keine Sicherungen","No backups yet")
                    color: Theme.secondaryColor
                }
                delegate: ListItem {
                    id: archiveItem
                    property string entryKey: modelData.key
                    property string entryTitle: modelData.title || modelData.pkg
                    contentHeight: archiveLabels.height+2*Theme.paddingMedium
                    enabled: !app.busy
                    Column {
                        id: archiveLabels
                        x: Theme.horizontalPageMargin
                        width: parent.width-2*x
                        anchors.verticalCenter: parent.verticalCenter
                        Label { width: parent.width; truncationMode: TruncationMode.Fade; textFormat: Text.PlainText; font.bold: true; text: archiveItem.entryTitle }
                        Label {
                            visible: archiveItem.entryTitle!==modelData.pkg
                            width: parent.width
                            truncationMode: TruncationMode.Fade
                            font.pixelSize: Theme.fontSizeExtraSmall
                            color: Theme.secondaryColor
                            text: modelData.pkg
                        }
                        Label {
                            width: parent.width
                            font.pixelSize: Theme.fontSizeSmall
                            textFormat: Text.PlainText
                            color: Theme.highlightColor
                            text: modelData.version+" ("+modelData.code+") · "+(typeof modelData.repo!=="boolean"?app.t("Lokal","Local"):modelData.repo?"F-Droid":"Google Play")+" · "+(modelData.total/1000000).toFixed(1)+" MB"
                        }
                    }
                    menu: ContextMenu {
                        MenuItem {
                            text: app.t("Nach Downloads exportieren","Export to Downloads")
                            onClicked: {
                                app.busy=true
                                backend.call("apk_archive.export_entry",[archiveItem.entryKey],function(name){
                                    app.busy=false
                                    archive.error=name ? "Downloads/"+name : app.t("Export fehlgeschlagen.","Export failed.")
                                })
                            }
                        }
                        MenuItem {
                            text: app.t("Aus Archiv löschen","Delete from archive")
                            onClicked: {
                                var key=archiveItem.entryKey
                                archiveItem.remorseAction(app.t("Löschen","Deleting"),function(){
                                    backend.call("apk_archive.remove",[key],function(ok){
                                        if (!ok) archive.error=app.t("Löschen fehlgeschlagen.","Could not delete.")
                                        archive.reload()
                                    })
                                })
                            }
                        }
                    }
                    onClicked: {
                        app.busy=true
                        var selectedTitle=entryTitle
                        backend.call("transfer.open_archive",[entryKey],function(r){
                            app.busy=false
                            if (!r.pkg) { archive.error=app.t("Archivprüfung fehlgeschlagen.","Archive verification failed."); return }
                            ++app.detailRequest
                            app.fromArchive=true
                            app.offer={}
                            app.localComponent=false
                            app.needsHelper=false
                            app.currentPackage=r.pkg
                            app.detail={title:selectedTitle || r.pkg}
                            app.repoDetail=!!r.repo
                            app.transferInfo=r
                            app.notice=app.t("Android kann ältere Versionen ablehnen. Das Archiv enthält keine App-Daten.","Android may reject older versions. The archive contains no app data.")
                            pageStack.push(detailPage)
                        })
                    }
                }
                VerticalScrollDecorator {}
            }
        }
    }
    Component {
        id: detailPage
        Page {
            backNavigation: !app.backingUp && !picker.loading && !app.downloading && !app.installing && !app.removing
            onStatusChanged: if (status===PageStatus.Inactive && !app.downloading && !app.installing) backend.call("transfer.discard",[],function(){})
            SilicaFlickable {
                anchors.fill: parent
                contentHeight: content.height+Theme.paddingLarge
                Column {
                    id: content
                    x: Theme.horizontalPageMargin
                    width: parent.width-2*x
                    spacing: Theme.paddingLarge
                    PageHeader { title: app.fromArchive?app.t("APK-Archiv","APK archive"):app.localComponent?"AppSupport":app.repoDetail?"F-Droid":"Google Play" }
                    Image {
                        anchors.horizontalCenter: parent.horizontalCenter
                        source: app.detail.icon || ""
                        width: Theme.iconSizeExtraLarge
                        height: width
                        visible: status===Image.Ready
                    }
                    Label { width: parent.width; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: app.detail.title || ""; font.pixelSize: Theme.fontSizeLarge }
                    Label {
                        width: parent.width
                        wrapMode: Text.WrapAnywhere
                        textFormat: Text.PlainText
                        color: Theme.highlightColor
                        text: (app.detail.info || "")+(app.detail.rating?"   ★ "+app.detail.rating:"")+"\n"+app.currentPackage
                        font.pixelSize: Theme.fontSizeSmall
                    }
                    Label {
                        width: parent.width
                        font.pixelSize: Theme.fontSizeSmall
                        wrapMode: Text.Wrap
                        visible: !app.localComponent
                        text: app.t("Mindestanforderung","Minimum requirement")+(app.minimumSdk?" · API "+app.minimumSdk:"")+
                              (app.apkReady && app.minimumSdk ? app.t(" (aus APK)"," (from APK)") : "")+
                              "\nAndroid 13 · "+app.sdkLabel(33)+"    Android 15 · "+app.sdkLabel(35)
                    }
                    Button {
                        width: parent.width
                        enabled: !app.busy
                        visible: !app.localComponent
                        text: app.favorite(app.currentPackage) ? app.t("★ Favorit entfernen","★ Remove favorite") : app.t("☆ Als Favorit speichern","☆ Add favorite")
                        onClicked: app.save("favorite",{source:app.repoDetail?"fdroid":"play",pkg:app.currentPackage,title:app.detail.title,icon:app.detail.playIcon || app.detail.icon || ""})
                    }
                    ComboBox {
                        width: parent.width
                        visible: !!app.currentVersion && !app.localComponent && !app.fromArchive
                        enabled: !app.busy
                        label: app.t("Update-Quelle","Update source")
                        currentIndex: app.assignedSource==="fdroid" ? 2 : app.assignedSource==="play" ? 1 : 0
                        menu: ContextMenu {
                            MenuItem { text: app.t("Unbekannt","Unknown"); enabled: false }
                            MenuItem { text: "Google Play"; onClicked: app.assignSource(false) }
                            MenuItem { text: "F-Droid"; onClicked: app.assignSource(true) }
                        }
                    }
                    Label { visible: !!app.version(app.currentPackage); text: app.t("Installiert · ","Installed · ")+app.version(app.currentPackage); textFormat: Text.PlainText }
                    Label {
                        visible: !!app.currentVersion && !!app.offer.status
                        width: parent.width
                        wrapMode: Text.Wrap
                        textFormat: Text.PlainText
                        color: app.offer.status==="available" ? Theme.highlightColor : Theme.secondaryColor
                        text: (app.offer.remote ? app.t("Im Store · ","Store version · ")+app.offer.remote+"\n" : "")+
                              ({checking:app.t("Suche nach Updates …","Checking for updates …"),
                                current:app.t("App ist aktuell","App is up to date"),
                                available:app.t("Update verfügbar","Update available"),
                                unsupported:app.t("Update für dieses Gerät nicht verfügbar","Update unavailable for this device"),
                                excluded:app.t("Von Updates ausgeschlossen","Excluded from updates"),
                                other:app.t("Updates über F-Droid","Updates via F-Droid"),
                                disabled:app.t("F-Droid deaktiviert","F-Droid disabled"),
                                unknown:app.t("Update-Status unbekannt","Update status unknown")}[app.offer.status] || "")
                    }
                    Button {
                        width: parent.width
                        visible: !!app.currentVersion && app.offer.status==="available" && !app.detail.paid &&
                                 !app.downloading && !app.installing && app.transferInfo.stage!=="ready"
                        enabled: !app.busy
                        text: app.t("Aktualisieren","Update")
                        onClicked: {
                            app.busy=true
                            app.downloading=true
                            app.transferInfo={stage:"resolving"}
                            backend.call("catalog.download_update",[app.currentPackage,app.german,app.repoDetail,app.offer.code,app.offer.remote],function(ok) {
                                if (ok) { app.notice=""; app.poll() }
                                else { app.busy=false; app.downloading=false; app.notice=app.t("Download nicht gestartet.","Download did not start.") }
                            })
                        }
                    }
                    Column {
                        width: parent.width
                        visible: !!app.currentVersion && !app.downloading && !app.installing
                        spacing: Theme.paddingMedium
                        Button {
                            width: parent.width
                            enabled: !app.busy
                            text: app.t("Öffnen","Open")
                            onClicked: backend.call("catalog.launch",[app.currentPackage],function(ok) {
                                if (!ok) app.notice=app.t("App konnte nicht geöffnet werden.","Could not open app.")
                            })
                        }
                        Button {
                            width: parent.width
                            visible: !app.localComponent && !app.fromArchive
                            enabled: !app.busy
                            text: app.t("Installierte Version archivieren","Archive installed version")
                            onClicked: {
                                app.busy=true
                                app.backingUp=true
                                app.beginReturn()
                                app.needsHelper=false
                                app.notice=app.t("In Android bestätigen …","Confirm in Android …")
                                backend.call("transfer.backup_start",[app.currentPackage,app.german],function(result){
                                    if (result==="requested") { backupTimer.restart(); return }
                                    app.returnPending=false
                                    app.backingUp=false
                                    app.busy=false
                                    app.needsHelper=result==="helper"
                                    app.notice=app.needsHelper ? app.t("Bitte Hilfsapp auf 0.3 aktualisieren.","Update the helper to 0.3.") :
                                        app.t("Sicherung nicht gestartet.","Could not start backup.")
                                })
                            }
                        }
                        Button {
                            width: parent.width
                            enabled: !app.busy
                            visible: !app.localComponent
                            text: app.t("Deinstallieren","Uninstall")
                            onClicked: app.removeApp(app.currentPackage)
                        }
                    }
                    ProgressBar {
                        visible: app.downloading && app.transferInfo.stage==="loading"
                        width: parent.width
                        maximumValue: 1
                        value: (app.transferInfo.done||0)/(app.transferInfo.total||1)
                        label: "APK "+(app.transferInfo.index||0)+"/"+(app.transferInfo.count||0)+" · "+Math.round(value*100)+" %"
                    }
                    Label {
                        visible: app.transferInfo.stage==="ready"
                        width: parent.width
                        wrapMode: Text.Wrap
                        textFormat: Text.PlainText
                        text: "Version "+(app.transferInfo.version||"")+(app.transferInfo.code?" ("+app.transferInfo.code+")":"")+" · "+((app.transferInfo.total||0)/1000000).toFixed(1)+" MB · "+(app.transferInfo.count||0)+app.t(" APKs geprüft"," APKs verified")
                    }
                    Label {
                        visible: !!app.detail.paid
                        width: parent.width
                        wrapMode: Text.Wrap
                        textFormat: Text.PlainText
                        color: Theme.highlightColor
                        text: (app.detail.price || "")+app.t(" · Kostenpflichtig. Anonyme Downloads sind für diese App nicht verfügbar."," · Paid app. Anonymous downloads are unavailable for this app.")
                    }
                    Versions {
                        id: picker
                        store: app
                        visible: !app.localComponent && !app.detail.paid && !app.repoDetail && !app.downloading && app.transferInfo.stage!=="ready"
                        enabled: !app.busy
                        onLookup: {
                            app.busy=true
                            backend.call("catalog.versions",[app.currentPackage],function(reply) {
                                app.busy=false
                                picker.rows=reply.rows
                                picker.loaded=!reply.error
                                picker.failed=reply.error
                                picker.loading=false
                            })
                        }
                        onDownload: {
                            app.busy=true
                            app.downloading=true
                            app.notice=app.repoDetail?"F-Droid …":app.t("Google Play wird abgefragt …","Contacting Google Play …")
                            app.transferInfo={stage:"resolving"}
                            backend.call("transfer.specific",[app.currentPackage,app.german,code],function(ok) {
                                if (ok) { app.notice=""; app.poll() }
                                else { app.busy=false; app.downloading=false; app.notice=app.t("Download nicht gestartet.","Download did not start.") }
                            })
                        }
                    }
                    Button {
                        width: parent.width
                        visible: !app.localComponent && !app.detail.paid && !picker.expanded && !app.currentVersion && (!app.repoDetail || app.prefs.fdroid) && !app.downloading && app.transferInfo.stage!=="ready"
                        enabled: !app.busy
                        text: app.t("Direkt herunterladen","Download directly")
                        onClicked: {
                            app.notice=app.repoDetail?"F-Droid …":app.t("Google Play wird abgefragt …","Contacting Google Play …")
                            app.busy=true
                            app.downloading=true
                            app.transferInfo={stage:"resolving"}
                            backend.call(app.repoDetail?"transfer.from_fdroid":"transfer.start",[app.currentPackage,app.german],function(){app.notice="";app.poll()})
                        }
                    }
                    Button {
                        width: parent.width
                        visible: app.downloading
                        text: app.t("Abbrechen","Cancel")
                        onClicked: backend.call("transfer.cancel",[],function(){})
                    }
                    HelperButton {
                        store: app
                        visible: app.needsHelper
                        enabled: !app.busy
                    }
                    Label {
                        visible: app.needsHelper && app.helperOpenError
                        width: parent.width
                        wrapMode: Text.Wrap
                        text: app.t("Installationsdialog konnte nicht geöffnet werden.",
                                    "Could not open the installer.")
                    }
                    Button {
                        width: parent.width
                        visible: app.apkReady && !app.transferInfo.archived
                        enabled: !app.busy
                        text: app.t("Im APK-Archiv speichern","Save to APK archive")
                        onClicked: {
                            app.busy=true
                            backend.call("transfer.save_archive",[],function(ok){
                                app.busy=false
                                if (ok) { var copy=JSON.parse(JSON.stringify(app.transferInfo)); copy.archived=true; app.transferInfo=copy; app.notice="" }
                                else app.notice=app.t("Archivierung fehlgeschlagen.","Archiving failed.")
                            })
                        }
                    }
                    Button {
                        width: parent.width
                        visible: app.transferInfo.stage==="ready" && !app.sameVersion
                        enabled: !app.busy
                        text: app.t("Installieren","Install")
                        onClicked: {
                            app.busy=true
                            app.installing=true
                            app.needsHelper=false
                            app.attempts=180
                            app.beginReturn()
                            app.notice=app.t("Bitte die Installation in Android bestätigen.","Confirm installation in Android.")
                            backend.call("transfer.android_install",[app.currentPackage],function(result) {
                                if (!app.installing) return
                                if (result==="requested") checkTimer.restart()
                                else {
                                    app.installing=false
                                    app.returnPending=false
                                    app.busy=false
                                    app.needsHelper=result==="helper"
                                    app.notice=app.needsHelper ? app.t("SailStore-Hilfsapp 0.3 erforderlich.","SailStore helper 0.3 required.") :
                                        app.t("Dateiübergabe an Android fehlgeschlagen.","Could not transfer files to Android.")
                                }
                            })
                        }
                    }
                    Label {
                        visible: app.transferInfo.stage==="ready"
                        width: parent.width
                        wrapMode: Text.Wrap
                        font.pixelSize: Theme.fontSizeSmall
                        text: app.transferInfo.archived ? app.t("Im APK-Archiv gespeichert.","Saved in the APK archive.") : app.t("Beim Zurückgehen werden die temporären Dateien gelöscht.","Going back deletes the temporary files.")
                    }
                    BusyIndicator { anchors.horizontalCenter: parent.horizontalCenter; running: app.busy; visible: running }
                    Label { visible: !!app.notice; width: parent.width; wrapMode: Text.Wrap; text: app.notice }
                    SectionHeader { visible: gallery.count>0; text: "Screenshots" }
                    SilicaListView {
                        id: gallery
                        width: parent.width
                        height: Theme.itemSizeHuge*2
                        visible: count>0
                        clip: true
                        orientation: ListView.Horizontal
                        spacing: Theme.paddingMedium
                        model: app.detail.shots || []
                        delegate: Image {
                            width: gallery.height*0.56
                            height: gallery.height
                            source: modelData
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                            MouseArea {
                                anchors.fill: parent
                                onClicked: pageStack.push(Qt.resolvedUrl("Preview.qml"),{shots:app.detail.shots,startIndex:index})
                            }
                        }
                    }
                    SectionHeader { visible: !!app.detail.description; text: app.t("Beschreibung","Description") }
                    Label { width: parent.width; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: app.detail.description || ""; font.pixelSize: Theme.fontSizeSmall }
                }
                VerticalScrollDecorator {}
            }
        }
    }
    cover: Component {
        CoverBackground {
            Column {
                anchors.centerIn: parent
                Image { anchors.horizontalCenter: parent.horizontalCenter; width: Theme.iconSizeLarge; height: width; source: "../assets/icon.png" }
                Label { text: "SailStore" }
            }
        }
    }
}
