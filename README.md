# pr-tracker

Keeps track of your pull requests and issues in other people's GitHub repositories. There is a
[web page](https://pr-tracker-bice.vercel.app) and a command-line tool.

![The overview: pull requests that need you, those that wait on others, the next badge and the latest news](docs/overview.png)

## What the web page answers

Enter a GitHub username, and see:

- **What needs you.** Every open pull request and issue with the person or check it waits on, the next step, and for how many
  days. If a failing check has nothing to do with you, set the pull request aside until something about it changes.
- **What is new.** Comments, reviews and merges since your last visit are marked. Each pull request opens on the page, with
  its conversation, checks and changed files.
- **What a repository asks for.** The rules in its contributing guide and pull request form (open an issue first, tests, use of
  AI tools, ...), how fast it merges work from outside, and what is being worked on now. This works for any public repository.
- **Which badge comes next.** The GitHub achievements on the profile, how far away the next ones are, and what to do for them.
  A small form makes the `Co-authored-by` line that shared work needs.

There is no login. The page only shows public data. What it remembers (your name, your last visit, what you set aside) stays
in your browser.

## In the terminal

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

### Install and run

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

Some details are easy to get wrong:

- **"All checks passed" can mean that no test has run.** Workflows from a new contributor wait for a maintainer's
  approval, and GitHub's combined check status leaves them out. The tool looks at the check suites as well and
  shows `needs approval`.
- **A red check isn't always a problem.** If a repository says which checks it requires, a failure of the others doesn't
  count. Many repositories don't say it, so the web page names the failing check and lets you decide.
- **Bots don't count as feedback.** A coverage comment after your last push doesn't mean that somebody wants an answer.
- **Some repositories limit the number of open pull requests per person.** GitHub's API doesn't tell the limit, so the ones
  I ran into are written down in `rules.py`. A draft that can't be opened because of the limit doesn't wait on you.

For an open issue, which only the web page shows, the rules are:

| Situation | Waiting on | Next step |
|---|---|---|
| Someone commented after your last comment or pull request for it | you | answer them |
| You opened a pull request that closes it | the pull request | nothing |
| Someone else did | the pull request | try the change |
| It is assigned | the assignee | nothing, unless that is you |
| Anything else | maintainer | reply |

## Limits

- It looks at the latest 30 comments, 30 reviews and 30 review threads of each pull request.
- The web page looks at the 25 open pull requests and 25 open issues that were updated last, and the latest 200 merged pull
  requests.
- It can't tell a question from a "thank you", so any new comment by a person counts as waiting on you.
- GitHub search returns at most 1,000 results, so the merged count stops there.
- The rules of a repository are found by looking for typical sentences. Some are missed, so read the guide as well.
- GitHub's API doesn't include achievements, so they are read from the public profile page. GitHub doesn't publish what they
  need either; the numbers are the ones that people have worked out.
- GitHub also counts private work for achievements, but the web page can't see it. If a badge proves more than the public
  numbers, the page says "at least".
- Shared work is looked up in the latest 100 merged pull requests of a user, and in the latest 100 of other people that the
  user reviewed, commented on or was mentioned in.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
```

The page is a React app in `web/`. Its data comes from `api/report.py`, a small function around the same Python package.
To run both, start each in its own terminal:

```bash
python api/report.py                  # the API on port 8000
npm --prefix web ci && npm --prefix web run dev
```

## Deployment

The repository is set up for [Vercel](https://vercel.com): import it and add one environment variable, `GITHUB_TOKEN`.
A fine-grained token with read-only access to public repositories is enough. It stays on the server, and good answers
are cached for a few minutes.
