def to_float(value):
    if isinstance(value, str):
        value = value.strip().replace("Rs", "").replace("₹", "")
    return float(value)


def round_rupees(value):
    return round(to_float(value), 2)


def as_money(value):
    return f"{round_rupees(value):.2f}"
