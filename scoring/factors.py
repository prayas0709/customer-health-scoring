"""Five transparent risk factors and the weights that combine them.

Every factor returns a value in [0, 1] where 1 is the worst case, plus a
one-line human explanation. Nothing here is learned: the point of the demo is
that a customer success team can argue with each number.
"""

WEIGHTS = {
    "usage_trend": 0.32,
    "seat_utilisation": 0.22,
    "support_load": 0.18,
    "billing": 0.16,
    "exec_engagement": 0.12,
}

LABELS = {
    "usage_trend": "Usage trend",
    "seat_utilisation": "Seat utilisation",
    "support_load": "Support load",
    "billing": "Billing",
    "exec_engagement": "Exec engagement",
}


def _clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def usage_trend(account):
    daily = account["daily_usage"]
    prev, last = sum(daily[30:60]), sum(daily[60:90])
    change = (last - prev) / max(prev, 1)
    risk = _clamp(-change * 1.6)
    return risk, f"usage {change * 100:+.0f}% in the last 30 days vs the 30 before"


def seat_utilisation(account):
    used = min(1.0, account.get("seats_active", account["seats"]) / max(account["seats"], 1))
    risk = _clamp(1 - used)
    return risk, f"{used * 100:.0f}% of {account['seats']} seats active"


def support_load(account):
    load = account["tickets_30d"] + 2 * account["p1_tickets_30d"]
    risk = _clamp(load / 12)
    return risk, f"{account['tickets_30d']} tickets, {account['p1_tickets_30d']} P1, first response {account['first_response_hours']}h"


def billing(account):
    days = account["invoice_days_late"]
    risk = _clamp(days / 30)
    return risk, "invoice paid on time" if days == 0 else f"invoice {days} days late"


def exec_engagement(account):
    logins = account["exec_logins_30d"]
    risk = _clamp(1 - logins / 8)
    return risk, f"{logins} executive logins in 30 days"


FACTORS = {
    "usage_trend": usage_trend,
    "seat_utilisation": seat_utilisation,
    "support_load": support_load,
    "billing": billing,
    "exec_engagement": exec_engagement,
}
