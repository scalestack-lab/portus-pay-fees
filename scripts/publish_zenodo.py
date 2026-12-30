"""Generate and publish the Portus payment-fee benchmark dataset to Zenodo."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if SRC_DIR.exists() and str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from portus_pay_fees import FEE_SNAPSHOT, LS_SHUTDOWN_DATE, compare_fees  # noqa: E402

DATASET_TITLE = "Portus Digital-Product Payment & MoR Fee Benchmark Dataset"
CSV_FILENAME = "portus_payment_fees_benchmark.csv"
JSON_FILENAME = "portus_payment_fees_benchmark.json"
LIVE_FEED_FILENAME = "pay_portus_fees_live_snapshot.json"
README_FILENAME = "DATASET_README.md"
USER_AGENT = "PortusZenodoPublisher/1.0 (+https://pay.portus.co.za)"
FEES_FEED_URL = "https://pay.portus.co.za/fees.json"

GMV_GRID = (1_000.0, 2_500.0, 5_000.0, 10_000.0, 25_000.0, 50_000.0, 100_000.0, 250_000.0)
TICKET_GRID = (19.0, 50.0, 99.0, 299.0)
INTL_GRID = (0.0, 0.30, 0.60)
DISPUTES_MO = 2.0


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


def _fetch_live_fees(url: str = FEES_FEED_URL) -> tuple[dict[str, Any] | None, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            if resp.status != 200:
                return None, f"HTTP {resp.status}"
            raw = resp.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed, "ok"
            return {"data": parsed}, "ok"
    except Exception as exc:
        return None, str(exc)


def _canonical_json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode("utf-8")


def build_artifacts() -> dict[str, Any]:
    """Build deterministic CSV, JSON, optional live feed snapshot, and README bytes."""
    rows: list[dict[str, Any]] = []
    for gmv in GMV_GRID:
        for ticket in TICKET_GRID:
            for intl in INTL_GRID:
                res = compare_fees(
                    monthly_gmv_usd=gmv,
                    ticket_usd=ticket,
                    intl_share=intl,
                    disputes_mo=DISPUTES_MO,
                )
                row: dict[str, Any] = {
                    "snapshot_date": res["snapshot_date"],
                    "monthly_gmv_usd": res["inputs"]["monthly_gmv_usd"],
                    "ticket_usd": res["inputs"]["ticket_usd"],
                    "txns_mo": res["inputs"]["txns_mo"],
                    "intl_share": res["inputs"]["intl_share"],
                    "disputes_mo": res["inputs"]["disputes_mo"],
                    "shopify_apps_mo": res["inputs"]["shopify_apps_mo"],
                    "lowest_ongoing_cost": res["lowest_ongoing_cost"],
                    "lowest_tax_included": res["lowest_tax_included"],
                }
                for key in sorted(res["monthly_total_usd"].keys()):
                    row[f"{key}_usd"] = res["monthly_total_usd"][key]
                rows.append(row)

    csv_buf = io.StringIO()
    writer = csv.DictWriter(csv_buf, fieldnames=list(rows[0].keys()), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    csv_bytes = csv_buf.getvalue().encode("utf-8")

    live_feed, feed_status = _fetch_live_fees()
    live_feed_hash = hashlib.sha256(_canonical_json_bytes(live_feed)).hexdigest() if live_feed else None

    core_payload = {
        "schema_version": "1.0",
        "snapshot_date": FEE_SNAPSHOT["snapshot_date"],
        "lemon_squeezy_final_date": LS_SHUTDOWN_DATE.isoformat(),
        "source_url": FEES_FEED_URL,
        "parameters": {
            "gmv_grid_usd": list(GMV_GRID),
            "ticket_grid_usd": list(TICKET_GRID),
            "intl_share_grid": list(INTL_GRID),
            "disputes_mo": DISPUTES_MO,
        },
        "fee_snapshot": FEE_SNAPSHOT,
        "row_count": len(rows),
        "live_feed_sha256": live_feed_hash,
        "rows": rows,
    }
    json_bytes = _canonical_json_bytes(core_payload)
    csv_md5 = hashlib.md5(csv_bytes).hexdigest()
    json_md5 = hashlib.md5(json_bytes).hexdigest()

    readme_text = f"""# {DATASET_TITLE}

