// SPDX-License-Identifier: GPL-3.0-only

package helium314.keyboard.latin

import helium314.keyboard.latin.NgramContext.WordInfo
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.util.Locale
import kotlin.test.Test
import kotlin.test.assertEquals

@RunWith(RobolectricTestRunner::class)
class NgramContextTest {
    private fun stored(context: NgramContext, vararg history: String) =
        context.inStoredSpelling(Locale.ENGLISH) { it in history }.extractPrevWordsContext()

    @Test fun `previous words are used in the stored spelling`() {
        val context = NgramContext(WordInfo("Code"), WordInfo("Open"), WordInfo.BEGINNING_OF_SENTENCE_WORD_INFO)
        assertEquals("<S> open code", stored(context, "open", "code"))
        assertEquals("<S> open Code", stored(context, "open", "code", "Code"))
        assertEquals("<S> Open Code", stored(context))
        assertEquals("<S>", stored(NgramContext.BEGINNING_OF_SENTENCE, "open"))
        assertEquals("", stored(NgramContext.EMPTY_PREV_WORDS_INFO, "open"))
    }
}
