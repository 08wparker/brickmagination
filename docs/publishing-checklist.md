# Publishing checklist

Do these after the repository exists on GitHub. Nothing in this repository creates or changes anything remote.

## Before the first push
- [ ] Decide the author email in `pyproject.toml` (a personal address now; alternative: the GitHub noreply address
      `ID+username@users.noreply.github.com`). Also check `git log --format='%ae'`: commits carry the author email too, and
      rewriting them must happen before the first push.
- [ ] Rename the project to `brickmagination` first (later task), then replace `OWNER` in `.github/ISSUE_TEMPLATE/config.yml`, here and in README links.
- [ ] Run `pre-commit run --all-files` (needs `pip install pre-commit`) and `gitleaks git .` once.
- [ ] Check `.github/workflows/secrets.yml` and `.pre-commit-config.yaml` point at a gitleaks version that exists.
- [ ] Skim `examples/` once more for anything you do not want public.

## Repository settings, as commands

Replace `OWNER/REPO` (the repository will be renamed to `brickmagination`; do the rename first). The repository starts private and goes
public after a code review passes. These `gh api` calls are written from memory of the REST API and were **not run**: check each against
https://docs.github.com/en/rest before relying on it, and confirm the result in the Settings pages.

```
# Secret scanning and push protection. On a private repository these need GitHub Advanced Security (paid); they are free once public.
gh api -X PATCH repos/OWNER/REPO \
  -f 'security_and_analysis[secret_scanning][status]=enabled' \
  -f 'security_and_analysis[secret_scanning_push_protection][status]=enabled'

# Private vulnerability reporting (SECURITY.md points people to it); GitHub offers it on public repositories
gh api -X PUT repos/OWNER/REPO/private-vulnerability-reporting

# Dependabot alerts and security updates (.github/dependabot.yml handles version updates)
gh api -X PUT repos/OWNER/REPO/vulnerability-alerts
gh api -X PUT repos/OWNER/REPO/automated-security-fixes
```

Run each workflow once (open a pull request) so the check names exist, then confirm them with `gh pr checks`. They should be
`offline-tests (ubuntu-latest)`, `offline-tests (macos-latest)` and `gitleaks`.

### Only the owner approves merges: the limitation first

`.github/CODEOWNERS` makes the owner the code owner of everything. But on a single-owner personal repository **GitHub does not let an
author approve their own pull request**, and a rule that includes administrators then blocks the owner from merging their own work.
Choose one:

- **Recommended: a ruleset with the owner on the bypass list** (below). Everyone else needs a pull request, an owner approval and
  passing checks. The owner opens a pull request, waits for the checks, and merges it by bypassing the review requirement; the bypass
  is recorded. Nobody else can.
- **Or a second account** you control, added as a collaborator with write access and listed in `CODEOWNERS`. It approves; the main
  account merges. Safest against mistakes, more to look after. With this option use the strict commands.

**Ruleset with owner bypass (recommended).** `actor_id` 5 is the repository Admin role (check this against the API docs):

```
gh api -X POST repos/OWNER/REPO/rulesets --input - <<'JSON'
{
  "name": "protect main",
  "target": "branch",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
  "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "pull_request"}],
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": 1, "dismiss_stale_reviews_on_push": true,
      "require_code_owner_review": true, "require_last_push_approval": false,
      "required_review_thread_resolution": false}},
    {"type": "required_status_checks", "parameters": {
      "strict_required_status_checks_policy": true,
      "required_status_checks": [
        {"context": "offline-tests (ubuntu-latest)"}, {"context": "offline-tests (macos-latest)"}, {"context": "gitleaks"}]}}
  ]
}
JSON
```

**Strict classic branch protection (for the second-account option; includes administrators, so the owner cannot merge alone).**

```
gh api -X PUT repos/OWNER/REPO/branches/main/protection --input - <<'JSON'
{
  "required_status_checks": {"strict": true,
    "contexts": ["offline-tests (ubuntu-latest)", "offline-tests (macos-latest)", "gitleaks"]},
  "enforce_admins": true,
  "required_pull_request_reviews": {"required_approving_review_count": 1,
    "require_code_owner_reviews": true, "dismiss_stale_reviews": true},
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON
```

Use one of the two, not both. Also set Actions to read-only workflow permissions and to require approval for workflows from outside
collaborators, add a description and topics, and the MIT licence is detected from `LICENSE`.

## After the first push
- [ ] Confirm both workflows pass on `ubuntu-latest` and `macos-latest`. The workflow has not been run on GitHub yet; the
      first run downloads the ~1 GB BrickNet meshes, then caches them.
- [ ] Open the Security tab and confirm secret scanning and private reporting show as enabled.
