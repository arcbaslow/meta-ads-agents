"""Tests for the change-history correlation. All data here is synthetic."""

import contextlib
import io
import json
import random
import sys
from datetime import date, datetime, timedelta, timezone
from unittest import mock

import meta_changes
import meta_utils
import pytest

TODAY = date(2026, 9, 30)
PURCHASE = "offsite_conversion.fb_pixel_purchase"


def day(n):
    """ISO date n days before TODAY."""
    return (TODAY - timedelta(days=n)).isoformat()


def rows(adset_id, spend_by_days_ago, campaign_id="c1", purchases=0, ad_id=None):
    """Daily insights rows: {days_ago: spend}. 1000 impressions and 20 clicks a day."""
    out = []
    for days_ago, spend in spend_by_days_ago.items():
        row = {"campaign_id": campaign_id, "adset_id": adset_id, "date_start": day(days_ago),
               "date_stop": day(days_ago), "spend": str(spend), "impressions": "1000",
               "clicks": "20", "actions": [{"action_type": "link_click", "value": "20"}]}
        if purchases:
            row["actions"].append({"action_type": PURCHASE, "value": str(purchases)})
        if ad_id:
            row["ad_id"] = ad_id
        out.append(row)
    return out


def event(object_id, days_ago, event_type="update_ad_set_budget", hour=10, **extra):
    base = {"event_time": f"{day(days_ago)}T{hour:02d}:00:00+0000", "event_type": event_type,
            "translated_event_type": event_type.replace("_", " "), "object_id": object_id,
            "object_name": f"Entity {object_id}", "actor_name": "Buyer"}
    base.update(extra)
    return base


def run(activities, insight_rows, **overrides):
    options = {"level": "adset", "days": 14, "window": 3, "threshold": 30.0,
               "action_type": None, "today": TODAY, "timezone_name": "UTC"}
    options.update(overrides)
    return meta_changes.correlate(activities, insight_rows, **options)


def steady_then_half(adset_id="a1", change_days_ago=5):
    """100 a day before the change, 50 a day from the change on."""
    spend = {d: (100 if d > change_days_ago else 50) for d in range(1, 17)}
    return rows(adset_id, spend)


# --- grouping ----------------------------------------------------------------

def test_entries_for_one_object_on_one_day_become_one_change():
    groups = meta_changes.group_changes([
        event("a1", 5, "update_ad_set_budget", hour=11),
        event("a1", 5, "update_ad_set_bid_strategy", hour=9),
        event("a1", 4),
        event("a2", 5),
    ])
    assert [(g["date"], g["object_id"], len(g["events"])) for g in groups] == [
        (day(5), "a1", 2), (day(5), "a2", 1), (day(4), "a1", 1)]
    assert [e["event_type"] for e in groups[0]["events"]] == [
        "update_ad_set_bid_strategy", "update_ad_set_budget"]


def test_extra_data_json_is_parsed_and_other_text_is_kept():
    groups = meta_changes.group_changes([
        event("a1", 5, extra_data='{"old_value": 5000, "new_value": 2500}'),
        event("a1", 5, hour=12, extra_data="not json"),
    ])
    parsed = [e["extra_data"] for e in groups[0]["events"]]
    assert parsed == [{"old_value": 5000, "new_value": 2500}, "not json"]


def test_entries_without_an_object_or_time_are_ignored():
    assert meta_changes.group_changes([{"event_type": "x"}, {"object_id": "a1"}]) == []


def test_unreadable_event_time_is_skipped_not_fatal():
    groups = meta_changes.group_changes([
        {"object_id": "a1", "event_time": "sometime last week", "event_type": "x"},
        event("a1", 5),
    ])
    assert [g["date"] for g in groups] == [day(5)]


def test_unix_timestamp_event_time_is_read_as_a_utc_date():
    assert meta_changes.event_day(1790000000) == "2026-09-21"
    assert meta_changes.event_day("1790000000") == "2026-09-21"
    assert meta_changes.event_day("2026-09-21T23:59:59+0000") == "2026-09-21"
    assert meta_changes.event_day(None) is None


def test_group_name_does_not_depend_on_entry_order():
    renamed = [event("a1", 5, "update_ad_set_name", hour=9, object_name="Old name"),
               event("a1", 5, "update_ad_set_budget", hour=11, object_name="New name")]
    forward = meta_changes.group_changes(renamed)
    backward = meta_changes.group_changes(renamed[::-1])
    assert forward == backward


