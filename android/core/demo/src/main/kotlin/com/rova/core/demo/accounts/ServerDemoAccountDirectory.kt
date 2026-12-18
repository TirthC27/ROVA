package com.rova.core.demo.accounts

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.EnvironmentRepository
import com.rova.core.model.BackendMode
import com.rova.core.model.DemoAccountOption
import com.rova.core.session.DemoAccountDirectory
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Demo test accounts as published by Kiro Cloud's demo backend (`GET /environment`,
 * docs/HANDOVER_KIRO_LOCAL.md §3). Sign-in goes through `SessionRepository.signInWithDemoAccount`.
 * A backend that does not report `demo_sign_in` offers no accounts (honest NotConfigured).
 */
@Singleton
class ServerDemoAccountDirectory @Inject constructor(
    private val environment: EnvironmentRepository,
) : DemoAccountDirectory {
    override suspend fun accounts(): DataResult<List<DemoAccountOption>> =
        when (val result = environment.refresh()) {
            is DataResult.Failure -> result
            is DataResult.Success -> {
                val env = result.data
                if (env.mode != BackendMode.DEMO || !env.demoSignIn) {
                    DataResult.Failure(RovaError.NotConfigured("demo_sign_in"))
                } else {
                    DataResult.Success(env.demoAccounts)
                }
            }
        }
}
