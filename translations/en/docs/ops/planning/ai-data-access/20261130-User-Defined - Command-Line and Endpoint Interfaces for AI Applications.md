> English translation of [docs/ops/planning/ai-data-access/20261130-用户定：命令行和接口给AI用.md](../../../../../../docs/ops/planning/ai-data-access/20261130-用户定：命令行和接口给AI用.md). The Chinese original is authoritative.

# User Requirements: Command-Line and API for AI Use

> Date: 2026-11-30
> Plan: [Command-line and API for AI use, background operation](20261130-Command-line%20and%20endpoint%20for%20AI%20applications.md)

Q&A regarding the requirements:

1. **What types of background operation are needed?** It should run without a desktop environment (`retainpdf serve`), the AI can submit jobs without requiring constant supervision, and jobs should continue running even after the window is closed. Additionally, MCP and skills are required.
2. **What can the AI do in the first batch?** It should be able to handle all four categories: submitting translations, checking progress, retrieving results; managing jobs; managing the library; and modifying settings.
3. **How will spending be controlled?** Set a quota, and if exceeded, require further approval. If not exceeded, the process runs automatically; if it does exceed the quota, it will pause at the "awaiting user approval" stage.
4. **How are skills distributed?** They are included with the command-line tools. A single command installs everything (`retainpdf agent install …`), and the version is consistent with the command-line tools.
5. **How can the AI be identified?** The backend will issue AI-specific keys. These keys are assigned to the AI during skill and MCP installation, and they control the quota and permissions. Users can use the terminal without limitations.

The following are recommended features in the plan (users can modify them):

- Default quota: 200 pages per day, 100 pages per job.
- Jobs exceeding the quota will have a new status: `awaiting_approval`. To proceed, use the `POST /jobs/:job_id/actions/approve` endpoint, which requires the AI key.
- The control tree also uses AI-specific keys: When a control session is not present, book nodes must be associated with a `document_id`.
- Installing as a system service (launchd / systemd) will not be implemented in this phase.
