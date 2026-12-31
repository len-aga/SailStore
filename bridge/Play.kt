import com.aurora.gplayapi.PlayClient
import com.aurora.gplayapi.web.WebPlayClient
import com.aurora.gplayapi.api.TopChartType
import com.aurora.gplayapi.device.DeviceRegistry
import com.aurora.gplayapi.engine.OkHttpEngine
import com.aurora.gplayapi.session.DefaultPlaySessions
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.*
import okhttp3.OkHttpClient
import java.util.Locale
import kotlin.system.exitProcess

fun main(args: Array<String>) {
    try {
        if (args[0] == "--verify-fdroid") {
            java.util.jar.JarFile(args[1], true).use { jar ->
                val item = requireNotNull(jar.getJarEntry("entry.json"))
                require(item.size in 1L..1000000L)
                jar.getInputStream(item).use { input ->
                    java.io.File(args[2]).outputStream().use { output ->
                        require(input.transferTo(output) == item.size)
                    }
                }
                val certificate = requireNotNull(item.codeSigners).single().signerCertPath.certificates.first()
                val fingerprint = java.security.MessageDigest.getInstance("SHA-256")
                    .digest(certificate.encoded).joinToString("") { "%02x".format(it) }
                require(fingerprint == "43238d512c1e5eb2d6569f4a3afbf5523418b82e0a3ed1552770abb9a9c9ccab")
            }
            return
        }
        val sdk = args[1].toInt()
        val profile = when (sdk) {
            35 -> "px_9a"
            33 -> "rm_note_12_4g"
            else -> error("unsupported")
        }
        val engine = OkHttpEngine(OkHttpClient())
        val client = PlayClient(engine, DefaultPlaySessions(engine,
            device = requireNotNull(DeviceRegistry.byId(profile)),
            locale = if (args[2]=="de") Locale.GERMANY else Locale.US))
        runBlocking {
            val web = WebPlayClient(engine, if (args[2]=="de") Locale.GERMANY else Locale.US)
            if (args[0] == "--charts") {
                val apps = web.charts.cluster(args[3], TopChartType.valueOf(args[4])).apps
                println(buildJsonArray {
                    for (entry in apps.take(50)) addJsonObject {
                        put("released", entry.releasedAt)
                        put("pkg", entry.packageName)
                        put("title", entry.displayName)
                        put("info", entry.developerName)
                        put("icon", entry.iconArtwork.url)
                    }
                })
                return@runBlocking
            }
            if (args[0] == "--info") {
                val entry = web.apps.details(args[3])
                println(buildJsonObject {
                    put("title", entry.displayName)
                    put("info", entry.developerName)
                    put("icon", entry.iconArtwork.url)
                    put("min", entry.minSdk)
                    put("paid", !entry.isFree && entry.price.isNotBlank())
                    put("price", entry.price)
                    put("description", entry.description)
                    put("rating", entry.rating.average)
                    putJsonArray("shots") { for (shot in entry.screenshots.take(12)) add(shot.url) }
                })
                return@runBlocking
            }
            if (args[0] == "--updates") {
                val packages = args.drop(3).distinct()
                require(packages.size in 1..40)
                val details = client.apps.details(packages)
                println(buildJsonArray {
                    for (entry in details) {
                        if (entry.packageName !in packages) continue
                        addJsonObject {
                            put("pkg", entry.packageName)
                            put("version", entry.versionName)
                            put("code", entry.versionCode.toString())
                            put("eligible", entry.isFree && entry.minSdk <= sdk && entry.versionCode > 0)
                        }
                    }
                })
                return@runBlocking
            }
            val app = client.apps.details(args[0])
            require(app.packageName == args[0] && app.versionCode > 0)
            val requested = args.getOrNull(3)?.toLong()
            if (!app.isFree || (requested == null && app.minSdk > sdk)) exitProcess(3)
            val files = client.delivery.resolve(packageName = app.packageName,
                versionCode = requested ?: app.versionCode, offerType = app.offerType)
            println(buildJsonObject {
                put("version", if (requested == null || requested == app.versionCode) app.versionName else "")
                put("code", (requested ?: app.versionCode).toString())
                put("title", app.displayName)
                put("sdk", app.minSdk)
                putJsonArray("files") {
                    for (f in files) addJsonObject {
                        put("type", f.type.name)
                        put("name", f.name)
                        put("size", f.size)
                        put("sha256", f.sha256)
                        put("url", f.url)
                    }
                }
            })
        }
    } catch (e: Exception) {
        System.err.println(e.javaClass.simpleName)
        exitProcess(2)
    }
    exitProcess(0)
}
