# Local Coordination Workflow

This file defines the local workflow for `planner-agent` and
`coder-agent` in the `sadist-planner` coordination repository.

The goal is to keep agent definitions, issues, and CI jobs centralized
in this repository while allowing agents to work on other repositories
through local checkouts and pull requests to the target repositories.

## Pre-flight Checks

Run these checks before an agent does Git or GitHub work:

1. Confirm the current directory is the coordination repo root.
2. Read `AGENTS.md` and any task-specific plan file.
3. Check the working tree state with `git status --short`.
4. Confirm the current branch with `git branch --show-current`.
5. Confirm GitHub CLI availability with `gh --version` when a pull
   request or issue operation is needed.
6. Confirm token-backed GitHub authentication with `gh auth status`
   when a pull request or issue operation is needed. Prefer `GH_TOKEN`
   or a dedicated `sadist-agent` credential store entry over personal
   browser-login state.
7. Confirm Docker Agent model credentials are available, such as
   `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or the relevant provider token,
   when a run should mirror CI.

`tools/task preflight` runs checks 1 and 3 to 7 and then compares the
plan metadata with GitHub; use it instead of running them by hand. With
`--reconcile` it creates the missing labels, issue, linked branch, plan
metadata and pull request (see the README, "Task commands").

If any check reveals unrelated user changes, authentication problems,
missing tokens, or an unexpected branch, stop and ask the user how to
proceed.

## Planning Sequence

Use this sequence for `planner-agent`:

1. Read the source idea, issue, or planning document.
2. Produce or update a Markdown plan under `.junie/plans/`.
3. Keep internal tracking files under `.junie/tracking/` when a
   session needs delivery-step status or execution notes.
4. Include goal, non-goals, affected repos, interfaces,
   acceptance criteria, tests, rollout notes, and handoff.
5. Ask for human review before implementation begins.
6. Record the final status summary for the branch or pull request.

## Repo Change Sequence

Use this sequence for `coder-agent`:

1. Run the pre-flight checks.
2. Work on the task's branch, named `agents/<issue>-<slug>` and linked
   to the task's issue (`gh issue develop`). Create the issue and the
   branch first if they do not exist. Never work on `develop`.
3. Apply the approved planning or coordination changes in this repo, or
   check out the target repo locally and apply target-repo changes there.
4. Validate Markdown and configuration files by inspection, and run
   project-specific checks if such checks are added later.
5. Prepare a pull request title and body for this repo or the target
   repo that received changes.
6. Push the branch and open or update the pull request. Every change
   reaches `develop` through a pull request; merging needs the human's
   explicit command.

## Pull Request Body Checklist

Use this checklist in pull request descriptions:

- [ ] Summary of the planning or coordination change.
- [ ] Link to the source issue or plan.
- [ ] Affected repositories listed.
- [ ] Acceptance criteria captured.
- [ ] Test strategy captured.
- [ ] Handoff notes captured where needed.
- [ ] Human review requested.

## Deferred Work

The following are intentionally deferred until the local workflow is
clear:

- Issue and pull request templates.
- Routing labels.
- GitHub Actions workflows.
- Generic GitHub command wrappers.
- Cross-repo dispatching.
- Status aggregation.
- Chatbot or messenger integration.