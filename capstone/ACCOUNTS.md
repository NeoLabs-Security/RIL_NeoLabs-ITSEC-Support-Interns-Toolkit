# Phase 5 — individual accounts
Portal accounts are distinct from Wazuh accounts and VCC synthetic business identities. No shared administrator account. Mentor runs the scripts from an authenticated SSH session. No public signup.

1. Create a private CSV outside the repository with header username,role. Use actual assigned unique IDs. Allowed roles: soc, itops, red, mentor. Only staff may receive mentor role.
2. Pull the capstone branch and run bash capstone/update.sh to install the provisioner.
3. Run bash capstone/provision.sh /home/ubuntu/roster.csv final-week (substitute actual location).
4. Distribute only the relevant individual's username and password via a private channel. The JSON stays under ~/.neolabs-capstone, mode 0600. A repeat of the same batch preserves credentials; a conflicting existing or revoked account aborts the database transaction. New participants require a separate batch.
5. Revoke an account at closeout:
sudo -n -u neolabs-portal env CAPSTONE_DB=/var/lib/neolabs-portal/portal.sqlite /opt/neolabs-portal/venv/bin/python /opt/neolabs-portal/manage.py revoke USERNAME

Student connectivity must use an approved private access path (see STUDENT_ACCESS.md). Do not publish port 8443 or distribute mentor keys.
