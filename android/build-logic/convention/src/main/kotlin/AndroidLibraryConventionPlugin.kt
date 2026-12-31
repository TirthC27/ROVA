import com.android.build.api.dsl.LibraryExtension
import com.rova.buildlogic.allowNoTestsWithoutHostTestSources
import com.rova.buildlogic.configureAndroidLibrary
import com.rova.buildlogic.disableNonDebugHostTests
import com.rova.buildlogic.enforceModuleGraphRules
import com.rova.buildlogic.lib
import com.rova.buildlogic.libs
import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.kotlin.dsl.configure
import org.gradle.kotlin.dsl.dependencies

class AndroidLibraryConventionPlugin : Plugin<Project> {
    override fun apply(target: Project) = with(target) {
        pluginManager.apply("com.android.library")
        extensions.configure<LibraryExtension> {
            configureAndroidLibrary(this)
        }
        dependencies {
            add("implementation", libs.lib("kotlinx-coroutines-core"))
            add("testImplementation", libs.lib("junit4"))
            add("testImplementation", libs.lib("kotlinx-coroutines-test"))
            add("testImplementation", libs.lib("turbine"))
            add("testImplementation", libs.lib("robolectric"))
            add("testImplementation", libs.lib("androidx-test-core"))
            add("androidTestImplementation", libs.lib("androidx-test-runner"))
            add("androidTestImplementation", libs.lib("androidx-test-ext-junit"))
        }
        disableNonDebugHostTests()
        allowNoTestsWithoutHostTestSources()
        enforceModuleGraphRules()
    }
}
