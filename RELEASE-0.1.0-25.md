SailStore now runs under Sailjail, including the optional background update checker. The first launch asks for Internet, Downloads, Documents and Notifications access. The package also provides rules for Android AppSupport, launcher icons, the helper's transfer folder and Java.

- Settings, favorites and the APK archive use Sailjail's private folders.
- Automatic update checks remain off on fresh installations.
- Removed the Google Play order history button from Settings.

**Upgrading from release 23 or earlier?** Close SailStore and follow the [data transfer instructions](https://github.com/len-aga/SailStore/blob/v0.1.0-25/README.md#upgrading-from-010-23-or-earlier) before the first launch. Old data is not imported automatically. Keep your existing Android apps.

**Installation** requires ARM64, Sailfish OS 5.2 and running Android AppSupport. Install the [shared Java runtime](https://github.com/len-aga/harbour-java-runtime/releases/tag/v25.0.5.1-1) first, then `harbour-sailstore-0.1.0-25.noarch.rpm`. Confirm the Sailjail prompt. If requested, install the bundled Android helper 0.3. The source RPM is for rebuilding.

This is a public preview. Please include your phone model, Sailfish OS version and Android AppSupport version when reporting problems.
