# GitHub Issues

Track issues and specs in `partomo/FINDIQ`. Use `gh repo view --json nameWithOwner` to verify the target before publishing.

- Publish a ticket with `gh issue create --title "..." --body-file <file>`.
- Read the ticket and its discussion with `gh issue view <number> --json title,body,labels,comments`.
- Find work with `gh issue list --state open`, adding `--label` when filtering by triage role.
- Link a child to its parent with `gh issue edit <parent> --add-sub-issue <child>`.
- Record prerequisites with `gh issue edit <child> --add-blocked-by <blocker>`. A ticket is unblocked when every prerequisite is closed.
- Apply a triage label with `gh issue edit <number> --add-label <label>`.
- Record the outcome with `gh issue comment <number> --body-file <file>`, then close the ticket with `gh issue close <number>`.

PRs as a request surface: no.
