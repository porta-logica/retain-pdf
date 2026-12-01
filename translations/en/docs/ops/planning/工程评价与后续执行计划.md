> English translation of [docs/ops/planning/工程评价与后续执行计划.md](../../../../../docs/ops/planning/工程评价与后续执行计划.md). The Chinese original is authoritative.

# Engineering Assessment and Subsequent Execution Plan

This document represents an internal assessment based on external evaluations, the current state of the repository, and issues encountered during recent development and delivery cycles.

The goal is not to simply reiterate the README, but to answer three key questions:

1.  How is the project progressing currently?
2.  What are the most critical weaknesses?
3.  What should be the next steps and in what order?

## 1. What Stage is the Project Currently In?

The project is no longer just a collection of scripts or a simple demo.

It now possesses the following characteristics:

*   A browser-based frontend
*   A Rust API service layer
*   A Python processing pipeline
*   Docker-based deployment
*   Desktop packaging
*   Features such as task directory management, event streams, product download, and phase diagnostics.

More accurately, it is:

*   A "working product prototype"
*   But not yet in a fully "low-maintenance, stable delivery" engineering state.

## 2. Which Judgments from External Evaluations are Correct?

### 2.1 The Navigation Structure in the README is Correct

The repository is indeed too complex to be fully described in a single README file.

Using the README for overall navigation, rather than including every detail, is the right approach.

### 2.2 The Overall Architecture of Frontend, Backend, and Pipeline is Sound

The current repository covers:

*   Frontend interaction
*   Task submission and querying
*   OCR integration
*   Translation processing
*   Layout reconstruction
*   Product download
*   Docker and desktop deployment

In terms of the product pipeline, the project is complete.

### 2.3 The Combination of Rust API + Python Pipeline is Reasonable

This architecture is not unusual and is well-suited for the current context:

*   Rust handles backend services, task scheduling, state management, interfaces, and delivery.
*   Python handles OCR, translation, layout, model ecosystems, and rapid experimentation.

This technical approach is inherently sound.

## 3. External Evaluations Missed Some Key Points, But These are the Most Critical Issues

External evaluations mentioned "documentation consistency, boundary definition, and reproducible builds," which are all valid points.

However, based on recent experiences, the most critical issues are:

## 3.1 The System Lacks a Sufficiently Strong "Single Source of Truth"

Many problems appear to be related to:

*   GitHub Actions errors
*   Desktop build failures
*   Frontend inability to retrieve fields
*   Interface changes after download path modifications

These surface-level issues are actually rooted in a lack of unified sources of truth for:

*   Documentation
*   Configuration
*   Product artifacts
*   Desktop build inputs
*   Paths and directory structure

This means:

*   Files available locally may not be available in the CI environment.
*   Parameters that are available by default locally may not be available in a clean environment.
*   Download paths are derived from code, not registered in a database.
*   Fields documented may not be consistently returned by the interface.

If these issues are not addressed, the maintenance cost will increase with each new feature added.

## 3.2 The Biggest Weakness is Not the Algorithm, But the Lack of Engineering Consistency

The core selling points of the project are:

*   Layout preservation
*   Translation quality
*   Final PDF output

However, the most time-consuming issues are not primarily due to limitations in the models, but rather:

*   Unstable long-form translations
*   Insufficient protection of formulas and placeholders
*   Unstable fallback strategies after block-level failures
*   Insufficiently direct phase diagnostics
*   Inconsistent build processes between local environments and the CI environment.
*   Occasional disconnect between documentation and code structure.

In other words:

*   What is needed is not "a more powerful model,"
*   But rather "a more stable, explainable, and easily debuggable workflow."

## 3.3 A Large Repository is Not Inherently Bad; Lack of Clear Boundaries is the Problem

The current repository is a monorepo with multiple components, which is acceptable in itself.

The real problem is not the number of directories, but that the boundaries between these directories are not well-defined, for example:

*   Which stable interfaces does the frontend depend on?
*   Which fields are the backend committed to providing long-term?
*   What parameters should the Python scripts accept?
*   Does the download functionality depend on directory derivation or database registration?
*   Which explicit files are required for desktop packaging?

As long as the boundaries are clear, a monorepo can be maintained effectively.

## 4. How Should We Determine if the Project is "Mature" at This Stage?

To determine if the project is truly mature, do not just look at whether it can "produce a PDF"; instead, consider the following four aspects:

### 4.1 Can a Clean Environment Build the Project Reliably?

