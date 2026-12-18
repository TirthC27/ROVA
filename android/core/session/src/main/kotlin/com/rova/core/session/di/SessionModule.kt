package com.rova.core.session.di
import com.rova.core.network.auth.AuthTokenSource
import com.rova.core.network.service.AuthService
import com.rova.core.network.service.SessionService
import com.rova.core.security.TokenStore
import com.rova.core.session.DefaultSessionRepository
import com.rova.core.session.SessionCleanup
import com.rova.core.session.SessionRepository
import dagger.Binds
import dagger.Lazy
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.Multibinds
import javax.inject.Provider
import javax.inject.Singleton
/**
 * Binds [SessionRepository] and [AuthTokenSource] to one [DefaultSessionRepository] singleton
 * (ADR-A250), and declares the [SessionCleanup] multibinding (empty unless modules contribute).
 *
 * [SessionService] is lazy and the cleanup set is a [Provider]: the API client depends on
 * [AuthTokenSource], and cleanups may depend on repositories that depend on the session.
 */
@Module
@InstallIn(SingletonComponent::class)
internal object SessionProvidesModule {
    @Provides
    @Singleton
    fun provideDefaultSessionRepository(
        tokenStore: TokenStore,
        authService: AuthService,
        sessionService: Lazy<SessionService>,
        cleanups: Provider<Set<@JvmSuppressWildcards SessionCleanup>>,
        config: com.rova.core.common.config.AppConfig,
    ): DefaultSessionRepository = DefaultSessionRepository(
        tokenStore = tokenStore,
        authService = authService,
        sessionService = { sessionService.get() },
        cleanups = { cleanups.get() },
        demoSignInAllowed = config.isDemo,
    )
}
@Module
@InstallIn(SingletonComponent::class)
internal abstract class SessionBindingsModule {
    @Binds
    abstract fun bindSessionRepository(impl: DefaultSessionRepository): SessionRepository
    @Binds
    abstract fun bindAuthTokenSource(impl: DefaultSessionRepository): AuthTokenSource
    @Multibinds
    abstract fun sessionCleanups(): Set<SessionCleanup>
}
