# Sovereign review build

Use the existing authenticated loopback preview at http://localhost:8501. For a fresh host follow the repository pilot setup and credential provisioning steps. Do not copy preview credentials into a release. Run the command in FRONTEND_REGRESSION_TEST_REPORT.md from the repository root. The preview receipt must show identical expected, served and revision API digests.

The review build is a separate image tag. Retain the running installation and previous digest until approval. For recovery, select the previously qualified image using the pilot rollback procedure and verify login, data revision and role checks. To inspect the prior UI without altering the working tree, use a separate checkout at d8e7ac9. No database migration is required.
