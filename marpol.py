"""MARPOL 2.0 – waste fee calculator; retains original Streamlit entry point."""
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
import streamlit as st
from core.calculator import Request, calculate, CUTOFF, START, KEYS, LIMITS, money, load_tariff
from core.holidays_tr import official_holiday
from services.tcmb import fetch_rate
from reports.pdf_generator import generate_pdf

st.set_page_config(page_title="MARPOL 2.0",page_icon="🚢",layout="wide")
lang=st.sidebar.radio("Dil / Language",["Türkçe","English"])
en=lang=="English"
def tr(a,b): return b if en else a
def fmt(x): return f"{x:,.2f}" if en else f"{x:,.2f}".translate(str.maketrans(",.",".,"))
def euro(x): return fmt(x)+" €"
ROOT=Path(__file__).resolve().parent
logo=ROOT/"mbblogo.svg"
if logo.exists():
    # Streamlit 1.41 reads SVG paths using the OS default encoding.
    # Pass UTF-8 SVG markup directly, without its XML declaration or DOCTYPE.
    svg = logo.read_text(encoding="utf-8-sig")
    start = svg.find("<svg")
    if start >= 0:
        st.image(svg[start:], width=260)
st.title(tr("MARPOL 2.0 | Gemi Atık Alım Ücretleri","MARPOL 2.0 | Ship Waste Reception Fees"))
st.caption(tr("Resmî Gazete 11.12.2026 / 33457 · Hesaplama aracı, fatura değildir.",
              "Official Gazette 11 Dec 2026 / 33457 · Estimate, not an invoice."))
today=datetime.now(ZoneInfo("Europe/Istanbul")).date()
tab,tariff_tab,compare=st.tabs([tr("Hesaplama","Calculator"),tr("Tarifeler / Tariffs","Tariffs / Tarifeler"),tr("Tarife analizi","Tariff analysis")])
names={"normal":tr("Ticari / diğer","Commercial / other"),"public":tr("Kamu mülkiyetinde ticari olmayan devlet gemisi","Non-commercial state vessel in public ownership"),
       "tanker":tr("Kabotaj tankeri","Cabotage tanker"),"cabotage":tr("Kabotaj diğer gemi","Other cabotage ship"),
       "yacht":tr("Yat / tekne (en çok 12 yolcu)","Yacht / boat (max 12 passengers)"),
       "tour":tr("Gezinti / tenezzüh teknesi","Excursion boat"),"scheduled":tr("Liman seferi, tarifeli ve düzenli hat izinli yolcu gemisi","Licensed scheduled port passenger vessel"),
       "fishing":tr("Balıkçı teknesi (Ek-1b kapsamı teyitli)","Fishing boat (Annex 1b eligibility confirmed)"),
       "small_transport":tr("Küçük ölçekli kıyı / ada yolcu taşıma (Ek-1b teyitli)","Small coastal / island passenger vessel (Annex 1b confirmed)")}
waste={"slop":"Slop","ballast":tr("Kirli balast","Dirty ballast"),"oil":tr("Ek-I: Sintine, slaç, atık yağ","Annex I: Bilge, sludge, waste oil"),
       "water":tr("Ek-IV: Evsel atık su","Annex IV: Sewage"),"garbage":tr("Ek-V: A/B/C/D/H (veya Ek-1b katı atık)","Annex V: A/B/C/D/H (or Annex 1b solid waste)")}
@st.cache_data(ttl=3600,show_spinner=False)
def quote(day):
    try:
        return fetch_rate(day), None
    except Exception as exc:
        # Cache failures too, so adjusting quantities does not repeat network timeouts.
        return None, type(exc).__name__

