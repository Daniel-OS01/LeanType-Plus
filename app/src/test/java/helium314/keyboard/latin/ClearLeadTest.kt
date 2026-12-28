// SPDX-License-Identifier: GPL-3.0-only
package helium314.keyboard.latin

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ClearLeadTest {
    @Test
    fun aLongWordWithOneCandidateFarAheadApplies() {
        // scores of an eight letter word typed with three wrong keys: the wanted word first, the next one far behind
        assertTrue(ClearLead.applies("abcdefgh", 75_883, -43_751))
        assertTrue(ClearLead.applies("abcdef", 30_000, -50_000))
        assertTrue(ClearLead.applies("abcdef", Int.MAX_VALUE, Int.MIN_VALUE)) // no overflow
    }

    @Test
    fun closeCandidatesDoNot() {
        assertFalse(ClearLead.applies("abcdefghi", 75_883, 22_396))
        assertFalse(ClearLead.applies("abcdefghi", 500_000, 420_001))
        assertTrue(ClearLead.applies("abcdefghi", 500_000, 420_000))
    }

    @Test
    fun shortWordsWeakCandidatesAndSingleCandidatesDoNot() {
        assertFalse(ClearLead.applies("abcde", 75_883, -43_751)) // too short
        assertFalse(ClearLead.applies("abcdefghi", 29_999, -200_000)) // no confidence in the first one
        assertFalse(ClearLead.applies("abcdefghi", -10_000, -200_000))
        assertFalse(ClearLead.applies("abcdefghi", 75_883, null)) // nothing to lead
    }
}
