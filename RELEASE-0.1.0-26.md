This update fixes a folder permission issue that could leave SailStore waiting for Android confirmation without showing an installation dialog.

- SailStore restores AppSupport group access to its helper's transfer folder before installing or archiving an app.
- A larger amber **Install helper** button makes the required action easier to find.
- **Settings → Android helper** shows the detected helper version and offers installation when needed.

**Upgrading from 0.1.0-25** — Install `harbour-sailstore-0.1.0-26.noarch.rpm` over the existing version. Keep your Java runtime, helper 0.3 and APK archive. Retry the interrupted action. If Android asks, allow installs from the SailStore helper and return to the confirmation screen.

For first-time setup or upgrades from release 23 or earlier, see the [installation and migration instructions](https://github.com/len-aga/SailStore/blob/v0.1.0-26/README.md#installation). The source RPM is for rebuilding.

**Testing** — The local test build restored the required folder permissions on an Xperia 10 III running Android AppSupport 13. A complete VLC installation on that device remains unconfirmed.
