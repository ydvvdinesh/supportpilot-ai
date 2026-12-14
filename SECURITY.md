# Reporting and handling sensitive data

Use synthetic inputs for reproduction. GitHub issues, screenshots and CI output are public. Never include live tickets, emails, secrets, model credentials, local paths or unedited logs. Report sensitive defects through GitHub private vulnerability reporting if available. Otherwise request a private channel from the maintainer without disclosing the issue.

## Boundaries

Run on a trusted workstation. Bind the API to loopback. Use a fresh random token per session and turn off access logs. Keep reports outside Git. The API has one shared local token and no tenant isolation. Process one organization per run.

Row labels preserve ordering and may be linkable. Timing, category and escalation metadata can still be sensitive. The agent host and any extensions may retain their own inputs. De-identify before ingestion. For sensitive workflows keep the cloud advisor disabled. Only use trusted local model snapshots. Treat suggested actions and historical matches as unverified until reviewed.

If information is exposed, restrict access, revoke affected credentials and contact your incident response owner. Removing a file in a later commit does not remove its history.
