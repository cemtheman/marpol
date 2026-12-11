import unittest
from datetime import date,time
from decimal import Decimal as D
from dataclasses import replace
from core.calculator import Request, calculate, CUTOFF, load_tariff
from services.tcmb import parse_quote

BASE=Request(CUTOFF,time(10),1500,quantities={"oil":5,"water":10,"garbage":2})

class CalculatorTests(unittest.TestCase):
    def test_regular(self):
        r=calculate(BASE)
        self.assertEqual((r.fixed,r.upper,r.lower),(D("210"),D("625"),D("459")))
    def test_all_band_boundaries(self):
        for band in load_tariff(CUTOFF)["bands"]:
            end=band["max"] or 60001
            with self.subTest(end=end):
                self.assertEqual(calculate(replace(BASE,gt=end)).fixed,D(band["fee"]))
        self.assertEqual(calculate(replace(BASE,gt=1001)).fixed,D("210"))
    def test_legacy(self):
        r=calculate(replace(BASE,day=date(2026,12,10)))
        self.assertEqual(r.upper,D("355"))
    def test_public(self):
        self.assertEqual(calculate(replace(BASE,vessel="public")).upper,D(0))
    def test_old_public(self):
        r=calculate(replace(BASE,day=date(2026,12,10),vessel="public",quantities={"water":2}))
        self.assertEqual(r.upper,D("15"))
    def test_cabotage_thresholds(self):
        for vessel,gt,expected in [("tanker",150,"1(b)"),("tanker",151,"1(a)"),("cabotage",399,"1(b)"),("cabotage",400,"1(a)")]:
            r=calculate(replace(BASE,vessel=vessel,gt=gt))
            self.assertEqual(r.schedule,expected); self.assertEqual(r.fixed,D(0))
    def test_blue_discount(self):
        r=calculate(replace(BASE,vessel="yacht",quantities={"oil":1,"water":1,"garbage":1},water_discount=D(80)))
        self.assertEqual(r.upper,D("48.75"))
        self.assertEqual(r.lower,D("40.95"))
        self.assertEqual(r.selected,r.lower)
    def test_local(self):
        r=calculate(replace(BASE,vessel="tour",local23=True,quantities={"water":1},water_discount=D(80)))
        self.assertEqual((r.upper,r.lower),(D("7.51"),D("1.50")))
    def test_mandatory_local_discount(self):
        with self.assertRaises(ValueError): calculate(replace(BASE,vessel="fishing"))
        r=calculate(replace(BASE,vessel="fishing",local23=True,quantities={"water":1}))
        self.assertEqual(r.upper,D("7.51"))
    def test_offshore_overtime(self):
        r=calculate(replace(BASE,reason="repeat",location="offshore",hour=time(20),quantities={"water":1}))
        self.assertEqual((r.upper,r.lower),(D("52.50"),D("31.50")))
    def test_technical(self):
        r=calculate(replace(BASE,reason="repeat",location="technical",quantities={"water":1}))
        self.assertEqual(r.upper,D("30"))
    def test_force(self):
        r=calculate(replace(BASE,reason="force",quantities={"water":1}))
        self.assertEqual((r.fixed,r.upper),(D(0),D("42")))
    def test_holiday_sunday(self):
        for day,holiday in [(date(2026,12,13),False),(date(2026,12,11),True)]:
            r=calculate(replace(BASE,day=day,holiday=holiday,reason="repeat",quantities={"water":1}))
            self.assertEqual(r.upper,D("37.50"))
    def test_saturday(self):
        self.assertEqual(calculate(replace(BASE,day=date(2026,12,12),reason="repeat",quantities={"water":1})).upper,D("30"))
    def test_exempt_reasons(self):
        for reason in ("repeat","return48","transit"):
            r=calculate(replace(BASE,reason=reason,quantities={"water":1}))
            self.assertEqual((r.fixed,r.upper),(D(0),D(30)))
    def test_slop_ballast(self):
        r=calculate(replace(BASE,reason="repeat",quantities={"slop":1,"ballast":1}))
        self.assertEqual(r.upper,D(13))
    def test_delay_direction(self):
        r=calculate(replace(BASE,hours=D(6),fault="provider"))
        self.assertEqual((r.delay,r.delay_direction,r.payable),(D(120),"provider",r.selected))
        self.assertEqual(calculate(replace(BASE,hours=D(6),fault="vessel",location="offshore")).delay,D(0))
    def test_selected_vat(self):
        r=calculate(replace(BASE,discount=D(40),vat=D(20),other=D(10)))
        self.assertEqual(r.selected,D(459)); self.assertEqual(r.vat,D("93.80")); self.assertEqual(r.payable,D("562.80"))
    def test_invalid(self):
        for change in ({"quantities":{"water":-1}},{"discount":D(41)},{"vessel":"yacht","discount":D(1)},{"vessel":"yacht","quantities":{"slop":1}},{"local23":True}):
            with self.subTest(change=change),self.assertRaises(ValueError): calculate(replace(BASE,**change))
    def test_quote(self):
        xml=b'<Tarih_Date Tarih="11.12.2026"><Currency Kod="EUR"><ForexSelling>55.1</ForexSelling><BanknoteSelling>55.3</BanknoteSelling></Currency></Tarih_Date>'
        self.assertEqual(parse_quote(xml,CUTOFF,"test").value,D("55.3"))
        with self.assertRaises(ValueError): parse_quote(xml,date(2026,12,10),"test")

if __name__=="__main__":
    unittest.main()