Judging criteria:

*   Building on a different machine or using GitHub Actions.
*   Not relying on local historical files.
*   Not requiring manual resource supplementation.
*   Producing a runnable package directly.

Recent GitHub Actions errors indicate that this aspect still needs improvement.

### 4.2 Are the Interface Contracts Stable?

Judging criteria:

*   Fields documented in the documentation are consistently returned by the interface.
*   The frontend can display the event timeline without needing to guess how to assemble the event stream.
*   The product download path is consistently exposed by the backend, without requiring the frontend to guess the directory.

### 4.3 Are Tasks and Products Traceable?

Judging criteria:

*   It should be possible to track what happened in each task.
*   It should be possible to track the time spent in each phase.
*   It should be possible to identify the cause of failures.
*   It should be possible to reliably obtain the files that should be downloaded.

### 4.4 Does the Translation Pipeline Have Stability Mechanisms?

Judging criteria:

*   Long paragraphs should not easily break down.
*   Formulas and placeholders should not be easily lost.
*   The system should automatically fall back in case of errors.
*   Users should see an explanation of the failure reason, rather than just "task failed."

## 5. The Most Promising Areas for Continued Investment

Looking at both "product effectiveness" and "engineering return," the following three areas are the most promising for future investment:

### 5.1 First Priority: Closing Engineering Loose Ends

Goal:

*   Stable packaging with GitHub Actions.
*   Reproducible builds for the Windows desktop.
*   Clear delivery materials for Docker, frontend, and backend.
*   Eliminating reliance on local implicit files.

This is a prerequisite for moving the project from "it works on my machine" to "it can be reliably delivered on other machines."

### 5.2 Second Priority: Solidifying Backend Contracts

Goal:

*   Ensuring consistency between API documentation and actual responses.
*   Maintaining the long-term stability of structures like `runtime.stage_history`, `events`, and `artifacts`.
*   Registering download capabilities in a database, rather than relying on directory guessing.
*   Tracking request parameters, task persistence, and downstream transparency.

This is critical for reducing the cost of frontend-backend integration.

### 5.3 Third Priority: Prioritizing Translation Stability Over "Fancy Enhancements"

Goal:

*   More stable long-form text segmentation.
*   More robust protection of formulas and placeholders.
*   More stable fallback and retry mechanisms.
*   More direct page-level quality diagnostics.

This is more important than features like RAG (Retrieval-Augmented Generation) or terminology database enhancements.

The reason is simple:

*   If the basic stability is insufficient, any additional enhancements will be offset by unstable results.
*   Only after the basic pipeline is stable can features like terminology tables, abbreviation tables, and RAG truly add value.

## 6. Recommended Three-Stage Plan

## Stage 1: Unify the "Single Source of Truth"

Prioritize:

*   Unifying the documentation entry point.
*   Unifying the version source.
*   Unifying the desktop packaging input.
*   Unifying the configuration source.
*   Unifying the product registration method.

Acceptance criteria:

*   A clean environment will no longer fail to build due to the absence of a local file.
*   The documentation will be clear about the current valid entry points.

## Stage 2: Establish Stable Contracts for APIs and Task Status

Prioritize:

*   Solidifying the task details structure.
*   Solidifying the phase timeline structure.
*   Solidifying the event stream structure.
*   Solidifying the product list structure.
*   Solidifying the error diagnostics structure.

Acceptance criteria:

*   The frontend should not need to guess fields.
*   The frontend should not need to reconstruct the task status that the backend should directly provide.

## Stage 3: Focus on Improving Translation Stability

Prioritize:

*   Long-form text segmentation strategies.
*   Protection of formulas and placeholders.
*   Fallback and retry mechanisms.
*   Page-level quality diagnostics.
*   Observability of quality issues.

Acceptance criteria:

*   The success rate for a given type of PDF should increase significantly.
*   The number of "failures" seen by users should decrease.
*   Even in the event of a failure, the reason for the failure should be clear.

## 7. Conclusion in a Nutshell

The strongest aspect of this project is not any single algorithm, but that it has successfully implemented the entire workflow from "PDF upload to OCR, translation, layout reconstruction, and product delivery."

The most critical areas for continued investment are not blindly adding more features, but improving:

*   Engineering consistency
*   Contract stability
*   Reproducibility of builds
*   Translation stability

By focusing on these four areas, this project can transition from a "promising prototype" to a "stable and deliverable product."