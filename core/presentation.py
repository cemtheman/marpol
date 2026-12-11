"""Presentation helpers: keep widget float artifacts out of amounts and reports."""
from decimal import Decimal, ROUND_HALF_UP

def quantity(value):
    return Decimal(str(value)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

def quantity_text(value, english=False, decimals=3):
    number=Decimal(str(value)).quantize(Decimal(1).scaleb(-decimals),rounding=ROUND_HALF_UP)
    formatted=format(number,"f").rstrip("0").rstrip(".") if decimals else format(number,"f")
    return formatted if english else formatted.replace(".",",")
