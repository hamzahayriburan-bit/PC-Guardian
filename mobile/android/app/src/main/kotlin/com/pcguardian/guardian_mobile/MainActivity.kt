package com.pcguardian.guardian_mobile

import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.File

class MainActivity : FlutterActivity() {
    private val apk get() = File(cacheDir, "guardian-updates/update.apk")

    override fun configureFlutterEngine(engine: FlutterEngine) {
        super.configureFlutterEngine(engine)
        MethodChannel(engine.dartExecutor.binaryMessenger, "pcguardian/updates")
            .setMethodCallHandler { call, result ->
                try {
                    when (call.method) {
                        "path" -> {
                            apk.parentFile?.mkdirs()
                            result.success(apk.absolutePath)
                        }
                        "install" -> result.success(install())
                        else -> result.notImplemented()
                    }
                } catch (e: Exception) {
                    result.error("install", e.javaClass.simpleName, null)
                }
            }
    }

    @Suppress("DEPRECATION")
    private fun install(): Boolean {
        val pm = packageManager
        val next = requireNotNull(pm.getPackageArchiveInfo(apk.absolutePath, PackageManager.GET_SIGNATURES))
        val current = pm.getPackageInfo(packageName, PackageManager.GET_SIGNATURES)
        require(next.packageName == packageName && next.versionCode > current.versionCode)
        val signers = requireNotNull(current.signatures)
        require(signers.isNotEmpty() && signers.toSet() == requireNotNull(next.signatures).toSet())
        if (Build.VERSION.SDK_INT >= 26 && !pm.canRequestPackageInstalls()) {
            startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + packageName)))
            return false
        }
        val uri = FileProvider.getUriForFile(this, packageName + ".updates", apk)
        startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(uri,"application/vnd.android.package-archive")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION))
        return true
    }
}
