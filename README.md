# pr-tracker

Shows your pull requests in other people's GitHub repositories, and who each one is waiting on.

```
$ pr-tracker
Merged: 10
    6  zauberzeug/nicegui
    3  PrefectHQ/prefect
    1  clipy-recorder/clipy

Open: 4
  Pull request             Checks          Waiting on  Next step                                    Days
  -----------------------  --------------  ----------  -------------------------------------------  ----
  PrefectHQ/prefect#24309  pass            maintainer  review (desertaxle, zzstoatzz, chrisguidry)  9
  frappe/insights#1675     needs approval  maintainer  approve the CI run                           7
  rq/rq#2626               pass            maintainer  review again (selwin)                        2
  PrefectHQ/prefect#24307  pass            maintainer  review (desertaxle, zzstoatzz, chrisguidry)  2
```

It uses GitHub's GraphQL API and has no dependencies besides Python 3.10 or later.

## Install and run

```bash
pip install git+https://github.com/Krish231204/pr-tracker
pr-tracker
```

It reads a token from `GITHUB_TOKEN` or `GH_TOKEN`. If neither is set, it uses the one from the
[GitHub CLI](https://cli.github.com/) (`gh auth login`). The tool only reads data, and only talks to `api.github.com`.

| Option | Meaning |
|---|---|
| `--user LOGIN` | Look up someone else instead of the owner of the token |
| `--exclude OWNER/REPO` | Leave out a repository; can be given more than once |
| `--format text\|markdown\|json` | Output format, `text` by default |

## How it decides

The first rule that fits wins:

| Situation | Waiting on | Next step |
|---|---|---|
| Merge conflict | you | resolve the merge conflict |
| A check failed | you | fix the failing checks |
| Someone commented or reviewed after your last comment or push | you | answer them |
| The pull request is a draft | you | mark it ready for review |
| Workflows wait for approval | maintainer | approve the CI run |
| Checks are still running | CI | finish the checks |
| Approved | maintainer | merge it |
| Anything else | maintainer | review, or review again |

Two details are easy to get wrong:

- **"All checks passed" can mean that no test has run.** Workflows from a new contributor wait for a maintainer's
  approval, and GitHub's combined check status leaves them out. The tool looks at the check suites as well and
  shows `needs approval`.
- **Bots don't count as feedback.** A coverage comment after your last push doesn't mean that somebody wants an answer.

## Limits

- It looks at the latest 30 comments, 30 reviews and 30 review threads of each pull request.
- It can't tell a question from a "thank you", so any new comment by a person counts as waiting on you.
- GitHub search returns at most 1,000 results, so the merged count stops there.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
```
