# Plans, AI agents and orchestration scripts for my-handicapped-pet.io

This repository is the local coordination repo for planning and
agent-orchestration experiments around
[my-handicapped-pet.io](https://my-handicapped-pet.io).

## Running agents locally

The local entry point is Docker Agent. Run one of the checked-in YAML
configurations from this repository; each configuration loads its role
instructions from the adjacent Markdown file in `.junie/agents/`.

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
- Prepare dedicated GitHub and model-provider credentials for the agent
  user, as described below. The checked-in configurations default to
  Anthropic Claude Sonnet 5.5.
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
docker agent models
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
docker agent run --dry-run .junie/agents/planner-agent.yaml
```

The checked-in YAML configurations use `anthropic/claude-sonnet-5-5` by
default, so set `ANTHROPIC_API_KEY` for these examples. To use another
configured provider, pass its model explicitly with `--model`, using the
`provider/model` format supported by `docker agent models`:

```sh
docker agent run --model openai/gpt-5 .junie/agents/planner-agent.yaml
```

Configure the corresponding provider credentials only for the
`sadist-agent` user and keep them out of the repository. Use
`docker agent models --all` to inspect model IDs supported by your
installation.

Before a local run that needs GitHub operations, verify GitHub CLI
authentication and the credential for the selected model provider from
the agent shell. For the default Anthropic model:

```sh
gh auth status
test -n "$ANTHROPIC_API_KEY"
```

When using `--model` to select another provider, check that provider's
credential instead.

Avoid relying on personal interactive browser sessions for repeatable
agent runs. Browser login is acceptable for one-off manual exploration,
but token-backed auth should be the default for `sadist-agent` whenever
you want local behavior to stay close to CI behavior.

#### Legacy GitHub authentication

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
agent user's environment or secret store. The agent's `user_prompt`
tool can ask follow-up questions in the interactive TUI; Docker Agent's
`--exec` mode declines these prompts automatically, so a headless task
must include all required choices and context in its initial message.

#### Tool-approval safety

Tool approvals are safer when scoped to the agent user instead of your
personal account.

- Keep allowlist entries narrow, for example project-relative file paths
  and exact command prefixes required by this repo.
- Avoid broad entries such as allowing every shell command, every file
  edit outside the project, or unrestricted MCP tools.
- Review the agent user's Docker Agent configuration before enabling
  broad approvals for a long-running or headless task.
- The checked-in configs grant filesystem and shell access in the user's
  environment and do not enable a sandbox. These tools can modify files
  and run commands beyond this checkout, including commands that can
  access credentials available to the user.
- A dedicated OS user and checkout reduce exposure, but are not a
  security boundary for the agent. The Markdown instructions describe
  intended behavior; they do not restrict what tools can do. Use Docker
  Agent's sandbox and strict approvals when stronger isolation is needed.

#### Starting an agent session

Run agents from the repository root as the dedicated user:

```sh
sudo -iu sadist-agent
cd /srv/agents/sadist-planner
docker agent run .junie/agents/planner-agent.yaml
```

The YAML files are the Docker Agent entry points. They load the adjacent
Markdown role instructions and provide filesystem, shell, and
interactive user-prompt tools. Run them in the full TUI when the agent
may need clarification or a decision from you.

### `planner-agent`

Use `planner-agent` to turn a rough idea, issue, or planning document
into a human-reviewable plan.

Run in the project root:

```sh
docker agent run .junie/agents/planner-agent.yaml
```

The YAML config loads `.junie/agents/planner-agent.md`, which uses
`.junie/templates/repo-handoff.md` when needed and refers to
`.junie/workflows/local-coordination.md` before Git or GitHub work. If
the planning task is not provided in the initial message, the agent can
ask for it in the interactive TUI. You can also pass the task directly:

```sh
docker agent run .junie/agents/planner-agent.yaml "Plan this idea: <describe the idea>"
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
docker agent run .junie/agents/coder-agent.yaml
```

The YAML config loads `.junie/agents/coder-agent.md` and runs the
pre-flight checks in `.junie/workflows/local-coordination.md` before Git
or GitHub work. If the approved task is not provided in the initial
message, the agent can ask for it in the interactive TUI. Pass an
approved task directly when needed:

```sh
docker agent run .junie/agents/coder-agent.yaml "Implement this approved change: <describe the change>"
```

For fully specified non-interactive work, use `--exec` and do not rely
on follow-up questions or confirmations:

```sh
docker agent run --exec .junie/agents/planner-agent.yaml "Create a plan for <fully specified task>"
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
