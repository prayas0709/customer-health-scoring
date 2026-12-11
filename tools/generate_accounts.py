#!/usr/bin/env python3
"""Seeded synthetic book of business for the Pulse demo.

Each account gets 90 days of daily usage, seat and support signals, and a
churn label drawn from a latent risk function so that the score has something
real to be measured against. Fixed seed: the demo numbers reproduce.
"""
import json
import math
import pathlib
import random

random.seed(20261211)
ROOT = pathlib.Path(__file__).resolve().parent.parent
PLANS = [("starter", 48000, 10, 25), ("growth", 180000, 40, 120), ("enterprise", 900000, 200, 800)]
NAMES = ["Helios Analytics", "Vantage Retail", "Kestrel Labs", "Meridian Foods", "Orbit Robotics",
         "Cobalt Insurance", "Riverbend Energy", "Quarry Software", "Pinecrest Travel", "Bluepeak Health",
         "Northwind Freight", "Lumen Fintech", "Sunrise Pharma", "Tessera Media", "Ironwood Logistics"]


USED = {}
SUFFIX = ["Analytics", "Retail", "Labs", "Foods", "Robotics", "Health", "Media", "Systems", "Partners", "Group"]


def unique_name():
    base = f"{random.choice(NAMES).split()[0]} {random.choice(SUFFIX)}"
    used = USED.get(base, 0)
    USED[base] = used + 1
    return base if used == 0 else f"{base} {['II','III','IV','V','VI'][min(used-1, 4)]}"


def gen_account(i):
    plan, base_arr, lo, hi = random.choice(PLANS)
    arr = int(base_arr * random.uniform(0.6, 1.8))
    seats = random.randint(lo, hi)
    base = random.uniform(4, 60) * (seats ** 0.5)
    # A latent trajectory: some accounts are quietly decaying, some are growing.
    drift = random.gauss(0.0, 0.35)
    daily, level = [], base
    for day in range(90):
        level *= (1 + drift / 100 + random.gauss(0, 0.03))
        level = max(0.5, level)
        daily.append(max(0, int(random.gauss(level, level * 0.18))))

    seat_util = random.uniform(0.25, 0.98)
    tickets = max(0, int(random.gauss(4, 3) + (1 - seat_util) * 6))
    p1 = max(0, int(random.gauss(tickets * 0.15, 0.6)))
    first_response = round(max(0.5, random.gauss(6, 4) + (1 - seat_util) * 6), 1)
    days_late = random.choice([0, 0, 0, 0, 0, 3, 7, 14, 21, 30])
    exec_logins = max(0, int(random.gauss(6, 4) * seat_util))

    prev30 = sum(daily[30:60])
    last30 = sum(daily[60:90])
    trend = (last30 - prev30) / max(prev30, 1)

    # Latent churn probability from the same signals the scorer will see, plus noise.
    latent = (
        0.32 * max(0.0, min(1.0, -trend * 1.6))
        + 0.22 * (1 - seat_util)
        + 0.18 * min(1.0, (tickets + 2 * p1) / 12)
        + 0.16 * min(1.0, days_late / 30)
        + 0.12 * (1 - min(1.0, exec_logins / 8))
    )
    p = 1 / (1 + math.exp(-9.0 * (latent - 0.50)))
    churned = random.random() < p

    return {
        "id": f"ACC-{1000 + i}",
        "name": unique_name(),
        "plan": plan,
        "arr": arr,
        "seats": seats,
        "seats_active": max(1, int(round(seats * seat_util))),
        "daily_usage": daily,
        "tickets_30d": tickets,
        "p1_tickets_30d": p1,
        "first_response_hours": first_response,
        "invoice_days_late": days_late,
        "exec_logins_30d": exec_logins,
        "churned": churned,
    }


def main():
    accounts = [gen_account(i) for i in range(240)]
    out = ROOT / "data" / "accounts.json"
    out.write_text(json.dumps(accounts, indent=0))
    print(f"{len(accounts)} accounts, {sum(a['churned'] for a in accounts)} churned")


if __name__ == "__main__":
    main()
