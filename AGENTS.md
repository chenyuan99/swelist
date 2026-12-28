# Pull request checks

For every pull request, inspect the latest hosted SonarQube analysis and its
annotations for the current head commit. Fix new findings and add regression
tests for affected behavior. Keep dependency installs locked to hashed wheels.
Do not suppress findings, narrow scan scope or weaken the quality gate.

After each push, confirm the analysis covers the new head. Verify a passing
SonarQube quality gate and all required CI checks before reporting the PR ready.
If a check is missing or blocked, report the head SHA and the outstanding check.
