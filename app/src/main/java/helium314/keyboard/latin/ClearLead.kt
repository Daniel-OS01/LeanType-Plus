// SPDX-License-Identifier: GPL-3.0-only
package helium314.keyboard.latin

/**
 * A long unknown word typed with several errors often has the right word as first candidate, but with a score
 * below the autocorrect threshold: the threshold looks at the first candidate alone. When that candidate is far
 * ahead of the second one, the decoder has only one explanation for what was typed, and the word is corrected
 * anyway. Short words have too many close candidates for this, see [ShortWordGuard].
 */
object ClearLead {
    const val MIN_LENGTH = 6

    // below this the decoder has no confidence in the candidate at all
    const val MIN_SCORE = 30_000

    // how far the first candidate needs to be ahead of the second
    const val MIN_LEAD = 80_000

    /** [secondScore] is null when there is no second candidate: then there is nothing to lead */
    fun applies(typed: String, firstScore: Int, secondScore: Int?): Boolean =
        typed.length >= MIN_LENGTH && secondScore != null && firstScore >= MIN_SCORE
            && firstScore.toLong() - secondScore >= MIN_LEAD
}
