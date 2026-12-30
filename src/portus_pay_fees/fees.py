"""Deterministic payment fee models matching pay.portus.co.za (2026-12-30)."""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

SNAPSHOT_DATE = "2026-12-30"
LS_SHUTDOWN_DATE = date(2027, 3, 31)

STRIPE_MANAGED_37 = frozenset({
    "US", "USA", "UNITED STATES", "CA", "CANADA",
    "AU", "AUSTRALIA", "HK", "HONG KONG", "HONG KONG SAR",
    "JP", "JAPAN", "SG", "SINGAPORE",
    "GB", "UK", "UNITED KINGDOM", "CH", "SWITZERLAND",
    "NO", "NORWAY", "LI", "LIECHTENSTEIN",
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR",
    "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL",
    "PL", "PT", "RO", "SK", "SI", "ES", "SE",
    "AUSTRIA", "BELGIUM", "BULGARIA", "CROATIA", "CYPRUS",
    "CZECHIA", "CZECH REPUBLIC", "DENMARK", "ESTONIA", "FINLAND",
    "FRANCE", "GERMANY", "GREECE", "HUNGARY", "IRELAND", "ITALY",
    "LATVIA", "LITHUANIA", "LUXEMBOURG", "MALTA", "NETHERLANDS",
    "POLAND", "PORTUGAL", "ROMANIA", "SLOVAKIA", "SLOVENIA", "SPAIN", "SWEDEN",
})

ONGOING_KEYS = (
    "whop_base_plus_billing",
    "shopify_basic_annual",
    "shopify_grow_annual",
    "paddle_mor",
    "stripe_managed_std_post_dec_2027",
    "gumroad_direct",
)

MOR_KEYS = (
    "stripe_managed_promo_til_dec_2027",
    "paddle_mor",
    "whop_tax_remit_2pct",
    "lemon_squeezy_legacy",
    "stripe_managed_std_post_dec_2027",
    "gumroad_direct",
)

FEE_SNAPSHOT: dict[str, Any] = {
    "snapshot_date": SNAPSHOT_DATE,
    "source_url": "https://pay.portus.co.za/fees.json",
    "lemon_squeezy_final_date": LS_SHUTDOWN_DATE.isoformat(),
    "whop": {
        "domestic_base": "2.7% + $0.30",
        "optional_billing_pct": 0.5,
        "optional_orchestration_pct": 0.8,
        "optional_tax_remit_pct": 2.0,
        "international_card_pct": 1.5,
        "fx_conversion_pct": 1.0,
        "us_next_day_ach_usd": 2.50,
        "wire_usd": 23.00,
        "dispute_usd": 15.00,
    },
    "stripe_managed_payments": {
        "promo_until": "2027-12-01",
        "promo_us_domestic": "4.4% + $0.30",
        "standard_us_domestic": "6.4% + $0.30",
        "non_us_card_pct": 1.5,
        "seller_countries": 37,
    },
    "paddle": {
        "base": "5.0% + $0.50",
        "fx_usd_eur_gbp_pct": 2.0,
        "fx_other_pct": 3.0,
    },
}


def _r2(val: float) -> float:
    return round(val + 1e-12, 2)


def _default_shopify_apps(gmv: float) -> float:
    if gmv >= 100_000:
        return 150.0
    if gmv >= 25_000:
        return 120.0
    return 95.0


def ls_days_remaining(today: date | None = None) -> int:
    ref = today or datetime.now(timezone.utc).date()
    return max(0, (LS_SHUTDOWN_DATE - ref).days)


