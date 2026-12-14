# Meta Ads Delivery Diagnosis

**Usage:** `/meta-ads delivery <account-id> [--days N]` or "Why is this ad set not spending?"

## Process

1. Verify auth: `python scripts/meta_auth.py --check`
2. Spawn `meta-delivery` agent with the account ID
3. Agent runs `python scripts/meta_delivery.py --account <id> --days 7 --json` and explains the findings
4. Present blocked and stalled ad sets first, then caps, learning status and budgets
5. List the checks that could not be evaluated, with the reason

## Default Parameters
- Date range: last 7 complete days, ending yesterday
- `--underspend-threshold 0.5`: flag spend below half of the daily budget
- `--learning-events 50`: optimisation events per week needed to leave the learning phase. Replaced per ad set by the threshold Meta returns in `learning_stage_info`, when it returns one.

## What it does not do

It reads settings and insights. It does not change a bid, a budget or a status. To act on a finding, use Ads Manager or Meta's own Ads MCP server.
