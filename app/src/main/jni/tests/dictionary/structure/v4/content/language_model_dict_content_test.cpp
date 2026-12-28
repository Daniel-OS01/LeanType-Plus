/*
 * Copyright (C) 2014 The Android Open Source Project
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *      http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

#include "dictionary/structure/v4/content/language_model_dict_content.h"

#include <gtest/gtest.h>

#include <array>
#include <unordered_set>

#include "dictionary/structure/v4/content/terminal_position_lookup_table.h"
#include "dictionary/utils/entry_counters.h"
#include "utils/int_array_view.h"
#include "utils/time_keeper.h"

namespace latinime {
namespace {

TEST(LanguageModelDictContentTest, TestUnigramProbability) {
    LanguageModelDictContent languageModelDictContent(false /* useHistoricalInfo */);

    const int flag = 0xF0;
    const int probability = 10;
    const int wordId = 100;
    const ProbabilityEntry probabilityEntry(flag, probability);
    languageModelDictContent.setProbabilityEntry(wordId, &probabilityEntry);
    const ProbabilityEntry entry =
            languageModelDictContent.getProbabilityEntry(wordId);
    EXPECT_EQ(flag, entry.getFlags());
    EXPECT_EQ(probability, entry.getProbability());

    // Remove
    EXPECT_TRUE(languageModelDictContent.removeProbabilityEntry(wordId));
    EXPECT_FALSE(languageModelDictContent.getProbabilityEntry(wordId).isValid());
    EXPECT_FALSE(languageModelDictContent.removeProbabilityEntry(wordId));
    EXPECT_TRUE(languageModelDictContent.setProbabilityEntry(wordId, &probabilityEntry));
    EXPECT_TRUE(languageModelDictContent.getProbabilityEntry(wordId).isValid());
}

TEST(LanguageModelDictContentTest, TestUnigramProbabilityWithHistoricalInfo) {
    LanguageModelDictContent languageModelDictContent(true /* useHistoricalInfo */);

    const int flag = 0xF0;
    const int timestamp = 0x3FFFFFFF;
    const int count = 10;
    const int wordId = 100;
    const HistoricalInfo historicalInfo(timestamp, 0 /* level */, count);
    const ProbabilityEntry probabilityEntry(flag, &historicalInfo);
    languageModelDictContent.setProbabilityEntry(wordId, &probabilityEntry);
    const ProbabilityEntry entry = languageModelDictContent.getProbabilityEntry(wordId);
    EXPECT_EQ(flag, entry.getFlags());
    EXPECT_EQ(timestamp, entry.getHistoricalInfo()->getTimestamp());
    EXPECT_EQ(count, entry.getHistoricalInfo()->getCount());

    // Remove
    EXPECT_TRUE(languageModelDictContent.removeProbabilityEntry(wordId));
    EXPECT_FALSE(languageModelDictContent.getProbabilityEntry(wordId).isValid());
    EXPECT_FALSE(languageModelDictContent.removeProbabilityEntry(wordId));
    EXPECT_TRUE(languageModelDictContent.setProbabilityEntry(wordId, &probabilityEntry));
    EXPECT_TRUE(languageModelDictContent.removeProbabilityEntry(wordId));
}

TEST(LanguageModelDictContentTest, TestIterateProbabilityEntry) {
    LanguageModelDictContent languageModelDictContent(false /* useHistoricalInfo */);

    const ProbabilityEntry originalEntry(0xFC, 100);

    const int wordIds[] = { 1, 2, 3, 4, 5 };
    for (const int wordId : wordIds) {
        languageModelDictContent.setProbabilityEntry(wordId, &originalEntry);
    }
    std::unordered_set<int> wordIdSet(std::begin(wordIds), std::end(wordIds));
    for (const auto& entry : languageModelDictContent.getProbabilityEntries(WordIdArrayView())) {
        EXPECT_EQ(originalEntry.getFlags(), entry.getProbabilityEntry().getFlags());
        EXPECT_EQ(originalEntry.getProbability(), entry.getProbabilityEntry().getProbability());
        wordIdSet.erase(entry.getWordId());
    }
    EXPECT_TRUE(wordIdSet.empty());
}

