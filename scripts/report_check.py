"""Report Check: compare this month's cost report with last month's and list what needs a look.
Same five rules as the Report Check tab in the cost dashboard.

    python scripts/report_check.py data/cost_report_2026-08.csv data/cost_report_2026-09.csv
"""
import sys
import pandas as pd

EAC_LIMIT = 0.05        # forecast move that needs a comment
COST_VS_WORK = 1.25     # cost this month vs value of work done this month
MIN_MONTH_COST = 100000 # ignore small months for the cost-vs-work rule


def check(prev, cur, trends):
    approved = set(trends.loc[trends.status == "Approved", "trend_id"])
    status = dict(zip(trends.trend_id, trends.status))
    m = cur.merge(prev, on="account_code", how="left", suffixes=("", "_prev"))
    out = []
    for r in m.itertuples():
        def add(rule, sev, what, action):
            out.append(dict(account=r.account_code, name=r.account_name, rule=rule, severity=sev, what=what, action=action))
        db = r.budget_usd - r.budget_usd_prev
        if db != 0:
            ref = str(r.trend_ref) if pd.notna(r.trend_ref) else ""
            if not ref:
                add("Budget moved, no trend", "High", f"Budget {db:+,.0f} with no trend reference", "Find the approval or reverse the change")
            elif ref not in approved:
                add("Budget moved, trend not approved", "High", f"Budget {db:+,.0f} on {ref}, which is {status.get(ref, 'unknown')}", "Hold until the trend is approved")
        da = r.actual_to_date_usd - r.actual_to_date_usd_prev
        if da < 0:
            add("Actuals went down", "High", f"Actual to date {da:+,.0f}", "Check for a reversal or a miscoded invoice")
        if r.eac_usd_prev:
            de = r.eac_usd / r.eac_usd_prev - 1
            if abs(de) > EAC_LIMIT and not (isinstance(r.comment, str) and r.comment.strip()):
                add("Forecast moved, no comment", "Medium", f"EAC {de:+.1%} ({r.eac_usd - r.eac_usd_prev:+,.0f})", "Ask the account owner for the reason")
        dev = r.earned_to_date_usd - r.earned_to_date_usd_prev
        if da > MIN_MONTH_COST and dev > 0 and da / dev > COST_VS_WORK:
            add("Cost far ahead of work", "Medium", f"Spent {da:,.0f} this month vs {dev:,.0f} of work done ({da / dev:.2f}x)", "Check invoice coding for this account")
        if r.actual_to_date_usd > r.committed_usd:
            add("Spent past commitment", "Medium", f"Actuals exceed commitments by {r.actual_to_date_usd - r.committed_usd:,.0f}", "Check for a missing PO change")
    return pd.DataFrame(out)


if __name__ == "__main__":
    prev, cur = (pd.read_csv(p, dtype={"wbs_code": str}) for p in sys.argv[1:3])
    trends = pd.read_csv("data/cost_trends.csv")
    ex = check(prev, cur, trends)
    print(f"{len(cur)} accounts checked, {len(ex)} items to review\n")
    print(ex.to_string(index=False) if len(ex) else "Nothing to review.")
