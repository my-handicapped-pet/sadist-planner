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

Each agent is a pair of files in `.junie/agents/`: a
Docker Agent YAML configuration (the entry point, run with
`docker agent run`) and an adjacent Markdown file with
the role instructions. The default model is
`anthropic/claude-sonnet-5-5`; another one can be chosen
with `--model`. Instructions describe intended behavior
only; they do not restrict what the tools can do.

Other shared files in `.junie/`:

- `plans/` holds canonical human-facing plans;
- `tracking/` holds internal task trackers, step status
  files, and execution notes;
- `templates/` holds the repo handoff template;
- `workflows/local-coordination.md` holds the pre-flight
  checks and the planning and change sequences;
- `commands/` holds slash-command prompts for the agents.

GitHub-native objects should define the protocol between
agents. An issue describes the requested change and its
state. Labels route work between roles, for example
`agent:planning`, `ready-for-implementation`,
`agent:backend`, `agent:frontend`, `qa-needed`, and
`needs-human`. Pull requests carry implementation and
review context. Checklists define the minimum acceptance
criteria. GitHub Actions provide repeatable checks,
deployments, and optional headless execution targets that
an agent can trigger when it needs remote work. Issues
and CI jobs for all repos are defined in this repo.

On a developer machine, agents run under a dedicated
local OS user (`sadist-agent`), with its own Git key, its own GitHub token (`GH_TOKEN`) and its own model-provider credentials (for example `ANTHROPIC_API_KEY`). Personal credentials
are not shared with it. Tokens never go into the repo.
Dedicated tokens also keep local runs close to future CI
runs. In headless mode (`--exec`) agents cannot ask
follow-up questions, so the initial task must be fully
specified.

The practical first milestone proves a local, manually
invoked agent workflow inside the coordination repo. It
should not run agents against other repositories yet. At
the same time, it includes enough Git and GitHub
interaction to be more than two chats with different
prompts. Most of it is already in place:

1. Choose a coordination repo. Done: `sadist-planner`
   stores shared agent conventions and the local
   command-center notes.
2. Define the minimum local convention to run
   `planner-agent` and `coder-agent` by hand. Done:
   agent YAML and Markdown files in `.junie/agents/`,
   run through Docker Agent from the repo root.
3. Document the mechanics for pre-flight checks,
   creating a branch in the coordination repo,
   preserving the plan as a file, and preparing or
   opening a pull request. Done as a documented sequence
   in `.junie/workflows/local-coordination.md`; a
   scripted command is optional.
4. Run `planner-agent` locally against a planning
   document or issue text and produce a human-reviewable
   implementation plan under `.junie/plans/`.
5. Run `coder-agent` locally to apply approved
   coordination-repo changes: create or update a branch
   and prepare or open the pull request that contains
   the plan. Commits, pushes, and pull requests happen
   only when the current task explicitly requests them.
   `planner-agent` may record the target repo and the
   proposed handoff in the plan.
6. Record the minimal handoff format used for target-repo
   work: plan link or file, affected repo, acceptance
   criteria, test strategy, expected branch or PR shape,
   and final status summary. Done:
   `.junie/templates/repo-handoff.md`.
7. Defer issue templates, pull request templates, routing
   labels, GitHub Actions workflows, generic GitHub
   helper scripts, status aggregation, chatbot
   integration, label-triggered execution, and
   cross-repo dispatching until the local coordination
   workflow is clear.

The second milestone can add automation:

1. Add issue templates, a pull request checklist, and
   routing labels in this repo. The labels should make
   it clear when work is waiting for planning,
   implementation, review, QA, or human attention.
2. Add a small layer to interact with GitHub objects.
   All agent commands should use this layer instead of
   scattering raw GitHub API, `gh`, GraphQL, or MCP calls
   through prompts and workflows. The layer should expose
   project-level operations such as `create-plan-issue`,
   `post-agent-report`, `create-repo-task`, `create-pr`,
   `mark-needs-human`, and `get-agent-status`.
