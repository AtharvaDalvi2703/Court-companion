from datetime import date, timedelta

LIMITATION_TABLE = {
    "138_notice_demand": {"days": 15, "source": "NI Act 1881, Section 138 proviso (b)"},
    "138_complaint_filing": {"days": 30, "source": "NI Act 1881, Section 142(b) — within one month from cause of action"},
    "set_aside_ex_parte": {"days": 30, "source": "Limitation Act 1963, Article 123"},
    "civil_appeal_district": {"days": 30, "source": "Limitation Act 1963, Article 116"},
    "civil_appeal_high_court": {"days": 90, "source": "Limitation Act 1963, Article 116"},
    "money_recovery_suit": {"days": 1095, "source": "Limitation Act 1963, Article 18 — 3 years"},
    "consumer_complaint": {"days": 730, "source": "Consumer Protection Act 2019, Section 69 — 2 years"},
    "rti_first_appeal": {"days": 30, "source": "RTI Act 2005, Section 19(1)"},
    "rti_second_appeal": {"days": 90, "source": "RTI Act 2005, Section 19(3)"},
    "written_statement": {"days": 30, "source": "CPC 1908, Order VIII Rule 1 — extendable to 90 days"},
}

def calculate(action_type: str, cause_of_action_date: date) -> dict:
    """Return {limitation_days, deadline_date, days_remaining, source} or raise KeyError if action_type unknown."""
    if action_type not in LIMITATION_TABLE:
        raise KeyError(f"Unknown action_type: {action_type}")
    
    info = LIMITATION_TABLE[action_type]
    limitation_days = info["days"]
    source = info["source"]
    
    deadline_date = cause_of_action_date + timedelta(days=limitation_days)
    days_remaining = (deadline_date - date.today()).days
    
    return {
        "limitation_days": limitation_days,
        "deadline_date": deadline_date,
        "days_remaining": days_remaining,
        "source": source
    }
