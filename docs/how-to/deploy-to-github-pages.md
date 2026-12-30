---
title: "Deploy to GitHub Pages"
kind: "how-to"
audience: [maintainer, operator, agent]
canonical_for: [deployment_procedure]
requires: []
---

# Deploy to GitHub Pages

Every push to `main` publishes both crates' API reference at
[https://biscuitbin.github.io/pachinko/](https://biscuitbin.github.io/pachinko/)
([decision 0013](../decisions/0013-api-reference-on-github-pages.md)). A run of
[`.github/workflows/pages.yml`](../../.github/workflows/pages.yml) started by hand from
`main` deploys too; from another branch it builds and publishes nothing. Pushing to `main`
and starting that run are both deployments, so each needs the maintainer's authorisation.
A failed deployment blocks no merge. The workflow's comments explain the jobs.

Never create a branch that differs from `main` only in case, such as `Main`. GitHub
ignores case in workflow expressions and concurrency groups, so only the environment rule
stops it publishing.

## Preview and roll back

| Task | Action |
| --- | --- |
| Preview locally | Run `just site`, then open `target/doc/index.html` |
| Roll back | Rerun the last good deployment from the Actions tab, or revert the commit and push |

## Check or restore repository settings

Both settings below are already configured. Check them, and restore them only if the site
or the `github-pages` environment is recreated.

### Pages source

Check that this prints `workflow` and the site address:

```console
gh api repos/BiscuitBin/pachinko/pages --jq '.build_type, .html_url'
```

If the workflow fails with `Failed to create deployment (status: 404)`, the source is not
set. Set it with:

```console
gh api -X POST repos/BiscuitBin/pachinko/pages -f build_type=workflow
```

If a site already exists, `POST` returns 409; use `-X PUT` instead.

### Environment branch rule

Check that this prints `main`:

```console
gh api repos/BiscuitBin/pachinko/environments/github-pages/deployment-branch-policies --jq '.branch_policies[].name'
```

If it prints nothing, read the environment's rule. `"protected_branches": true` is also
correct, and is what the repair below sets. `null` lets every branch deploy:

```console
gh api repos/BiscuitBin/pachinko/environments/github-pages --jq .deployment_branch_policy
```

To allow only protected branches (`main` is the only protected branch), run:

```console
printf '%s\n' '{"deployment_branch_policy": {"protected_branches": true, "custom_branch_policies": false}}' | gh api -X PUT repos/BiscuitBin/pachinko/environments/github-pages --input -
```
