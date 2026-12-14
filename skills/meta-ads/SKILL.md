---
name: meta-ads
description: "Meta Ads analysis for Facebook and Instagram campaigns. Full account audits, campaign performance, creative fatigue detection, audience insights, Pixel/CAPI tracking health, budget optimization, attribution modeling, and PDF/HTML reporting. Multi-account support. Triggers on: meta ads, facebook ads, instagram ads, campaign analysis, ad performance, ROAS, creative fatigue, pixel, CAPI, ad set not spending, learning phase, meta ads change history, budget scaling, bid strategy, cost cap, bid cap, audience overlap."
user-invokable: true
argument-hint: "[command] [account-id] [options]"
license: MIT
metadata:
  author: arcbaslow
  version: "1.0.0"
  category: meta-ads
---

# Meta Ads: Campaign Analysis Skill

**Invocation:** `/meta-ads $1 $2` where `$1` is the command and `$2` is the account ID or argument.

**Scripts:** Located at the plugin root `scripts/` directory.

Multi-agent Meta Ads analysis covering campaign performance, creative fatigue,
audience targeting, Pixel/CAPI events, budget optimization, and attribution modeling.
Supports multiple ad accounts.

## Commands

`commands/…` means: read that file in this skill's directory and follow it. Load only the one you need.

| Command | What it does | How |
|---------|--------------|-----|
| `audit <account-id>` | Full account audit with parallel agent delegation | `commands/audit.md` |
| `performance <account-id>` | Campaign performance analysis (spend, ROAS, CPA, CTR) | `commands/performance.md` |
| `creative <account-id>` | Creative analysis with fatigue detection | `commands/creative.md` |
| `audience <account-id>` | Audience targeting and demographic insights | `commands/audience.md` |
| `events <account-id>` | Pixel/CAPI health and conversion funnel | `commands/events.md` |
| `budget <account-id>` | Budget utilization and scaling opportunities | `commands/budget.md` |
| `delivery <account-id>` | Why ad sets are not spending: caps, learning phase, budget | `commands/delivery.md` |
| `changes <account-id>` | Change history lined up with performance before and after | `commands/changes.md` |
| `report <account-id>` | Generate PDF/HTML report | `commands/report.md` |
| `auth` | Set up authentication (OAuth or manual token) | `python scripts/meta_auth.py --oauth` or `--configure` |
| `accounts` | List accessible ad accounts | `python scripts/meta_auth.py --accounts` |

For a question without a command, pick the row that answers it: "how are my campaigns doing" is
`performance`, "is my pixel working" is `events`, "run a full analysis" is `audit`.

## Authentication

Before any analysis command, verify auth:
```bash
python scripts/meta_auth.py --check
```

If auth fails, guide user through setup:
1. `python scripts/meta_auth.py --oauth --app-id <id> --app-secret <secret>` (recommended)
2. `python scripts/meta_auth.py --configure --app-id <id> --app-secret <secret> --access-token <token>` (manual)

## Multi-Account

If user has multiple accounts configured, prompt which account to analyze.
Show: `python scripts/meta_auth.py --accounts`

## Reference Files

Load on-demand as needed (do NOT load all at startup):
- `references/meta-api-limits.md`: Rate limit tiers and backoff strategy
- `references/benchmarks.md`: Industry average CTR, CPA, ROAS by vertical
- `references/campaign-objectives.md`: ODAX objectives and optimization events

## Date Ranges

Default date ranges per analysis type:
- Performance, creative, audience, budget, account: **30 days**
- Events/tracking: **7 days**
- Override with `--days N` on any command

## After Analysis

After any analysis command completes, offer:
- "Generate a PDF report? Use `/meta-ads report <account-id>`"
- "Run a full audit? Use `/meta-ads audit <account-id>`"
