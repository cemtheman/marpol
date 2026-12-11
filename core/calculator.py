"""Pure fee calculation; no UI, network or binary floating point."""
from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import json

D = Decimal
ZERO = D("0")
ONE = D("1")
KEYS = ("slop", "ballast", "oil", "water", "garbage")
CLASSES = ("normal", "public", "tanker", "cabotage", "yacht", "tour", "scheduled", "fishing", "small_transport")
REASONS = ("first", "repeat", "return48", "transit", "force")
CUTOFF = date(2026, 12, 11)
START = date(2010, 1, 1)
ROOT = Path(__file__).resolve().parents[1]
LIMITS = {"slop":10, "ballast":10, "bilge":4, "sludge":4, "waste_oil":2,
          "noxious":4, "water":4, "garbage":1, "annex6":2}

def number(value):
    v = D(str(value))
    if not v.is_finite() or v < 0:
        raise ValueError("Negative or non-finite value / Negatif veya geçersiz değer")
    return v

def money(value):
    return value.quantize(D("0.01"), rounding=ROUND_HALF_UP)

def load_tariff(day):
    if day < START:
        raise ValueError("Dates before 2010 are unsupported / 2010 öncesi desteklenmiyor")
    filename = "2026-12-11.json" if day >= CUTOFF else "2009-3.json"
    return json.loads((ROOT / "tariffs" / filename).read_text(encoding="utf-8"))

@dataclass(frozen=True)
class Request:
    day: date
    hour: time
    gt: int
    vessel: str = "normal"
    reason: str = "first"
    location: str = "alongside"  # alongside, technical, offshore
    holiday: bool = False
    local23: bool = False
    quantities: dict = None
    other: Decimal = ZERO  # independently agreed fee; no automatic modifiers
    mkts: Decimal = ZERO  # externally confirmed service fee
    delay_type: str = "water"
    hours: Decimal = ZERO
    fault: str = "none"  # vessel, provider, none
    discount: Decimal = ZERO  # percent; Annex 1(a)
    water_discount: Decimal = ZERO  # percent; Annex 1(b)
    vat: Decimal = ZERO  # explicitly supplied, applies to service subtotal only

@dataclass(frozen=True)
class Line:
    key: str
    quantity: Decimal
    allowance: Decimal
    billable: Decimal
    base_rate: Decimal
    factor: Decimal
    max_discount: Decimal
    chosen_discount: Decimal
    upper: Decimal
    lower: Decimal
    selected: Decimal

@dataclass(frozen=True)
class Result:
    tariff: str
    schedule: str
    fixed: Decimal
    lines: tuple
    upper: Decimal
    lower: Decimal
    selected: Decimal
    other: Decimal
    mkts: Decimal
    delay: Decimal
    delay_direction: str
    vat: Decimal
    payable: Decimal
    references: tuple
    warnings: tuple

