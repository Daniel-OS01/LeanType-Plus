// SPDX-License-Identifier: GPL-3.0-only
package helium314.keyboard.latin.personalization

import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File
import kotlin.test.AfterTest
import kotlin.test.Test
import kotlin.test.assertEquals

@RunWith(RobolectricTestRunner::class)
class SessionWordBoostTest {
    private val file = File.createTempFile("session_word_boost", ".dat").also { it.delete() }
    private val boost = SessionWordBoost::class.java.getDeclaredConstructor(File::class.java, Int::class.javaPrimitiveType)
        .apply { isAccessible = true }.newInstance(file, 10)

    @AfterTest fun cleanup() { file.delete() }

    @Test fun `deleting a word takes back one use`() {
        repeat(3) { boost.recordWord("review") }
        boost.forgetOneUse("review")
        assertEquals(2, boost.getCount("review"))
        repeat(2) { boost.forgetOneUse("review") }
        assertEquals(0, boost.getCount("review"))
        boost.forgetOneUse("review")
        assertEquals(0, boost.getCount("review"))
    }
}
