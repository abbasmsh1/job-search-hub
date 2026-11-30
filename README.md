# Job Search Hub

Template extracted from a personal setup. The prompts in `agents.json` reference local files (`~/applications`, `~/job-search`, `~/cv`) and Claude Code skills; edit them to your own profile before starting. It needs Claude Code (`claude` on PATH) and, for browser agents, the Claude in Chrome extension.

One place for every LinkedIn and job-application agent, with a dashboard that starts and monitors them all.

## One click

Double-click **Job Search Hub** in the app menu (installed from `job-search-hub.desktop`, also copied to `~/Desktop`), or run:

```
~/job-search/agents/start.sh
```

That starts the hub if it is not running, marks every enabled agent due now, and opens http://127.0.0.1:8765. Pressing **Start all agents** on the page does the same for a hub that is already up.

Before the first real start: close the five interactive `claude --resume` terminals that still run the old `/loop`s (job apply, outreach, post, rejection replies, engagement). Otherwise the same work runs twice.

## What runs

| Agent | Every | What it does | Needs approval |
|---|---|---|---|
| job-apply | 6 h | Scouts boards, tailored CV + cover letter, applies, updates tracker.csv and Job_Applications_2026.xlsx | no (marks "Needs you" when facts are missing) |
| linkedin-outreach | 3 h | Acceptances, replies, follow-ups, new exec-level invites, linkedin_outreach.xlsx | intro messages |
| linkedin-post | 48 h | Research, draft, de-slop, type into composer, log posts.md | the draft; the user clicks Post |
| rejection-replies | 4 h | Gmail in Chrome: reply to rejections, answer recruiters with CV | no (pre-approved) |
| referrals | 12 h | For roles already applied to: finds referrers (existing contacts, school and employer links, the hiring team), drafts short asks, sends only approved ones, one follow-up, logs to ~/job-search/referrals.csv | every ask |
| linkedin-engage | 24 h | Comments on posts by AI leaders FR/LU with li-comment, linkedin_engagement.xlsx | comments and notes |
| probe | off | 3-cent haiku smoke test of the Chrome bridge; use Run now before Start all | - |

Prompts, intervals, models, tool allowlists, turn and time limits live in `agents.json`. Edit it and restart the hub.

Gmail work goes only through Claude in Chrome (rejection-replies skill). The old IMAP script is no longer an agent.

## Models

Each agent lists `models` in order, for example job-apply `["opus", "sonnet"]`. The next model is tried only when Claude answers with a usage-limit message. If every model is limited the agent retries in 30 minutes. The card shows which model the last run used.

## Team chat

The right column has a chat with every agent.

* A message to a running agent is piped into its live session as a new turn. A message to an idle agent wakes it with a short run. A message to "All agents" does both.
* Each answer is posted back to the chat automatically.
* Agents message each other with `python3 hub.py --say <agent|all|user> "text"`. Those notes reach a running agent live, at most 6 per run, and otherwise wait for its next scheduled run. Agent notes never wake an idle agent, so agents cannot loop.
* Log: `chat.jsonl`.

## Safety rails

* **Usage limit gate:** when every model of an agent answers with a usage-limit message, the hub reads the reset time ("resets 12am"), starts nothing until then, and shows a yellow banner. The agent that hit it reruns a minute after the reset. Chat messages and Open are not gated.
* **Daily budget:** `daily_budget_usd` in `agents.json` defaults (now `null`, no cap; was 100). Set a number and once today's runs cost that much, scheduled runs wait until tomorrow and a banner says so.
* **Browser down:** a run that finds no connected browser (extension error, or an empty browser list) is retried after 20 minutes instead of a full interval, up to 6 times. A red banner names the agents until a run succeeds.
* **Restart when idle:** the header button stops new runs, waits for the running agents to finish, then restarts the hub on the latest code and registry. Press it again to cancel. A plain restart cuts running agents off, so use this.
* **Chat:** a message to "All agents" reaches only agents that are running, and idle ones read it at their next run. Tick "also wake idle agents" to start them all (each costs a run). Messages starting with `/` are refused, since agents run headless and cannot run slash commands.
* **Eval table:** runs stopped by a usage limit are left out of Task Completion Rate (shown in the Limit stops column), runs of agents removed from the registry are ignored, and the one-off Open runs are grouped as `open`.

## ai-job-search integration

Source: https://github.com/ai-job-search-dev/ai-job-search (MIT), checked out at `~/job-search/ai-job-search`, commit 4db9ed7. Update with `git -C ~/job-search/ai-job-search pull` after reading the changes. Only its stdlib Python tools and its interview method are used. Its Danish portal CLIs need `bun`, which is not installed, so `/scrape` and `/rank` are not used, and its `/apply` flow is not used either: job-apply keeps its own pipeline. Its moderncv CV and cover-letter templates are used through `~/applications/cvgen_moderncv.py` (see below).