with tab:
    left,right=st.columns(2)
    with left:
        st.subheader(tr("Gemi ve sefer","Vessel and voyage"))
        with st.expander(tr("Gemi kimliği (isteğe bağlı)","Vessel identity (optional)")):
            ship=st.text_input(tr("Gemi adı","Vessel name"),max_chars=120)
            ident=st.text_input(tr("IMO / kayıt no","IMO / registration"),max_chars=40)
        day=st.date_input(tr("Hizmet tarihi","Service date"),today,min_value=START)
        modern=day>=CUTOFF
        st.caption("2026-12-11" if modern else "2009/3 (2010-01-01)")
        hour=st.time_input(tr("Hizmet saati","Service time"),time(10))
        gt=int(st.number_input("GT",min_value=0,max_value=1_000_000,value=1500,step=1))
        choices=[k for k in names if modern or k not in ("tour","fishing","small_transport")]
        vessel=st.selectbox(tr("Gemi statüsü","Vessel class"),choices,format_func=names.get)
        reason_names={"first":tr("İlk atık teslimi","First reception"),"repeat":tr("Sabit ücret ödendi; tekrar / başka tesiste teslim","Fixed fee paid; repeat / other facility"),
                      "return48":tr("Yurt dışından 48 saat içinde dönüş","Return from foreign port within 48 hours"),
                      "transit":tr("Uğraksız sefer","Non-calling voyage"),"force":tr("Mücbir sebep; ilk limandan önce","Force majeure before first port")}
        reason=st.selectbox(tr("Sefer durumu","Voyage status"),[k for k in reason_names if modern or k!="force"],format_func=reason_names.get)
        loc_names={"alongside":tr("Yanaşık / liman içi","Alongside"),"technical":tr("Liman/platform teknik nedeni ile yanaşamıyor","Cannot berth due to port/platform technical reason"),"offshore":tr("Açıkta atık alımı","Offshore")}
        loc=st.selectbox(tr("Hizmet yeri","Service location"),list(loc_names),format_func=loc_names.get)
        try: holiday_default,holiday_name=official_holiday(day,hour)
        except Exception:
            holiday_default,holiday_name=False,""
            st.warning(tr("Tatil takvimi doğrulanamadı; elle teyit edin.","Calendar unavailable; verify manually."))
        holiday=holiday_default
        if holiday_name: st.caption(holiday_name)
        with st.expander(tr("Tatil durumunu değiştir","Override holiday status")):
            holiday=st.checkbox(tr("Resmî tatil / yarım gün tatili (teyit edin)","Official holiday / half-day (verify)"),value=holiday_default,key=f"holiday-{day}-{hour}")
    with right:
        st.subheader(tr("Atık miktarları (m³)","Waste quantities (m³)"))
        blue=modern and ((vessel=="tanker" and gt<=150) or (vessel=="cabotage" and gt<400) or vessel in ("yacht","tour","scheduled","fishing","small_transport"))
        q={k:Decimal(str(st.number_input(waste[k],min_value=0.0,max_value=100000.0,step=.1,format="%.3f",key=f"qty-{k}-{blue}"))) for k in KEYS if not blue or k not in ("slop","ballast")}
        local23=False
        if blue and vessel in ("fishing","small_transport"):
            local23=True
            st.info(tr("Ek-2/11: bu statüde %23 indirim zorunludur.","Annex 2/11: mandatory 23% reduction for this class."))
        elif blue and vessel in ("tour","scheduled"):
            local23=st.checkbox(tr("Ek-2/11 kapsamındaki %23 indirim şartları teyit edildi","Annex 2/11 mandatory 23% eligibility confirmed"))
        discount=Decimal(0); water_disc=Decimal(0)
        if blue:
            water_disc=Decimal(st.slider(tr("Ek-IV isteğe bağlı indirim (%)","Annex IV optional discount (%)"),0,80,0))
        else:
            discount=Decimal(st.slider(tr("Atık birim ücretinde indirim (%)","Waste fee discount (%)"),0,40,0))
        with st.expander(tr("Diğer ücretler / süre aşımı / KDV","Other fees / delay / VAT")):
            other=Decimal(str(st.number_input(tr("Tarife dışı atık için teyitli anlaşma bedeli (€)","Confirmed agreed fee for unlisted waste (€)"),min_value=0.,step=1.)))
            mkts=Decimal(str(st.number_input(tr("TÜÇA MKTS teyitli bedeli (€)","Confirmed TÜÇA MKTS service fee (€)"),min_value=0.,step=1.))) if blue else Decimal(0)
            delays={"slop":"Slop","ballast":waste["ballast"],"bilge":tr("Sintine","Bilge"),"sludge":tr("Slaç","Sludge"),"waste_oil":tr("Atık yağ","Waste oil"),"noxious":tr("Zehirli sıvı atık","Noxious liquid waste"),"water":waste["water"],"garbage":waste["garbage"],"annex6":"MARPOL VI"}
            delay_type=st.selectbox(tr("Süreye tabi atık","Timed waste"),[k for k in LIMITS if modern or k!="annex6"],format_func=delays.get)
            hours=Decimal(str(st.number_input(tr("Hizmet süresi (saat)","Service duration (hours)"),min_value=0.,step=.5)))
            fault=st.selectbox(tr("Kusurlu taraf","Responsible party"),["none","vessel","provider"],format_func=lambda x:{"none":tr("Yok","None"),"vessel":tr("Gemi","Vessel"),"provider":tr("Atık alım yükümlüsü","Reception provider")}[x])
            vat=Decimal(str(st.number_input(tr("Teyitli KDV oranı (%) — 0 ise hariç","Confirmed VAT (%) — 0 excludes VAT"),min_value=0.,max_value=100.,step=1.)))
            st.caption(tr("KDV yalnız seçili hizmet + anlaşma bedeline uygulanır; MKTS ve tazminat ayrı değerlendirilir.","VAT applies only to selected service + agreed fee; assess MKTS and compensation separately."))
        st.subheader(tr("Döviz kuru","Exchange rate"))
        pay_day=st.date_input(tr("Ödeme tarihi","Payment date"),today,min_value=START)
        rate=None; rate_note=tr("Yalnız EUR","EUR only")
        override=st.checkbox(tr("Kur bilgisini manuel gir","Enter exchange rate manually"),value=False)
        if not override:
            fx,fx_error=quote(pay_day)
            if fx is not None:
                rate=fx.value
                rate_note=f"TCMB BanknoteSelling | {fx.day} | {fx.source}"
                st.success(f"TCMB · {fx.day:%d.%m.%Y} · 1 EUR = {fx.value} TRY")
                if not modern: st.warning(tr("Tarihsel işlem için geçerli kur türünü ayrıca teyit edin.","Verify historical applicable rate type separately."))
            else:
                st.warning(tr("Ödeme tarihine ait efektif satış kuru alınamadı. TL hesaplaması için teyitli kur girin veya yeniden sorgulayın.","Exact-date banknote selling rate unavailable. Enter a verified rate or retry."))
                if st.button(tr("Kuru yeniden sorgula","Retry rate lookup")):
                    quote.clear()
                    st.rerun()
        if override or rate is None:
            manual=st.number_input("EUR/TRY",min_value=0.,value=0.,step=.0001,format="%.4f",key=f"manual-rate-{pay_day}")
            source=st.text_input(tr("Kur tarihi ve dayanağı (zorunlu)","Rate date and source (required)"),max_chars=160,key=f"manual-source-{pay_day}")
            if manual>0 and source.strip():
                rate=Decimal(str(manual)); rate_note=tr("Manuel: ","Manual: ")+source
    if pay_day<day: st.warning(tr("Ödeme hizmetten önce: tarihleri ve uygulanacak tarifeyi teyit edin.","Payment precedes service: verify dates and applicable tariff."))
    try:
        request=Request(day,hour,gt,vessel,reason,loc,holiday,local23,q,other,mkts,delay_type,hours,fault,discount,water_disc,vat)
        result=calculate(request)
    except (ValueError,ArithmeticError) as exc:
        st.error(str(exc)); result=None
    if result:
        st.divider()
        a,b,c=st.columns(3)
        a.metric(tr("Asgari tarife (KDV hariç)","Minimum tariff (excl. VAT)"),euro(result.lower))
        b.metric(tr("Azami tarife (KDV hariç)","Maximum tariff (excl. VAT)"),euro(result.upper))
        c.metric(tr("Seçilen hizmet tarifesi","Selected service tariff"),euro(result.selected))
        if rate is not None:
            a.metric(tr("Asgari TL","Minimum TRY"),fmt(money(result.lower*rate))+" ₺")
            b.metric(tr("Azami TL","Maximum TRY"),fmt(money(result.upper*rate))+" ₺")
            c.metric(tr("Seçilen hizmet TL","Selected service TRY"),fmt(money(result.selected*rate))+" ₺")
        if result.other or result.mkts or result.vat:
            st.metric(tr("Seçilen toplam (ayrı kalemler dahil)","Selected total (incl. separate items)"),euro(result.payable))
            if rate is not None: st.metric(tr("Toplam TL","Total TRY"),fmt(money(result.payable*rate))+" ₺")
        if result.delay:
            st.warning(tr("Ayrı gecikme tazminatı: ","Separate delay compensation: ")+euro(result.delay)+" | "+result.delay_direction)
        columns=[tr("Atık","Waste"),"m³",tr("Dahil","Included"),tr("Ücretli","Billable"),"€/m³",tr("Katsayı","Factor"),tr("Tavan €","Max €"),tr("Seçilen €","Selected €")]
        rows=[[waste[x.key],str(x.quantity),str(x.allowance),str(x.billable),str(x.base_rate),str(x.factor),fmt(x.upper),fmt(x.selected)] for x in result.lines if x.quantity or x.allowance]
        st.dataframe([dict(zip(columns,row)) for row in rows],use_container_width=True,hide_index=True)
        totals=[[tr("Kalem","Item"),tr("Tutar","Amount")],[tr("Sabit ücret","Fixed fee"),fmt(result.fixed)],
                [tr("Asgari hizmet","Minimum service"),fmt(result.lower)],[tr("Azami hizmet","Maximum service"),fmt(result.upper)],
                [tr("Seçilen hizmet","Selected service"),fmt(result.selected)],[tr("Anlaşma","Agreed fee"),fmt(result.other)],
                ["MKTS",fmt(result.mkts)],["KDV / VAT",fmt(result.vat)],[tr("Toplam","Total"),fmt(result.payable)],
                [tr("Ayrı tazminat","Separate compensation")+" ("+result.delay_direction+")",fmt(result.delay)]]
        for item in totals[1:]:
            item[1] += " €"
        if rate is not None:
            totals.extend([[tr("Asgari hizmet (TL)","Minimum service (TRY)"),fmt(money(result.lower*rate))+" ₺"],
                           [tr("Azami hizmet (TL)","Maximum service (TRY)"),fmt(money(result.upper*rate))+" ₺"],
                           [tr("Seçilen hizmet (TL)","Selected service (TRY)"),fmt(money(result.selected*rate))+" ₺"],
                           [tr("Toplam (TL)","Total (TRY)"),fmt(money(result.payable*rate))+" ₺"]])
        st.table([dict(zip(totals[0],x)) for x in totals[1:]])
        notes=list(result.references)+list(result.warnings)+[tr("Bilgilendirme amaçlıdır; işletme tarifesi, mevzuat ve vergi durumu teyit edilmelidir.","Estimate only; verify operator tariff, applicable law and tax status."),
              tr("Tebliğ Ek-2/16–20: muaf limanlarda anlaşmalı yükümlü; ayrılmadan ödeme; banka/MKTS usulü.","Annex 2/16–20: contracted provider at exempt ports; payment before departure; bank/MKTS process.") if modern else "2009/3"]
        for note in result.warnings: st.warning(note)
        st.caption(" · ".join(result.references))
        meta=[[tr("Parametre","Parameter"),tr("Değer","Value")],[tr("Gemi","Vessel"),ship+" "+ident],
              ["GT",gt],[tr("Statü / sefer","Class / voyage"),names[vessel]+" / "+reason_names[reason]],
              [tr("Hizmet","Service"),f"{day} {hour:%H:%M} | {loc_names[loc]} | holiday={holiday}"],
              [tr("Tarife","Tariff"),result.tariff+" | "+result.schedule],[tr("Ödeme / kur","Payment / rate"),f"{pay_day} | {rate_note} | {rate or '-'}"],
              [tr("İndirimler","Discounts"),f"1(a)={discount}% | IV={water_disc}% | 23%={local23}"]]
        try:
            pdf=generate_pdf(tr("Atık alım hesaplama fişi","Waste fee calculation sheet"),meta,[columns]+rows,totals,notes)
            st.download_button(tr("PDF hesaplama fişini indir","Download PDF calculation sheet"),pdf,file_name=f"MARPOL_{day}.pdf",mime="application/pdf",type="primary",use_container_width=True)
        except Exception as exc:
            st.error(tr("PDF oluşturulamadı: ","PDF generation failed: ")+str(exc))
