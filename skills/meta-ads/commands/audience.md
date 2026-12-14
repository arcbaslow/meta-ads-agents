# Meta Ads Audience Analysis

**Usage:** `/meta-ads audience <account-id> [--days N]` or "Which audiences convert best?"

## Process

1. Verify auth: `python scripts/meta_auth.py --check`
2. Spawn `meta-audience` agent with the account ID
3. Agent analyzes targeting, demographics, placements, and overlap
4. Present audience insights with optimization recommendations
5. Offer report generation
