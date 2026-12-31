import com.android.build.api.dsl.ApplicationExtension
import com.rova.buildlogic.allowNoTestsWithoutHostTestSources
import com.rova.buildlogic.configureAndroidApplication
import com.rova.buildlogic.disableNonDebugHostTests
import com.rova.buildlogic.enforceModuleGraphRules
import com.rova.buildlogic.lib
import com.rova.buildlogic.libs
import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.kotlin.dsl.configure
import org.gradle.kotlin.dsl.dependencies

class AndroidApplicationConventionPlugin : Plugin<Project> {
    override fun apply(target: Project) = with(target) {
        pluginManager.apply("com.android.application")
        extensions.configure<ApplicationExtension> {
            configureAndroidApplication(this)
        }
        dependencies {
            add("implementation", libs.lib("kotlinx-coroutines-android"))
            add("testImplementation", libs.lib("junit4"))
            add("testImplementation", libs.lib("kotlinx-coroutines-test"))
            add("androidTestImplementation", libs.lib("androidx-test-runner"))
            add("androidTestImplementation", libs.lib("androidx-test-ext-junit"))
        }
        disableNonDebugHostTests()
        allowNoTestsWithoutHostTestSources()
        enforceModuleGraphRules()
    }
}
