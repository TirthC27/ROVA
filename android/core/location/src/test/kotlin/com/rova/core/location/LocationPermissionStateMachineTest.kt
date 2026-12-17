package com.rova.core.location

import com.rova.core.location.device.LocationAccess
import com.rova.core.location.device.LocationGrant
import com.rova.core.location.permission.AndroidLocationPermissionController
import com.rova.core.location.permission.PermissionMemory
import com.rova.core.location.permission.PermissionStateStore
import org.junit.Assert.assertEquals
import org.junit.Test

class LocationPermissionStateMachineTest {

    private class FakeAccess(var grant: LocationGrant = LocationGrant.NONE) : LocationAccess {
        override fun grant(): LocationGrant = grant
        override fun servicesEnabled(): Boolean = true
    }

    private class MemoryStore(var memory: PermissionMemory = PermissionMemory()) : PermissionStateStore {
        override fun read(): PermissionMemory = memory
        override fun write(memory: PermissionMemory) {
            this.memory = memory
        }
    }

    private val access = FakeAccess()
    private val store = MemoryStore()

    private fun controller() = AndroidLocationPermissionController(access, store)

    @Test
    fun `fresh install is NotAsked and asks for the system prompt`() {
        val controller = controller()
        assertEquals(LocationPermissionState.NotAsked, controller.state.value)
        assertEquals(LocationPermissionAction.REQUEST, LocationPermissions.actionFor(controller.state.value))
    }

    @Test
    fun `precise and approximate grants are distinguished`() {
        val controller = controller()
        access.grant = LocationGrant.APPROXIMATE
        controller.onPermissionResult(granted = true, precise = false, shouldShowRationale = false)
        assertEquals(LocationPermissionState.Granted(precise = false), controller.state.value)

        access.grant = LocationGrant.PRECISE
        controller.onPermissionResult(granted = true, precise = true, shouldShowRationale = false)
        assertEquals(LocationPermissionState.Granted(precise = true), controller.state.value)
        assertEquals(LocationPermissionAction.NONE, LocationPermissions.actionFor(controller.state.value))
    }

    @Test
    fun `denial with rationale is Denied and shows the rationale before asking again`() {
        val controller = controller()
        controller.onPermissionResult(granted = false, precise = false, shouldShowRationale = true)
        assertEquals(LocationPermissionState.Denied, controller.state.value)
        assertEquals(LocationPermissionAction.SHOW_RATIONALE_THEN_REQUEST, LocationPermissions.actionFor(controller.state.value))
    }

    @Test
    fun `a dismissed first dialog is not treated as permanent`() {
        val controller = controller()
        controller.onPermissionResult(granted = false, precise = false, shouldShowRationale = false)
        assertEquals(LocationPermissionState.Denied, controller.state.value)
    }

    @Test
    fun `second denial without rationale is permanent and survives a restart`() {
        val controller = controller()
        controller.onPermissionResult(granted = false, precise = false, shouldShowRationale = true)
        controller.onPermissionResult(granted = false, precise = false, shouldShowRationale = false)
        assertEquals(LocationPermissionState.PermanentlyDenied, controller.state.value)
        assertEquals(LocationPermissionAction.OPEN_SETTINGS, LocationPermissions.actionFor(controller.state.value))

        // Process death: a new controller reads the persisted memory.
        assertEquals(LocationPermissionState.PermanentlyDenied, controller().state.value)
    }

    @Test
    fun `granting from Settings after permanent denial is picked up on refresh`() {
        val controller = controller()
        controller.onPermissionResult(granted = false, precise = false, shouldShowRationale = true)
        controller.onPermissionResult(granted = false, precise = false, shouldShowRationale = false)
        access.grant = LocationGrant.PRECISE
        controller.refresh()
        assertEquals(LocationPermissionState.Granted(precise = true), controller.state.value)
        assertEquals(PermissionMemory(asked = true, lastGranted = true), store.memory)
    }

    @Test
    fun `revocation in Settings is detected on refresh and after a restart`() {
        access.grant = LocationGrant.PRECISE
        val controller = controller()
        controller.onPermissionResult(granted = true, precise = true, shouldShowRationale = false)

        access.grant = LocationGrant.NONE
        controller.refresh()
        assertEquals(LocationPermissionState.Revoked, controller.state.value)
        assertEquals(LocationPermissionAction.REQUEST, LocationPermissions.actionFor(controller.state.value))
        assertEquals(LocationPermissionState.Revoked, controller().state.value)
    }

    @Test
    fun `denial after revocation starts a new denial history`() {
        access.grant = LocationGrant.PRECISE
        val controller = controller()
        controller.onPermissionResult(granted = true, precise = true, shouldShowRationale = false)
        access.grant = LocationGrant.NONE
        controller.refresh()
        controller.onPermissionResult(granted = false, precise = false, shouldShowRationale = false)
        assertEquals(LocationPermissionState.Denied, controller.state.value)
    }

    @Test
    fun `system grant wins over a stale denied result`() {
        val controller = controller()
        access.grant = LocationGrant.APPROXIMATE
        controller.onPermissionResult(granted = false, precise = false, shouldShowRationale = false)
        assertEquals(LocationPermissionState.Granted(precise = false), controller.state.value)
    }

    @Test
    fun `permission result helpers map RequestMultiplePermissions output`() {
        val approximateOnly = mapOf(LocationPermissions.FINE to false, LocationPermissions.COARSE to true)
        assertEquals(true, LocationPermissions.granted(approximateOnly))
        assertEquals(false, LocationPermissions.precise(approximateOnly))
        assertEquals(listOf(LocationPermissions.FINE, LocationPermissions.COARSE), LocationPermissions.FOREGROUND.toList())
    }
}
