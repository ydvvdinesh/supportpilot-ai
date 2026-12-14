# Team inbox preview

Run these commands from the source directory in a Python 3.11 or 3.12 virtual environment.

    python -m pip install -r requirements-web.txt
    python start_workspace.py --knowledge assets/knowledge.csv

Open http://127.0.0.1:8000 in a private browser window. Copy the temporary token from your local terminal into the login field. Keep the terminal private and stop the server with Ctrl+C. A new token is generated on restart.

## First review

1. Choose **New tickets**, then **Use synthetic sample**. Attach assets/history.csv for three resolved payment examples. The deadline field is optional and applies to this whole batch.
2. Choose **Add to inbox**. Select SP-0001 in a new queue. Inspect the knowledge match and expand Evidence. H references refer to the history rows of this batch only. K references refer to the knowledge file at ingestion.
3. Assign a desk, mark the draft reviewed and set the status to Resolved. Save changes. The ticket moves to Resolved. No customer message is sent. Reopen it by changing its status.
4. Open Analytics for active workload, priorities, tone, service deadlines and status counts. Refresh to update deadlines and changes made from another tab. Conflicting saves reload the latest case and require another review.
5. Lock when leaving. Lock clears this tab. It does not invalidate the server token or close other sessions.

![Workload analytics from the synthetic example](analytics.png)

## Storage and privacy

Default mode uses in-memory SQLite, cleared on server shutdown. Add --save to persist projections to private/cases.sqlite. That file is unencrypted. Keep it on a protected local device outside shared or synced directories. Do not publish, email or commit it. One token grants access to the whole inbox. Desk aliases are workflow labels, not identities or role-based permissions. Use one process and one trusted organization. This preview is for small local queues and returns all cases on refresh.

Raw messages, uploaded history, original identifiers and arbitrary knowledge text are excluded from stored cases. Projections still contain operational metadata, including timestamps, estimates and up to 25 activity events. Use de-identified inputs only. The original stateless quick review remains at /quick.html.

## Custom knowledge

Start with a private copy of assets/knowledge.csv. Provide unique id, text, team and action columns. Use approved, de-identified example questions. Each approved team accepts default. Payments also accepts provider status, Setup accepts app version, Network accepts network permissions, and Sync accepts same workspace. Other supported teams are Access, Profile, Retention and Technical.

Word and character similarity ranks examples. Ambiguous competing matches are discarded. A match can resolve an unknown team or supply an approved action for a known team. It cannot replace a different known team or add historical timing evidence. Scores are similarity measures, not confidence probabilities. For the CLI use --knowledge with a CSV path. For direct Uvicorn startup set PILOT_KB, PILOT_TOKEN and optionally PILOT_DB.

## API

Use the same Bearer token on all endpoints. POST /api/inbox accepts the same JSON as /api/triage and saves the projected results. Pass a history array or history_csv string. GET /api/inbox returns the current snapshot. PATCH /api/inbox/1 accepts a version plus optional owner, status and reviewed fields.

    {"version":1,"owner":"Desk A","status":"In progress","reviewed":false}

Use the latest version when saving. A stale version returns HTTP 409. Missing owner or review on resolution returns HTTP 422. The CLI skill archive omits the web server and dashboard.