3. Add manual CLI entry points for the fuller workflow:
   create or update a planning issue, run
   `planner-agent`, create repo-specific tasks, run
   `coder-agent` against a local checkout of a target
   repo, create a pull request, and collect the current
   status. These commands can later be mapped to slash
   commands, GitHub comments, or a chatbot.
4. Keep agent roles in the coordination repo:
   `planner-agent`, `coder-agent`, `review-agent`,
   `qa-agent`, `marketing-agent`, shared review rules,
   QA orchestration, and shared scripts. Target repos
   get no agent configuration. The only exception is
   repo-specific skills (for example test commands or
   conventions), added by a pull request when a task
   explicitly needs them.
5. Add a command that prepares a local checkout of a
   target repo for `coder-agent`: clone or fetch it,
   create a task branch, and, after the work, open a pull
   request in that repo. It never pushes directly to the
   default branch. This replaces the earlier idea of
   `enroll-repo` and `enroll-all-repos` commands.
6. Add GitHub Actions workflows, defined in this repo, as
   tools that agents can trigger for remote work: tests,
   deployments, QA runs, or optional headless agent
   tasks. Start with explicit `workflow_dispatch` calls
   made by the command layer, then add label-triggered or
   comment-triggered shortcuts only after permissions and
   failure modes are understood. Dedicated tokens are
   required for such runs.
7. Add cross-repo dispatching. A planning issue in the
   coordination repo should be able to create linked
   implementation issues, local `coder-agent` runs, or
   workflow runs for the affected application repos.
8. Add richer status aggregation across all open plans,
   related issues, pull requests, workflow runs, staging
   checks, and items waiting for human attention.
9. Add chatbot or messenger slash-command mapping only as
   an interface over the same deterministic CLI commands.

Useful references:

- [GitHub Issues documentation](https://docs.github.com/en/issues/tracking-your-work-with-issues/about-issues)
- [GitHub pull request documentation](https://docs.github.com/en/pull-requests)
- [GitHub Actions documentation](https://docs.github.com/en/actions)
- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub labels documentation](https://docs.github.com/en/issues/using-labels-and-milestones-to-track-work/managing-labels)
- [GitHub branch protection rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches)
- [GitHub CLI manual](https://cli.github.com/manual/)
- [Docker Agent](https://github.com/docker/docker-agent)
- [Model Context Protocol documentation](https://modelcontextprotocol.io/docs/getting-started/intro)
- [AGENTS.md format](https://agents.md/)
- [Agent Skills specification](https://agentskills.io/specification)

## Acceptance Criteria

For milestone #1:
 - `planner-agent`, running interactively, can read or
   edit this very document according to the guidelines;
 - `repo-agent`, running interactively in the coordination
   repo, can implement branch creation and pull request
   creation for coordination-repo planning changes;
 - `repo-agent` also implements the local command sequence
   that performs pre-flight checks before the agent does
   Git or GitHub work;
 - both agents, running in the coordination repo, can
   update the branch and the pull request;

For milestone #2:
 - `planner-agent`, running interactively from this
   repo, can enroll other repos by creating pull
   requests;
 - I accept these pull requests;
 - in `planner-agent`, running interactively from this
   repo, I ask, for the notification feature, implemented
   recently in the backend, implement frontend;
 - `planner-agent`, through the command layer, checks out
   the frontend repo with the correct branch, creates a
   plan, pushes it, creates a pull request for the
   frontend repo, and creates a ticket in the frontend
   repo pointing to that plan with correct labels;
 - by interactive communication with `planner-agent`,
   it can update the pull request;
 - by commenting the ticket or the pull request,
   `planner-agent` can trigger the required remote
   workflow or headless agent command and update the
   pull request;
 - once the ticket labeled as approved, `repo-agent`,
   through the command layer in the frontend repo, can
   trigger remote checks or a headless update and update
   the pull request with the implementation;
 - by commenting the ticket or the pull request,
   `repo-agent` can trigger the required remote workflow
   or headless agent command and update the implementation
   in the pull request;
 - `repo-agent`, running interactively, can
   update the implementation in the pull request.