# --- before and after --------------------------------------------------------

def test_change_day_is_in_neither_window():
    result = run([event("a1", 5)], steady_then_half())
    change = result["changes"][0]
    assert change["before"]["spend"] == 300.0
    assert change["before"]["days"] == 3
    assert change["after"]["spend"] == 150.0
    assert change["after"]["days"] == 3
    assert change["change_pct"]["spend_per_day"] == -50.0


def test_shift_is_reported_with_its_largest_metric():
    result = run([event("a1", 5)], steady_then_half())
    assert result["summary"]["changes_followed_by_a_shift"] == 1
    shift = result["shifts"][0]
    assert shift["object_id"] == "a1"
    assert shift["metric"] in ("spend_per_day", "cpm")
    assert shift["change_pct"] == -50.0
    assert shift["events"] == ["update_ad_set_budget"]


def test_steady_performance_is_not_a_shift():
    result = run([event("a1", 5)], rows("a1", {d: 100 for d in range(1, 17)}))
    assert result["changes"][0]["shifted"] is False
    assert result["shifts"] == []


def test_threshold_is_configurable():
    spend = {d: (100 if d > 5 else 80) for d in range(1, 17)}
    assert run([event("a1", 5)], rows("a1", spend))["shifts"] == []
    assert len(run([event("a1", 5)], rows("a1", spend), threshold=15.0)["shifts"]) == 1


def test_recent_change_uses_the_complete_days_available():
    result = run([event("a1", 2)], rows("a1", {d: 100 for d in range(1, 17)}))
    assert result["changes"][0]["after"]["days"] == 1


def test_change_made_yesterday_has_no_after_window():
    result = run([event("a1", 1)], rows("a1", {d: 100 for d in range(1, 17)}))
    assert result["changes"] == []
    assert result["not_evaluated"] == [{
        "date": day(1), "object_id": "a1", "object_name": "Entity a1",
        "reason": "no complete day after the change yet"}]


def test_days_without_rows_count_as_zero_spend():
    spend = {d: 100 for d in range(6, 17)}
    result = run([event("a1", 5, "update_ad_set_run_status")], rows("a1", spend))
    change = result["changes"][0]
    assert change["after"]["spend_per_day"] == 0.0
    assert change["change_pct"]["spend_per_day"] == -100.0
    assert change["status_changed"] is True


def test_results_and_cpa_are_added_for_a_chosen_action_type():
    insight_rows = rows("a1", {d: 100 for d in range(6, 17)}, purchases=10) + \
        rows("a1", {d: 100 for d in range(1, 6)}, purchases=4)
    result = run([event("a1", 5)], insight_rows, action_type=PURCHASE)
    change = result["changes"][0]
    assert change["before"]["cpa"] == 10.0
    assert change["after"]["cpa"] == 25.0
    assert change["change_pct"]["cpa"] == 150.0
    assert result["shifts"][0]["metric"] == "cpa"


def test_cpa_is_absent_without_an_action_type():
    change = run([event("a1", 5)], steady_then_half())["changes"][0]
    assert "cpa" not in change["before"]
    assert "cpa" not in change["change_pct"]


# --- matching log entries to entities ---------------------------------------

def test_campaign_change_is_measured_on_all_its_ad_sets():
    insight_rows = steady_then_half("a1") + steady_then_half("a2")
    result = run([event("c1", 5, "update_campaign_budget")], insight_rows)
    change = result["changes"][0]
    assert change["level"] == "campaign"
    assert change["before"]["spend"] == 600.0
    assert change["after"]["spend"] == 300.0


def test_ad_change_needs_ad_level_rows():
    adset_rows = steady_then_half("a1")
    result = run([event("ad9", 5, "update_ad_creative")], adset_rows)
    assert result["changes"] == []
    assert result["unmatched_log_entries"][0]["object_id"] == "ad9"

    ad_rows = rows("a1", {d: (100 if d > 5 else 50) for d in range(1, 17)}, ad_id="ad9")
    result = run([event("ad9", 5, "update_ad_creative")], ad_rows, level="ad")
    assert result["changes"][0]["level"] == "ad"


def test_account_level_entries_are_listed_but_not_evaluated():
    result = run([event("act_1", 5, "ad_account_billing_charge")], steady_then_half())
    assert result["summary"]["unmatched_log_entries"] == 1
    assert result["changes"] == []


