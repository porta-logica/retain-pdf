> English translation of [docs/ops/planning/learning-system/20261125-学习区界面.md](../../../../../../docs/ops/planning/learning-system/20261125-学习区界面.md). The Chinese original is authoritative.

# Learning Area Interface (Right Panel of the "Learning" Tab)

2026-11-25. User: "Design the frontend first." After seeing the following interface, they said, "Okay." The prototype code is located in `frontend/packages/learning`.
All the data is hardcoded (Szabo, Chapter 3). It does not connect to any models or backends. Teaching methods on "how to explain it so that the person understands" will be discussed separately.

## Structure: Three Layers in the Right Panel

```
┌ Right Panel ───────────────────────────────────┐
│ ① Top: Which chapter?                       ✕ │
├────────────────────────────────────────┤
│ ② Middle: Main Area (A. Chapter Map / B. Knowledge Point Card /
│            C. Practice Problems / D. Explanation / Q&A, displayed cyclically) │
├────────────────────────────────────────┤
│ ③ Bottom: Ask a question anytime [Page 129 · Fock Operator ✕] … │
└────────────────────────────────────────┘
```

The question box is always at the bottom and automatically includes "which page" and "which knowledge point" (the point currently being viewed takes precedence; otherwise, it's the first point on that page). The "✕" button does not appear automatically.

- **A. Chapter Map:** Shows progress (completed / stuck / likely misunderstanding / unverified) with counters and progress bars. Knowledge points are listed by section, with the status indicators and the small circles on the page edges using the same color scheme.
  When a page is selected in the left panel, the corresponding points on that page are highlighted. Each row includes a "p.129 ↗" link to refer to the book. At the bottom are buttons for "Start from the problem point" and "Test this chapter."
- **B. Knowledge Point Card:** Includes the source (link to the book), a one-sentence explanation, **evidence** (questions answered correctly/incorrectly, date, hint level - mastery percentage is not displayed),
  prerequisites (with status, which links to the respective point), and the number of times it has been asked. Buttons: "Test," "Explain to me," "See an example problem."
- **C. Practice Problems:** Includes the problem statement, options (formulas use MathJax), and a "I don't know" button. Diagnostic questions ask for a confidence level of 1-5. If the answer is incorrect, buttons: "Give me a hint (level N)" and "Explain it."
  Each hint only advances the level by one. The final level provides the answer directly, and the problem is marked as answered incorrectly.
- **D. Explanation:** A whiteboard (@retainpdf/whiteboard) provides step-by-step explanations. Below the whiteboard is a link: "This step is on page p.129 ↗" in the book. Only three buttons are available: "I still don't understand," "Explain it differently," and "I understand."
  If "I understand" is clicked, the status does not change, and the next problem is displayed.
- **Q&A:** The question is at the top, and the answer is at the bottom. Answers with derivations use the whiteboard. Below the answer is a button: "I understand, generate a problem." Questions are counted by knowledge point.

## Rules are Written in Code (`state/session.ts`, the Orchestrator in the prototype)

| Scenario | Status |
|---|---|
| Answered correctly without a hint, first time | Completed |
| Answered correctly after a hint | Unchanged (unverified problems are marked as "stuck") |
| Answered incorrectly, selected "I don't know," saw the answer | Stuck |
| Diagnostic question, confidence level 4 or 5, answered incorrectly | Likely misunderstanding (further reasoning → prediction → confirmation with counterexamples will be used in the future; the prototype only indicates this) |

## Integration with the Reader

The learning area does not natively recognize the reader. It only needs three pieces of information: the ability to jump to a specific page in the book, the ability to display page margin indicators, and the current page number. This is implemented in `frontend/web/src/app/reader/learning-side-pane.tsx`.
The second column of the reader's interface (the [reader side pane](../../../core/frontend/reader-side-pane.md)) is connected to this learning area. In the prototype, the "Learning" tab's demo mode is always available.
In the actual implementation, this feature only appears in the Szabo task (`20261101161029-662f61`), and the anchor point is the block number of that book. The page margin indicators are drawn on the actual book.

## Features Not Implemented in the Prototype

- "Zoom" (the whiteboard temporarily occupies the entire reader page): Requires an additional capability from the reader. Will be added if deemed necessary.
- Problem-solving records are not saved (refreshing resets to the demo's starting state). There is no review schedule, no "Hook" feature, and no timeline recording.
- The "Explain it differently" option only has one explanation. Questions are answered with three pre-written responses based on keywords; otherwise, the response is "Not yet connected to the model."
- The problems, hints, and explanations are drafts and are subject to user review.