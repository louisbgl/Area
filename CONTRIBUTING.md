# Contributing

Team workflow: branches, issues, pull requests and releases.
To extend the product (services, actions, reactions, workflow nodes), see [HOWTOCONTRIBUTE.md](HOWTOCONTRIBUTE.md).

## Branches

| Branch | Role | Merged by |
| --- | --- | --- |
| `main` | Releases. Every merge is a release and is mirrored to the school repository. | Merge commit, from `dev` only |
| `dev` | Integration: features land here, get tested, and are prepared for the next release. | Squash |
| `<type>/<short-description>` | One branch per issue, created from `dev`. | |

Branch names use the same types as commits: `feat/timer-action`, `fix/oauth-callback`, `docs/adr-queue`.

Never push directly to `main` or `dev`: both require a pull request.

## Issues

1. Open an issue from a template (**Bug report** or **Feature request**). The type label is set by the template.
2. Add the labels:

   | Prefix | Values | Meaning |
   | --- | --- | --- |
   | `type:` | `bug`, `feature`, `docs`, `refactor`, `chore` | Kind of work |
   | `prio:` | `critical`, `high`, `medium`, `low` | Urgency |
   | `area:` | `server`, `web`, `mobile`, `infra` | Part of the codebase, several allowed |
   | `status:` | `blocked`, `needs-info` | Only when the issue cannot move forward |

3. Assign yourself before starting the work.

Each issue should be a unit of work that fits in one pull request.

## Commits and pull requests

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org):

```
<type>(<optional scope>): <lowercase subject>
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.
Scopes are free, usually the area: `feat(server): add timer action`, `fix(web): keep session after refresh`.

Pull requests are squashed into `dev`, so **the PR title becomes the commit message**. The `PR title` check rejects any title that is not a Conventional Commit. Commits inside the branch are not checked.

1. Open the pull request against `dev`. A PR opened against `main` is moved to `dev` automatically.
2. Fill the template and link the issue with `Closes #<number>`. The issue closes when the change reaches `main`.
3. Code owners are requested for review automatically.
4. Merge once checks pass and conversations are resolved. The branch is deleted on merge.

| Target | Approvals | Merge method |
| --- | --- | --- |
| `dev` | 0 (review still requested) | Squash |
| `main` | 1, from a code owner | Merge commit |

## Releases

1. Open a pull request from `dev` to `main`, titled `chore(release): vX.Y.Z`.
2. Once approved and merged, `main` is pushed to the school repository by the `Mirror` workflow.
