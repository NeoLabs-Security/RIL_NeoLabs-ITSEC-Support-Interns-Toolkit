# Operation Silent Signal — IT Operations foundation

Dedicated IT Operations EC2, not an attack target. Restricted maintenance workspace, individual identity, incident ticket queue, read-only infrastructure monitoring, mentor-approved changes and recovery verification. No unrestricted root or AWS console access for interns.

The local case tracker (casebook.py) supports open/list/show and auditable transitions. It is an offline prototype, not a multiuser authentication service. It runs no remote commands and changes no target resources.

Example: `python3 capstone/casebook.py --db /tmp/capstone-demo.sqlite open --actor soc-demo --title "Unexpected activity" --evidence alert-demo-1`. Use `list` to see IDs and `advance ID --actor it-demo --state triaged --evidence ref` to record a transition. Actor labels are self-reported in this offline prototype; not authenticated.

Workflow: open → triaged → approved → contained → recovered → verified → closed. Approval is a mentor role in the future authenticated service; SOC verifies recovery. Every transition requires evidence. Do not store secrets in evidence fields. Cases are local and not synchronized between users.

Native identity and incident coordination are now staged in portal.py and manage.py; see NATIVE_AUTH.md. No AWS IAM or Systems Manager dependency. Mentor-controlled SSH handles approved maintenance independently of the portal. Server-enforced roles, protected external audit, recovery snapshots and live validation are release requirements. No remote response action is executed by either prototype.