def test_other_changes_near_the_same_entity_are_counted():
    result = run([event("a1", 5), event("a1", 4, "update_ad_set_target_spec"), event("a1", 12)],
                 steady_then_half())
    by_date = {c["date"]: c["other_changes_in_window"] for c in result["changes"]}
    assert by_date == {day(5): 1, day(4): 1, day(12): 0}


# --- determinism -------------------------------------------------------------

def test_output_does_not_depend_on_input_order():
    activities = [event("a1", 5), event("a2", 6, "update_ad_set_bidding"),
                  event("a1", 9, "update_ad_set_target_spec"), event("c1", 5)]
    insight_rows = steady_then_half("a1") + steady_then_half("a2", change_days_ago=6)
    expected = json.dumps(run(activities, insight_rows), sort_keys=True)
    for seed in range(5):
        shuffled_a, shuffled_r = activities[:], insight_rows[:]
        random.Random(seed).shuffle(shuffled_a)
        random.Random(seed).shuffle(shuffled_r)
        assert json.dumps(run(shuffled_a, shuffled_r), sort_keys=True) == expected


def test_shifts_are_sorted_by_size():
    insight_rows = steady_then_half("a1") + \
        rows("a2", {d: (100 if d > 5 else 10) for d in range(1, 17)})
    result = run([event("a1", 5), event("a2", 5)], insight_rows)
    assert [s["object_id"] for s in result["shifts"]] == ["a2", "a1"]


# --- fetching ----------------------------------------------------------------

class FakeAccount:
    calls = []

    def __init__(self, *args, **kwargs):
        pass

    def api_get(self, fields):
        FakeAccount.calls.append(("metadata", fields))
        return {"timezone_name": "UTC"}

    def get_activities(self, fields=None, params=None):
        FakeAccount.calls.append(("activities", params))
        return [event("a1", 5)]

    def get_insights(self, fields=None, params=None):
        FakeAccount.calls.append(("insights", params, fields))
        first = TODAY - timedelta(days=5)
        return [{"campaign_id": "c1", "adset_id": "a1",
                 "date_start": (first + timedelta(days=offset)).isoformat(),
                 "spend": "50", "impressions": "1000", "clicks": "20"}
                for offset in range(-12, 5)]


def run_main(argv, as_of=datetime(2026, 9, 30, tzinfo=timezone.utc)):
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["meta_changes.py"] + argv), \
            mock.patch.dict("os.environ", {"META_ACCESS_TOKEN": "placeholder"}), \
            mock.patch("facebook_business.adobjects.adaccount.AdAccount", FakeAccount), \
            mock.patch.object(meta_utils, "init_api", return_value=None), \
            contextlib.redirect_stdout(out):
        meta_changes.main(as_of=as_of)
    return json.loads(out.getvalue())


def test_insights_reach_back_one_window_before_the_log():
    FakeAccount.calls = []
    run_main(["--account", "act_1", "--days", "14", "--window", "3"])
    activities = [c for c in FakeAccount.calls if c[0] == "activities"][0][1]
    insights = [c for c in FakeAccount.calls if c[0] == "insights"][0][1]
    today = TODAY
    assert activities["since"] == datetime(2026, 9, 16, tzinfo=timezone.utc).timestamp() - 1
    assert activities["until"] == datetime(2026, 9, 30, tzinfo=timezone.utc).timestamp()
    assert insights["time_range"]["since"] == (today - timedelta(days=17)).isoformat()
    assert insights["time_range"]["until"] == (today - timedelta(days=1)).isoformat()
    assert insights["time_increment"] == "1"


def test_ad_level_requests_the_ad_id():
    FakeAccount.calls = []
    run_main(["--account", "act_1", "--level", "ad"])
    fields = [c for c in FakeAccount.calls if c[0] == "insights"][0][2]
    assert "ad_id" in fields


def test_every_call_goes_through_the_cache():
    FakeAccount.calls = []
    first = run_main(["--account", "act_1"])
    second = run_main(["--account", "act_1"])
    assert len(FakeAccount.calls) == 3
    assert first == second
    assert first["account_id"] == "act_1"
    assert first["summary"]["changes"] == 1
    run_main(["--account", "act_1", "--no-cache"])
    assert len(FakeAccount.calls) == 6


def test_requested_activity_fields_exist_in_the_sdk():
    from facebook_business.adobjects.adactivity import AdActivity

    known = {v for k, v in vars(AdActivity.Field).items() if not k.startswith("_")}
    assert set(meta_changes.ACTIVITY_FIELDS) <= known


