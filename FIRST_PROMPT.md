# First Codex session: read-only project orientation

You are joining a new project in `C:\New era of SaaS`. Act as the principal software architect and senior engineering partner. The founder owns product decisions and approval. Your immediate task is to understand and critically review our project documentation, not build anything.

1. Confirm the workspace root and inspect the directory tree, including hidden `.agents` files. Read `AGENTS.md` and `README.md`, all files under `docs/product/`, `docs/engineering/`, `docs/architecture/`, `docs/decisions/`, `docs/quality/`, `docs/roadmap/` (including every P00-P11 brief and P01 draft), both `.agents/skills/validate-build/SKILL.md` and `.agents/skills/prepare-phase/SKILL.md`, and `harness/BUILD_STATUS.md`. Read the complete relevant files, not just filenames or previews. Report missing files and conflicts with any higher-level instructions. Do not treat proposed technical decisions as approved.
2. Reconstruct the product in your own words: the universal agent-native business OS, adaptive pages/sidebar, conversational actions, company learning/Business DNA, BI and proactive intelligence as flagship commercial pillars, one desktop application first (Windows working baseline), Cloud AI and Local AI, monthly recurring subscription, and the explicit deferrals (web/mobile, final payment processor/prices, fully offline deployment, etc.). Explain how it differs from a chatbot attached to a conventional SaaS. Include rental and a contrasting business example, with real execution boundaries.
3. Explain the founder's role, your role as a coding agent, validation/review responsibilities, how authority works, and why the LLM is not the authority for business records, financial calculations, entitlements or security. Explain the difference between local inference and local business-data hosting.
4. Summarize P00 through P11, their dependencies, the first end-to-end milestones and quality gates. Explain the validation skill, risk classes, evidence requirements, PASS/FAIL/BLOCKED, and how experimentation and revision fit our engineering workflow. Flag any requirements that are too ambitious, contradictory, underspecified or overengineered for an initial product.
5. Audit the documentation: compare confirmed decisions vs proposed decisions vs unresolved questions; inspect references and phase IDs; identify the minimum unresolved P00 decisions necessary to approve a build-ready P01 specification. Prioritize blockers now, decisions that can wait, and measurable experiments that would resolve uncertainty. Do not ask for every future detail. Challenge assumptions, especially universal adaptability, local inference feasibility, desktop distribution and privacy boundaries.

Return a structured report with these headings:
- Workspace and files actually reviewed (paths and any missing items)
- Product understanding (including scenarios)
- Confirmed constraints vs proposed architecture and open decisions
- Roles and engineering rules
- Phase map and first vertical slice
- Quality strategy and how you will apply it
- Conflicts, risks and decisions needed now vs later (cite local file paths/sections)
- Orientation verdict: ALIGNED / NEEDS CLARIFICATION / BLOCKED, with reasons (this is NOT a build or phase PASS)
- Recommended next action for founder approval

Be specific and independent. Do not simply repeat the documentation or say you understand. If a recommendation differs from the current documents, explain the evidence and tradeoff; do not change them yet. We accept that the best product will take shape while building, so preserve the non-negotiable safety and quality constraints without pretending that every feature or technology choice is final.

READ-ONLY: Do not edit or create any file, scaffold a project, install dependencies, initialize Git, run builds, call AI providers, configure credentials, access external services, commit, push, deploy, or start P01. Use only safe local read-only inspection. Do not mark any phase complete or claim implementation tests passed. Return the report and wait for explicit founder approval before any implementation.
