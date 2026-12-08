"""Build two monthly cost report snapshots (Aug and Sep 2026) by control account,
from the sample project data, with a few seeded issues for the Report Check to find.
Writes data/cost_report_2026-08.csv and data/cost_report_2026-09.csv. SAMPLE DATA ONLY."""
import pandas as pd

ACCOUNTS = {
    "1.1": [("01", "Pier labor", .45), ("02", "Drill rigs and equipment", .25), ("03", "Rebar cages", .15), ("04", "Pier concrete", .15)],
    "1.2": [("01", "Excavation labor", .40), ("02", "Earthmoving equipment", .35), ("03", "Dewatering", .10), ("04", "Imported fill", .15)],
    "1.3": [("01", "Formwork", .25), ("02", "Rebar", .25), ("03", "Concrete supply", .30), ("04", "Foundation labor", .20)],
    "1.4": [("01", "Pipe material", .35), ("02", "Trench labor", .35), ("03", "Utility equipment", .20), ("04", "Testing and flushing", .10)],
    "1.5": [("01", "Conduit", .30), ("02", "Encasement concrete", .25), ("03", "Duct bank labor", .30), ("04", "Cable pull", .15)],
    "1.6": [("01", "Site staff", .50), ("02", "Temporary facilities", .25), ("03", "Permits and fees", .10), ("04", "Safety", .15)],
}
COLS = ["account_code", "wbs_code", "account_name", "budget_usd", "committed_usd", "earned_to_date_usd",
        "actual_to_date_usd", "eac_usd", "trend_ref", "comment"]

wbs = pd.read_csv("data/wbs.csv", dtype={"wbs_code": str}).set_index("wbs_code")
cost = pd.read_csv("data/cost_monthly.csv", dtype={"wbs_code": str}, parse_dates=["period_start"])


def snapshot(month_end):
    c = cost[(cost.period_start <= month_end) & cost.ac_usd.notna()].groupby("wbs_code")[["ev_usd", "ac_usd"]].sum()
    rows = []
    for w, accts in ACCOUNTS.items():
        ev, ac = (c.loc[w, "ev_usd"], c.loc[w, "ac_usd"]) if w in c.index else (0.0, 0.0)
        cpi = ev / ac if ac else 1.0
        for code, name, share in accts:
            budget = round(wbs.loc[w, "bac_usd"] * share)
            a = round(ac * share)
            rows.append(dict(account_code=f"{w}-{code}", wbs_code=w, account_name=name, budget_usd=budget,
                             committed_usd=round(max(a * 1.12, budget * .5)),
                             earned_to_date_usd=round(ev * share), actual_to_date_usd=a,
                             eac_usd=round(budget / cpi), trend_ref="", comment=""))
    return pd.DataFrame(rows, columns=COLS).set_index("account_code")


aug = snapshot(pd.Timestamp("2026-08-01"))
sep = snapshot(pd.Timestamp("2026-09-01"))


def bump_budget(code, amount, trend, comment=""):
    sep.loc[code, "budget_usd"] += amount
    sep.loc[code, "eac_usd"] = round(sep.loc[code, "eac_usd"] * sep.loc[code, "budget_usd"] / (sep.loc[code, "budget_usd"] - amount))
    sep.loc[code, "trend_ref"], sep.loc[code, "comment"] = trend, comment


# ---- Seeded situations (what a reviewer would want to catch, plus two that are fine) ----
bump_budget("1.4-02", 310000, "T07", "Utility conflict rework, trend T07 approved Aug 28")   # fine: approved trend
bump_budget("1.3-01", 450000, "T09", "Cold weather protection")                              # flag: T09 still pending
bump_budget("1.5-01", 120000, "")                                                            # flag: no trend at all
sep.loc["1.6-03", "actual_to_date_usd"] = aug.loc["1.6-03", "actual_to_date_usd"] - 38000     # flag: actuals went down
sep.loc["1.3-02", "actual_to_date_usd"] += 400000                                            # flag: a $400K pier rebar invoice coded to foundations
sep.loc["1.4-01", "eac_usd"] = round(aug.loc["1.4-01", "eac_usd"] * 1.07)                     # flag: EAC +7%, no comment
sep.loc["1.1-01", "eac_usd"] = round(aug.loc["1.1-01", "eac_usd"] * 1.06)                     # fine: EAC +6%, explained
sep.loc["1.1-01", "comment"] = "Overtime extended through September (see T02)"
sep.loc["1.2-04", "committed_usd"] = sep.loc["1.2-04", "actual_to_date_usd"] - 55000          # flag: spent past the PO

for df, name in ((aug, "2026-08"), (sep, "2026-09")):
    df.reset_index()[COLS].to_csv(f"data/cost_report_{name}.csv", index=False)
print("wrote data/cost_report_2026-08.csv and data/cost_report_2026-09.csv,", len(sep), "accounts each")
