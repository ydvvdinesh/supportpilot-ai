# Using SupportPilot

Extract the Community archive into a directory named supportpilot-ai. The directory should directly contain SKILL.md and scripts. For project discovery use .agents/skills/supportpilot-ai in Codex or .claude/skills/supportpilot-ai in Claude Code. Reopen the project after installation. In another file-capable client, open SKILL.md explicitly if discovery fails. Direct Python execution is the reference fallback.

## Demo prompt

> Use SupportPilot AI on the bundled synthetic queue and history as of 2026-01-15T09:00:00Z. Summarize the urgent cases, show internal evidence separately and prepare one draft. Do not send anything.

Expected output with default settings

| Row | Team | Priority | Deadline | Historical estimate |
|---|---|---|---|---|
| T1 | Payments | Critical | Overdue | 4 hours from 3 matches |
| T2 | Profile | Low | Unknown | Insufficient evidence |
| T3 | Sync | Medium | Within SLA | Insufficient evidence |

T1 is the first queue data row. H1 through H3 refer to history rows. Keep these internal. An example customer draft follows.

> I'm sorry checkout is failing across your team. Could you check the payment provider's status page for an active incident?

## Local CSV workflow

Use UTF-8 with a header row. Queue columns are id,text,due_at. History columns are id,text,solution,hours. Leave optional times empty or omit their columns. Use unique opaque identifiers and timezone-aware dates. Use only positive elapsed durations from comparable resolved cases.

    python scripts/triage.py assets/queue.csv --history assets/history.csv --as-of 2026-01-15T09:00:00Z --reports reports/first

Use a new destination on subsequent runs. The queue CSV includes controlled draft text and evidence references. The Markdown review puts escalations first. For PDF install requirements-extra.txt and add --pdf. For the optional graph add --graph. For semantic routing install requirements.txt and add --model-dir pointing at local MiniLM weights. None of these add-ons is required for the base skill.

## Dashboard

See [Team inbox](workspace.md) for the new workspace. For single-batch review open /quick.html. Follow the [server setup](../README.md#local-dashboard-and-api). Paste only sanitized text, one message per line. Select Analyze queue, filter Critical and expand each row to review the draft. The mobile view uses a single column.

<img src="mobile.png" width="320" alt="Mobile view with the critical ticket filter selected">
