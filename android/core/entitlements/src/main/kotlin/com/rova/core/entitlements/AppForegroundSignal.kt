package com.rova.core.entitlements
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.ProcessLifecycleOwner
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.flow.flowOn
/** Emits each time the app returns to the foreground. A seam so the gate is testable on the JVM. */
internal interface AppForegroundSignal {
    val foregrounded: Flow<Unit>
}
/**
 * [ProcessLifecycleOwner] `ON_START`: the app moved from background to foreground (ProcessLifecycle
 * already debounces configuration changes). The state the process is in when collection starts
 * is not an event, so starting to collect while the app is visible emits nothing.
 */
internal class ProcessLifecycleForegroundSignal : AppForegroundSignal {
    override val foregrounded: Flow<Unit> = callbackFlow {
        val lifecycle = ProcessLifecycleOwner.get().lifecycle
        var registering = true
        val observer = object : DefaultLifecycleObserver {
            override fun onStart(owner: LifecycleOwner) {
                if (!registering) trySend(Unit)
            }
        }
        // addObserver replays the current state synchronously; that replay is ignored.
        lifecycle.addObserver(observer)
        registering = false
        awaitClose { lifecycle.removeObserver(observer) }
    }.flowOn(Dispatchers.Main.immediate)
}
