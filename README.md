# SailStore

<img src="assets/icon.png" width="96" alt="SailStore">

SailStore is a native Sailfish OS app for browsing, installing and updating Android apps through Android AppSupport. It supports ARM64 devices. It is independent of Google, F-Droid, Jolla and Aurora OSS.

[Download release 0.1.0-26](https://github.com/len-aga/SailStore/releases/tag/v0.1.0-26) · [Report an issue](https://github.com/len-aga/SailStore/issues) · [GPL-3.0-or-later](LICENSE)

## Installation

1. Use Sailfish OS 5.2 on ARM64 with Android AppSupport installed and running. SailStore uses Python 3.11 or newer. The Play bridge supports Android 13 and 15 profiles.
2. Install the [shared Java runtime RPM](https://github.com/len-aga/harbour-java-runtime/releases/tag/v25.0.5.1-1) first. It replaces the previous runtime package. Only the ARM64 RPM is required.
3. Install `harbour-sailstore-0.1.0-26.noarch.rpm`. The app RPM is architecture-independent, but the supplied Java runtime requires ARM64. The source RPM and source archives are for developers.
4. Open SailStore and confirm the Sailjail permissions. Open **Settings → Android helper** to check the helper version. If needed, tap **Install helper** and confirm in Android. The bundled helper 0.3 handles installation, removal and archiving. If necessary, allow installs from this source in Android. Retry the original action after installing the helper.
5. Pull down for **Settings**. English is the default. German and the system language are available. F-Droid, automatic checks and automatic archiving are opt-in.

## Upgrading from 0.1.0-23 or earlier

Sailjail uses new private folders. Older preferences, favorites and archived APKs stay in their original folders and are not imported automatically. Installed Android apps are unaffected. To copy your data, close SailStore and run these commands as the normal Sailfish user before the first launch. Skip this step for a fresh installation.

```sh
for base in "$HOME/.config" "$HOME/.local/share"; do
    old="$base/harbour-sailstore"
    new="$base/io.github.len_aga/SailStore"
    if [ -d "$old" ]; then
        mkdir -p "$new" && cp -an "$old/." "$new/"
    fi
done
```

This keeps the originals and skips files already present. Check available storage before copying large archives. Open Settings and save your automatic update preference again. Sign out and back in once to load the new user timer.

## What you can do

* Browse Google Play anonymously and enable F-Droid as a second source. Search, explore charts, save favorites and compare Android requirements.
* Update one or several apps, exclude packages and choose the update source for existing installations.
* Archive installed versions and verified downloads. Export APKs and split APK sets or import them from a trusted source.
* Open **APK archive → Save exporter to Downloads** to copy the included SailStore Exporter to a separate Android phone. The exporter is optional and separate from the AppSupport helper.

## Screenshots

| Google Play charts | Google Play search | VLC app details |
| :---: | :---: | :---: |
| [![Google Play charts](screenshots/01-charts.png)](screenshots/01-charts.png) | [![Google Play search](screenshots/02-search.png)](screenshots/02-search.png) | [![VLC app details](screenshots/03-vlc.png)](screenshots/03-vlc.png) |

| F-Droid search | Settings | APK archive |
| :---: | :---: | :---: |
| [![F-Droid search](screenshots/04-fdroid.png)](screenshots/04-fdroid.png) | [![Settings](screenshots/05-settings.png)](screenshots/05-settings.png) | [![APK archive](screenshots/06-apk-archive.png)](screenshots/06-apk-archive.png) |

## Privacy and limitations

The Updates page lists apps locally. Manual checks and optional scheduled checks send included Play package names to Google Play. Exclusions persist locally. Android system packages, Play Services and the helper are omitted. Play search queries, requested Play listings and Play icon requests go to Google. Direct downloads use the unofficial GPlayAPI anonymous session with a bundled ARM64 device profile for SDK 35 or 33, plus locale and device check-in. No personal Google account is used. A matching SDK does not guarantee app compatibility. Google can change or restrict this interface.

Only free base and split APKs with SHA-256 metadata are supported. Temporary downloads are checked before installation. Install or update assets/removal.apk (helper 0.3) once. The helper uses Android PackageInstaller sessions for single and split APKs and requests user confirmation for installs and removals. Android may ask you to allow this source. Files are staged in the helper's Android/media directory and hashed again as they enter the session. SailStore and its background checker run under Sailjail. A package profile grants access to the Java runtime, AppSupport commands, launcher icons and the helper’s shared media directory.

Paid Play downloads and personal Google sign-in are unavailable. The anonymous API can stop working. APK hashes check file integrity. They cannot establish the origin of a file you import yourself. Only install software you trust. Android may reject downgrades and packages signed with a different key. Back up app data separately before uninstalling anything.

## Build and licence

SailStore is licensed under **GPL-3.0-or-later**. See [third-party notices](THIRD_PARTY.md). The release includes the corresponding application source RPM and GPlayAPI sources. Java sources are available in the [runtime project](https://github.com/len-aga/harbour-java-runtime/releases).

From a checkout, use a JDK 17+, curl, unzip, Python 3.11+, sha256sum and rpmbuild.

```sh
(cd bridge && bash deps && bash cc)
python3 -m unittest discover -s tests
./build.sh
```

The signed helper and exporter APKs are included. To rebuild them with your own keys, use `android/build.sh` and `exporter/build.sh`. Both scripts use the Android 35 SDK layout shown in the scripts and read keystores from outside the repository. The helper uses helper.p12 and pass. The exporter uses exporter.p12 and exporter-pass. Signing keys are private. Locally signed builds cannot update an APK signed by someone else.

## Updates (0.1.0-3)
Open Updates, exclude unwanted apps and tap Check for updates. AppSupport exposes installed version names. SailStore compares numeric components (1.10 follows 1.9), so identical names with different build codes cannot be distinguished. Ambiguous changes are marked separately. Update one app or use Update all to process eligible offers sequentially. Android checks signatures and version codes and can reject an update. Cancelling an Android prompt stops the remaining queue. Recheck after changing exclusions or if an offer changes.

## Version selection (0.1.0-4)
Choose version on the app page, then enter an Android version code directly or load the list. Only loading the list sends the package name to Aurora's Exodus API. Dates are report dates, and entries can include different device variants. Select a row and tap Download this version. Google Play may no longer supply a listed build. SailStore checks the base APK package and version code before offering installation. Android may reject downgrades or incompatible variants.

## Browsing (0.1.0-5)
Installed icons come from AppSupport. Charts show Google Play rankings by category and locale. Opening a listing loads Play details, including screenshots and the description where available. Android 13 and 15 indicators compare API 33 and 35 with the listed minimum SDK. This cannot verify device, architecture or Play Services support. Paid charts are for browsing only.
Favorites and the last 20 distinct searches are saved locally in ~/.config/io.github.len_aga/SailStore/library.json. Tap the favorite button again to remove an app. Clear searches from the history page pull-down menu.

## Settings (0.1.0-6)
Pull down on the main page for Settings. Select English (default), German or the system language. Automatic checks are off by default. The user timer starts at login. When automatic checks are enabled it checks hourly whether 6, 12 or 24 hours have elapsed. Notifications can be disabled independently. The last automatic count is shown on the Updates button. A notification never triggers an installation.
Wi-Fi only binds APK downloads and F-Droid index transfers to the active wlan interface. Automatic checks are deferred without Wi-Fi. Play metadata, images and manual Play checks can use mobile data.
Enable F-Droid and select it under Search to load the official repository. The Java bridge verifies the v2 entry JAR against the pinned repository certificate. SailStore validates the index digest and caches a filtered catalog for 24 hours. Stable builds matching the SDK and ARM64 or universal architecture are listed. APK digests, package names and version codes are checked before installation. Confirmed installs retain their source. For an existing installation, select its update source in the app details. Exclude externally installed apps manually if you do not want them checked against Play. Historical version selection remains a Play feature.

## Charts and New (0.1.0-7)
Select Google Play or enable F-Droid in Settings. Play's New tab sorts dated entries in the selected chart by first release. F-Droid's New tab offers recently added and recently updated apps. F-Droid charts aggregate published weekly APK requests from http02–04 via https://fdroid.gitlab.io/metrics/ for packages in the local catalog. These figures exclude mirrors and do not measure installations. Weekly metrics are cached for 24 hours.

## App details (0.1.0-16)
Opening an installed app checks its version against the selected store. Excluded apps skip this check. F-Droid uses its cached catalog. Play checks send the selected package name to Google Play. Update downloads the displayed offer for manual confirmation. Different builds with identical version names cannot be distinguished.

## Local APK archive (0.1.0-18)
Save a verified download manually before leaving its page or enable automatic archiving in Settings. The pull-down menu opens the archive. Tap a version to verify it and open the installation page. Hold an entry to delete its local copy. Android checks signatures and may reject downgrades. The archive stores APKs and their splits, not app data. Uninstalling an app can erase its data. It does not automatically back up previously installed versions from Android.

## Installed versions and file exchange (0.1.0-19)
Archive installed version asks helper 0.3 to copy the installed APK and splits after confirmation. The helper needs package visibility to locate the selected non-system app. No app data is copied. Hold an archive item to export to Downloads. Single files use APK, split sets use a ZIP with base.apk and split1.apk through splitN.apk (.apks). Use the archive pull-down menu to import these files. Imported files are local, with no verified store provenance. Only install files from trusted sources. Android checks signatures on installation. Split sets may be specific to the original device.

## SailStore Exporter
The fixed entry in the APK archive copies SailStore-Exporter.apk to Downloads. Install it on an Android 8+ phone. Select a non-system app and choose a destination. Transfer the APK or intact APKS file to Sailfish and import it from the archive menu. The exporter requests package visibility to list installed apps. It has no network permission. App data and licences are not transferred. The exporter is separate from the AppSupport helper. Rebuild with exporter/build.sh using the same SDK as android/build.sh and your own exporter.p12 and exporter-pass in ~/.local/share/sailstore-dev/.
