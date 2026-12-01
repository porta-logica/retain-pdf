> English translation of [docs/ops/planning/translation-agent/20261118-编辑重写和翻译腔.md](../../../../../../docs/ops/planning/translation-agent/20261118-编辑重写和翻译腔.md). The Chinese original is authoritative.

# Editing and "Translationese"

2026-11-18. User: The reading experience for humanities texts is still awkward. For example, "The first forensic expert he contacted also created obstacles"; question: should we add a writing agent, or use multiple rounds of translation?

## Experiment

From *The Interloper* by Anteby (2024, 209 pages of ethnography), pages 41–46. This experiment uses 20 paragraphs of text. It compares the results of a full read-through and a glossary with existing results, running six groups:

| Group | Configuration | Token Usage | Observations |
|---|---|---|---|
| 1 | Current process (initial translation + error correction) using qwen3.8-flash | qwen: 37k input / 0.36k output | Accurate meaning, but with heavy "translationese": "a tough class," "a thick-skinned face," "showed an obstructive attitude." |
| 2 | Current process using claude-haiku-5-5 | Haiku: 55k input / 0.83k output | Most like a Chinese book, actively adding inferred tones; uses direct quotes, e.g., "created obstacles." |
| 3 | qwen initial translation + qwen editing | qwen: 37k input / 0.55k output | 7 paragraphs were edited, but the improvements were minimal: qwen couldn't identify its own "translationese." |
| 4 | qwen initial translation + Haiku editing | qwen: 23k input / 0.17k output; Haiku: 14k input / 0.36k output | 12 paragraphs were edited, restructuring sentences and improving word order, bringing it closer to Group 2. Adds words like "frankly," and misses the change from "programs" to "program." |
| 5 | Second round: Same as Group 4, with the following additions | qwen: 27k input / 0.2k output; Haiku: 19k input / 0.5k output | "The first forensic expert he contacted was extremely obstructive." Also adds "probably" and "actually." |
| 6 | Second round: All Haiku (initial translation + editing) | Haiku: 58k input / 1.1k output | "The first forensic expert he contacted created obstacles and was unwilling to cooperate." Most stable. |

The three additions in the second round: The term "obstructing" was changed from "阻碍" (obstacle - an impediment without intent) to "阻挠" (obstruct - actively hindering) (manual change, simulating a read-through). The initial translation prompt was relaxed regarding the morphological forms of terms. The editing process first focuses on the Chinese text, then provides a list of "translationese" examples, and highlights potentially problematic sentence structures. The translationese identified by the program (using the same rules as the list given to the editor, with an optimistic bias): Groups 1-4 had 6 instances each, Group 5 had 0, and Group 6 had 1.

## Conclusion

- Writing quality primarily depends on the model's capabilities: Having the same weak model act as an editor (Group 3) is ineffective. A stronger model acting as an editor (Groups 4 and 5) shows significant improvement, using about one-third of the tokens of using a strong model for the entire process.
- There are also issues with the process, which are the direct cause of awkward phrases like "created obstacles":
  1. Terminology selection: The read-through incorrectly defines "obstructing" as "阻碍" (obstacle - an impediment without intent) based on the dictionary's first definition, while the text refers to a person intentionally blocking something, which should be "阻挠" (obstruct - actively hindering), which has existing collocations.
  2. The glossary rigidly forces nouns into every word form (e.g., "proved obstructive" becomes "created obstacles").
  3. The error correction only accepts "actual mistakes" and doesn't address writing quality at all.
- We will not add a dedicated writing agent, nor will we use multiple rounds of translation. Instead, for each page, the second pass will be changed from "error correction" to "editing and rewriting the entire paragraph," with one request per page. On-demand re-translation rounds will remain the same.

## Implementation (feat/agent-rewrite-pass)

- `rewrite.py`: The editor submits a completely rewritten paragraph. Criteria: The number of errors should not increase, the tone and pronouns should be preserved, terminology should not be violated, the length should be between 0.7 and 1.4 times the initial translation, and any added words like "honestly," "actually," "obviously," "of course," "probably," "maybe," or "perhaps" that are not present in the original English text will not be accepted.
- `translationese.py`: This script highlights suspect sentence structures (e.g., auxiliary verbs paired with abstract nouns, "demonstrated an attitude," "conducted...," sentence beginnings with "through...," "as a...," "which...," a string of "的," passive voice, "flavor," repeated "likewise"), and puts them in the `suspects` section for each paragraph, for the editor. The editor is prompted to first read the Chinese text, then compare it to the original.
- Scheduling: For humanities and popular books, the second pass uses editing and rewriting. Otherwise, it uses the standard error correction process.
- Initial translation prompt (version 17): Terminology focuses on the concept itself, and morphological changes should follow Chinese conventions. Read-through prompt: For humanities concepts, choose words based on "who is doing it, and is it intentional," and try to create suitable pairings.
- Reusing the reviewer models in the task creation (`reviewer_*`): The model name and the translation model are different. If the key is available, the error correction and editing requests are routed to the connection based on the model name. The token usage is tracked by model.

## To be verified

- The changes made based on the read-through prompt have not been tested (in the experiment, the changes were made manually).
- The "all qwen" configuration (without an editing model) for the second round has not been tested.
- More pages from this book need to be tested before a final conclusion can be reached.