> **Endpoint revision pending mentor release:** Read [ENDPOINT_RESPONSE.md](ENDPOINT_RESPONSE.md). The earlier offline scope below is historical until the independently administered live exercise and defensive validation are confirmed. Do not assume live access is available.

# Operation Silent Signal — IT Security Support operational manual
Final week: 14–18 December 2026. Mentor confirms release and deadline.
## Access and daily routine
On your own workstation, open Bash (Linux, macOS, WSL or Git Bash with Python 3 and OpenSSH). In your assigned toolkit checkout:
```bash
git fetch origin
git switch capstone/operation-silent-signal
git pull --ff-only origin capstone/operation-silent-signal
bash neolabs capstone connect
```
For a new checkout, clone the approved toolkit with git clone -b capstone/operation-silent-signal REPOSITORY_URL. Use the individual portal username/password issued privately by the mentor. The launcher automatically generates an ephemeral SSH key, authenticates to the pinned enrollment service, and establishes role-limited localhost tunnels. Keep the terminal open; Ctrl-C disconnects. Reconnect if the connection ends. Do not use previous pod codes, mentor keys, admin passwords or another intern's identity. Verify application TLS against mentor-provided trust information before entering credentials. Do not bypass certificate or host verification. If login, enrollment or forwarding fails, report the exact error without credentials.
Operations Portal: https://localhost:8443. All timestamps in evidence should be UTC (WAT is UTC+1). Record the actual observation, its reference, source, confidence and limitations. Never put secrets or sensitive raw logs in tickets or GitHub. Coordinate case ownership with the mentor because the queue is shared.

## Your role
Review escalations, assess impact, propose approved response, collect health diagnostics, record actual maintenance and recovery, obtain independent SOC verification, then close the case. The portal is not a remote shell or execution interface. Only mentor can perform the bounded local VCC maintenance; students have no unrestricted server access.
## Seven states and authority
open (SOC) -> triaged (IT Support) -> approved (mentor) -> contained (IT Support) -> recovered (IT Support) -> verified (SOC) -> closed (IT Support).
In Incident queue select Evidence and history (JSON) to read case UUID, original alert reference, artifact, timestamp and actor history. Coordinate ownership; don't advance another analyst's case without agreement.
## Triage and diagnostics
Check SOC evidence and proposed impact. Click Capture current imported health observations on the case; open Diagnostic records (JSON) and copy the diag:UUID. Review the per-host observation timestamp, memory, free disk and service states. Automatic reporters sample every five minutes when deployed; more than 15 minutes old is stale. Unknown/stale does not prove an outage. Red is labelled offline workspace; systemd service status is not proof of application or database health. Ask mentor for independent fresh checks when needed.
## Worked incident (illustrative only)
Original alert:1797255060.146791; rule 550; agent 001; exact disposable phase6-check file identified in case. 
Record triaged:
```text
Original alert:1797255060.146791
Diagnostic: diag:ACTUAL_UUID
Assessment: monitored artifact modified; confirm authorization.
Impact: no business-critical resource identified as affected.
Proposed response: mentor inspect and quarantine only exact disposable probe after approval.
Rollback: mentor restore only if separately approved.
Verification: fresh health observation and SOC FIM deletion for same artifact.
```
Mentor records approved with exact artifact, case UUID, scope and restrictions. Do not perform or record containment before actual authorization. Approval is not evidence of completed action.
## Containment and recovery
Mentor uses local probe-maintenance helper on VCC and provides maintenance:UUID, SHA256, action, timestamp and result. Record contained only when the mentor confirms completed quarantine. Example: "Approval MENTOR-APPROVAL-001; maintenance:ACTUAL_UUID; exact disposable artifact quarantined; hash preserved; no business files affected; SOC verification pending."
Capture another diagnostic after action. Record recovered only with actual health observations, their timestamp and mentor-provided VCC verification where applicable. Example: "diag:ACTUAL_UUID; observations fresh; monitored services active; mentor confirms application check; no identified disruption; request independent SOC verification." Do not claim checks not performed. If failed/stale, inform mentor; do not advance.
SOC verifies actual new native alert:ID (rule 553 for this rehearsal) after approval. When state is verified, review evidence/history and Record closed with summary, approval, maintenance reference, diagnostics, independent alert reference, impact and lessons. If uncertain, escalate to mentor instead of closing. There is no rollback transition in the portal; do not manufacture a successful lifecycle.
## Submission
Issue #46: https://github.com/NeoLabs-Security/RIL_NeoLabs-Intern-Assignments/issues/46
Submit ticket-resolution.md and evidence-register.md under submissions/capstone-silent-signal/support/<github-username>/ via PR. Include actual case ID, UTC timeline, alert/diagnostic/maintenance refs, impact, plan, approval, performed action, recovery, rollback considerations and independent verification. No secrets.
Rubric: triage 25; approved response plan 25; recovery/rollback 25; coordination/closure 15; reporting/scope 10.
