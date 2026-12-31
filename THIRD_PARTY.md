# Third-party software

SailStore, its bridge code, helper and exporter are distributed under GPL-3.0-or-later. Dependencies retain their own licences.

* [Aurora OSS GPlayAPI 4.0.1](https://gitlab.com/AuroraOSS/gplayapi/-/tree/4.0.1), GPL-3.0-or-later. The unmodified classes.jar is extracted from the Maven AAR. The corresponding upstream source archive accompanies the release. See [GPLv3](LICENSE).
* [Kotlin standard library 2.3.21](https://github.com/JetBrains/kotlin), [kotlinx.coroutines 1.11.0](https://github.com/Kotlin/kotlinx.coroutines) and [kotlinx.serialization 1.11.0](https://github.com/Kotlin/kotlinx.serialization), JetBrains and contributors, [Apache-2.0](licenses/Apache-2.0.txt).
* [OkHttp 5.3.2](https://github.com/square/okhttp) and [Okio 3.16.4](https://github.com/square/okio), Square and contributors, [Apache-2.0](licenses/Apache-2.0.txt).
* [Protocol Buffers Java Lite 4.34.1](https://github.com/protocolbuffers/protobuf/tree/v34.1), Google and contributors, [BSD-3-Clause](licenses/protobuf.txt).
* Separate runtime package, [Eclipse Temurin 25.0.5.1+2](https://github.com/adoptium/temurin25-binaries/releases/tag/jdk-25.0.5.1%2B2), GPL-2.0-only WITH Classpath-exception-2.0 and component-specific notices in the JRE legal directory. The [runtime project](https://github.com/len-aga/harbour-java-runtime) provides the JRE package, RPM spec and source archive.

The [dependency script](bridge/deps) identifies the Maven artifacts. [SHA256SUMS](bridge/SHA256SUMS) records the runtime JARs. Google Play, F-Droid, Android and Sailfish OS belong to their respective owners. This independent project is not endorsed by those services.
