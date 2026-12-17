import com.rova.buildlogic.VerifyExcludedFeaturesTask
import org.gradle.api.Plugin
import org.gradle.api.Project

/**
 * Root-project conventions:
 *  - redirects build outputs out of OneDrive-synced folders (sync locks and uploads break builds)
 *  - registers the targeted excluded-feature/brand check and wires it into `check`.
 */
class RovaRootConventionPlugin : Plugin<Project> {
    override fun apply(target: Project) = with(target) {
        require(this == rootProject) { "rova.root must be applied to the root project" }
        pluginManager.apply("base")

        // One directory per checkout (hash of the root path) so git worktrees never share outputs.
        val checkoutId = Integer.toHexString(rootDir.absolutePath.lowercase().hashCode())
        val externalBuildRoot = providers.gradleProperty("rova.buildRoot").orNull
            ?: System.getenv("LOCALAPPDATA")
                ?.takeIf { rootDir.absolutePath.contains("OneDrive", ignoreCase = true) }
                ?.let { "$it/rova-android-build/$checkoutId" }
        if (externalBuildRoot != null) {
            allprojects {
                val relative = if (path == ":") "root" else path.removePrefix(":").replace(':', '/')
                layout.buildDirectory.set(file("$externalBuildRoot/$relative"))
            }
        }

        val verify = tasks.register("verifyExcludedFeatures", VerifyExcludedFeaturesTask::class.java) {
            group = "verification"
            description = "Targeted check for excluded features and brand misspellings."
            modulePaths.set(subprojects.map { it.path })
            routeSources.from(fileTree("core/navigation/src/main") { include("**/*.kt") })
            contractFiles.from(
                files("../contracts/openapi.yaml", "contract/openapi.android-draft.yaml")
                    .filter { it.exists() },
            )
            userFacingResources.from(
                fileTree(rootDir) {
                    include("app/src/*/res/values*/strings.xml")
                    include("core/*/src/*/res/values*/strings.xml")
                    include("feature/*/src/*/res/values*/strings.xml")
                    include("app/src/main/AndroidManifest.xml")
                },
            )
            report.set(layout.buildDirectory.file("reports/rova/excluded-features.txt"))
        }
        tasks.named("check") { dependsOn(verify) }
        Unit
    }
}