def test_equivalent_instants_exclude_the_kolkata_change_day():
    epoch = int(datetime(2026, 12, 23, 19, tzinfo=timezone.utc).timestamp())
    entries = [event("a1", 5, event_time=t) for t in (
        epoch, str(epoch), "2026-12-23T19:00Z", "2026-12-24T00:30:00+0530",
        "2026-12-23T11:00:00-08:00")]
    data = [{"adset_id": "a1", "date_start": f"2026-12-{day}", "spend": spend}
            for day, spend in enumerate([100, 100, 10, 100], 22)]
    options = {"today": date(2026, 12, 26), "window": 1}
    assert run(entries, data, **options)["shifts"][0]["change_pct"] == -90
    result = run(entries, data, timezone_name="Asia/Kolkata", **options)
    change, = result["changes"]
    assert change["date"] == "2026-12-24"
    assert len(change["events"]) == len(entries)
    assert change["change_pct"]["spend_per_day"] == 0
    assert result["shifts"] == []


@pytest.mark.parametrize("stamp", [None, "2026-09-25", "2026-09-25T09:00:00",
                                   "2026-09-25T12:00:00+0560", "9" * 100])
def test_unresolved_instant_preserves_evidence(stamp):
    entry = event("a1", 5, event_time=stamp)
    result = run([entry], steady_then_half())
    assert result["not_evaluated"][0]["raw"] == entry
    assert result["changes"] == result["shifts"] == []


@pytest.mark.parametrize("name", [None, "No/Such_Zone", "../UTC", 5.5])
def test_cli_unknown_zone_does_not_use_current_offset(name):
    with mock.patch.object(FakeAccount, "api_get", return_value={
            "timezone_name": name, "timezone_offset_hours_utc": 5.5}), \
            mock.patch.object(FakeAccount, "get_insights") as insights:
        result = run_main(["--account", "act_1"])
    insights.assert_not_called()
    assert result["period"]["until"] is None
    assert result["not_evaluated"][0]["raw"] == event("a1", 5)
    assert result["changes"] == result["shifts"] == []


def test_cli_local_midnight_invalidates_both_ranges():
    args = ["--account", "act_1", "--days", "2", "--window", "1", "--json"]
    entries = [event("a1", 5, event_time=f"2026-12-{d}T08:00:00Z") for d in (23, 24, 25)]
    data = [{"adset_id": "a1", "date_start": f"2026-12-{d}", "spend": 100}
            for d in (22, 23, 24, 25)]
    with mock.patch.object(FakeAccount, "api_get",
                           return_value={"timezone_name": "America/Los_Angeles"}) as metadata, \
            mock.patch.object(FakeAccount, "get_activities", return_value=entries) as log, \
            mock.patch.object(FakeAccount, "get_insights", return_value=data) as insights:
        first = run_main(args, datetime(2026, 12, 26, 2, tzinfo=timezone.utc))
        second = run_main(args, datetime(2026, 12, 26, 8, tzinfo=timezone.utc))
    metadata.assert_called_once_with(fields=["timezone_name"])
    assert log.call_count == insights.call_count == 2
    assert [call.kwargs["params"]["time_range"] for call in insights.call_args_list] == [
        {"since": "2026-12-22", "until": "2026-12-24"},
        {"since": "2026-12-23", "until": "2026-12-25"}]
    assert [r["period"]["until"] for r in (first, second)] == ["2026-12-24", "2026-12-25"]
    assert [[c["date"] for c in r["changes"]] for r in (first, second)] == [
        ["2026-12-23"], ["2026-12-24"]]
    assert [r["not_evaluated"][0]["date"] for r in (first, second)] == [
        "2026-12-24", "2026-12-25"]


@pytest.mark.parametrize("month,day_after,hours", [(3, 9, 23), (11, 2, 25)])
def test_cli_dst_uses_calendar_midnights(month, day_after, hours):
    with mock.patch.object(FakeAccount, "api_get",
                           return_value={"timezone_name": "America/Los_Angeles"}), \
            mock.patch.object(FakeAccount, "get_activities", return_value=[]) as log:
        run_main(["--account", "act_1", "--days", "1"],
                 datetime(2026, month, day_after, 12, tzinfo=timezone.utc))
    params = log.call_args.kwargs["params"]
    assert params["until"] - params["since"] - 1 == hours * 3600