Machine-readable benchmark comparing monthly checkout and Merchant of Record (MoR) fees across Whop, Stripe Managed Payments, Paddle, Shopify (Basic/Grow annual), Lemon Squeezy (legacy pre-shutdown), Gumroad Direct, and Patreon.

- **Snapshot date:** {FEE_SNAPSHOT["snapshot_date"]}
- **Lemon Squeezy final processing date:** {LS_SHUTDOWN_DATE.isoformat()}
- **Grid size:** {len(rows)} scenarios ({len(GMV_GRID)} GMV tiers x {len(TICKET_GRID)} ticket sizes x {len(INTL_GRID)} international shares, {DISPUTES_MO:g} disputes/month)
- **Live fee feed fetch status:** {feed_status}
- **Interactive calculator:** https://pay.portus.co.za/
- **Migration matrix:** https://pay.portus.co.za/lemon-squeezy-shutdown-alternatives-2027
- **Python package:** https://pypi.org/project/portus-pay-fees/

## Files

- `{CSV_FILENAME}` — Flat tabular benchmark ({len(rows)} rows; MD5 `{csv_md5}`).
- `{JSON_FILENAME}` — Structured JSON benchmark + fee schedule parameters (MD5 `{json_md5}`).
- `{LIVE_FEED_FILENAME}` — Raw snapshot fetched from `{FEES_FEED_URL}` when reachable.

## Methodology & Caveats

All values are deterministic USD estimates built from published processor pricing schedules via the open-source `portus-pay-fees` package. Optional add-ons (such as Whop 2% tax & remit) and promo expirations (Stripe Managed Payments 1.5% MoR promo through Dec 1, 2027) are surfaced as separate columns. Verify current rates directly with each processor before migrating live billing.

