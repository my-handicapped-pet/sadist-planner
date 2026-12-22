---
plan: '0001'
title: "Phase I orchestration tooling: commands, agent wiring, templates, workflows"
base: develop
repos:
  my-handicapped-pet/sadist-planner:
    issue: 3
    branch: agents/3-task-command-layer
    pr: 4
done:
- repo: my-handicapped-pet/sadist-planner
  issue: 1
  pr: 2
---

# AI Orchestration

## Introduction

Because the job of a software developer has recently
drastically shifted from writing code to writing essays,
and because I have a pretty vague idea of how the
development process that I aim to implement will look
like, and because I'm not familiar with any 
"best-practice" projects where it's already set up, and
I don't want to give the initiative in such an important
architectural decision to the AI agents themselves,
I'm starting this essay.

The goal, however, is not writing itself. The goal is
to set up a nice, effective, transparent, cheap,
flexible, extendable process for the development
of [my-handicapped-pet.io](https://my-handicapped-pet.io),
which can also be adapted for other projects of similar
size.

Because I already had some problems with interpretation
of the documents written for both humans and AI agents,
I feel a necessity to clarify prepositions,
like in legal documents. "I" means me, Ilya L.,
the solo (as for 2026-09-30) developer of this project.
"You", if encountered anywhere in the text, likely
means the metaphorical Socratic conversation peer,
but can be defaulted to any individual reader,
never mind human or bot.

However, if you are an AI agent, editing this document,
please follow the following guidelines:
 - edit only sections which title specifically says
*Written by the AI Agent*;
 - keep nice 60-character-per-line formatting,
unless for long links or stuff styled as `code`;
 - be high-level. Implementation details can be further
clarified in the tasks.

Besides the necessity, this writing is inspired
by a few Internet posts, among them 
[Chad Arimura's blog post](https://chad.cm/posts/2026-8-11-my-agent-setup)
that I encountered on Hacker News, and the diary
of [Nancy Sadkov](https://lj.rossia.org/users/nancygold/)
who writes, besides her magnificent life experience,
about the revival of her old software projects with the
power of the modern agentic coding.

## Current Setup and Requirements

Currently I use an old-school way of doing agentic coding:
open chat in my IDE, ask the AI agent to write
requirements for a new feature or change request,
or to analyze and edit a document I've already started.
Then, after we've got detailed enough requirements,
I ask to write the code, to test it internally with unit
tests, then I test it end-to-end (normally, manually),
deploy to the staging and then to the prod.

While this process speeds up development significantly,
it leaves clear room for improvement. I'll list 
one-by-one items that I wish to improve, and also
common requirements.

1. The project consists of several repos (the full list
is within GitHub 
[my-handicapped-pet](https://github.com/orgs/my-handicapped-pet/repositories)
organization). AI agent within the IDE is scoped to 
a single IDE's project, therefore, to a single repo. 
The obvious solution is to open the IDE with the root
that contains all repos, but it's not necessarily
the best. The goal is to keep interfaces between
the parts of the project (e.g. between backend
and frontend) clear i.e. minimalistic in terms 
of technical design and effective in terms of runtime.
So, it's probably better to keep a separate agent for
each repo, and allow them to communicate with each other.
2. Planning. Currently, planning is started by me with
a high-level or sometimes more detailed proposition,
then I together with the AI agent update the docs
back and forth recursively. Basically, this process
is synchronous and requires human attendance. I still
want a human to be mandatory in the workflow before
implementation, but maybe introducing another agent
can reduce the number of iterations and give the
higher quality design for the human review.
Then, the reviewer can accept the design, criticize it,
or amend or rewrite it manually.
3. Marketing. This might be not an obvious part
of the development workflow, but AI agents can search
the web, find similar projects (competitors, or
projects to merge/integrate with), potential users,
potential use cases, potential places 
to promote the project. Also, the marketing agent
may suggest features to the planning agent.
4. Durability. Asynchronous and independent agentic work 
will require hosting agents in the cloud; the developer
workstation must be removed from the loop. So, we'll
need some service or solution to host the agents.
5. Messaging. The AI agents must be able to communicate
to each other; the developers must be able to read their
communications and communicate to them; the AI agents
must be able to summon the developer when they need
human attention. Therefore, we need to set up 
some bot-friendly messenger.
6. Documentation. After the feature is implemented, its
documentation must follow. A bunch of MD files is
technically OK, but in the current structure it is
just a task log, not organized around the project 
structure.
7. Price. This is a non-commercial pet project. 
Currently it costs me about $30 per month for the AWS
hosting. If AI agent infrastructure adds some expenses,
they should be the same order of magnitude.
8. Deployments. Currently deployments are triggered
by pushing to the `develop` branch. We can keep this
logic, if the AI agents are able to make pull requests.
9. Testing. After deployment to the staging, we can
trigger a specific testing AI agent, that plans and
executes end-to-end tests. A more sophisticated
alternative is for the agents to create a temporary
dev environment in their own cloud.

The first implementation doesn't necessarily need to implement
all requirements listed above. We can start with some
reasonable setup that implements a part of them.

## Implementation Proposals (Written by the AI Agent)

*Synchronized with `README.md`, which is the source of truth
for how agents are run locally. If the two disagree, the
README wins.*

### Proposal 1: GitHub-Native Orchestration

The first implementation uses GitHub as the durable
coordination layer and
[Docker Agent](https://github.com/docker/docker-agent)
as the agent runtime. GitHub keeps the source of truth:
issues, pull requests, labels, comments, checklists,
branch protection, and Actions logs. Docker Agent does
the actual planning, implementation, review, and QA work
in scoped runs.

The backbone is not a custom always-on agent service at
first. It is a combination of GitHub-native workflow
objects, local or headless Docker Agent runs, and
deterministic command tools. Once started, an agent should
be able to call pre-flight checks, GitHub commands, branch
helpers, and GitHub Actions workflows as tools. Workflows
should normally support the agent, not be the only thing
that starts or controls it.

Everything agent-related lives in one place: this
coordination repo. Agent definitions, issues, and CI jobs
are kept here. Application repos are not enrolled and do
not get AI-agent files, except for repo-specific skills
when a task explicitly needs them. When an agent has to
change another repo, it checks that repo out locally,
makes the changes there, and prepares a pull request to
that repo.

Each run is scoped to one repo or one planning artifact.
Cross-repo work happens through explicit issue links and
interface notes, not by letting one agent freely edit
every repository at once.

The recommended first set of agents is:

- `planner-agent`: expands a high-level idea into goals,
  non-goals, affected repos, interface changes,
  acceptance criteria, test strategy, and rollout notes.
  It writes plans under `.junie/plans/`.
- `coder-agent`: implements an approved repo-scoped task,
  creates a branch, and prepares a pull request. The
  repo is either this one or a local checkout of a
  target repo.
- `review-agent` (not implemented yet): reviews pull
  requests for correctness, tests, documentation, and
  boundary violations.
- `qa-agent` (not implemented yet): runs or designs
  staging checks after a deployment and posts a concise
  report.
- `marketing-agent` (not implemented yet): researches
  users, competitors, integration opportunities, and
  feature ideas, but does not create implementation work
  without human triage.

Everything that Docker Agent reads lives in `.agents/`:
one YAML file, `sadist.yaml`, defines the whole team
(`planner` and `coder`, selected with `--agent`), and each
agent has an adjacent Markdown file with its role
instructions. Slash commands (`/plan`, `/implement`) are
defined in the YAML. `skills/` is for skills (enabled in
the config), and `memory/` is a Git-ignored local database
of notes (see the README). The guidelines for all agents
are in `AGENTS.md` at the repo root. The default model is
`anthropic/claude-sonnet-5-5`; another one can be chosen
with `--model`. Instructions describe intended behavior
only; they do not restrict what the tools can do.

Plain documents that no tool reads on its own live in
`.junie/` (the name is historical):

- `plans/` holds canonical human-facing plans;
- `tracking/` holds internal task trackers, step status
  files, and execution notes;
- `templates/` holds the repo handoff template;
- `workflows/local-coordination.md` holds the pre-flight
  checks and the planning and change sequences.

Phase I adds two more places: the deterministic command
layer (see "Task commands") and `.github/` with workflows,
issue form, and pull request template.

GitHub-native objects define the protocol between agents.
An issue describes the requested change and its state.
Labels route work between roles and mark who is expected
to act next. Pull requests carry implementation and review
context. Checklists define the minimum acceptance
criteria. GitHub Actions provide repeatable checks,
deployments, and headless execution of the same agents.
Issues and CI jobs for all repos are defined in this repo.

Credentials. On a developer machine, agents run under a
dedicated local OS user (`sadist-agent`), with its own Git
key, its own GitHub token (`GH_TOKEN`) and its own
model-provider credentials (for example
`ANTHROPIC_API_KEY`). Personal credentials are not shared
with it. Tokens never go into the repo. In GitHub Actions
the same identity is used: a GitHub machine account named
`sadist-agent`, whose token is stored as a repository
secret. The same name serves as the `@sadist-agent`
mention handle. In headless mode (`--exec`) agents cannot
ask follow-up questions, so either the initial task is
fully specified or the question goes out as a comment
(see "Run modes").

### Roadmap

The work is split into three phases. Each phase ends with
a demonstration that I can repeat, not with a list of
files.

- **Phase I: two agents, one repo, full delivery loop.**
  `planner-agent` and `coder-agent` take a task in this
  repo from an idea to a merged change: issue, linked
  branch, pull request, review, merge. Runs can start
  locally or from GitHub. Editing documents is not the
  point: a plain AI chat already does that. The point is
  that the Git and GitHub bookkeeping is done by the
  agents, deterministically and verifiably. This repo
  holds only documents and agent configuration, so there
  is nothing to deploy.
- **Phase II: the same loop across several repos.** A
  change that touches more than one repo is planned once,
  split into per-repo work, implemented, merged in the
  right order, and, where needed, deployed.
- **Phase III: work entirely from the agent panel.** Code
  review, approvals, and deployment control become
  commands in the same panel. This is a direction, not a
  commitment; it only constrains Phase I design.

### Task lifecycle (Phase I)

A task is one plan file, one issue, one branch, and one
pull request. The branch and the pull request carry the
whole life of the task: plan commits first, then the
implementation commits.

1. Idea. I describe it in a local session, or in an issue
   body or comment that mentions `@sadist-agent`.
2. Open. Pre-flight creates whatever is missing: issue,
   linked branch, labels, and later the draft pull
   request. The identifiers are written into the plan.
3. Plan. `planner-agent` writes or updates the plan on
   the branch, commits, and pushes.
4. Plan review. I comment or edit in the pull request.
   The `approved` label on the issue is the gate to
   implementation.
5. Implement. `coder-agent` works on the same branch,
   validates, pushes, and marks the pull request ready.
6. Review and merge. I review and approve the pull
   request. Branch protection allows the merge only after
   my approval and green checks, so the agent cannot
   merge on its own. It merges when I tell it to.
7. Close. The merge closes the issue through the closing
   keyword in the pull request. There is no deploy step
   in Phase I.

Lifecycle state is not stored in a file. It is derived
from the labels, the pull request, and the workflow runs.
The labels needed in Phase I are few: `approved`,
`needs-human`, and `agent:working` (set while a run is
active, so two runs do not collide). The agent's own
account can set labels too, so `approved` counts only if
an allowlisted login applied it; the command layer checks
who did it in the issue timeline.

### Plan metadata

Every plan file starts with a YAML front matter block.
It records the identity of the task, so that any run,
local or remote, can find everything that belongs to it:

```yaml
---
plan: "0001"
title: "Phase I orchestration tooling: commands, agent wiring, templates, workflows"
base: develop
repos:
  my-handicapped-pet/sadist-planner:
    issue: 12
    branch: agents/12-two-agent-loop
    pr: 13
---
```

Rules:

- Required: `plan` (a quoted string, so that YAML keeps
  the leading zeros), `title`, `base`, and at least one
  entry under `repos` with `issue` and `branch`. `pr` is
  filled in as soon as the pull request exists.
- The block holds identity, not state. There is no
  `status` field: a second copy of the state would go
  stale. Status is always read from GitHub.
- Only the command layer writes the block. This is the
  one exception to the rule that agents edit just the
  sections written by the AI agent, and it must be stated
  in the agent instructions.
- Branches are named `agents/<issue>-<slug>`, which keeps
  the issue findable from the branch name alone.
- The branch is linked to the issue through GitHub's own
  linking (`gh issue develop`), and the pull request body
  closes the issue. Both show up in the issue.
- This document, `0001`, stays one document for all
  phases. A plan may therefore outlive its task: the block
  always describes the current task. When that task's
  pull request is merged, the finished entry moves to a
  `done` list (issue and pull request numbers only) and
  the next task opens with new identifiers.
- The changes I ask for in Phase II are not new sections
  of `0001`. Each gets its own plan document.
- The shape already allows several repos. Phase I always
  has exactly one entry; Phase II adds entries and an
  order between them. No schema migration is needed.
- The current task is the plan whose `branch` matches the
  current branch. No separate "current task" pointer
  exists.

### Pre-flight

The existing pre-flight checks (repo root, local
guidelines, clean tree, branch, `gh`, authentication,
model credentials) stay. Pre-flight gets a second half
that reads the plan metadata and compares it with GitHub.
It has two modes:

- `check` is read-only. It reports what is missing or
  inconsistent. It is what a human or CI runs.
- `reconcile` creates what is missing, in this order:
  labels; issue (from the plan title); branch linked to
  the issue, created from `base`, with uncommitted plan
  changes carried over; metadata written into the plan;
  and, after the first push, the draft pull request. A
  pull request cannot exist before the branch has a
  commit, which is why it comes last.

Checking the issue link needs care: once the pull request
exists, GitHub drops the branch from the issue's list of
linked branches (`gh issue develop --list`) and shows the
pull request instead. After that, the link is verified
through the pull request's closing reference to the issue.

Reconcile is idempotent: a second run changes nothing.
It creates missing objects, but never silently repairs
contradictions. A closed issue, a deleted branch, a
different plan on the current branch, unrelated local
changes, or a failed authentication stop the run and
ask. In a headless run, "ask" means a comment (see below).

### Agent account

The agent acts on GitHub as its own user, `sadist-agent`,
not as me. A separate user keeps its access limited and
revocable, makes its commits, comments, and pull requests
recognizable, and gives me something to mention in an
issue. A GitHub App would not do here: it cannot be
mentioned like a user. The README has the setup steps.

- GitHub's terms allow one free machine account next to a
  personal one. A human creates it, accepts the terms,
  gives it a real email address, and stays responsible
  for what it does.
- It gets the Write role on the repos it works in, never
  Admin. In Phase II its access grows to the listed
  target repos and nothing else.
- Its token is fine-grained, limited to those repos, and
  expires. Local runs and Actions runs use separate
  tokens, so that each can be revoked on its own.
- It cannot approve its own pull requests, which is what
  makes my approval a real gate.

### Run modes

The same agents, the same command layer, and the same
pre-flight run in two places. `README.md` describes the
local one; the GitHub one is a workflow in this repo.

- **Local.** Interactive `docker agent run`, as in the
  README, under the `sadist-agent` OS user. Questions go
  to the TUI.
- **GitHub.** A workflow starts a headless
  `docker agent run --exec` when the issue body, an issue
  comment, or a pull request comment mentions
  `@sadist-agent`. The first word after the mention may
  select the action (`plan`, `implement`, `status`,
  `merge`); without it, the task state decides.

The workflow does nothing but start the agent. It does
not create issues, branches, labels, or pull requests,
and it does not react to labels. All of that is done by
the agent logic, through the task commands, with the same
code and the same GitHub account in a local run and in an
Actions run. Other workflows, such as validation, only
report results.

Differences that matter in GitHub mode:

- Runs are stateless. Context is rebuilt from the issue
  thread, the plan file, and the pull request. This is a
  second reason for the plan metadata.
- Questions are comments. An agent that cannot ask in the
  TUI posts the question on the issue, sets `needs-human`
  and stops. My reply, mentioning the agent, resumes it.
  Agent instructions must describe both channels.
- The workflow file always runs from the default branch.
  A change to the workflow takes effect only after it is
  merged into `develop`.
- Events created with the built-in `GITHUB_TOKEN` do not
  trigger other workflows. Pushes and pull requests
  created that way would not start checks. The agent
  account's token is therefore required in Phase I.
- A mention is an instruction from the outside, and this
  repo is public, so anyone can write one. Only logins
  listed in `.github/agent-access.yml` (initially just
  me) can trigger a run, comments by the bot itself are
  ignored, each issue has one concurrent run, and each
  run has a timeout. The list is read from the default
  branch only, so a pull request cannot add its author
  to it. Issue text is treated as untrusted input.
- Cost control: concurrency and timeout limits above, and
  the `approved` gate before any implementation run.

### Task commands

A small deterministic command layer does everything that
touches Git or GitHub. Agents call it through the shell
tool; Actions call the same commands. Names are tentative;
they are meant to stay stable and to offer `--json`
output, because agents and a future panel will parse it.

Phase I:

- `task status`: the current task: plan, issue, branch,
  pull request, checks, labels, and what is waiting for
  whom.
- `task list`: open tasks, one line each.
- `task switch <plan|issue|branch>`: moves to another
  task's branch. Refuses on a dirty tree.
- `task preflight [--reconcile]`: the pre-flight above.
- `task pr`: creates or updates the pull request from the
  plan and the checklist.
- `task merge`: guarded merge, on my explicit command.

Slash commands in `.agents/sadist.yaml` and the agent
instructions are thin wrappers over these. The status and
switch commands come almost for free from pre-flight, so
they belong to Phase I. Commands that trigger and observe
deployments come later (see Phase II).

### Phase I delivery plan

**Goal.** The loop from the Roadmap works, started
locally and from GitHub, for a task in this repo.

**Non-goals.** Changing other repos. Deployments.
`review-agent`, `qa-agent`, `marketing-agent`. Chatbot
integration. A scheduled maintenance task (token expiry,
new models). A merge without my explicit command. Several
tasks running in parallel on one issue. GitHub App
authentication. Commands for review and approval in the
agent panel.

**Affected repositories.** `my-handicapped-pet/sadist-planner`
only.

**Interface and contract changes.**

- Plan format: front matter block, branch naming.
- Command layer and its slash-command wrappers.
- `local-coordination.md`: pre-flight second half and the
  new lifecycle. The README is updated to match.
- Permission model, replacing the current rule that
  commits, pushes, and pull requests happen only on
  explicit request: an approved task authorizes commit,
  push, and pull request on its own branch. Direct pushes
  to `develop` are never allowed; merge needs my command.
- Agent instructions: both channels for questions, the
  metadata exception.
- `.github/`: issue form, pull request template, a
  validation workflow, a mention workflow, and
  `agent-access.yml`, the allowlist of logins (already
  in place, with just me on it).
- Repository settings: labels, protection of `develop`
  (pull request, my approval, and green checks required),
  the agent account as a collaborator, secrets for its
  token and the model provider.

**Test strategy.**

- The command layer is tested against a fake `gh`, and
  end to end against a scratch repository, so that failed
  attempts do not pollute the real issue list.
- Every pull request runs validation: plan metadata,
  agent YAML, workflow lint, Markdown.
- The acceptance runs below are the final test, on the
  real repo.

**Rollout notes.**

- Slice I.a: agent account, metadata, pre-flight, command
  layer, labels, templates, validation. Local only.
  Delivered by hand, with the current agents; the tool
  cannot deliver itself before it exists.
- Slice I.b: mention workflow and secrets. Delivered
  through the I.a pipeline. It can be tested only after
  it is merged, so its acceptance run is a separate,
  later task.
- Local `sadist-agent` runs and Actions runs use the
  dedicated GitHub and model tokens, never personal
  interactive credentials.

**Deployment.** None in Phase I. The repo contains
documents and agent configuration only; a merge into
`develop` ends the task.

**Handoff (`sadist-planner`).** Plan: this document.
Branch shape: `agents/<issue>-<slug>` per slice. Pull
request title: the slice name. Interface notes: the
sections above. Blockers: the agent account and its
tokens must exist before slice I.b.

### Phase II: several repos

The goal is the same loop for a change that needs updates
in other repos.

- The change gets its own plan document and a main issue
  in this repo. The plan names every affected repo, the
  interface between them, and the order, where a
  dependent repo waits for the repo it depends on.
- Every other repo that needs changes gets a dependent
  issue. The main issue lists all dependent issues, and
  each dependent issue links back to the main one. GitHub
  sub-issues can be used for this if the organization
  has them; otherwise a task list with cross-repo
  references does the same.
- Metadata gets one `repos` entry per repo, each with its
  own issue, branch, and pull request, plus a
  `depends_on` list. In this repo's entry, `issue` is the
  main issue.
- Reconcile works on every entry: it checks out the repo
  into a git-ignored workspace, creates the branch, and
  opens the pull request there. Nothing is pushed to the
  default branch of a target repo, and target repos still
  get no agent files.
- A `coder-agent` run is scoped to one repo, and gets the
  plan and the interface notes as its context.
- Status is aggregated on the main issue: for each repo,
  the dependent issue, pull request, checks, and, once
  deployments are covered, the deployment.
- Tokens are fine-grained, limited to the listed repos.
- Cross-repo dispatching and status aggregation, which
  were deferred earlier, land here.
- Deployments are done by workflows in the `sadist-ci`
  repo, and the way they start stays as it is: staging
  deploys start by a merge or push to `develop`, and
  production deploys are started by hand from Actions.
  So in Phase II a merged pull request deploys to
  staging on its own; the agents need no command for
  that, only a way to see the result in the status
  (`task deploy-status`). Starting a production deploy
  stays a human act in the GitHub UI until Phase III.

### Phase III: the agent panel (direction)

Everything the panel needs is a command in the layer
above, so that the panel, GitHub comments, and a future
chatbot are only different front ends. The likely
additions: a `review-agent` run on a pull request, a
review summary, approval, deployment control through
`sadist-ci`, and status across all tasks. One design
constraint for now: approval is a human act, so it runs
with my credentials and a confirmation, never with the
agent's token.

A wrapper command around the production deploy would make
the panel a single control point. It needs a review and
approval interface in the panel first, because starting
production should not be less visible than reviewing the
change. If such an interface turns out to be impractical,
the GitHub UI stays in the loop for review and the
production deploy, and the panel only reports status.

### Decisions

Settled:

1. **Deployment.** None in Phase I, because this repo
   only holds documents. Deploys are workflows in
   `sadist-ci`, started as described in item 7.
2. **One document.** `0001` covers all phases; the
   metadata describes its current task.
3. **Separate GitHub user** for the agents, used as the
   mention handle. Machine account, not a GitHub App.
4. **Phase II issues.** A main issue in this repo lists
   the dependent issues in the other repos; each of them
   links back to the main one.
5. **Triggers.** Agents in Actions start when the agent
   user is tagged. After that, the agent logic does the
   GitHub work through the task commands, the same way in
   a local run and in an Actions run.
6. **Who may trigger runs.** Only the logins in
   `.github/agent-access.yml`, which holds just me for
   now.
7. **How `sadist-ci` starts.** Unchanged: staging by a
   merge or push to `develop`, production by hand from
   Actions. A panel wrapper is a Phase III option (see
   there); it is not part of Phase I or II.
8. **Token renewal and upkeep.** By hand for now: I
   renew the fine-grained tokens before they expire and
   update both places (see the README). Later, a
   scheduled maintenance task is wanted: it checks token
   expiry, new model versions, and similar things that
   age, and reports them. It is not part of Phase I; it
   gets its own plan when it is picked up.

Nothing is left open for Phase I. Questions for Phase II
(whether sub-issues are available, which commands the
`sadist-ci` status needs) are settled when that phase is
planned.

### Useful references

- [GitHub Issues documentation](https://docs.github.com/en/issues/tracking-your-work-with-issues/about-issues)
- [GitHub issue forms syntax](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-issue-forms)
- [GitHub pull request documentation](https://docs.github.com/en/pull-requests)
- [GitHub Actions documentation](https://docs.github.com/en/actions)
- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
- [Automatic token authentication (`GITHUB_TOKEN`)](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication)
- [GitHub labels documentation](https://docs.github.com/en/issues/using-labels-and-milestones-to-track-work/managing-labels)
- [GitHub branch protection rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches)
- [GitHub CLI manual](https://cli.github.com/manual/)
- [`gh issue develop`](https://cli.github.com/manual/gh_issue_develop)
- [Docker Agent](https://github.com/docker/docker-agent)
- [Model Context Protocol documentation](https://modelcontextprotocol.io/docs/getting-started/intro)
- [AGENTS.md format](https://agents.md/)
- [Agent Skills specification](https://agentskills.io/specification)

## Acceptance Criteria (Written by the AI Agent)

For Phase I, in this repo only. The tooling itself is
delivered by hand (slice I.a). Everything below is then
demonstrated by tasks that go through the pipeline, so
that "deliver this document and all related files" is
done by the agents, not about them. There is no deploy
step.

Run A, local, delivering this document and the files
related to it:

 - starting from a plan without metadata, `task preflight`
   reports exactly what is missing and changes nothing;
 - `task preflight --reconcile` creates the issue, the
   labels, the branch linked to the issue (visible in the
   issue's Development panel), writes the metadata into
   the plan, and, after the push, opens a draft pull
   request that closes the issue; a second run changes
   nothing;
 - everything the agent does on GitHub is attributed to
   the `sadist-agent` user, not to me;
 - `planner-agent` and `coder-agent`, running
   interactively, both update the same branch and the
   same pull request;
 - implementation does not start before the issue has the
   `approved` label, applied by an allowlisted login;
 - the agent cannot merge before I approve the pull
   request and the checks are green (enforced by branch
   protection); `task merge` also refuses in that case
   and merges on my explicit command once they pass;
 - the merge closes the issue;
 - the agent's token cannot push to `develop` directly.

Task commands:

 - `task status` shows the current task, from its branch,
   with pull request, checks, and who must act next;
 - `task list` shows all open tasks;
 - `task switch` changes the task and refuses on a dirty
   tree.

Run B, from GitHub, delivering a small follow-up change
(for example a README update):

 - an issue whose body mentions `@sadist-agent` starts
   `planner-agent`, which opens the branch and the pull
   request exactly as in Run A;
 - a comment on the issue or the pull request updates the
   plan or, after `approved`, the implementation;
 - when the agent needs a decision, it asks in a comment,
   sets `needs-human`, and continues after my reply;
 - the push made by the agent starts the repository
   checks (that is, the agent account's token is used,
   not `GITHUB_TOKEN`);
 - the mention workflow only starts the agent: the issue,
   branch, labels, and pull request are created by the
   agent through the task commands;
 - a mention by anyone outside the allowlist, a comment
   by the bot itself, and an `approved` label applied by
   anyone outside the allowlist start nothing.

For Phase II:
 - I ask for a change that is only possible with updates
   in several repos (for example, a feature implemented
   in the backend that the frontend must now use), from
   the local panel or in an issue;
 - the change gets a plan with its own metadata, naming
   every affected repo, the interface between them, and
   the order;
 - there is a main issue in this repo that lists the
   dependent issues, and each dependent issue in the
   other repos links back to the main one;
 - reconcile creates the issue, the branch, and the pull
   request in each target repo, with no agent files
   added to them and nothing pushed to their default
   branches;
 - once approved, `coder-agent` implements each part in
   a local checkout (or a remote run) and updates its
   pull request; interactive and comment-triggered
   updates both work, as in Phase I;
 - the pull requests are merged in the planned order, and
   the main issue shows the state of every repo and is
   closed when all are done;
 - merging into `develop` starts the staging deploy of
   each repo through its `sadist-ci` workflow, and the
   result is shown on the main issue; production deploys
   are still started by me from GitHub.

For Phase III (direction only, no criteria yet): the same
commands, plus review, approval, and deployment control,
are available from the agent panel without opening
GitHub, if a review interface in the panel proves
practical; otherwise the GitHub UI stays in the loop for
review and production deploys.
