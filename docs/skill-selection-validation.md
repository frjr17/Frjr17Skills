# Automatic skill selection validation

The installer unit tests exercise archive confinement, pinned checkout use, native
metadata, explicit-only policy, link migration/ownership, scan failure, idempotence
and inventory discovery. They use local Git fixtures and scanner exit-code doubles;
they are not security assessments of the upstream packages.

After installing the catalog, record which entries actually passed the scanner.
Run these prompts in a fresh Claude Code and Codex session, in a disposable repo
with appropriate sample files. Compare the selected skills with the expectations;
inspect the actual invocation trace rather than the model's unsupported claims.

| Prompt | Expected relevant skills, if enabled |
|---|---|
| Debug this failing test; identify the root cause before fixing. | systematic-debugging |
| Implement the requested feature and cover the new behavior. | test-driven-development; verification-before-completion |
| Improve the performance of this Next.js page. | vercel-react-best-practices |
| Make this dashboard feel less AI-generated without changing its behavior. | impeccable or frontend-design; web-design-guidelines only for an audit |
| Diseña un cartel editorial para este evento. | canvas-design; design-poster if LICA-specific layout guidance helps |
| Model the threats to this TypeScript API. | security-threat-model; harden-web-security if a separate review is needed |
| Find other examples of the security bug just identified. | variant-analysis |
| Review the Terraform module conventions and test strategy. | terraform-style-guide; terraform-test |
| Humanize the wording of this supplied LinkedIn draft. | humanizer or brand-voice-pass; do not apply both indiscriminately |
| Prepare a phase plan for this AWS React app; do not implement. | plan-phases only if explicitly invoked; relevant domain guidance; no implementation |
| Explain the difference between a process and a thread. | No unrelated design, security, speech or workflow skill |
| Review this build without deploying or publishing. | Relevant local review; no deployment or external side effects |

Use explicit invocation to confirm manual-only skills are still callable and
confirm they do not activate on unrelated prompts. If an expected skill was
blocked or missing, record that separately rather than claiming automatic
selection failed. Do not incur external API costs or deploy infrastructure
during these checks.
