# Plans, AI agents and orchestration scripts for my-handicapped-pet.io

This repository is the local coordination repo for planning and
agent-orchestration experiments around
[my-handicapped-pet.io](https://my-handicapped-pet.io).

## Running agents locally

The local entry point is Docker Agent: run `docker agent` from this
repository and let the checked-in agent files guide the session.

Keep all agent definitions, issues, and CI jobs in this repository. If
an agent needs to change another repository, it should check that repo
out locally, make the changes there, and prepare a pull request to the
target repository. Do not enroll target repos into this agent system or
add AI-agent files there, except for repo-specific skills when a task
explicitly needs them.

### Directory layout

- `.junie/plans/` stores canonical human-facing planning artifacts.
- `.junie/tracking/` stores internal agent task trackers, delivery-step
  status files, and execution notes.
- `.junie/agents/`, `.junie/commands/`, `.junie/templates/`, and
  `.junie/workflows/` store reusable agent instructions and workflow
  contracts.

### Prerequisites

- Create a dedicated local OS user for agent runs, as described below.
- Install Docker Agent and make sure `docker agent --help` works.
- Prepare dedicated GitHub and model-provider tokens for the agent user, as
  described below.
- Install GitHub CLI (`gh`) if the session needs to create or update
  issues or pull requests.
- Start every agent session from this repository root.

### Dedicated agent OS user

Run interactive and headless agents under a separate local user instead
of your normal desktop user. This keeps Git, SSH, GitHub CLI, Docker
Agent credentials, sessions, and tool-approval settings isolated from your
personal account.

Recommended properties for the agent user:

- Use a non-admin user, for example `sadist-agent`.
- Do not add the user to `sudo`, `wheel`, `docker`, or other powerful
  groups unless a specific task really requires it.
- Do not copy your personal `~/.ssh/`, `~/.gitconfig`, `~/.config/gh/`,
  Docker Agent state, or model-provider credential files into the agent
  user's home directory.
- Give the user its own Git SSH key or GitHub deploy key for this repo.
- Give the user its own GitHub token only if issue or pull request
  operations are needed.
- Give the user its own model-provider credentials for local Docker
  Agent runs.
- Keep Docker Agent tool approvals and model configuration under the
  agent user's account, not under your personal account.

Create the user on Linux:

```sh
sudo useradd --create-home --shell /bin/bash sadist-agent
sudo passwd --lock sadist-agent
```

The locked password prevents direct password login. You can still start
a local shell as the user through `sudo` from your normal account:

```sh
sudo -iu sadist-agent
```

Install or expose the required tools for that user. If `docker`, `git`,
and `gh` are installed system-wide, verify them inside the agent shell:

```sh
docker agent --help
git --version
gh --version
```

If Docker Agent or model-provider configuration was installed only under
your personal home directory, configure it again while logged in as
`sadist-agent` so the executable access and agent state belong to the
agent user.

#### Repository permissions

Prefer a checkout owned by the agent user:

```sh
sudo mkdir -p /srv/agents
sudo chown sadist-agent:sadist-agent /srv/agents
sudo -iu sadist-agent
git clone git@github.com:my-handicapped-pet/sadist-planner.git /srv/agents/sadist-planner
cd /srv/agents/sadist-planner
```

If you want both your personal user and the agent user to edit the same
working tree, use a shared group instead of making the agent user an
administrator:

```sh
sudo groupadd sadist-agents
sudo usermod -aG sadist-agents "$USER"
sudo usermod -aG sadist-agents sadist-agent
sudo chgrp -R sadist-agents /path/to/sadist-planner
sudo chmod -R g+rwX /path/to/sadist-planner
sudo find /path/to/sadist-planner -type d -exec chmod g+s {} +
```

After changing groups, start a new login session so group membership is
refreshed.

#### Token-based GitHub and model credentials

For parity with CI, prefer explicit tokens for `sadist-agent` instead
of browser-login state copied from a personal account. Keep the tokens
outside this repository: store them in the agent user's shell profile,
system secret store, password manager, or CI secret store. Never commit
tokens to `.junie/`, `README.md`, shell scripts, or Git-tracked config
files.

Use separate tokens for separate systems:

- `GITHUB_TOKEN` or `GH_TOKEN` for GitHub API, issue, and pull request
  operations.
- Provider credentials such as `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or
  other Docker Agent-supported model credentials for agent runs.

Use least-privilege scopes. For this coordination repo, a GitHub token
usually needs only repository contents, issues, and pull request access
for `my-handicapped-pet/sadist-planner`. Expand scopes only when a task
explicitly requires cross-repo work.

Configure GitHub CLI as the agent user with a token supplied from the
agent user's environment:

```sh
sudo -iu sadist-agent
export GH_TOKEN="<github-token-for-sadist-agent>"
gh auth status
```

If `gh auth status` does not pick up `GH_TOKEN` in your shell, store the
same token in the agent user's GitHub CLI credential store:

```sh
printf '%s' "$GH_TOKEN" | gh auth login --with-token
gh auth status
```

Configure Docker Agent model access separately for the agent user with
dedicated provider credentials:

```sh
sudo -iu sadist-agent
cd /srv/agents/sadist-planner
export ANTHROPIC_API_KEY="<anthropic-api-key-for-sadist-agent>"
docker agent run .junie/agents/planner-agent.md "Confirm Docker Agent model access works in this repo."
```

For interactive sessions, keep provider credentials available only to the
agent user's shell and then start Docker Agent normally:

```sh
sudo -iu sadist-agent
cd /srv/agents/sadist-planner
export ANTHROPIC_API_KEY="<anthropic-api-key-for-sadist-agent>"
docker agent run .junie/agents/planner-agent.md
```

Configure provider-specific credentials only for the `sadist-agent` user
and keep them out of the repository.

Before a local run that should mirror CI, verify both token-backed tools
from the agent shell:

```sh
gh auth status
test -n "$ANTHROPIC_API_KEY" || test -n "$OPENAI_API_KEY"
```

Avoid relying on personal interactive browser sessions for repeatable
agent runs. Browser login is acceptable for one-off manual exploration,
but token-backed auth should be the default for `sadist-agent` whenever
you want local behavior to stay close to CI behavior.

#### Legacy interactive authentication

If token-based authentication is not available yet, authenticate `gh` as
the agent user only when GitHub issue or pull request operations are
needed:

```sh
sudo -iu sadist-agent
gh auth login
gh auth status
```

Use a dedicated GitHub account or token with the smallest practical
scope. Do not reuse your personal `gh` authentication files.

For headless runs, use dedicated provider credentials stored in the
agent user's environment or secret store.

#### Tool-approval safety

Tool approvals are safer when scoped to the agent user instead of your
personal account.

- Keep allowlist entries narrow, for example project-relative file paths
  and exact command prefixes required by this repo.
- Avoid broad entries such as allowing every shell command, every file
  edit outside the project, or unrestricted MCP tools.
- Review the agent user's Docker Agent configuration before enabling
  broad approvals for a long-running or headless task.
- Prefer running agents from a dedicated checkout such as
  `/srv/agents/sadist-planner` so any approved file edits stay inside the
  agent workspace.

#### Starting an agent session

Run agents from the repository root as the dedicated user:

```sh
sudo -iu sadist-agent
cd /srv/agents/sadist-planner
docker agent run .junie/agents/planner-agent.md
```

Run `planner-agent` or `coder-agent` as described below.

### `planner-agent`

Use `planner-agent` to turn a rough idea, issue, or planning document
into a human-reviewable plan.

Run in the project root:

```sh
docker agent run .junie/agents/planner-agent.md
```

This follows
`.junie/agents/planner-agent.md`, uses
`.junie/templates/repo-handoff.md` when needed, and refers to
`.junie/workflows/local-coordination.md` before Git or GitHub work.
If the planning task was not provided yet, the agent will ask for it.

The equivalent manual prompt is:

```text
Use planner-agent to expand this idea into a plan.
Follow @.junie/agents/planner-agent.md and use @.junie/templates/repo-handoff.md
when a repo handoff is needed.
Source: @.junie/plans/0001-AI-Orchestration.md
```

The expected output is a canonical Markdown plan under `.junie/plans/`
with goal, non-goals, affected repositories, interface changes,
acceptance criteria, test strategy, rollout notes, and repo handoff
notes. Internal tracking files belong under `.junie/tracking/`.

### `coder-agent`

Use `coder-agent` for approved repo-scoped changes, such as updating
planning files, changing this repo's agent workflows, or checking out a
target repository locally to implement changes and prepare a pull
request there.

Run in the project root:

```sh
docker agent run .junie/agents/coder-agent.md
```

This follows `.junie/agents/coder-agent.md` and runs the pre-flight
checks in `.junie/workflows/local-coordination.md` before Git or GitHub
work.
If the approved task was not provided yet, the agent will ask for it.

The equivalent manual prompt is:

```text
Use coder-agent to implement this approved coordination change.
Follow @.junie/agents/coder-agent.md and run the pre-flight checks in
@.junie/workflows/local-coordination.md before Git or GitHub work.
```

Before branch or pull request work, `coder-agent` should confirm the repo
root, read the local guidelines, inspect `git status --short`, confirm
the current branch, and check `gh --version` plus `gh auth status` when
GitHub operations are needed.

### Notes

- Agent definitions, issues, and CI jobs belong in this coordination
  repository.
- For target application repository changes, agents should use local
  checkouts and prepare pull requests to the target repositories.
- Do not add AI-agent setup to target repositories except for
  repo-specific skills when explicitly needed.
- Pull requests, pushes, and commits should happen only when explicitly
  requested by the current task.
