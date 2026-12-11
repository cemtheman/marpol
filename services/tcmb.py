"""Exact-date TCMB EUR BanknoteSelling. No silent fallback."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

@dataclass(frozen=True)
class Quote:
    value: Decimal
    day: date
    source: str

def fetch_rate(day: date):
    today = datetime.now(ZoneInfo("Europe/Istanbul")).date()
    if day > today:
        raise ValueError("Future payment date / Gelecekteki ödeme tarihi")
    url = f"https://www.tcmb.gov.tr/kurlar/{day:%Y%m}/{day:%d%m%Y}.xml"
    with urlopen(Request(url,headers={"User-Agent":"MARPOL/2.0"}),timeout=5) as response:
        data = response.read(512_001)
    if len(data)>512_000:
        raise ValueError("Unexpected TCMB response size")
    return parse_quote(data,day,url)

def parse_quote(data, day, url):
    root = ET.fromstring(data)
    actual = datetime.strptime(root.attrib["Tarih"],"%d.%m.%Y").date()
    if actual != day:
        raise ValueError("TCMB date mismatch / Kur tarihi farklı")
    eur = root.find("./Currency[@Kod='EUR']")
    if eur is None:
        raise ValueError("EUR missing")
    value = Decimal(eur.findtext("BanknoteSelling") or "NaN")
    if not value.is_finite() or value<=0:
        raise ValueError("BanknoteSelling unavailable")
    return Quote(value,actual,url)
