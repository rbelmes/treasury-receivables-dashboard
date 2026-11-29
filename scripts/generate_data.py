"""
Synthetic data generator for the Treasury & Receivables Dashboard.

All data is FICTITIOUS. "NorteSur Payments" is an invented company.
Run:  python scripts/generate_data.py
Output: data/raw/*.csv and data/nortesur.db (SQLite)
Requires: Python 3.10+, numpy, pandas (no other dependencies).
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
START = date(2024, 12, 1)
AS_OF = date(2026, 11, 27)  # snapshot date: open invoices are measured against this
N_CUSTOMERS = 300

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "nortesur.db"

rng = np.random.default_rng(SEED)


def daterange(d0: date, d1: date):
    for i in range((d1 - d0).days + 1):
        yield d0 + timedelta(days=i)


# ---------------------------------------------------------------- FX rates
def build_fx() -> pd.DataFrame:
    """Daily ARS per USD: steady depreciation (~2.5%/month) plus noise."""
    days = list(daterange(START, AS_OF))
    rate, rows = 1000.0, []
    for d in days:
        rate *= 1 + 0.025 / 30 + rng.normal(0, 0.003)
        rows.append({"rate_date": d.isoformat(), "ars_per_usd": round(rate, 2)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------ bank accounts
def build_bank_accounts() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"bank_account_id": 1, "bank_name": "Banco Austral (fictitious)", "currency": "ARS", "opening_balance": 450_000_000.0},
            {"bank_account_id": 2, "bank_name": "Banco Andino (fictitious)", "currency": "ARS", "opening_balance": 450_000_000.0},
            {"bank_account_id": 3, "bank_name": "Global Trust Bank (fictitious)", "currency": "USD", "opening_balance": 600_000.0},
        ]
    )


# ---------------------------------------------------------------- customers
PREFIX = ["Grupo", "Comercial", "Distribuidora", "Tienda", "Servicios", "Inversiones", "Logística", "Mercado", "Red", "Centro"]
CORE = ["Andes", "Pampa", "Litoral", "Patagonia", "Cuyo", "Austral", "Sol", "Río", "Delta", "Norte", "Sierra", "Valle", "Puerto", "Cumbre", "Lago"]
SUFFIX = ["S.A.", "S.R.L.", "SAS", "Ltda.", "S.A. de C.V."]
COUNTRY_SUFFIX = {"AR": ["S.A.", "S.R.L."], "CL": ["SpA", "Ltda."], "CO": ["SAS"], "MX": ["S.A. de C.V."], "UY": ["S.A."]}


def build_customers() -> pd.DataFrame:
    countries = rng.choice(["AR", "CL", "CO", "MX", "UY"], N_CUSTOMERS, p=[0.55, 0.12, 0.12, 0.14, 0.07])
    segments = rng.choice(["SMB", "Mid-Market", "Enterprise"], N_CUSTOMERS, p=[0.65, 0.27, 0.08])
    risk = rng.choice(["low", "medium", "high"], N_CUSTOMERS, p=[0.55, 0.32, 0.13])
    used, rows = set(), []
    for i in range(N_CUSTOMERS):
        c = countries[i]
        while True:
            name = f"{rng.choice(PREFIX)} {rng.choice(CORE)} {rng.choice(COUNTRY_SUFFIX[c])}"
            if name not in used:
                used.add(name)
                break
        # AR customers bill in ARS (80%) or USD; the rest bill in USD
        currency = ("ARS" if rng.random() < 0.8 else "USD") if c == "AR" else "USD"
        terms = int(rng.choice([15, 30, 45, 60], p=[0.2, 0.5, 0.2, 0.1]) if segments[i] != "SMB" else rng.choice([15, 30], p=[0.4, 0.6]))
        onboard = START + timedelta(days=int(rng.integers(0, 540))) if rng.random() < 0.35 else START
        base_usd = {"SMB": rng.lognormal(7.0, 0.5), "Mid-Market": rng.lognormal(8.6, 0.4), "Enterprise": rng.lognormal(10.0, 0.4)}[segments[i]]
        rows.append(
            {
                "customer_id": f"C{i + 1:04d}",
                "customer_name": name,
                "segment": segments[i],
                "country": c,
                "currency": currency,
                "payment_terms_days": terms,
                "onboarding_date": onboard.isoformat(),
                "_risk": risk[i],
                "_base_usd": base_usd,
            }
        )
    df = pd.DataFrame(rows)
    df["credit_limit_usd"] = (df["_base_usd"] * 3).round(-2)
    return df


# ---------------------------------------------------------------- invoices
LATENESS = {  # (mean days late, sd, partial-pay prob, never-pay prob)
    "low": (1, 3, 0.02, 0.003),
    "medium": (12, 8, 0.08, 0.02),
    "high": (38, 22, 0.20, 0.10),
}


def month_starts(d0: date, d1: date):
    d = d0.replace(day=1)
    while d <= d1:
        yield d
        d = (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def build_invoices_and_payments(customers: pd.DataFrame, fx: pd.DataFrame):
    fx_map = dict(zip(fx["rate_date"], fx["ars_per_usd"]))
    inv_rows, pay_rows = [], []
    inv_n = pay_n = 0
    for _, c in customers.iterrows():
        onboard = date.fromisoformat(c["onboarding_date"])
        for m in month_starts(START, AS_OF):
            if m < onboard.replace(day=1):
                continue
            # monthly processing-fee invoice + occasional extra services invoice
            lines = [("Monthly processing fees", 1.0)]
            if rng.random() < 0.08:
                lines.append(("Integration / setup services", rng.uniform(0.3, 1.2)))
            for desc, mult in lines:
                issue = m + timedelta(days=int(rng.integers(0, 5)))
                if issue > AS_OF:
                    continue
                growth = 1 + 0.01 * ((m.year - START.year) * 12 + m.month - START.month)
                usd = c["_base_usd"] * mult * growth * rng.lognormal(0, 0.15)
                amount = usd * fx_map[issue.isoformat()] if c["currency"] == "ARS" else usd
                amount = round(amount, 2)
                due = issue + timedelta(days=int(c["payment_terms_days"]))
                inv_n += 1
                inv_id = f"INV-{inv_n:06d}"
                inv_rows.append(
                    {
                        "invoice_id": inv_id,
                        "customer_id": c["customer_id"],
                        "issue_date": issue.isoformat(),
                        "due_date": due.isoformat(),
                        "currency": c["currency"],
                        "amount": amount,
                        "description": desc,
                    }
                )
                # ---- payment behaviour
                mean, sd, p_partial, p_never = LATENESS[c["_risk"]]
                if rng.random() < p_never:
                    continue
                late = max(-5, int(round(rng.normal(mean, sd))))
                pay_date = due + timedelta(days=late)
                acct = (1 if rng.random() < 0.7 else 2) if c["currency"] == "ARS" else 3
                method = rng.choice(["transfer", "card", "cash_deposit"], p=[0.85, 0.12, 0.03])
                if rng.random() < p_partial:
                    first = round(amount * rng.uniform(0.3, 0.8), 2)
                    parts = [(pay_date, first)]
                    if rng.random() < 0.7:  # most partials get settled later
                        parts.append((pay_date + timedelta(days=int(rng.integers(10, 60))), round(amount - first, 2)))
                else:
                    parts = [(pay_date, amount)]
                for pdate, pamt in parts:
                    if pdate > AS_OF:
                        continue
                    pay_n += 1
                    pay_rows.append(
                        {
                            "payment_id": f"PAY-{pay_n:06d}",
                            "invoice_id": inv_id,
                            "customer_id": c["customer_id"],
                            "payment_date": pdate.isoformat(),
                            "amount": pamt,
                            "currency": c["currency"],
                            "bank_account_id": acct,
                            "method": method,
                        }
                    )
    return pd.DataFrame(inv_rows), pd.DataFrame(pay_rows)


# ------------------------------------------------------- vendors & payables
VENDORS = [
    ("V001", "CloudCore Hosting (fictitious)", "Cloud infrastructure", "USD", 0.10),
    ("V002", "CardNet Processing (fictitious)", "Card network fees", "USD", 0.18),
    ("V003", "Oficinas Centro (fictitious)", "Rent", "ARS", 0.06),
    ("V004", "SoftStack Licenses (fictitious)", "Software", "USD", 0.05),
    ("V005", "Impulso Marketing (fictitious)", "Marketing", "ARS", 0.07),
    ("V006", "Talento Externo (fictitious)", "Contractors", "ARS", 0.16),
    ("V007", "Seguridad Digital (fictitious)", "Security & compliance", "USD", 0.04),
    ("V008", "Logística Express (fictitious)", "Operations services", "ARS", 0.05),
]


def build_vendor_payments(invoices: pd.DataFrame, fx: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    fx_map = dict(zip(fx["rate_date"], fx["ars_per_usd"]))
    vendors = pd.DataFrame(VENDORS, columns=["vendor_id", "vendor_name", "category", "currency", "_share"])
    inv = invoices.copy()
    inv["usd"] = np.where(inv["currency"] == "USD", inv["amount"], inv["amount"] / inv["issue_date"].map(fx_map))
    inv["month"] = inv["issue_date"].str[:7]
    monthly_rev_usd = inv.groupby("month")["usd"].sum()
    rows, n = [], 0
    for month, rev in monthly_rev_usd.items():
        for _, v in vendors.iterrows():
            pay_day = date.fromisoformat(f"{month}-01") + timedelta(days=int(rng.integers(5, 25)))
            if pay_day > AS_OF:
                continue
            usd = rev * v["_share"] * rng.lognormal(0, 0.08)  # costs ~71% of revenue in total
            amount = usd * fx_map[pay_day.isoformat()] if v["currency"] == "ARS" else usd
            acct = (1 if rng.random() < 0.75 else 2) if v["currency"] == "ARS" else 3
            n += 1
            rows.append(
                {
                    "vendor_payment_id": f"VP-{n:05d}",
                    "vendor_id": v["vendor_id"],
                    "payment_date": pay_day.isoformat(),
                    "amount": round(amount, 2),
                    "currency": v["currency"],
                    "bank_account_id": acct,
                }
            )
    return vendors.drop(columns="_share"), pd.DataFrame(rows)


# ---------------------------------------------------------- dirty the data
def inject_quality_issues(customers: pd.DataFrame, payments: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Realistic problems to clean in SQL (documented in data/DATA_DICTIONARY.md)."""
    customers = customers.copy()
    payments = payments.copy()
    # 1) inconsistent country codes: lowercase / trailing spaces
    idx = rng.choice(customers.index, 12, replace=False)
    customers.loc[idx[:6], "country"] = customers.loc[idx[:6], "country"].str.lower()
    customers.loc[idx[6:], "country"] = customers.loc[idx[6:], "country"] + " "
    # 2) duplicated payment rows (same data, new payment_id) ~0.4%
    dup = payments.sample(frac=0.004, random_state=SEED).copy()
    start = len(payments) + 1
    dup["payment_id"] = [f"PAY-{i:06d}" for i in range(start, start + len(dup))]
    payments = pd.concat([payments, dup], ignore_index=True)
    # 3) missing payment method ~1%
    miss = payments.sample(frac=0.01, random_state=SEED + 1).index
    payments.loc[miss, "method"] = None
    return customers, payments


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    fx = build_fx()
    banks = build_bank_accounts()
    customers = build_customers()
    invoices, payments = build_invoices_and_payments(customers, fx)
    vendors, vendor_payments = build_vendor_payments(invoices, fx)
    customers_out, payments = inject_quality_issues(customers.drop(columns=["_risk", "_base_usd"]), payments)
    payments = payments.sort_values(["payment_date", "payment_id"]).reset_index(drop=True)

    tables = {
        "customers": customers_out,
        "invoices": invoices,
        "payments": payments,
        "bank_accounts": banks,
        "vendors": vendors,
        "vendor_payments": vendor_payments,
        "fx_rates": fx,
    }
    if DB.exists():
        DB.unlink()
    with sqlite3.connect(DB) as con:
        for name, df in tables.items():
            df.to_csv(RAW / f"{name}.csv", index=False)
            df.to_sql(name, con, index=False)
    for name, df in tables.items():
        print(f"{name:16s} {len(df):>7,} rows")


if __name__ == "__main__":
    main()
