package com.rova.core.designsystem

import org.junit.Assert.assertEquals
import org.junit.Test

class DisplayCopyTest {
    @Test fun seededCopyKeepsTheContent() {
        assertEquals("Rohan", privateDisplayCopy("Rohan (demo)"))
        assertEquals("My footprint.", privateDisplayCopy("My demo footprint."))
        assertEquals("Crowds are lower than usual.", privateDisplayCopy("Crowds are lower than usual (simulated demo data)."))
        assertEquals(
            "Hidden Gems, 3D terrain and crowd forecasts are unlocked.",
            privateDisplayCopy("Hidden Gems, 3D terrain and crowd forecasts are unlocked (simulated payment)."),
        )
    }

    @Test fun ordinaryCopyIsUnchanged() {
        listOf("Crowd unavailable", "Asha", "Local dance demonstration", "Cola Beach").forEach {
            assertEquals(it, privateDisplayCopy(it))
        }
    }
}