License: CC-BY-4.0.
"""
    files: dict[str, bytes] = {
        CSV_FILENAME: csv_bytes,
        JSON_FILENAME: json_bytes,
        README_FILENAME: readme_text.encode("utf-8"),
    }
    if live_feed is not None:
        files[LIVE_FEED_FILENAME] = _canonical_json_bytes(live_feed)

    return {
        "files": files,
        "row_count": len(rows),
        "csv_md5": csv_md5,
        "json_md5": json_md5,
        "feed_status": feed_status,
        "snapshot_date": FEE_SNAPSHOT["snapshot_date"],
    }


class ZenodoClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _request(
        self,
        method: str,
        url: str,
        data: bytes | None = None,
        content_type: str | None = None,
        expected: tuple[int, ...] = (200, 201, 202, 204),
    ) -> tuple[int, Any]:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "User-Agent": USER_AGENT,
        }
        if content_type:
            headers["Content-Type"] = content_type
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8", errors="replace").strip()
                status = resp.status
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"Zenodo {method} {url} -> HTTP {exc.code}: {body[:600]}") from exc
        if status not in expected:
            raise RuntimeError(f"Zenodo {method} {url} -> unexpected HTTP {status}: {raw[:600]}")
        if not raw:
            return status, None
        try:
            return status, json.loads(raw)
        except json.JSONDecodeError:
            return status, raw

    def find_existing(self, deposition_id: str | None = None) -> dict[str, Any] | None:
        if deposition_id:
            _, rec = self._request("GET", f"{self.base_url}/api/deposit/depositions/{deposition_id}")
            return rec
        query = urllib.parse.urlencode({"size": 100})
        _, items = self._request("GET", f"{self.base_url}/api/deposit/depositions?{query}")
        if not isinstance(items, list):
            return None
        matches = [
            item
            for item in items
            if (item.get("metadata") or {}).get("title") == DATASET_TITLE
        ]
        if not matches:
            return None
        matches.sort(key=lambda x: int(x.get("id", 0)), reverse=True)
        published = [m for m in matches if m.get("submitted")]
        return published[0] if published else matches[0]

    def create_deposition(self) -> dict[str, Any]:
        _, rec = self._request(
            "POST",
            f"{self.base_url}/api/deposit/depositions",
            data=b"{}",
            content_type="application/json",
        )
        return rec

    def create_new_version_draft(self, rec: dict[str, Any]) -> dict[str, Any]:
        nv_url = (rec.get("links") or {}).get("newversion") or (
            f"{self.base_url}/api/deposit/depositions/{rec['id']}/actions/newversion"
        )
        _, resp = self._request("POST", nv_url)
        draft_url = (resp.get("links") or {}).get("latest_draft")
        if not draft_url:
            raise RuntimeError(f"Zenodo newversion response missing links.latest_draft: {resp}")
        _, draft = self._request("GET", draft_url)
        return draft

    def clear_draft_files(self, draft: dict[str, Any]) -> None:
        dep_id = draft["id"]
        for entry in draft.get("files") or []:
            fid = entry.get("id")
            if fid:
                self._request(
                    "DELETE",
                    f"{self.base_url}/api/deposit/depositions/{dep_id}/files/{fid}",
                    expected=(200, 204),
                )

    def upload_file(self, draft: dict[str, Any], filename: str, payload: bytes) -> None:
        bucket = (draft.get("links") or {}).get("bucket")
        if not bucket:
            raise RuntimeError("Zenodo draft missing links.bucket.")
        target = f"{bucket.rstrip('/')}/{urllib.parse.quote(filename)}"
        self._request(
            "PUT",
            target,
            data=payload,
            content_type="application/octet-stream",
            expected=(200, 201),
        )

    def update_metadata(self, draft: dict[str, Any], version: str) -> dict[str, Any]:
        today = datetime.now(timezone.utc).date().isoformat()
        metadata = {
            "title": DATASET_TITLE,
            "upload_type": "dataset",
            "publication_date": today,
            "version": version,
            "description": (
                "<p>Deterministic monthly fee benchmark dataset comparing digital-product checkout "
                "and Merchant of Record (MoR) platforms (Whop, Stripe Managed Payments, Paddle, "
                "Shopify Basic/Grow annual, Lemon Squeezy legacy pre-March 31, 2027 shutdown, "
                "Gumroad Direct, and Patreon) across 96 GMV/ticket/international scenarios.</p>"
                "<p>Generated automatically from published pricing schedules via "
                "<code>portus-pay-fees</code>. Interactive calculator: "
                "<a href='https://pay.portus.co.za/'>pay.portus.co.za</a>. "
                "Verify current processor rates before migrating live billing.</p>"
            ),
            "creators": [{"name": "Portus Payment Ops", "affiliation": "Portus Payment Ops"}],
            "keywords": [
                "payment processing fees",
                "merchant of record",
                "lemon squeezy shutdown",
                "stripe managed payments",
                "paddle",
                "whop",
                "shopify",
                "gumroad",
                "digital products",
            ],
            "access_right": "open",
            "license": "cc-by-4.0",
            "related_identifiers": [
                {
                    "identifier": "https://pay.portus.co.za/",
                    "relation": "isSupplementTo",
                    "scheme": "url",
                },
                {
                    "identifier": "https://pay.portus.co.za/fees.json",
                    "relation": "isDerivedFrom",
                    "scheme": "url",
                },
                {
                    "identifier": "https://pypi.org/project/portus-pay-fees/",
                    "relation": "isCompiledBy",
                    "scheme": "url",
                },
            ],
        }
        _, updated = self._request(
            "PUT",
            f"{self.base_url}/api/deposit/depositions/{draft['id']}",
            data=json.dumps({"metadata": metadata}).encode("utf-8"),
            content_type="application/json",
            expected=(200,),
        )
        return updated

    def publish(self, draft: dict[str, Any]) -> dict[str, Any]:
        pub_url = (draft.get("links") or {}).get("publish") or (
            f"{self.base_url}/api/deposit/depositions/{draft['id']}/actions/publish"
        )
        _, published = self._request("POST", pub_url, expected=(200, 201, 202))
        return published


def _existing_file_md5(rec: dict[str, Any], filename: str) -> str | None:
    for entry in rec.get("files") or []:
        if entry.get("filename") == filename or entry.get("key") == filename:
            raw_sum = str(entry.get("checksum") or "")
            return raw_sum.split(":", 1)[-1].lower() if raw_sum else None
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Build & publish Portus fee benchmark to Zenodo.")
    parser.add_argument("--dry-run", action="store_true", help="Build artifacts and print hashes without calling Zenodo.")
    parser.add_argument("--sandbox", action="store_true", help="Target sandbox.zenodo.org.")
    parser.add_argument("--no-publish", action="store_true", help="Leave deposition as draft instead of publishing.")
    parser.add_argument("--force", action="store_true", help="Publish a new version even if JSON MD5 is unchanged.")
    args = parser.parse_args()

    dry_run = args.dry_run or _env_bool("ZENODO_DRY_RUN", False)
    use_sandbox = args.sandbox or _env_bool("ZENODO_SANDBOX", False)
    should_publish = (not args.no_publish) and _env_bool("ZENODO_PUBLISH", True)
    force = args.force or _env_bool("ZENODO_FORCE", False)
    base_url = os.environ.get("ZENODO_BASE_URL", "").strip() or (
        "https://sandbox.zenodo.org" if use_sandbox else "https://zenodo.org"
    )
    deposition_id = os.environ.get("ZENODO_DEPOSITION_ID", "").strip() or None

    artifacts = build_artifacts()
    print(
        f"Built {artifacts['row_count']} rows | snapshot={artifacts['snapshot_date']} "
        f"| json_md5={artifacts['json_md5']} | csv_md5={artifacts['csv_md5']} "
        f"| live_feed={artifacts['feed_status']}"
    )

    out_dir = ROOT / "dist_zenodo"
    out_dir.mkdir(parents=True, exist_ok=True)
    for fname, content in artifacts["files"].items():
        (out_dir / fname).write_bytes(content)
    print(f"Wrote {len(artifacts['files'])} files to {out_dir}")

    if dry_run:
        print("DRY RUN complete — no Zenodo API calls made.")
        return 0

    token = os.environ.get("ZENODO_TOKEN", "").strip()
    if not token:
        print("FAIL: ZENODO_TOKEN env var is missing.", file=sys.stderr)
        return 1

    client = ZenodoClient(base_url=base_url, token=token)
    existing = client.find_existing(deposition_id=deposition_id)

    if existing and existing.get("submitted"):
        prev_json_md5 = _existing_file_md5(existing, JSON_FILENAME)
        if prev_json_md5 == artifacts["json_md5"] and not force:
            print(
                f"UNCHANGED: Zenodo record {existing.get('id')} (DOI: {existing.get('doi')}) "
                f"already has {JSON_FILENAME} MD5 {prev_json_md5}. Skipping duplicate DOI."
            )
            return 0
        print(f"Data changed (prev={prev_json_md5}, new={artifacts['json_md5']}); creating new version draft...")
        draft = client.create_new_version_draft(existing)
        client.clear_draft_files(draft)
    elif existing and not existing.get("submitted"):
        print(f"Reusing existing unpublished draft {existing.get('id')}...")
        draft = existing
        client.clear_draft_files(draft)
    else:
        print("No existing Zenodo record found; creating first deposition...")
        draft = client.create_deposition()

    for fname, content in artifacts["files"].items():
        client.upload_file(draft, fname, content)
        print(f"Uploaded {fname} ({len(content)} bytes)")

    version_tag = f"{artifacts['snapshot_date']}-{artifacts['json_md5'][:8]}"
    draft = client.update_metadata(draft, version=version_tag)

    if should_publish:
        published = client.publish(draft)
        doi = published.get("doi") or (published.get("metadata") or {}).get("doi")
        concept_doi = published.get("conceptdoi")
        print(f"PUBLISHED: id={published.get('id')} | doi={doi} | concept_doi={concept_doi}")
        print(f"Record URL: https://doi.org/{doi}" if doi else f"Record: {published.get('links', {})}")
    else:
        draft_link = (draft.get("links") or {}).get("html", f"{base_url}/deposit/{draft['id']}")
        print(f"DRAFT READY (not published): id={draft['id']} | url={draft_link}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
