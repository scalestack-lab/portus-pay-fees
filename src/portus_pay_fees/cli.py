"""Command-line interface for portus-pay-fees."""
from __future__ import annotations

import argparse
import json
from typing import Sequence

from .fees import MOR_KEYS, recommend_rail


def _fmt_table(res: dict, mor_only: bool) -> str:
    gmv = res["inputs"]["monthly_gmv_usd"]
    monthly = res["monthly_total_usd"]
    items = [
        (name, cost)
        for name, cost in monthly.items()
        if (not mor_only or name in MOR_KEYS)
    ]
    items.sort(key=lambda pair: pair[1])

    lines = [
        f"Portus Pay Fee Snapshot ({res['snapshot_date']}) | "
        f"GMV=${gmv:,.2f} | AOV=${res['inputs']['ticket_usd']:,.2f} | "
        f"Intl={res['inputs']['intl_share'] * 100:.0f}% | "
        f"LS days left={res['ls_days_remaining']}",
        "-" * 74,
        f"{'Platform':<38} {'Monthly':>12} {'Eff. Rate':>10}",
        "-" * 74,
    ]
    for name, cost in items:
        mark = " *" if name == res["recommended_primary"] else "  "
        lines.append(f"{name:<38} ${cost:>10,.2f} {(cost / gmv) * 100:>8.2f}%{mark}")
    lines.append("-" * 74)
    lines.append(f"Primary recommendation: {res['recommended_primary']}")
    if res["stripe_managed_country_eligible"] is not None:
        status = "YES" if res["stripe_managed_country_eligible"] else "NO"
        lines.append(f"Stripe Managed Payments eligible: {status}")
    for warn in res["warnings"]:
        lines.append(f"WARN: {warn}")
    lines.append(f"Interactive calculator: {res['guide_url']}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="portus-pay-fees",
        description="Compare digital-product checkout & MoR fees (Dec 2026 rates).",
    )
    parser.add_argument("--gmv", type=float, default=10_000.0, help="Monthly GMV in USD (default: 10000)")
    parser.add_argument("--ticket", type=float, default=50.0, help="Average ticket in USD (default: 50)")
    parser.add_argument("--intl-pct", type=float, default=30.0, help="Non-US card share %% (default: 30)")
    parser.add_argument("--disputes", type=float, default=2.0, help="Monthly disputes (default: 2)")
    parser.add_argument("--country", default="", help="Seller entity country / ISO-2 code (e.g. US, GB, ZA, IN)")
    parser.add_argument("--mor", action="store_true", help="Filter to tax-included / MoR platforms")
    parser.add_argument("--migrating-ls", action="store_true", help="Show Lemon Squeezy Mar 31, 2027 warnings")
    parser.add_argument("--paypal-subs", action="store_true", help="Flag non-portable PayPal subscriptions")
    parser.add_argument("--license-keys", action="store_true", help="Flag native license-key/file delivery need")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args(argv)

    res = recommend_rail(
        monthly_gmv_usd=args.gmv,
        ticket_usd=args.ticket,
        intl_share=args.intl_pct / 100.0,
        disputes_mo=args.disputes,
        seller_country=args.country,
        needs_mor_tax=args.mor,
        is_migrating=args.migrating_ls,
        has_paypal_subs=args.paypal_subs,
        needs_license_keys=args.license_keys,
    )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(_fmt_table(res, args.mor))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