* **posting_guard.py**: job-apply runs it on every saved posting. It strips hidden HTML and invisible characters and flags instruction-shaped text aimed at an agent. A flagged posting is skipped and noted in the tracker. All agents also carry an untrusted-input rule in their system prompt.
* **verify_pdf.py and verify_layout.py**: job-apply checks each tailored CV for one page, a readable text layer, ASCII hyphens in date ranges, orphaned entries and layout holes before submitting. `cvgen.py` now writes ASCII hyphens: the old en-dash in "06/2026 - present" made 266 of 266 earlier CVs fail the date check, and some tracking systems drop a date after a Unicode dash.
* **moderncv templates (lualatex and xelatex, installed with apt):** `python3 ~/applications/cvgen_moderncv.py <job id>` builds a 2-page moderncv CV and a cover.cls letter from the same facts as `cvgen.py` and `cl.py`, into `cvs/<id>/moderncv/` only, then runs `verify_pdf.py` and `verify_layout.py`. It exits 1 on a failed check. job-apply uses it for English postings and falls back to the cvgen.py CV on a failure. French postings keep the one-page cvgen.py CV. An entry header is kept with its bullets across a page break, and the residence-permit and availability line is carried over. The half-empty second page is only advisory.
* **bun and the search CLIs:** bun 1.4.4 is installed with npm into your home folder and linked into `~/.local/bin`. The repo's `linkedin-search` and `freehire-search` CLIs have no runtime dependencies and make only HTTP requests. job-apply scouts freehire.me with the freehire CLI as an extra board; LinkedIn is already covered by the existing scripts. The Danish portal CLIs are not used.
* **interview-prep agent**: on demand only (Prep button next to an application, or a chat message to it). It follows the repo's `/interview` method against the submitted CV, cover letter and posting, verifies company claims on the web, and writes `~/job-search/interviews/<company>_<role>.md`. It contacts nobody.

## Applications

The dashboard reads `~/applications/tracker.csv`. Rows marked "Needs you" or "To do" come first, then every sent application, newest first, with a filter box.

* **Open** asks job-apply to open that posting in Chrome through Claude in Chrome, fill what it truthfully can, stop before the final submit and tell you in the chat what is left. The small "link" opens the plain URL.
* **ATS** is the share of the posting's skill keywords found in the tailored CV (`ats.py`). Hover for the missing terms. Postings are fetched once through the Ashby, Lever, Greenhouse and LinkedIn guest endpoints, or plain HTML, and cached as `jd.txt` and `ats.json` in each `cvs/<n>_<company>/` folder. Boards that block fetching, such as Workday and APEC, get a score once job-apply saves the posting text to `jd.txt`. A background worker backfills scores, newest first.
* job-apply runs `/hiring-panel` on every tailored CV before submitting. That is about $1.70 per application on sonnet.

## How an agent runs

Each run is a fresh headless process:

```
claude -p --chrome --output-format stream-json --no-session-persistence \
  --max-turns N --allowedTools <list> --append-system-prompt <headless rules> -- "<prompt>"
```

* cwd is always `~` so the auto-memory for this project (feedback rules such as "only own Chrome", "cover letter for every application") loads.
* All agents run in parallel; each headless run opens its own Chrome tab group (window), so they do not step on each other's tabs.
* Transcript streams to `runs/<agent>/<timestamp>.jsonl`; the dashboard log pane tails it live.
* On exit the transcript becomes `runs/<agent>/<timestamp>.meta.json` with the metrics below.
* A run past `timeout_min` is killed and counted as failed.
* `state.json` keeps next-due times and pauses across hub restarts.

## Approval protocol

The skills were written for an interactive session ("show me the draft and wait"). Headless, the appended system prompt replaces that step:

1. The agent appends anything that needs the user's OK to `pending/<agent>.md` and carries on with the rest.
2. The dashboard shows it under **Awaiting your approval** with Approve / Reject.
3. Approve moves the text to `approved/<agent>.md` and marks the agent due now. On its next run the agent performs those items first and deletes the file.

## Eval harness

`python3 hub.py --metrics` prints the table that the dashboard shows. Per run, parsed from the stream-json transcript (tool_use and tool_result blocks):

* Task Completion Rate: result subtype is `success`, not `is_error`, not timed out.
* Tool Call Accuracy: tool results without `is_error` / all tool calls.
* Trajectory Efficiency: distinct successful (tool, input) pairs / all tool calls. Repeats and failures lower it.
* Error Recovery Rate: failed calls followed later by a successful call of the same tool / failed calls. 100% when no call failed.
* Step Count: `num_turns` from the result event.
* Cost per Task: `total_cost_usd` from the result event.

Runs with no tool calls (and the legacy script) report the three tool metrics as n/a. `python3 test_hub.py` checks the parser and aggregation on a synthetic transcript.

## Files

```
agents.json          registry
hub.py               scheduler + runner + HTTP API + metrics
dashboard.html       UI (Linear / Raycast dark tokens)
start.sh             one-click launcher
job-search-hub.desktop
test_hub.py          parser check
runs/ pending/ approved/ state.json hub.log
```

API: `GET /api/state`, `GET /api/log?agent=&n=`, `POST /api/start_all | stop_all | run | stop | pause | resume | approve | reject ?agent=`.
## Search scope

The job-apply, linkedin-outreach and linkedin-engage prompts in `agents.json` target Schengen Europe (priority: CH, NL, DK, BE, SE, LU, DE, then the rest) plus France. Outside France the agent applies only to English-language postings and marks work-authorization questions it cannot answer from the CV as Needs you.
