package com.rova.feature.plus

import com.rova.core.model.Money
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.Currency
import java.util.Locale

/**
 * Formats server prices (integer minor units, ISO 4217) for display. Whole amounts drop the
 * fraction ("₹499", "$5"); others keep the currency's digits ("$4.50"). Prices are never
 * hard-coded on the client; Play's localised price stays authoritative at checkout.
 */
internal object MoneyFormat {
    fun format(money: Money, locale: Locale = localeFor(money.currency)): String {
        val currency = runCatching { Currency.getInstance(money.currency) }.getOrNull()
        val digits = currency?.defaultFractionDigits?.coerceAtLeast(0) ?: 2
        val amount = BigDecimal.valueOf(money.amountMinor, digits)
        val whole = amount.stripTrailingZeros().scale() <= 0
        val format = NumberFormat.getCurrencyInstance(locale).apply {
            if (currency != null) this.currency = currency
            minimumFractionDigits = if (whole) 0 else digits
            maximumFractionDigits = if (whole) 0 else digits
        }
        return format.format(amount)
    }

    /** Total for [quantity] units of [unit]: computed for display only. */
    fun times(unit: Money, quantity: Int): Money = unit.copy(amountMinor = unit.amountMinor * quantity)

    private fun localeFor(currency: String): Locale =
        if (currency == "INR") Locale.Builder().setLanguage("en").setRegion("IN").build() else Locale.US
}
