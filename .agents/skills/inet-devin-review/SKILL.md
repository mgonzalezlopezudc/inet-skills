---
name: inet-devin-review
description: Read and summarize findings directly in Devin Review for a GitHub pull request. Use with a PR URL, an owner/repo#number reference, or a Devin Review link when the user asks what Devin found or what remains open, including without an API key.
---

# Read Devin Review findings

## Open the existing review

Use the supplied Devin Review link or construct `https://app.devin.ai/review/OWNER/REPO/pull/NUMBER` from the GitHub PR. Use a JavaScript-capable browser. A public PR can be read signed out. A private PR requires an authorized Devin session. [Opening a Devin review](https://docs.devin.ai/work-with-devin/devin-review#other-ways-to-open-a-review)

A plain fetch typically returns only the application shell. When browser automation packages are unavailable, start `geckodriver --host 127.0.0.1 --port 0` and use its logged address from Python's `urllib.request`. Create the Firefox session with `POST /session` and the `-headless` argument in `moz:firefoxOptions`. End it with `DELETE /session/<id>`.

## Read findings in Devin

In the **Info** sidebar, expand the relevant **Bugs**, **Flags**, and **Vulnerabilities** groups. A zero count can hide resolved findings. Read the finding details and resolution notes in Devin. If access or review status blocks the lookup, report the displayed state. [Reading a review](https://docs.devin.ai/work-with-devin/devin-review#reading-a-review) · [Finding statuses](https://docs.devin.ai/work-with-devin/devin-review#resolving-findings)

Use the review history or stale-review banner to identify the reviewed commit. For a current assessment, compare it with the PR head and cite any diff that addresses a displayed open finding. [Review history](https://docs.devin.ai/work-with-devin/devin-review#navigate-changes-and-review-history)

## Report what Devin found

Report open findings and relevant resolved findings with Devin's displayed status, issue, location, and link. State the reviewed SHA when known if Devin is behind the PR head.
