# Agent Guidelines for sadist-planner

## Delivery rule

Every change reaches `develop` through a pull request. This applies to
both agents and to every kind of change, including documentation.

- Never commit or push to `develop`; the branch is protected, and a
  rejected push is not something to work around.
- Work on the task's own branch, `agents/<issue>-<slug>`, linked to the
  task's issue. Committing, pushing, and opening or updating the pull
  request on that branch do not need a separate request.
- Do not merge a pull request, approve one, or change repository
  settings unless the human explicitly tells you to.
- Report what you did in the issue or the pull request, not only in the
  chat.

The pre-flight checks in `.junie/workflows/local-coordination.md` come
before any Git or GitHub work.
