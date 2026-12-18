package com.rova.core.data.account

import com.rova.core.common.result.DataResult
import com.rova.core.data.repository.EnvironmentRepository
import com.rova.core.model.AppEnvironment
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.service.EnvironmentService
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import javax.inject.Inject
import javax.inject.Singleton

/**
 * `GET /environment` (public). Kept in memory only: the label must reflect the backend the app is
 * talking to right now, so a stale cached "demo" or "live" is never shown after a restart.
 */
@Singleton
internal class NetworkEnvironmentRepository @Inject constructor(
    private val service: EnvironmentService,
) : EnvironmentRepository {
    private val current = MutableStateFlow<AppEnvironment?>(null)
    override val environment: StateFlow<AppEnvironment?> = current.asStateFlow()

    override suspend fun refresh(): DataResult<AppEnvironment> {
        val result = safeApiCall({ service.getEnvironment() }) { it.toDomain() }
        if (result is DataResult.Success) current.value = result.data
        return result
    }
}
