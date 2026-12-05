> English translation of [docs/core/frontend/reader-side-pane.md](../../../../../docs/core/frontend/reader-side-pane.md). The Chinese original is authoritative.

# Reading Page: Second Column (Removed)

2026-11-25 Added and then removed on the same day. The reader used to have an optional feature called `sidePane`: it would add a tab to the top bar (labeled "Learning" within the learning system), with the book content on the left and the host's content on the right.
The reader would provide navigation options like jumping to anchors, page dots, and the current page. The prototype for the learning area (`@retainpdf/learning`) was linked here.

Users reviewed the prototype and found this format to be unsatisfactory. They felt that learning shouldn't occupy a separate tab, but rather should be **centered around the PDF document**. They suggested that questions should be accessible via a right-click menu within the original text, comparison text, or translated text, and that the whiteboard and notes should be implemented as floating windows (see [Question, Whiteboard, and Note Functionality Centered Around PDF](../../ops/planning/learning-system/20261125-PDF-Centered-Questioning-Whiteboard-Notes.md)).
Later, it was decided to focus on completing the reading page itself first, with the whiteboard functionality to be added later. Therefore, this feature, the "Learning" tab, and the learning area prototype were all removed (commit `chore/remove-learning-tab`).

To retrieve the code: The second column feature is located at commit `4b9274a46`, and the learning area prototype is located at commit `a8a458496` (merged in commit `4b9a95bad`).