with tariff_tab:
    for day_ in (CUTOFF,START):
        data=load_tariff(day_)
        st.subheader(data["effective"])
        st.dataframe([{"GT max":str(b["max"]) if b["max"] is not None else "∞","Fixed / Sabit (€)":b["fee"],"I (m³)":b["allowance"]["oil"],"IV (m³)":b["allowance"]["water"],"V (m³)":b["allowance"]["garbage"]} for b in data["bands"]],hide_index=True,use_container_width=True)
        st.table([{"Atık / Waste":waste[k],"EUR/m³":v} for k,v in data["rates"].items()])
        if "blue" in data: st.table([{"Atık / Waste":waste[k],"Ek/Annex 1(b) EUR/m³":v} for k,v in data["blue"].items()])
        st.markdown(f"[Resmî Gazete / Official Gazette]({data['source']})")
    st.caption(tr("Bunlar mevzuat üst sınırlarıdır, işletmenin yayımlanmış tarifesi değildir.","These are statutory ceilings, not a published operator tariff."))
with compare:
    st.caption(tr("Aynı GT ve atık miktarı ile ilk teslim, normal ticari gemi, yanaşık ve mesai içi. KDV hariç.","Same GT and quantities; first reception, normal commercial ship, alongside, business hours. Excludes VAT."))
    cg=int(st.number_input("GT (analysis)",min_value=0,value=1500,step=1,key="cgt"))
    cq={k:Decimal(str(st.number_input(waste[k],min_value=0.,value=0.,step=.1,key="c-"+k))) for k in KEYS}
    old=calculate(Request(date(2026,12,10),time(10),cg,quantities=cq))
    new=calculate(Request(CUTOFF,time(10),cg,quantities=cq))
    st.table([{"Tarife / Tariff":r.tariff,"Min EUR":fmt(r.lower),"Max EUR":fmt(r.upper)} for r in (old,new)])
    st.metric(tr("Azami fark","Ceiling difference"),euro(new.upper-old.upper))
    count=int(st.number_input(tr("Yıllık eşdeğer işlem sayısı","Annual equivalent transactions"),min_value=0,value=1,step=1))
    st.metric(tr("Yıllık azami senaryo farkı","Annual ceiling scenario difference"),euro((new.upper-old.upper)*count))
    st.caption(tr("Tahmin senaryosu; gerçek gelir veya işletme tarifesi değildir.","Scenario only; not actual revenue or operator tariff."))
