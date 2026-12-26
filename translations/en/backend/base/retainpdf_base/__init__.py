"""RetainPDF worker The base：Both assembly lines and translators are used, but they don't belong to either one.

- contracts    worker stdout Tags and summary / Event file name（pipeline-stdout.v1）
- events       Stage Events writer（logs/pipeline_events.jsonl）
- upstream_wait Service provider flow control and waiting for progress report（upstream_wait）
- io           JSON Print out（Stream-based writing, atomic writing）
- paths        Root of the repository, output root, and its associated cache directory
- output_layout Names of the subdirectories within the task directory
- local_env    Local .env Keys in the table of contents
- credentials  stage spec Inside credential_ref Analysis

Relying only on standard libraries. The modules here do not import retainpdf_pipeline，Also not import Translation.
"""
