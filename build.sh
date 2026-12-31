#!/bin/sh
set -eu
project=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
if command -v rpmbuild >/dev/null 2>&1; then
    builder=rpmbuild
else
    tools=${SAILFISH_RPM_TOOLS:-"$HOME/.cache/sailupp-plus/rpm-tools"}
    builder="$tools/usr/bin/rpmbuild"
    export LD_LIBRARY_PATH="$tools/usr/lib/x86_64-linux-gnu"
    export RPM_CONFIGDIR="$tools/usr/lib/rpm"
fi
mkdir -p "$build/SOURCES" "$build/harbour-sailstore-0.1.0" "$project/dist"
cp -R "$project"/README.md "$project"/THIRD_PARTY.md "$project"/licenses "$project"/LICENSE "$project"/bridge "$project"/python "$project"/qml "$project"/android "$project"/exporter "$project"/assets "$project"/harbour-sailstore.desktop "$project"/tests "$project"/rpm "$build/harbour-sailstore-0.1.0/"
tar -C "$build" --exclude=compiler --exclude="*.idsig" --exclude="*.aar" --exclude=__pycache__ --exclude='*.pyc' \
    -czf "$build/SOURCES/harbour-sailstore-0.1.0.tar.gz" harbour-sailstore-0.1.0
"$builder" -ba --target noarch "$@" --define "_topdir $build" --define "__os_install_post %{nil}" \
    --define "_binary_payload w3.gzdio" "$project/rpm/harbour-sailstore.spec"
cp "$build"/RPMS/noarch/*.rpm "$build"/SRPMS/*.rpm "$project/dist/"
