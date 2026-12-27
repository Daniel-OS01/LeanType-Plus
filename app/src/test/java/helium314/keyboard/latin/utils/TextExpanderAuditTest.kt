// SPDX-License-Identifier: GPL-3.0-only
package helium314.keyboard.latin.utils

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import helium314.keyboard.latin.SuggestedWords
import helium314.keyboard.latin.SuggestedWords.SuggestedWordInfo
import helium314.keyboard.latin.dictionary.Dictionary
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment

@RunWith(RobolectricTestRunner::class)
class TextExpanderAuditTest {
    private val context = RuntimeEnvironment.getApplication()

    private fun shortcuts(vararg entries: Pair<String, String>) {
        context.prefs().edit()
            .putBoolean(TextExpanderUtils.PREF_ENABLED, true)
            .putBoolean(TextExpanderUtils.PREF_SUGGESTIONS, true)
            .commit()
        TextExpanderUtils.saveShortcuts(context, entries.associate { (key, template) ->
            key to TextExpanderUtils.ShortcutEntry(template = template, prefix = "")
        })
    }

    @Test
    fun regexMatchingTheEndOfAWordKeepsItsStart() {
        shortcuts(TextExpanderUtils.REGEX_PREFIX + "tion" to "X")
        val expanded = TextExpanderUtils.getExpandedWordForTyped("nation", "nation", context)!!
        assertEquals("naX", expanded.expandedText)
        assertEquals("nation", expanded.matchedString)
        assertEquals(0, expanded.prefixLength)
        val offer = TextExpanderUtils.getMatchingSuggestions("nation", "nation", context).single()
        assertEquals("naX", offer.template)
        assertEquals("X", offer.previewLabel)
        assertEquals(0, offer.prefixLength)
    }

    @Test
    fun regexOfferUsesItsGroupsAndCoversTextBeforeTheWord() {
        shortcuts(TextExpanderUtils.REGEX_PREFIX + "(\\d+) eur" to "$1 Euro")
        val offer = TextExpanderUtils.getMatchingSuggestions("eur", "10 eur", context).single()
        assertEquals("10 Euro", offer.template)
        assertEquals(3, offer.prefixLength)
    }

    @Test
    fun regexTemplateWithDollarSign() {
        shortcuts(TextExpanderUtils.REGEX_PREFIX + "(\\d+)usd" to "$1 = $50\\")
        assertEquals("7 = $50\\", TextExpanderUtils.getExpandedWordForTyped(null, "7usd", context)?.expandedText)
        assertEquals("7 = $50\\", TextExpanderUtils.getMatchingSuggestions("7usd", "7usd", context).single().template)
    }

    @Test
    fun clipboardTextIsNotSearchedForPlaceholders() {
        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        clipboard.setPrimaryClip(ClipData.newPlainText("t", "%year% %day%"))
        assertEquals("%year% %day%", TextExpanderUtils.expand("%clipboard%", context))
    }

    @Test
    fun olderSuggestionsLeaveOutExpanderOffers() {
        fun info(word: String, kind: Int, label: String?) = SuggestedWordInfo(word, "", 1, kind,
            Dictionary.DICTIONARY_USER_TYPED, SuggestedWordInfo.NOT_AN_INDEX, SuggestedWordInfo.NOT_A_CONFIDENCE, label)
        val typed = info("adq", SuggestedWordInfo.KIND_TYPED, null)
        val previous = SuggestedWords(arrayListOf(typed, info("Billing address", SuggestedWordInfo.KIND_SHORTCUT, "Billing"),
            info("add", SuggestedWordInfo.KIND_CORRECTION, null)), null, typed, false, false, false,
            SuggestedWords.INPUT_STYLE_TYPING, SuggestedWords.NOT_A_SEQUENCE_NUMBER)
        val kept = SuggestedWords.getTypedWordAndPreviousSuggestions(info("adqz", SuggestedWordInfo.KIND_TYPED, null), previous)
        assertEquals(listOf("adqz", "add"), kept.map { it.mWord })
    }

    @Test fun `long clipboard text is inserted whole`() {
        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        val text = (0 until 60_000 step 50).joinToString("") { it.toString().padStart(5, '0') + " ".padEnd(44, 'x') + "\n" }
        clipboard.setPrimaryClip(ClipData.newPlainText("t", text))
        assertEquals("before $text after", TextExpanderUtils.expand("before %clipboard% after", context))
        assertEquals(text.trim(), TextExpanderUtils.expand("%clipboard:trim%", context))
    }

    @Test fun `all clipboard placeholders together stay within the limit`() {
        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        val max = TextExpanderUtils.MAX_CLIPBOARD_LENGTH
        val text = "a".repeat(max - 10)
        clipboard.setPrimaryClip(ClipData.newPlainText("t", text))
        assertEquals("$text-${"a".repeat(10)}-.", TextExpanderUtils.expand("%clipboard%-%clipboard%-%clipboard%.", context))
        assertEquals("$text-${"a".repeat(10)}", TextExpanderUtils.expand("%clipboard_clean%-%clipboard_nocite%", context))
        assertEquals("b".repeat(max), TextExpanderUtils.expand("%clipboard:replace(a,bb)%", context))
        clipboard.setPrimaryClip(ClipData.newPlainText("t", "hi"))
        assertEquals("hi hi hi", TextExpanderUtils.expand("%clipboard% %clipboard_clean% %clipboard%", context))
    }

    @Test fun `clean removes long runs of spaces`() {
        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        val spaces = " ".repeat(TextExpanderUtils.MAX_CLIPBOARD_LENGTH / 2 - 10)
        clipboard.setPrimaryClip(ClipData.newPlainText("t", "a$spaces.b [1] , c${spaces}d"))
        assertEquals("a.b, c d", TextExpanderUtils.expand("%clipboard:clean%", context))
    }

    @Test fun `long texts are not cut inside an emoji`() {
        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        val max = TextExpanderUtils.MAX_CLIPBOARD_LENGTH
        clipboard.setPrimaryClip(ClipData.newPlainText("t", "a".repeat(max - 1) + "😀b"))
        assertEquals("a".repeat(max - 1), TextExpanderUtils.expand("%clipboard%", context))
        clipboard.setPrimaryClip(ClipData.newPlainText("t", "a".repeat(max - 2) + "😀b"))
        assertEquals("a".repeat(max - 2) + "😀", TextExpanderUtils.expand("%clipboard%", context))
        clipboard.setPrimaryClip(ClipData.newPlainText("t", "a".repeat(max - 2) + "😀"))
        assertEquals("a".repeat(max - 2) + "😀", TextExpanderUtils.expand("%clipboard%", context))
    }

    @Test
    fun shortcutAtTheEndOfALongerWordIsNotOffered() {
        shortcuts("ok" to "Okay", "@ok" to "Mail")
        fun offers(typed: String, text: String = typed) =
            TextExpanderUtils.getMatchingSuggestions(typed, text, context).map { it.template }
        assertEquals(emptyList<String>(), offers("book"))
        assertEquals(emptyList<String>(), offers("e\u0301ok")) // after a combining mark
        assertEquals(listOf("Okay"), offers("ok", "a ok"))
        assertEquals(listOf("Okay"), offers("\u4f60ok")) // no spaces between words in Chinese
        assertEquals("Mail", offers("ok", "me@ok").first())
    }
}
