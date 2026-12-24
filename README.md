# Plans, AI agents and orchestration scripts for my-handicapped-pet.io

This repository is the local coordination repo for planning and
agent-orchestration experiments around
[my-handicapped-pet.io](https://my-handicapped-pet.io).

## Running agents locally

The local entry point is Docker Agent. A single checked-in
configuration, `.agents/sadist.yaml`, defines both agents (`planner` and
`coder`); each loads its role instructions from the adjacent Markdown
file in `.agents/`. Pick the agent with `--agent`; `planner` is the
default.

Keep all agent definitions, issues, and CI jobs in this repository. If
an agent needs to change another repository, it should check that repo
out locally, make the changes there, and prepare a pull request to the
target repository. Do not enroll target repos into this agent system or
add AI-agent files there, except for repo-specific skills when a task
explicitly needs them.

### Directory layout

- `AGENTS.md` holds the guidelines for every agent working in this repo;
  both agents load it (`add_prompt_files`).
- `.agents/` holds everything Docker Agent reads:
  - `sadist.yaml` is the agent team configuration, including the slash
    commands `/plan` (planner) and `/implement` (coder);
  - `planner-agent.md` and `coder-agent.md` are the role instructions;
  - `skills/<name>/SKILL.md` is where skills go (none yet; the agents
    already have `skills: true`);
  - `memory/` holds the agents' local memory database, see
    [Agent memory](#agent-memory). It is Git-ignored.
- `.github/agent-access.yml` lists the GitHub logins allowed to start
  or steer agents (by mentioning `@sadist-agent`, or by applying the
  `approved` label). Add a login there, through a reviewed pull request,
  to let someone else trigger runs. It is read from the default branch
  only. Local sessions do not use it.
- `tools/` holds the `task` command layer (Python), see
  [Task commands](#task-commands), with its tests in `tools/tests/`.
- `.github/labels.yml` lists the labels the task commands rely on.
- `.junie/plans/` stores canonical human-facing planning artifacts.
- `.junie/tracking/` stores internal agent task trackers, delivery-step
  status files, and execution notes.
- `.junie/templates/` and `.junie/workflows/` store the handoff template
  and the workflow contracts the agents follow. They are plain Markdown;
  no tool reads this directory automatically, the agent instructions
  refer to the files by path.

### Prerequisites

 - [ ] Create a dedicated local OS user for agent runs, as described below.
 - [ ] Install Docker Agent and make sure `docker agent --help` works.
 - [ ] Create the `sadist-agent` GitHub account and its tokens, as described in
  [GitHub agent account](#github-agent-account).
 - [ ] Prepare dedicated GitHub and model-provider credentials for the agent
  user, as described below. The checked-in configurations default to
  Anthropic Claude Sonnet 5.6.
 - [ ] Install Python 3.10+ with the `venv` module (on Debian/Ubuntu:
  `sudo apt install python3-venv`). The `task` commands build their own
  virtualenv on first use, see [Task commands](#task-commands).
 - [ ] Install GitHub CLI (`gh`) if the session needs to create or update
  issues or pull requests.
 - [ ] Set `SADIST_HOME` to this repository's root, as described below.
 - [ ] Start every agent session from this repository root.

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
sudo chown -R sadist-agent .
```

If you want both your personal user and the agent user to edit the same
working tree, use a shared group instead of making the agent user an
administrator:

```sh
sudo usermod $USER -aG sadist-agent
sudo usermod sadist-agent -aG $USER
```

### Docker Agent installation

Install Docker Agent as a plugin under the target user, as of 2026-12-18
state of the art, the following shell script installs it under Linux/Mac:
```shell
OS=$(uname -s | tr '[:upper:]' '[:lower:]')
ARCH=$(uname -m); case "$ARCH" in x86_64) ARCH=amd64;; aarch64) ARCH=arm64;; esac
curl -L "https://github.com/docker/docker-agent/releases/latest/download/docker-agent-${OS}-${ARCH}" -o docker-agent
chmod +x docker-agent

mkdir -p ~/.docker/cli-plugins
mv docker-agent ~/.docker/cli-plugins
docker agent version
```

Check out 
[Installation](docs.docker.com/ai/docker-agent/getting-started/installation/)
for more details.

### GitHub agent account

Agents act on GitHub as their own user, `sadist-agent`, not as you. The
user is also the handle you mention (`@sadist-agent`) to start an agent
from an issue or a comment. GitHub's terms allow one free *machine
account* in addition to your personal one: a human creates it, accepts
the terms, provides a valid email address, and remains responsible for
what it does. A GitHub App is not a substitute, because it cannot be
mentioned like a user.

Only a human can do steps 1 to 4 (sign-up, email, two-factor
authentication, and accepting invitations all need a person).

1. **Create the account.** Sign up at <https://github.com/signup> in a
   private browser window, so you do not touch your own session. Use a
   separate email address that you can read; a plus address such as
   `you+sadist-agent@example.com` works if your provider supports it.
   Choose the username `sadist-agent` (it was free when this was written;
   check `https://github.com/sadist-agent`).
2. **Secure it.** Verify the email, enable two-factor authentication,
   and keep the recovery codes in your password manager. Fill in the
   profile with a note that this is a bot run by you.
3. **Give it access.** As an owner of `my-handicapped-pet`, invite the
   account to `sadist-planner` with the **Write** role (repository
   *Settings > Collaborators and teams*, or organization *People*).
   Never Admin. Log in as the agent and accept the invitation. A paid
   plan may count the account as a seat; this repository is public.
4. **Create tokens.** Logged in as `sadist-agent`, open *Settings >
   Developer settings > Personal access tokens > Fine-grained tokens*.
   Set the resource owner to the organization (an owner may need to
   approve the token under the organization's token settings), select
   only the repositories the agents work in, and grant:
   - Contents: read and write;
   - Issues: read and write;
   - Pull requests: read and write;
   - Metadata: read (always on);
   - Workflows: read and write, only if agents may edit
     `.github/workflows/` (pushes that touch workflow files are rejected
     without it);
   - Actions: read, plus write later when agents have to start workflows
     in other repositories.

   Set the shortest expiry you can live with. Make **two** tokens, one for
   local runs and one for GitHub Actions, so that either can be revoked
   alone.
5. **Store them outside the repo.** The local token goes into the agent
   OS user's environment as `GH_TOKEN` (see below). The Actions token
   goes into the repository secrets (*Settings > Secrets and variables >
   Actions*) as `SADIST_AGENT_TOKEN`, next to the model-provider key
   (for example `ANTHROPIC_API_KEY`).
6. **Set the commit identity** for the agent OS user, using the account's
   noreply address:

   ```sh
   id=$(gh api users/sadist-agent --jq .id)
   git config --global user.name "sadist-agent"
   git config --global user.email "${id}+sadist-agent@users.noreply.github.com"
   ```
7. **Protect `develop`** (a ruleset or branch protection rule) so that
   the agent's Write role cannot bypass your review: require a pull
   request, at least one approval, and, once they exist, the validation
   checks; block force pushes and direct pushes. The agent cannot approve
   its own pull request, so your approval stays a real gate.

Verify the setup as the agent OS user:

```sh
gh auth status
gh api user --jq .login                    # sadist-agent
gh api repos/my-handicapped-pet/sadist-planner \
  --jq '.permissions | {push, admin}'      # push: true, admin: false
```

Fine-grained tokens expire. Renew them before the expiry date and update
both places (the agent user's environment and the repository secret).

### GitHub and model credentials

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

### GitHub CLI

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

### Repository location (`SADIST_HOME`)

Examples in this README use `$SADIST_HOME` for the root of this
repository's checkout. Point it at your checkout, for example in the
agent user's `~/.bashrc` (or `~/.profile`):

```sh
echo 'export SADIST_HOME="/path/to/sadist-planner"' >> ~/.bashrc
source ~/.bashrc
test -f "$SADIST_HOME/.agents/sadist.yaml" && echo ok
```

The agent user needs read/write access to that directory; see
[Repository permissions](#repository-permissions).

### Starting an agent session

Run agents from the repository root as the dedicated user:

```sh
sudo -iu sadist-agent
cd "$SADIST_HOME"
docker agent run .agents/sadist.yaml --agent planner
```

`.agents/sadist.yaml` is the Docker Agent entry point. It loads the
adjacent Markdown role instructions and provides filesystem, shell,
interactive user-prompt, and memory tools. Run it in the full TUI when
the agent may need clarification or a decision from you. Inside a
session, `/plan` (planner) and `/implement` (coder) start the usual
tasks.

Start sessions from the repository root: `AGENTS.md` and skills in
`.agents/skills/` are found relative to the working directory.

### `planner-agent`

Use `planner-agent` to turn a rough idea, issue, or planning document
into a human-reviewable plan.

Run in the project root:

```sh
docker agent run .agents/sadist.yaml --agent planner
```

The `planner` agent loads `.agents/planner-agent.md`, which uses
`.junie/templates/repo-handoff.md` when needed and refers to
`.junie/workflows/local-coordination.md` before Git or GitHub work. If
the planning task is not provided in the initial message, the agent can
ask for it in the interactive TUI. You can also pass the task directly:

```sh
docker agent run .agents/sadist.yaml --agent planner "Plan this idea: <describe the idea>"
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
docker agent run .agents/sadist.yaml --agent coder
```

The `coder` agent loads `.agents/coder-agent.md` and runs the
pre-flight checks in `.junie/workflows/local-coordination.md` before Git
or GitHub work. If the approved task is not provided in the initial
message, the agent can ask for it in the interactive TUI. Pass an
approved task directly when needed:

```sh
docker agent run .agents/sadist.yaml --agent coder "Implement this approved change: <describe the change>"
```

For fully specified non-interactive work, use `--exec` and do not rely
on follow-up questions or confirmations:

```sh
docker agent run --exec .agents/sadist.yaml --agent planner "Create a plan for <fully specified task>"
```

Before branch or pull request work, `coder-agent` should confirm the repo
root, read the local guidelines, inspect `git status --short`, confirm
the current branch, and check `gh --version` plus `gh auth status` when
GitHub operations are needed.

### Task commands

`tools/task` does all the Git and GitHub bookkeeping that agents must not
improvise: finding the current task, creating the issue, the linked branch
and the pull request, and guarding the merge. Agents call it through their
shell tool; you can run it yourself. Every command accepts `--json` (before the command name) and sets the exit
code: 0 fine, 1 something is missing, 2 stopped (a human is needed).

```sh
tools/task status                 # current task, PR, checks, who acts next
tools/task list                   # open tasks
tools/task switch 3               # to another task (issue number, plan id, or branch)
tools/task preflight              # read-only: what is missing?
tools/task preflight --reconcile --plan 0001 --title "Add the thing"
                                  # start a task: labels, issue, linked branch, plan metadata
tools/task pr [--summary-file F] [--ready]   # open or update the pull request
tools/task merge --yes            # guarded merge, only on your explicit command
tools/task validate               # offline checks of plans and config files
```

A task is one plan file, one issue, one branch, and one pull request. The
plan's front matter holds their identifiers; the current task is the plan
whose `branch` equals the current branch. `preflight --reconcile` only
creates what is missing and stops on contradictions (a closed issue, an
unknown `agents/` branch, a PR number that disagrees with GitHub).
`merge` refuses unless the `approved` label was applied by a login from
`.github/agent-access.yml`, a login from that list approved the PR, checks
are not failing or pending, the PR is not a draft, and `--yes` is given.

#### Python environment

`tools/task` is a standard-library launcher. On first use, and whenever
`tools/requirements.txt` or the Python minor version changes, it builds or
updates a private virtualenv, then re-runs itself inside it. `task
preflight` reports this as the "python environment" check. Details:

- The virtualenv lives outside the repository, per OS user:
  `${XDG_CACHE_HOME:-~/.cache}/sadist-planner/venv` (override with
  `SADIST_VENV`). Your user and `sadist-agent` therefore never write into
  each other's environment, even in one shared checkout.
- Simultaneous starts are serialized with a lock file.
- If the virtualenv cannot be built (no `python3-venv`, no network), the
  launcher says how to fix it and, if the system Python happens to have
  PyYAML, carries on with that; preflight then reports the environment as
  MISSING.
- The commands always act on the checkout that contains the `tools/task`
  being run, whatever the current directory is; relative paths in options
  such as `--summary-file` are relative to where you are.

#### Shortcut for your own shell

In `~/.bashrc` (or `~/.zshrc`) of your personal user:

```sh
task() { "${SADIST_HOME:?SADIST_HOME is not set}/tools/task" "$@"; }
```

Use a function, not an alias: a shell alias is pasted in as text, so
arguments end up after the closing parenthesis of `(cd ... && ...)` and
the line is a syntax error. No `cd` is needed, since the launcher finds
its checkout itself. Things to know:

- A function in your profile exists only in your interactive shells.
  Agents, scripts and Actions run `tools/task` by path.
- It runs with *your* `gh` login and git identity, not `sadist-agent`'s.
  That is right for `status`, `list` and `merge --yes` (a human act), but
  `preflight --reconcile` or `pr` would create issues and pull requests in
  your name. For those, use a `sadist-agent` shell
  (`sudo -iu sadist-agent`).
- `task` is also the name of Taskwarrior and of go-task. If you have one
  installed, the function shadows it; pick another name such as `sp`.

The workflow `.github/workflows/validate.yml` runs `tools/task validate` and
the unit tests on every pull request (Python 3.12, and the tests on 3.10).
It needs no secrets. To make it a merge requirement, add it as a required
status check to the `develop` ruleset (repository admin).

Run the tests (standard library only, no network):

```sh
python3 -m unittest discover -s tools/tests -t tools
```

### Starting an agent from GitHub

`.github/workflows/agent-mention.yml` starts a headless agent when someone
mentions `@sadist-agent` in an issue (title or body), an issue comment, or a
pull request comment. The first word after the mention may name the action:
`plan`, `implement`, `status` or `merge`; without one, the task decides
(`implement` if the issue has the `approved` label, otherwise `plan`).
Examples: `@sadist-agent plan`, `@sadist-agent status`, `@sadist-agent merge`.

How it behaves:

- Only logins in `.github/agent-access.yml` start anything. Everyone else,
  and the agent's own comments, are ignored silently. The decision is made
  by `tools/task mention` (tested), using the file from the default branch.
- The workflow only starts the agent. The agent creates the issue, branch,
  labels and pull request itself through the `task_*` tools, with the
  `sadist-agent` token, exactly as in a local session.
- A headless agent cannot ask in a terminal. It asks in an issue comment
  and sets `needs-human`; your reply, mentioning `@sadist-agent`, starts a
  new run, which rebuilds its context from the issue, the plan and the PR.
- One run per issue at a time, 30 minutes at most. A failed or timed-out
  run is reported on the issue.
- Workflows run from the default branch, so a change to this workflow only
  takes effect after it is merged into `develop`.

To enable it (repository admin, once): add the repository secrets
`SADIST_AGENT_TOKEN` (the Actions token of the `sadist-agent` account,
see [GitHub agent account](#github-agent-account)) and `ANTHROPIC_API_KEY`.
Without them the run fails with a clear error.

Read this before enabling it. In a headless run nobody can approve tool
calls, so the agent runs with `--safety autonomous`, including shell
access, and its input includes text written by others. The protection is
around the agent, so make sure it is in place first:

- The agent token is limited to this repository, and the account has the
  Write role, not Admin.
- `develop` is protected **and requires at least one approving review**.
  Today the ruleset requires zero, which would let a compromised run merge
  its own pull request with `gh`. Set it to 1: the agent cannot approve its
  own pull request.
- The prompt marks issue text as untrusted data, and the workflow never
  interpolates it into a shell command (`task validate` checks this), but
  prompt injection cannot be ruled out by instructions alone.

### Agent memory

Both agents have Docker Agent's `memory` toolset. It is a small SQLite
database of short text notes (optionally with a category such as
`preference`, `fact`, or `project`), stored in `.agents/memory/memory.db`
and shared by `planner` and `coder`. The file does not exist until the
first note is saved.

- The agent decides when to use it, through the tools `add_memory`,
  `get_memories`, `search_memories`, `update_memory`, and
  `delete_memory`. Nothing is written automatically. To store something,
  tell the agent, for example "remember that we merge with squash".
- It is meant for durable preferences and lessons across your local
  sessions. It is not a place for task state or decisions: those belong
  in the plan, the issue, and the pull request, where other runs and
  other people can see them.
- It is local to the checkout and the agent OS user, and it is
  Git-ignored. GitHub Actions runs start with no memory.
- To inspect it, ask the agent to list its memories, or run
  `docker agent debug tool .agents/sadist.yaml get_memories`.
  To reset it, delete `.agents/memory/`.

### Notes

- Agent definitions, issues, and CI jobs belong in this coordination
  repository.
- For target application repository changes, agents should use local
  checkouts and prepare pull requests to the target repositories.
- Do not add AI-agent setup to target repositories except for
  repo-specific skills when explicitly needed.
- Every change reaches `develop` through a pull request; `develop` is
  protected. Agents commit, push, and open pull requests on their own
  task branch (`agents/<issue>-<slug>`) without separate requests, but
  merge only on your explicit command.
