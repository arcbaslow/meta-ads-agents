# Meta Ads Budget Analysis

**Usage:** `/meta-ads budget <account-id> [--days N]` or "Should I increase my budget?"

## Process

1. Verify auth: `python scripts/meta_auth.py --check`
2. Spawn `meta-budget` agent with the account ID
3. Agent analyzes budget utilization, allocation, and scaling readiness
4. Present recommendations for budget optimization