def compare_fees(
    monthly_gmv_usd: float = 10_000.0,
    ticket_usd: float = 50.0,
    intl_share: float = 0.30,
    disputes_mo: float = 2.0,
    shopify_apps_mo: float | None = None,
) -> dict[str, Any]:
    """Return monthly USD total fee estimates across major payment stacks."""
    gmv = max(100.0, float(monthly_gmv_usd))
    aov = max(1.0, float(ticket_usd))
    raw_intl = float(intl_share)
    intl = min(1.0, max(0.0, raw_intl / 100.0 if raw_intl > 1.0 else raw_intl))
    disputes = max(0.0, float(disputes_mo))
    apps = _default_shopify_apps(gmv) if shopify_apps_mo is None else max(0.0, float(shopify_apps_mo))

    txns = gmv / aov
    intl_gmv = gmv * intl

    monthly = {
        "whop_base_plus_billing": _r2(
            gmv * 0.027 + txns * 0.30 + gmv * 0.005 + intl_gmv * 0.025 + disputes * 15.0 + 2.50
        ),
        "whop_tax_remit_2pct": _r2(
            gmv * 0.027
            + txns * 0.30
            + gmv * 0.005
            + gmv * 0.020
            + intl_gmv * 0.025
            + disputes * 15.0
            + 2.50
        ),
        "shopify_basic_annual": _r2(
            29.0 + apps + gmv * 0.029 + txns * 0.30 + intl_gmv * 0.010 + disputes * 15.0
        ),
        "shopify_grow_annual": _r2(
            79.0 + apps + gmv * 0.027 + txns * 0.30 + intl_gmv * 0.010 + disputes * 15.0
        ),
        "paddle_mor": _r2(gmv * 0.050 + txns * 0.50 + intl_gmv * 0.020),
        "lemon_squeezy_legacy": _r2(
            gmv * 0.050 + txns * 0.50 + intl_gmv * 0.015 + gmv * 0.005
        ),
        "stripe_managed_promo_til_dec_2027": _r2(
            gmv * 0.044 + txns * 0.30 + intl_gmv * 0.015
        ),
        "stripe_managed_std_post_dec_2027": _r2(
            gmv * 0.064 + txns * 0.30 + intl_gmv * 0.015
        ),
        "gumroad_direct": _r2(
            min(gmv, 20_000.0) * 0.10
            + max(gmv - 20_000.0, 0.0) * 0.05
            + txns * 0.50
            + gmv * 0.029
            + txns * 0.30
        ),
        "patreon_std": _r2(gmv * 0.129 + txns * 0.30 + intl_gmv * 0.025),
    }

    lowest_ongoing = min(ONGOING_KEYS, key=lambda k: monthly[k])
    lowest_mor = min(MOR_KEYS, key=lambda k: monthly[k])

    return {
        "snapshot_date": SNAPSHOT_DATE,
        "ls_days_remaining": ls_days_remaining(),
        "inputs": {
            "monthly_gmv_usd": _r2(gmv),
            "ticket_usd": _r2(aov),
            "txns_mo": _r2(txns),
            "intl_share": round(intl, 4),
            "disputes_mo": disputes,
            "shopify_apps_mo": _r2(apps),
        },
        "monthly_total_usd": monthly,
        "lowest_ongoing_cost": lowest_ongoing,
        "lowest_tax_included": lowest_mor,
        "reference_url": "https://pay.portus.co.za/",
    }


def recommend_rail(
    monthly_gmv_usd: float = 10_000.0,
    ticket_usd: float = 50.0,
    intl_share: float = 0.30,
    disputes_mo: float = 2.0,
    seller_country: str = "",
    needs_mor_tax: bool = False,
    is_migrating: bool = False,
    has_paypal_subs: bool = False,
    needs_license_keys: bool = False,
) -> dict[str, Any]:
    """Return a context-aware recommendation and operational warnings."""
    result = compare_fees(
        monthly_gmv_usd=monthly_gmv_usd,
        ticket_usd=ticket_usd,
        intl_share=intl_share,
        disputes_mo=disputes_mo,
    )
    norm_country = seller_country.strip().upper()
    stripe_eligible: bool | None = (norm_country in STRIPE_MANAGED_37) if norm_country else None

    warnings: list[str] = []
    if is_migrating:
        warnings.append(
            f"Lemon Squeezy stops processing on 2027-03-31 ({result['ls_days_remaining']} days left). "
            "Guided migrations take 4-8 weeks (target start: mid-January 2027)."
        )
    if has_paypal_subs:
        warnings.append(
            "PayPal recurring subscriptions cannot auto-migrate to any processor; buyers must resubscribe manually."
        )
    if needs_license_keys:
        warnings.append(
            "Stripe Managed Payments does not migrate storefronts, digital file delivery, license keys, or affiliates."
        )
    if stripe_eligible is False:
        warnings.append(
            f"'{norm_country}' is outside Stripe Managed Payments' 37 supported seller countries. "
            "Verify payout availability directly inside Paddle, Polar, Dodo Payments, Creem, or Whop."
        )

    if needs_mor_tax:
        primary = "stripe_managed_promo_til_dec_2027" if stripe_eligible is True else "paddle_mor"
    else:
        primary = result["lowest_ongoing_cost"]

    return {
        "recommended_primary": primary,
        "stripe_managed_country_eligible": stripe_eligible,
        "warnings": warnings,
        "guide_url": (
            "https://pay.portus.co.za/lemon-squeezy-shutdown-alternatives-2027"
            if is_migrating
            else "https://pay.portus.co.za/"
        ),
        **result,
    }
