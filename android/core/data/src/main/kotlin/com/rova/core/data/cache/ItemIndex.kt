package com.rova.core.data.cache

/**
 * Bounded in-memory index of list items by id (LRU). Backs single-item reads the contract lacks
 * (CC-21, CC-22) together with the cached first pages. Cleared on logout.
 */
internal class ItemIndex<T>(private val maxEntries: Int = 500, private val idOf: (T) -> String) {
    private val entries = object : LinkedHashMap<String, T>(64, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, T>?): Boolean = size > maxEntries
    }

    fun record(items: Iterable<T>) = synchronized(entries) { items.forEach { entries[idOf(it)] = it } }

    fun get(id: String): T? = synchronized(entries) { entries[id] }

    fun update(id: String, change: (T) -> T) = synchronized(entries) { entries[id]?.let { entries[id] = change(it) } }

    fun remove(id: String) = synchronized(entries) { entries.remove(id) }

    fun clear() = synchronized(entries) { entries.clear() }
}