TEST(LanguageModelDictContentTest, TestGetWordProbability) {
    LanguageModelDictContent languageModelDictContent(false /* useHistoricalInfo */);

    const int flag = 0xFF;
    const int probability = 10;
    const int bigramProbability = 20;
    const int trigramProbability = 30;
    const int wordId = 100;
    const std::array<int, 2> prevWordIdArray = {{ 1, 2 }};
    const WordIdArrayView prevWordIds = WordIdArrayView::fromArray(prevWordIdArray);

    const ProbabilityEntry probabilityEntry(flag, probability);
    languageModelDictContent.setProbabilityEntry(wordId, &probabilityEntry);
    const ProbabilityEntry bigramProbabilityEntry(flag, bigramProbability);
    languageModelDictContent.setProbabilityEntry(prevWordIds[0], &probabilityEntry);
    languageModelDictContent.setNgramProbabilityEntry(prevWordIds.limit(1), wordId,
            &bigramProbabilityEntry);
    EXPECT_EQ(bigramProbability, languageModelDictContent.getWordAttributes(prevWordIds, wordId,
            false /* mustMatchAllPrevWords */, nullptr /* headerPolicy */).getProbability());
    const ProbabilityEntry trigramProbabilityEntry(flag, trigramProbability);
    languageModelDictContent.setNgramProbabilityEntry(prevWordIds.limit(1),
            prevWordIds[1], &probabilityEntry);
    languageModelDictContent.setNgramProbabilityEntry(prevWordIds.limit(2), wordId,
            &trigramProbabilityEntry);
    EXPECT_EQ(trigramProbability, languageModelDictContent.getWordAttributes(prevWordIds, wordId,
            false /* mustMatchAllPrevWords */, nullptr /* headerPolicy */).getProbability());
}

// The probability of a learned word is its count divided by the total count of all inputs. The two
// tests below type one word once and another word many times, and expect the first word to keep
// its probability: while the other word is typed, and after a GC.

int getUnigramProbability(const LanguageModelDictContent &languageModelDictContent,
        const int wordId) {
    return languageModelDictContent.getWordAttributes(WordIdArrayView(), wordId,
            false /* mustMatchAllPrevWords */, nullptr /* headerPolicy */).getProbability();
}

bool inputWord(LanguageModelDictContent *const languageModelDictContent, const int wordId,
        MutableEntryCounters *const entryCounters) {
    const HistoricalInfo historicalInfo(TimeKeeper::peekCurrentTime(), 0 /* level */,
            1 /* count */);
    return languageModelDictContent->updateAllEntriesOnInputWord(WordIdArrayView(), wordId,
            true /* isValid */, historicalInfo, nullptr /* headerPolicy */, entryCounters);
}

TEST(LanguageModelDictContentTest, TestTotalCountGrowsByOnePerInput) {
    TimeKeeper::setCurrentTime();
    LanguageModelDictContent languageModelDictContent(true /* useHistoricalInfo */);
    MutableEntryCounters entryCounters;
    const int rareWordId = 1;
    const int frequentWordId = 2;
    EXPECT_TRUE(inputWord(&languageModelDictContent, rareWordId, &entryCounters));
    const int probabilityBefore = getUnigramProbability(languageModelDictContent, rareWordId);
    // 200 inputs of one word: its count is 200 and the total is 201, still below the assumed
    // minimum of 8192. Adding the word's whole count on every input makes the total 20302.
    const int inputCount = 200;
    for (int i = 0; i < inputCount; ++i) {
        EXPECT_TRUE(inputWord(&languageModelDictContent, frequentWordId, &entryCounters));
    }
    EXPECT_EQ(inputCount, languageModelDictContent.getProbabilityEntry(frequentWordId)
            .getHistoricalInfo()->getCount());
    EXPECT_EQ(probabilityBefore, getUnigramProbability(languageModelDictContent, rareWordId));
}

TEST(LanguageModelDictContentTest, TestGCKeepsTotalCount) {
    TimeKeeper::setCurrentTime();
    LanguageModelDictContent languageModelDictContent(true /* useHistoricalInfo */);
    MutableEntryCounters entryCounters;
    const int rareWordId = 1;
    const int frequentWordId = 2;
    EXPECT_TRUE(inputWord(&languageModelDictContent, rareWordId, &entryCounters));
    // More inputs than the assumed minimum of 8192, so that the total decides the probability.
    const int inputCount = 20000;
    for (int i = 0; i < inputCount; ++i) {
        EXPECT_TRUE(inputWord(&languageModelDictContent, frequentWordId, &entryCounters));
    }
    const int probabilityBefore = getUnigramProbability(languageModelDictContent, rareWordId);

    TerminalPositionLookupTable::TerminalIdMap terminalIdMap;
    terminalIdMap[rareWordId] = rareWordId;
    terminalIdMap[frequentWordId] = frequentWordId;
    LanguageModelDictContent contentAfterGC(true /* useHistoricalInfo */);
    EXPECT_TRUE(contentAfterGC.runGC(&terminalIdMap, &languageModelDictContent));
    EXPECT_EQ(inputCount,
            contentAfterGC.getProbabilityEntry(frequentWordId).getHistoricalInfo()->getCount());
    EXPECT_EQ(probabilityBefore, getUnigramProbability(contentAfterGC, rareWordId));
}

}  // namespace
}  // namespace latinime
