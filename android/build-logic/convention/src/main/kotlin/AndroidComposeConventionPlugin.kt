import com.android.build.api.dsl.ApplicationExtension
import com.android.build.api.dsl.LibraryExtension
import com.rova.buildlogic.lib
import com.rova.buildlogic.libs
import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.api.file.DirectoryProperty
import org.gradle.kotlin.dsl.dependencies

/** Applies the Compose compiler plugin and the shared Compose BOM dependencies. */
class AndroidComposeConventionPlugin : Plugin<Project> {
    override fun apply(target: Project) = with(target) {
        pluginManager.apply("org.jetbrains.kotlin.plugin.compose")
        pluginManager.withPlugin("com.android.application") {
            extensions.getByType(ApplicationExtension::class.java).buildFeatures.compose = true
        }
        pluginManager.withPlugin("com.android.library") {
            extensions.getByType(LibraryExtension::class.java).buildFeatures.compose = true
        }
        // Opt-in Compose compiler reports and metrics (ROADMAP P2-09): -Prova.composeReports=true
        // writes them to <module build dir>/compose_compiler/. Default builds are unchanged. The
        // extension is read by name because build-logic does not compile against Kotlin plugins.
        if (providers.gradleProperty("rova.composeReports").orNull == "true") {
            val composeCompiler = extensions.getByName("composeCompiler")
            val outputDir = layout.buildDirectory.dir("compose_compiler")
            for (getter in listOf("getReportsDestination", "getMetricsDestination")) {
                (composeCompiler.javaClass.getMethod(getter).invoke(composeCompiler) as DirectoryProperty).set(outputDir)
            }
        }
        dependencies {
            val bom = libs.lib("androidx-compose-bom")
            add("implementation", platform(bom))
            add("implementation", libs.lib("androidx-compose-ui"))
            add("implementation", libs.lib("androidx-compose-ui-graphics"))
            add("implementation", libs.lib("androidx-compose-foundation"))
            add("implementation", libs.lib("androidx-compose-material3"))
            add("implementation", libs.lib("androidx-compose-animation"))
            add("implementation", libs.lib("androidx-compose-ui-tooling-preview"))
            add("debugImplementation", libs.lib("androidx-compose-ui-tooling"))
            add("debugImplementation", libs.lib("androidx-compose-ui-test-manifest"))
            add("testImplementation", platform(bom))
            add("testImplementation", libs.lib("androidx-compose-ui-test-junit4"))
            add("androidTestImplementation", platform(bom))
            add("androidTestImplementation", libs.lib("androidx-compose-ui-test-junit4"))
        }
    }
}
