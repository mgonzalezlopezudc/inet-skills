---
name: inet-devin-review
description: Read and summarize findings directly in Devin Review for a GitHub pull request. Use with a PR URL, an owner/repo#number reference, or a Devin Review link when the user asks what Devin found or what remains open, including without an API key.
---

# Read Devin Review findings

## Open the existing review

Use the supplied Devin Review link or construct `https://app.devin.ai/review/OWNER/REPO/pull/NUMBER` from the GitHub PR. Use a JavaScript-capable browser; prefer the runner's built-in browser tool or subagent (such as Antigravity's `browser` subagent) when available. A public PR can be read signed out. A private PR requires an authorized Devin session. [Opening a Devin review](https://docs.devin.ai/work-with-devin/devin-review#other-ways-to-open-a-review)

A plain fetch usually returns the application shell. For a local WebDriver session without Selenium, use `geckodriver --host 127.0.0.1 --port 0 --log info` and its logged address. With Snap Firefox, add `--profile-root "$profile_root"` from the first invocation. Create that directory with `mktemp -d "$HOME/snap/firefox/common/devin-review.XXXXXX"` so both the driver and browser can access it.

Create a session with `POST /session` and `-headless` in `moz:firefoxOptions`. End it with `DELETE /session/<id>`. If Snap blocks termination from the calling shell, stop the driver started for this review with `snap run --shell firefox.geckodriver -c 'kill -TERM "$1"' sh "$driver_pid"`.

## Read findings in Devin

In the **Info** sidebar, expand the relevant **Bugs**, **Flags**, and **Vulnerabilities** groups. A zero count can hide resolved findings. Read the finding details and resolution notes in Devin. If access or review status blocks the lookup, report the displayed state. [Reading a review](https://docs.devin.ai/work-with-devin/devin-review#reading-a-review) · [Finding statuses](https://docs.devin.ai/work-with-devin/devin-review#resolving-findings)

Use the review history or stale-review banner to identify the reviewed commit. For a current assessment, compare it with the PR head and cite any diff that addresses a displayed open finding. [Review history](https://docs.devin.ai/work-with-devin/devin-review#navigate-changes-and-review-history)
