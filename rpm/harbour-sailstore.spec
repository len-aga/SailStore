Name: harbour-sailstore
Version: 0.1.0
Release: 26
Summary: Android application catalogue for Sailfish OS
License: GPL-3.0-or-later
Source0: %{name}-%{version}.tar.gz
BuildArch: noarch
Requires: libsailfishapp-launcher
Requires: sailfishsilica-qt5
Requires: sailfish-components-pickers-qt5
Requires: pyotherside-qml-plugin-python3-qt5
Requires: python3-base >= 3.11
Requires: apkd8
Requires: xdg-utils
Requires: curl
Requires: /usr/bin/gdbus
Requires: nemo-qml-plugin-dbus-qt5
Requires: harbour-java-runtime >= 25.0.5.1
%description
Browse, install and update Android apps with Android AppSupport.
%prep
%setup -q
%install
install -d %{buildroot}%{_datadir}/%{name}
install -d %{buildroot}%{_datadir}/%{name}/bridge/lib
cp bridge/play.jar %{buildroot}%{_datadir}/%{name}/bridge/
cp bridge/lib/*.jar %{buildroot}%{_datadir}/%{name}/bridge/lib/
cp -R qml python assets %{buildroot}%{_datadir}/%{name}/
install -Dm644 %{name}.desktop %{buildroot}%{_datadir}/applications/%{name}.desktop
install -Dm644 assets/icon.png %{buildroot}%{_datadir}/icons/hicolor/172x172/apps/%{name}.png
install -Dm644 rpm/sailstore-check.timer %{buildroot}/usr/lib/systemd/user/sailstore-check.timer
install -Dm644 rpm/sailstore-check.service %{buildroot}/usr/lib/systemd/user/sailstore-check.service
install -Dm644 rpm/%{name}.profile %{buildroot}/etc/sailjail/permissions/%{name}.profile
install -d %{buildroot}/usr/lib/systemd/user/default.target.wants
ln -s ../sailstore-check.timer %{buildroot}/usr/lib/systemd/user/default.target.wants/sailstore-check.timer
%files
/etc/sailjail/permissions/%{name}.profile
/usr/lib/systemd/user/default.target.wants/sailstore-check.timer
/usr/lib/systemd/user/sailstore-check.*
%doc README.md THIRD_PARTY.md
%license licenses
%license LICENSE
%{_datadir}/%{name}
%{_datadir}/applications/%{name}.desktop
%{_datadir}/icons/hicolor/172x172/apps/%{name}.png
