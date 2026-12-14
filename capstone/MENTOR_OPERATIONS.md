# Operation Silent Signal — mentor operations manual
Final week 14–18 December 2026. Mentor confirms the exact submission deadline and release. This manual governs the verified scope: native defensive telemetry, offline Grey-Box evidence, supervised maintenance, individual accounts and sampled health. No live Sliver C2 or student target execution is supplied.
## 1. Before release
Confirm the existing four hosts and public/private IPs have not changed. Keep admin SSH separate; student forwarding only 2222 to localhost dashboards, authenticated enrollment 8444 on IT Operations, health receiver 8445 restricted to private reporters. Never expose indexer 9200, manager API 55000 or database ports publicly. Check student source restrictions, TLS fingerprints, individual read-only Wazuh permissions and negative authorization tests. Enrollment certificates permit new authentication for 15 minutes; existing connections may persist until stopped. Use mentor-controlled emergency stop.
On IT Operations use the existing mentor SSH tunnel: ssh -i YOUR_KEY -N -L 8443:127.0.0.1:8443 ubuntu@51.20.75.89 (confirm address; use local port 18443 instead if 8443 busy). Sign in using your separate mentor portal account. The student enrollment broker deliberately does not issue mentor certificates.
## 2. Student onboarding
Private credential files on IT Operations: ~/.neolabs-capstone/portal-final-week.json (18 accounts); SOC: ~/.neolabs-capstone/wazuh-final-week.json (13 separate ss-prefixed accounts). Mentor batch separately if provisioned. Distribute each learner only their own entries over a trusted private channel. Never share whole files, passwords, tokens or private keys in class groups, GitHub or tickets. Verify the application TLS trust separately from enrollment TLS. No old pod code, shared admin account or student shell.
All interns use bash neolabs capstone connect after updating their own toolkit branch. SOC sees https://localhost:9443 and https://localhost:8443; Red and IT Support see portal only. Have one authorized test account per role demonstrate success and rejection of unauthorized access; record result and UTC.
## 3. Structured evidence acceptance
Red test identity runs python3 capstone/generate_fixture.py A01 on its local workstation. Submit exact JSON and analysis in Structured exercise evidence handoffs. Mentor opens View structured evidence, reviews and publishes. SOC sees fixture:UUID and structured JSON, not private notes. Before publication SOC must not see it. Red cannot view case history. Duplicate fixture IDs are rejected. Do not treat synthetic evidence as a native alert or claim live Sliver activity.
## 4. Native FIM rehearsal
Use separate authorized test identities; do not create fictitious evidence. On VCC:
```bash
cd ~/capstone-vcc
bash capstone/mentor-probe.sh
```
Save the exact printed filename. On SOC:
```bash
cd ~/capstone-soc
sudo -n python3 capstone/phase6_evidence.py --probe EXACT_FILENAME
```
Confirm actual native added/modified alerts in Wazuh Threat Hunting, agent 001. Wait for telemetry rather than invent it. SOC opens case with alert:ACTUAL_ID, timestamp, exact artifact, impact and proposed investigation. Record portal case UUID. IT captures diagnostics and triages with proposed scoped quarantine/rollback. Mentor opens history and approves only the exact disposable file after checking authorization.
On VCC, after approval and independently confirming case/artifact:
```bash
sudo -n python3 capstone/probe-maintenance.py inspect EXACT_FILENAME --case CASE_UUID
sudo -n python3 capstone/probe-maintenance.py quarantine EXACT_FILENAME --case CASE_UUID
```
These are mentor-local commands, not portal-triggered. Record actual maintenance UUID, SHA256, path, result and UTC. No arbitrary file, business data or service change is authorized. Restore only with explicit approval; it may generate additional native events. If an operation fails, investigate without recording success. 
IT records contained with maintenance evidence, captures fresh diagnostics and confirms recovery (mentor can run VCC verify.sh for available application checks). Then Record recovered. SOC searches native deletion rule 553 for the exact same path after approval, records distinct alert:ACTUAL_DELETION_ID in Record verified. If no alert, do not advance. IT closes with case summary.
## 5. Machine-check the rehearsal
On SOC export every actual initial and recovery ID referenced in open/verified states (2–10 total):
```bash
sudo -n python3 capstone/export-rehearsal.py --alert INITIAL_ID --alert DELETION_ID > ~/rehearsal-evidence.json
chmod 600 ~/rehearsal-evidence.json
```
Add --alert for any additional referenced initial IDs. Use --file for selected rotated JSONL logs if required. Transfer only this minimal JSON privately through the existing mentor-managed SSH connection to IT Operations; no raw logs or credentials.
On IT Operations:
```bash
sudo -n -u neolabs-portal /opt/neolabs-portal/venv/bin/python -B /opt/neolabs-portal/accept-rehearsal.py --case CASE_UUID < ~/rehearsal-evidence.json
```
Expected status PASS only if seven transitions, correct roles, distinct identities, exact native IDs, same probe and approval chronology validate. The manifest is mentor-transferred, not cryptographic attestation or proof of an attack. Capture the actual result privately and log any missing checks. Do not use a fixture as native evidence.
## 6. Health and assessment
Check the reporter timers and service logs on each host; receiver is private. Health samples update every five minutes, stale after 15 minutes. Red offline workspace is not a C2 service status. No CPU, deep database checks or proof of recovery from systemd alone. Follow ASSESSMENT.md (100 points per track, proposed until mentor approval). Coordinate one live case owner and supporting analysts if sharing a rehearsal; each intern submits their own analysis, not duplicate tickets or invented activity.
Assignment issues: SOC #44, Grey-Box #45, IT Support #46. Individual PRs use the existing templates and link the relevant issue. Record UTC deadline explicitly; no deadline has been assumed.
## 7. Emergency stop and closeout
If unexpected activity, stop the exercise, preserve relevant minimal evidence and contact mentor. On SOC and IT Operations stop neolabs-cert-ssh to terminate student forwarding (confirm sessions ended); stop neolabs-enrollment on IT Operations to block new issuance. Do not stop administrative SSH. Remove student SG rules when closed. Revoke portal users via the documented manage.py revoke command, disable/remove individual Wazuh identities through the mentor UI, verify denial. Stop neolabs-health-report.timer on all hosts and neolabs-health-ingest on IT Operations when no longer needed; remove private 8445 rule. Retain protected evidence per mentor policy, securely remove temporary bundles and credentials, and shut down unneeded EC2 instances only after confirming dependencies and retention. Never assume revocation immediately closes existing SSH sessions.
