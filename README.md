<p align="center">
  <img src="assets/hero.jpg" alt="Meta Ads Agents: robot curators examine a gallery wall of ad frames, checking a faded one with a magnifier and thermometer while another carries in a fresh frame." width="100%">
</p>

# Meta Ads Agents

Campaign performance, creative fatigue and event health.

[![Tests](https://github.com/arcbaslow/meta-ads-agents/actions/workflows/tests.yml/badge.svg)](https://github.com/arcbaslow/meta-ads-agents/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/arcbaslow/meta-ads-agents?color=7c3aed&label=release)](https://github.com/arcbaslow/meta-ads-agents/releases)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-7c3aed?logo=python&logoColor=white)](#installation)
[![MIT license](https://img.shields.io/badge/license-MIT-475569)](LICENSE)

[Quick start](#quick-start) | [Example output](#example-output) | [Agent workflow](#agent-workflow) | [Tests](#tests) | [Releases](#releases) | [Contributing](CONTRIBUTING.md)

A Python toolkit for Facebook and Instagram advertising analysis. It reads Marketing API data, works out why ad sets stall, what changed before a metric moved and which creatives are wearing out, and combines specialist findings into reports through the `/meta-ads` agent workflow.

## What you can do

| Area | Included capabilities |
| --- | --- |
| Performance | Spend, purchases, revenue, ROAS, CPA, CTR and frequency at campaign, ad-set and ad level |
| Creative | Creative metadata, metrics, and per-ad fatigue scored from frequency, CTR change and CPM drift over the period |
| Audiences | Age, gender, geography, device and placement breakdowns |
| Measurement | Pixel health, browser and Conversions API coverage per event, and conversion-funnel checks |
| Budget | Agent analysis of utilization, pacing and bid-strategy fit |
| Change history | Activity log lined up with each entity's metrics before and after a change |
| Delivery | Stalled ad sets: caps below the account's real CPA, learning phase status, budgets too small for the optimisation event |
| Reports | Markdown, HTML, PDF, CSV tables and period comparisons |

The adapters retrieve data and compute the delivery, change history and fatigue checks; specialist agents interpret the results. The complete audit is an agent skill, not a standalone `meta_audit.py` command. The adapters only read; account changes go through the gated MCP tools in `scripts/meta_mcp.py` ([docs/WRITES.md](docs/WRITES.md)).

## Next to Meta's Ads MCP server

Meta ships its own [Ads MCP server](https://developers.facebook.com/documentation/ads-commerce/ads-ai-connectors/ads-mcp-server/ads-mcp-server-overview). It lists accounts and entities, runs insights queries, reads the activity log and datasets, offers benchmarks and anomaly signals, and creates and changes campaigns. This toolkit does not rebuild that. It covers the analysis the server leaves to the person running the account:

| Question | Official server | This toolkit |
| --- | --- | --- |
| Why is this ad set not spending? | Returns the raw bid, budget and learning fields | `meta_delivery.py` compares them with the account's real cost per result |
| What changed before this dropped? | Activity log and insights are separate tools | `meta_changes.py` lines each change up with the metrics before and after |
| Which creatives are wearing out? | Frequency and CTR series, no score | `meta_creatives.py --fatigue` scores each ad |
| How do conversions differ by attribution window? | No window parameter | `meta_insights.py --attribution` |
| Can I get a report file, or diff two runs? | Conversational output | Markdown, HTML, PDF and CSV reports; sorted, stable JSON |

Since 2026-11-26 an MCP host can also register `meta_mcp.py`: `list_profiles`, and `plan_changes` / `apply_changes`, which create PAUSED campaigns, ad sets, creatives and ads, edit one field or pause, validated with `validate_only` and applied once with a token after the host's gate. A plan with new media uploads it to the account's media library, also after the gate. Activation stays in Ads Manager. The full comparison, with sources, is in the [roadmap](docs/ROADMAP.md).

## Installation

Requires **Python 3.10+**, a Meta app and access to the ad account. See [docs/SETUP.md](docs/SETUP.md) for app setup and permissions.

```bash
git clone https://github.com/arcbaslow/meta-ads-agents.git
cd meta-ads-agents
python -m venv .venv
```

Activate with `source .venv/bin/activate` on macOS/Linux or `.venv\Scripts\Activate.ps1` in Windows PowerShell, then:

```bash
python -m pip install -e ".[dev]"
```

Run the adapters from the cloned repository. The project is distributed as an agent toolkit; the source tree includes the scripts, reference material and skill definitions needed for that workflow.

## Quick start

Configure credentials using the OAuth browser flow:

```bash
python scripts/meta_auth.py --oauth --app-id YOUR_APP_ID --app-secret YOUR_APP_SECRET
python scripts/meta_auth.py --check
python scripts/meta_auth.py --accounts
```

The callback listens on `localhost:8477`. For environments where that flow is unavailable, use the manual configuration path documented in [setup](docs/SETUP.md). Credentials are stored locally in `~/.claude/meta-ads-credentials.json`; never commit that file.

To run without a credentials file, for example in CI or on a schedule, set `META_ACCESS_TOKEN`. When it is set the adapters use it and do not read the file.

Replace the example account ID with one returned by `--accounts`:

```bash
python scripts/meta_insights.py --account act_123456789 --days 30
python scripts/meta_creatives.py --account act_123456789 --with-metrics
python scripts/meta_events.py --account act_123456789 --health-check
```

Both `123456789` and `act_123456789` are accepted and normalized to `act_123456789`. Data adapters print JSON to stdout.

## Example output

![Meta Ads report generated from the bundled synthetic account fixture](assets/screenshot.png)

This screenshot shows the actual Markdown report rendered for documentation, with **synthetic campaign data**. Reproduce it without a Meta account:

```bash
python scripts/meta_report.py --input examples/demo/account.json --format md --output report.md
python scripts/meta_report.py --input examples/demo/account.json --format html --output report.html
```

Read the [generated report](examples/demo/report.md) or inspect the [report input](examples/demo/account.json). The report input is an assembled report object, not the raw response from `meta_insights.py`.

## Agent workflow

With the repository's [plugin](.claude-plugin/plugin.json) and [skills](skills/) loaded, the [router](skills/meta-ads/SKILL.md) provides:

```text
/meta-ads audit act_123456789
/meta-ads performance act_123456789
/meta-ads creative act_123456789
/meta-ads audience act_123456789
/meta-ads events act_123456789
/meta-ads budget act_123456789
/meta-ads delivery act_123456789
/meta-ads changes act_123456789
```

The audit skill distributes work across the specialists in [agents/](agents/), then combines their findings:

```mermaid
flowchart LR
  A["meta_auth.py --check"] --> B["Account structure<br/>meta_campaigns.py<br/>--fetch-all"]
  B --> C["7 specialists in parallel<br/>performance, creative, audience, events,<br/>budget, account, delivery"]
  B -. "sales, leads or app objectives" .-> D["Attribution specialist"]
  C --> E["Prioritized action plan<br/>Critical, High, Medium, Low"]
  D --> E
  E -. "/meta-ads report" .-> F["Markdown, HTML, PDF or CSV"]
  classDef step fill:#f3edfd,stroke:#7c3aed,color:#17202a
  class A,B,C,D,E,F step
```

Each specialist fetches its own data through the Python adapters. The attribution specialist joins only when the account has conversion-optimized campaigns. Other agent runtimes can follow [AGENTS.md](AGENTS.md) and run the underlying adapters directly.

## Reports and comparisons

```bash
python scripts/meta_insights.py --account act_123456789 --level adset --breakdown age --days 30
python scripts/meta_report.py --input examples/demo/account.json --format pdf --output report.pdf
python scripts/meta_report.py --input examples/demo/account.json --format csv --output csv-output
python scripts/meta_report.py --input current.json --compare previous.json --format md --output comparison.md
```

Campaign queries typically use 30 days; event checks use 7. Inspect the adapter's `--help` for overrides. Benchmark reference files in [skills/meta-ads/references/](skills/meta-ads/references/) support interpretation; they are bundled reference material, not continuously updated market data.

### Creative fatigue

```bash
python scripts/meta_creatives.py --account act_123456789 --fatigue --days 14
```

Compares each ad's CTR and CPM in the second half of the period with the first half, reads its frequency for the period, and labels it `fatigued`, `near_fatigue` or `ok` with a rotation recommendation. Ads with fewer than `--min-impressions` (default 1000) in either half are listed as not scored.

### Delivery diagnosis

```bash
python scripts/meta_delivery.py --account act_123456789 --days 7
```

Lists active ad sets that Meta reports an issue on, that served nothing, or that underspend, and checks three causes: a bid or cost cap below the account's cost per optimisation event, learning limited status, and a weekly budget that buys fewer events than the learning phase needs. Findings are sorted and carry their evidence, so two runs on the same data produce the same output. Checks that cannot run are listed under `not_evaluated` with the reason.

### Change history

```bash
python scripts/meta_changes.py --account act_123456789 --days 14 --window 3
python scripts/meta_changes.py --account act_123456789 --level ad --action-type offsite_conversion.fb_pixel_purchase
```

Reads the ad account activity log and daily insights, and for every change to a campaign, ad set or ad compares spend per day, CPM and CTR (and CPA, when an action type is given) over the days before and after it. Changes followed by a move of 30% or more are listed first. This is a before and after comparison: it shows what moved together, not what caused it.

The report uses the ad account’s `timezone_name` to group edits and compare closed calendar days through yesterday. Insights retain their original daily labels. The edit day is excluded. Conversions can still arrive after a day closes. Entries with unreadable or offset-free timestamps appear as raw evidence in `not_evaluated`. If the named zone is unavailable, the report retrieves a wider UTC activity range, leaves period dates null and skips comparisons. The `tzdata` dependency supplies zone rules on Windows and other systems without a system database.

### Caching and API behavior

Responses use a 15-minute JSON cache under the OS temporary directory, in `claude-meta-ads/`. Pass `--no-cache` to refresh a query. Retryable rate-limit errors and network failures use exponential backoff.

The adapters call Marketing API v26.0, set in `scripts/meta_utils.py`. Field availability still depends on the account and its permissions.

A failed call exits with code 1 and prints a JSON error with an `error_kind`: `auth` (expired or revoked token), `rate_limit` (with `retry_after_minutes` when Meta reports it), `too_much_data`, `network` or `api`. Access tokens are removed from error text before it is printed, logged or cached.

Fatigue, event-health and change-history signals are heuristics to investigate, not proof of a cause.

## Tests

```bash
python -m ruff check scripts/
python -m pytest scripts/ -q
```

The fixture-based suite requires no Meta account and covers auth and OAuth state validation, cache behavior, campaign and audience queries, creative scoring and fatigue, event health, delivery diagnosis, change history, the gated write tools against a fake Graph API, report formats, error output without tokens, agent-command parsing and version consistency. It also checks every field the adapters request against the installed SDK's field lists. CI runs Python 3.10–3.13. See the [release verification](docs/VERIFICATION.md).

## Repository map

| Path | Purpose |
| --- | --- |
| [scripts/](scripts/) | Marketing API adapters, reports and tests |
| [agents/](agents/) | Performance, creative, audience, events, budget, account, delivery, change history and attribution specialists |
| [skills/](skills/) | `/meta-ads` commands and analysis reference material |
| [examples/demo/](examples/demo/) | Synthetic report input and generated Markdown |
| [docs/](docs/) | App setup, releases, verification and the [roadmap](docs/ROADMAP.md) |

## Releases

**[v1.1.0](https://github.com/arcbaslow/meta-ads-agents/releases/tag/v1.1.0)** - see the [release notes](docs/RELEASE_NOTES.md) for this release and the [changelog](CHANGELOG.md) for project history.

GitHub Releases include downloadable artifacts and checksums. Package-registry publication is a separate, opt-in workflow; a GitHub release does not imply that the same version is available on PyPI or npm. Maintainers can follow the [release guide](docs/RELEASING.md).

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), run the checks above, and include a minimal reproduction for bugs. Report vulnerabilities through [SECURITY.md](SECURITY.md).

## Related tools

| Project | Use it for |
| --- | --- |
| [Google Ads Agents](https://github.com/arcbaslow/google-ads-agents) | Paid media audits, tracking checks and reviewed changes. |
| [Google Analytics Agent](https://github.com/arcbaslow/google-analytics-agent) | GA4 data quality, funnels and property management. |
| [Search Console Agent](https://github.com/arcbaslow/google-search-console-agent) | Search performance, indexing and page experience. |
| [GTM Diff](https://github.com/arcbaslow/gtm-diff) | Review the changes in your Google Tag Manager exports. |
| [Figma Taxonomy Gen](https://github.com/arcbaslow/figma-taxonomy-gen) | Turn interactive designs into a reviewable tracking plan. |

Maintained by [Good Labs](https://goodlabs.kz) - measurement implementation, tracking plans and analytics audits.

## License

[MIT](LICENSE) © Dilshat Rakhimov. This is an independent project; it is not an official product of the platform vendors.