def calculate(req):
    tariff = load_tariff(req.day)
    modern = req.day >= CUTOFF
    if req.vessel not in CLASSES or req.reason not in REASONS or req.location not in ("alongside","technical","offshore"):
        raise ValueError("Invalid vessel, voyage or location")
    if isinstance(req.gt, bool) or not isinstance(req.gt,int) or req.gt < 0:
        raise ValueError("GT must be a nonnegative integer")
    if req.fault not in ("none","vessel","provider") or req.delay_type not in LIMITS:
        raise ValueError("Invalid delay data")
    q = req.quantities or {}
    if set(q) - set(KEYS):
        raise ValueError("Unsupported waste category; use agreed fee")
    qty = {k:number(q.get(k,0)) for k in KEYS}
    discount, water_disc, vat_rate = map(number,(req.discount,req.water_discount,req.vat))
    other,mkts,hours = map(number,(req.other,req.mkts,req.hours))
    if discount > 40 or water_disc > 80 or vat_rate > 100:
        raise ValueError("Discount or VAT exceeds allowed input")
    small = (req.vessel=="tanker" and req.gt<=150) or (req.vessel=="cabotage" and req.gt<400)
    blue = modern and (small or req.vessel in ("yacht","tour","scheduled","fishing","small_transport"))
    if not modern and req.vessel in ("tour","fishing","small_transport"):
        raise ValueError("Historical classification requires verified 2009 vessel status")
    if modern and req.vessel in ("fishing","small_transport") and not req.local23:
        raise ValueError("Confirmed fishing/small transport class requires the mandatory 23% reduction")
    if req.local23 and (not blue or req.vessel not in ("tour","scheduled","fishing","small_transport")):
        raise ValueError("23% requires eligible Annex 1(b) activity")
    if req.local23 and not modern:
        raise ValueError("23% is unavailable before 2026")
    if modern and req.reason in ("transit","force") and blue:
        raise ValueError("Overlapping Annex 2/4 or 18 and 7: confirm legal classification")
    if not modern and req.reason == "force":
        raise ValueError("2026 force-majeure rule unavailable under 2009 tariff")
    if mkts and (not modern or not blue):
        raise ValueError("MKTS only for current Annex 1(b) case")
    if blue and (qty["slop"] or qty["ballast"]):
        raise ValueError("Annex 1(b) has no slop or ballast rate; enter an agreed fee if applicable")
    if blue and discount:
        raise ValueError("40% Annex 1(a) discount cannot be applied to Annex 1(b)")
    if not blue and water_disc:
        raise ValueError("80% discount is only for Annex 1(b) sewage")
    if modern and req.vessel=="public" and (other or mkts):
        raise ValueError("Public non-commercial vessel is exempt from waste service fees")
    band = next(b for b in tariff["bands"] if b["max"] is None or req.gt<=b["max"])
    exempt = req.vessel!="normal" or req.reason in ("repeat","return48") or (modern and req.reason in ("transit","force"))
    # 2009 transit retained fixed fee; conflicting classifications are not silently combined.
    fixed = ZERO if exempt else D(band["fee"])
    if not modern and req.reason=="transit" and req.vessel!="normal":
        raise ValueError("Historical transit with special class requires manual review")
    offshore = req.location=="offshore"
    overtime = req.holiday or req.day.weekday()==6 or not time(8)<=req.hour<=time(17)
    forced = modern and req.reason=="force"
    refs = ["Ek-1(a)/Annex 1(a)" if not blue else "Ek-1(b)/Annex 1(b)"]
    warnings = []
    if modern:
        refs += ["Ek-2/1–7, 10, 14"]
        if req.reason=="force": refs.append("Ek-2/18")
        if req.location=="technical": refs.append("Ek-2/12")
        if req.local23: refs.append("Ek-2/11")
    else:
        refs += ["Ek-2/2–7, 13 (2009/3)"]
    if offshore or forced: refs.append("Ek-2/8")
    if overtime: refs.append("Ek-2/9 (2026)" if modern else "Ek-2/10–11 (2009)")
    if req.location=="technical" and not modern: refs.append("Ek-2/9 (2009)")
    lines = []
    for k in KEYS:
        allowance = D(band["allowance"].get(k,0)) if fixed else ZERO
        billable = max(ZERO, qty[k]-allowance)
        base = D((tariff["blue"] if blue else tariff["rates"]).get(k,"0"))
        factor = ONE
        if offshore or forced:
            if not modern and k in ("slop","ballast"):
                factor *= D("5")/base
            else:
                factor *= D(tariff["offshore"])
        if overtime: factor *= D(tariff["overtime"])
        if req.local23: factor *= D(".77")
        if not modern:
            if small: factor *= D(".75")
            elif req.vessel in ("public","yacht","scheduled"): factor *= D(".50")
        if modern and req.vessel=="public":
            factor = ZERO
        # Annex 2/10: 40% refers to 1(a); 1(b) optional reduction only for Annex IV.
        cap = (D("80") if k=="water" else ZERO) if blue else D("40")
        chosen = (water_disc if k=="water" else ZERO) if blue else discount
        raw = billable*base*factor
        lines.append(Line(k,qty[k],allowance,billable,base,factor,cap,chosen,
                          money(raw),money(raw*(ONE-cap/100)),money(raw*(ONE-chosen/100))))
    if modern and req.vessel=="public":
        refs.append("Ek-2/3")
    if req.fault!="none" and hours>0 and not offshore:
        if req.delay_type=="annex6" and not modern:
            raise ValueError("Annex VI time limit unavailable in 2009 schedule")
        delay = money(max(ZERO,hours-D(LIMITS[req.delay_type]))*D(tariff["delay"]))
        refs.append("Ek-2/13 (2026)" if modern else "Ek-2/12 (2009)")
        if hours != hours.to_integral_value():
            warnings.append("Partial hours prorated; confirm settlement / Kesirli saat orantılı; teyit edin.")
    else:
        delay = ZERO
    if other:
        refs.append("Ek-2/15 (2026)" if modern else "Ek-2/14 (2009)")
        warnings.append("Agreed fee entered separately / Mutabakat ücreti ayrıca girildi.")
    if mkts:
        refs.append("Ek-2/14,20")
        warnings.append("MKTS fee is user-confirmed, not a published rate / MKTS tutarı kullanıcı teyitlidir.")
    upper = money(fixed+sum(x.upper for x in lines))
    lower = money(fixed+sum(x.lower for x in lines))
    selected = money(fixed+sum(x.selected for x in lines))
    vat = money((selected+other)*vat_rate/100)
    # Compensation is shown separately, never netted against service fees automatically.
    payable = money(selected+other+mkts+vat)
    if delay: warnings.append("Delay compensation excluded from payable; settle separately / Gecikme bedeli ayrı tahsil/mahsup değerlendirmesine tabidir.")
    return Result(tariff["effective"],"1(b)" if blue else "1(a)",fixed,tuple(lines),upper,lower,selected,
                  money(other),money(mkts),delay,req.fault,vat,payable,tuple(refs),tuple(warnings))
