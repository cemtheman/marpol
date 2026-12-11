"""MARPOL 2.0 – waste fee calculator; retains original Streamlit entry point."""
from base64 import b64encode
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
import streamlit as st
from core.calculator import Request, calculate, CUTOFF, START, KEYS, LIMITS, money, load_tariff
from core.holidays_tr import official_holiday
from core.presentation import quantity, quantity_text
from services.tcmb import fetch_rate
from reports.pdf_generator import generate_pdf

st.set_page_config(page_title="MARPOL 2.0",page_icon="🚢",layout="wide",initial_sidebar_state="collapsed")
st.markdown("""<style>
/* Use the stable Streamlit test ID, and override the responsive default. */
[data-testid="stMainBlockContainer"], [data-testid="stAppViewBlockContainer"], .block-container {
    max-width: 1200px;
    padding-top: 4.5rem !important;
    padding-bottom: 1.5rem;
}
.marpol-brand {padding: 6px 0; width: 100%; line-height: 0;}
.marpol-brand img {display: block; width: 400px; max-width: 100%; height: auto; aspect-ratio: 8000 / 878.6; object-fit: contain;}
@media (max-width: 768px) {
    [data-testid="stMainBlockContainer"], [data-testid="stAppViewBlockContainer"], .block-container {
        padding-top: 5.75rem !important;
    }
}
[data-testid="stVerticalBlock"] {gap: .75rem;}
[data-testid="stHeadingWithActionElements"] h1 {font-size: 1.75rem; line-height: 1.22; margin: 0;}
[data-testid="stHeadingWithActionElements"] h3 {font-size: 1.05rem; margin: 0;}
[data-testid="stMetricValue"] {font-size: 1.75rem;}
[data-testid="stDownloadButton"] button {background: #00407a; color: white; border-color: #00407a;}
[data-testid="stDownloadButton"] button:hover {background: #07558e; color: white;}
</style>""",unsafe_allow_html=True)
logo_col,lang_col=st.columns([4,1])
with lang_col:
    lang=st.radio("Dil / Language",["Türkçe","English"],horizontal=True,label_visibility="collapsed")
en=lang=="English"
def tr(a,b): return b if en else a
def fmt(x): return f"{x:,.2f}" if en else f"{x:,.2f}".translate(str.maketrans(",.",".,"))
def euro(x): return fmt(x)+" €"
ROOT=Path(__file__).resolve().parent
logo=ROOT/"mbblogo.svg"
with logo_col:
    if logo.exists():
        # Render the original SVG in an explicitly sized responsive image.
        # Avoid Streamlit's image wrapper and its SVG size normalization.
        encoded=b64encode(logo.read_bytes()).decode("ascii")
        st.markdown(
            f'<div class="marpol-brand"><img src="data:image/svg+xml;base64,{encoded}" '
            'width="400" height="44" alt="T.C. Muğla Büyükşehir Belediyesi"></div>',
            unsafe_allow_html=True,
        )
st.title(tr("Gemilerden Atık Alım Hizmeti Ücret Hesaplayıcı","Ship Waste Reception Fee Calculator"))
st.caption(tr("Resmî Gazete 11.12.2026 / 33457 · Hesaplama aracı, fatura değildir. · v2.0.1",
              "Official Gazette 11 Dec 2026 / 33457 · Estimate, not an invoice. · v2.0.1"))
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
    summary=st.container()
    left,right=st.columns(2,gap="large")
    with left:
        st.subheader(tr("Gemi ve sefer bilgileri","Vessel and voyage"))
        dcol,tcol=st.columns(2)
        day=dcol.date_input(tr("Hizmet tarihi","Service date"),today,min_value=START)
        modern=day>=CUTOFF
        hour=tcol.time_input(tr("Hizmet saati","Service time"),time(10))
        gt=int(st.number_input(tr("Gros tonaj (GT)","Gross tonnage (GT)"),min_value=0,max_value=1_000_000,value=1500,step=1))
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
        st.caption(tr("Tarife: ","Tariff: ")+("11.12.2026" if modern else "2009/3"))
    with right:
        st.subheader(tr("Atık miktarları (m³)","Waste quantities (m³)"))
        blue=modern and ((vessel=="tanker" and gt<=150) or (vessel=="cabotage" and gt<400) or vessel in ("yacht","tour","scheduled","fishing","small_transport"))
        q={k:quantity(st.number_input(waste[k],min_value=0.0,max_value=100000.0,step=.1,format="%.3f",key=f"qty-{k}-{blue}")) for k in KEYS if not blue or k not in ("slop","ballast")}
        local23=False
        if blue and vessel in ("fishing","small_transport"):
            local23=True
            st.info(tr("Ek-2/11: bu statüde %23 indirim zorunludur.","Annex 2/11: mandatory 23% reduction for this class."))
        elif blue and vessel in ("tour","scheduled"):
            local23=st.checkbox(tr("Ek-2/11 kapsamındaki %23 indirim şartları teyit edildi","Annex 2/11 mandatory 23% eligibility confirmed"))
    with st.expander(tr("İsteğe bağlı ayrıntılar • İndirim, KDV, gemi kimliği, ödeme ve diğer ücretler","Optional details • Discount, VAT, vessel identity, payment and other fees")):
        opt_left,opt_right=st.columns(2)
        with opt_left:
            ship=st.text_input(tr("Gemi adı (isteğe bağlı)","Vessel name (optional)"),max_chars=120)
            ident=st.text_input(tr("IMO / kayıt no","IMO / registration"),max_chars=40)
            holiday=st.checkbox(tr("Resmî tatil / yarım gün tatili","Official holiday / half-day"),value=holiday_default,key=f"holiday-{day}-{hour}")
            discount=Decimal(0); water_disc=Decimal(0)
            if blue:
                water_disc=Decimal(st.slider(tr("Ek-IV isteğe bağlı indirim (%)","Annex IV optional discount (%)"),0,80,0))
            else:
                discount=Decimal(st.slider(tr("Atık birim ücretinde indirim (%)","Waste fee discount (%)"),0,40,0))
            pay_day=st.date_input(tr("Ödeme tarihi","Payment date"),day,min_value=START,key=f"payment-{day}")
            override=st.checkbox(tr("Kur bilgisini manuel gir","Enter exchange rate manually"),value=False)
        with opt_right:
            other=Decimal(str(st.number_input(tr("Tarife dışı atık için teyitli anlaşma bedeli (€)","Confirmed agreed fee for unlisted waste (€)"),min_value=0.,step=1.)))
            mkts=Decimal(str(st.number_input(tr("TÜÇA MKTS teyitli bedeli (€)","Confirmed TÜÇA MKTS service fee (€)"),min_value=0.,step=1.))) if blue else Decimal(0)
            delays={"slop":"Slop","ballast":waste["ballast"],"bilge":tr("Sintine","Bilge"),"sludge":tr("Slaç","Sludge"),"waste_oil":tr("Atık yağ","Waste oil"),"noxious":tr("Zehirli sıvı atık","Noxious liquid waste"),"water":waste["water"],"garbage":waste["garbage"],"annex6":"MARPOL VI"}
            delay_type=st.selectbox(tr("Süreye tabi atık","Timed waste"),[k for k in LIMITS if modern or k!="annex6"],format_func=delays.get)
            hours=Decimal(str(st.number_input(tr("Hizmet süresi (saat)","Service duration (hours)"),min_value=0.,step=.5)))
            fault=st.selectbox(tr("Kusurlu taraf","Responsible party"),["none","vessel","provider"],format_func=lambda x:{"none":tr("Yok","None"),"vessel":tr("Gemi","Vessel"),"provider":tr("Atık alım yükümlüsü","Reception provider")}[x])
            vat=Decimal(str(st.number_input(tr("Teyitli KDV oranı (%) — 0 ise hariç","Confirmed VAT (%) — 0 excludes VAT"),min_value=0.,max_value=100.,step=1.)))
            st.caption(tr("KDV yalnız seçili hizmet + anlaşma bedeline uygulanır; MKTS ve tazminat ayrı değerlendirilir.","VAT applies only to selected service + agreed fee; assess MKTS and compensation separately."))
    with st.container():
        rate=None; rate_note=tr("Yalnız EUR","EUR only")
        rate_display=""
        if not override:
            fx,fx_error=quote(pay_day)
            if fx is not None:
                rate=fx.value
                rate_note=f"TCMB BanknoteSelling | {fx.day} | {fx.source}"
                rate_display=f"TCMB · {fx.day:%d.%m.%Y} · 1 EUR = {quantity_text(fx.value, en, 4)} TL"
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
                rate_display=tr("Manuel kur","Manual rate")+f" · 1 EUR = {quantity_text(rate,en,4)} TL"
    if pay_day<day: st.warning(tr("Ödeme hizmetten önce: tarihleri ve uygulanacak tarifeyi teyit edin.","Payment precedes service: verify dates and applicable tariff."))
    try:
        request=Request(day,hour,gt,vessel,reason,loc,holiday,local23,q,other,mkts,delay_type,hours,fault,discount,water_disc,vat)
        result=calculate(request)
    except (ValueError,ArithmeticError) as exc:
        st.error(str(exc)); result=None
    if result:
        with summary:
            st.caption(tr("UYGULANABİLECEK ÜCRET SINIRLARI · KDV hariç","APPLICABLE FEE LIMITS · Excl. VAT")+((" | "+rate_display) if rate_display else ""))
            lo,hi=st.columns(2)
            for panel,label,amount,color in ((lo,tr("ASGARİ (TABAN)","MINIMUM"),result.lower,"#177346"),(hi,tr("AZAMİ (TAVAN)","MAXIMUM"),result.upper,"#00407A")):
                primary=fmt(money(amount*rate))+" ₺" if rate is not None else euro(amount)
                secondary=euro(amount) if rate is not None else tr("TL kuru bekleniyor","TRY rate unavailable")
                panel.markdown(f"""<div style="background:#fff;border:1px solid #d4e0ea;border-left:5px solid {color};border-radius:9px;padding:12px 16px">
                <div style="font-size:.8rem;font-weight:700;color:{color}">{label}</div>
                <div style="font-size:1.85rem;line-height:1.25;color:#172c42;font-weight:700">{primary}</div>
                <div style="font-size:.92rem;color:#526478">{secondary}</div></div>""",unsafe_allow_html=True)
            if discount or water_disc or result.other or result.mkts or result.vat:
                selected=euro(result.payable)+(f" / {fmt(money(result.payable*rate))} ₺" if rate is not None else "")
                st.caption(tr("Seçilen toplam: ","Selected total: ")+selected)
        if result.delay:
            st.warning(tr("Ayrı gecikme tazminatı: ","Separate delay compensation: ")+euro(result.delay))
        columns=[tr("Atık","Waste"),"m³",tr("Dahil","Included"),tr("Ücretli","Billable"),"€/m³",tr("Katsayı","Factor"),tr("Tavan €","Max €"),tr("Seçilen €","Selected €")]
        rows=[[waste[x.key],quantity_text(x.quantity,en),quantity_text(x.allowance,en),quantity_text(x.billable,en),fmt(x.base_rate),quantity_text(x.factor,en,4),fmt(x.upper),fmt(x.selected)] for x in result.lines if x.quantity or x.allowance]
        totals=[[tr("Ücret bileşeni","Fee component"),tr("ASGARİ","MINIMUM"),tr("AZAMİ","MAXIMUM")],
                [tr("Sabit ücret","Fixed fee"),euro(result.fixed),euro(result.fixed)],
                [tr("Atık alım ücreti","Waste fee"),euro(result.lower-result.fixed),euro(result.upper-result.fixed)],
                [tr("Toplam hizmet (EUR)","Service total (EUR)"),euro(result.lower),euro(result.upper)]]
        if rate is not None:
            totals.append([tr("Toplam hizmet (TL)","Service total (TRY)"),fmt(money(result.lower*rate))+" ₺",fmt(money(result.upper*rate))+" ₺"])
        if discount or water_disc or result.other or result.mkts or result.vat:
            totals.append([tr("Seçilen hizmet","Selected service"),"",euro(result.selected)])
        for label,value in ((tr("Mutabakat","Agreed fee"),result.other),("MKTS",result.mkts),("KDV / VAT",result.vat)):
            if value: totals.append([label,"",euro(value)])
        if result.other or result.mkts or result.vat:
            totals.append([tr("Seçilen genel toplam","Selected total"),"",euro(result.payable)+(f" / {fmt(money(result.payable*rate))} ₺" if rate is not None else "")])
        if result.delay:
            party=tr("Gemi kusuru","Vessel fault") if result.delay_direction=="vessel" else tr("Hizmet sağlayıcı kusuru","Provider fault")
            totals.append([tr("Ayrı tazminat","Separate compensation")+" · "+party,"",euro(result.delay)])
        notes=list(result.references)+list(result.warnings)+[tr("Bilgilendirme amaçlıdır; işletme tarifesi, mevzuat ve vergi durumu teyit edilmelidir.","Estimate only; verify operator tariff, applicable law and tax status."),
              tr("Tebliğ Ek-2/16–20: muaf limanlarda anlaşmalı yükümlü; ayrılmadan ödeme; banka/MKTS usulü.","Annex 2/16–20: contracted provider at exempt ports; payment before departure; bank/MKTS process.") if modern else "2009/3"]
        for note in result.warnings: st.warning(note)
        yes_no=lambda v:tr("Evet","Yes") if v else tr("Hayır","No")
        meta=[[tr("Gemi ve işlem bilgileri","Vessel and service"),tr("Değer","Value")],
              ["GT",gt],[tr("Statü / sefer","Class / voyage"),names[vessel]+" / "+reason_names[reason]],
              [tr("Hizmet","Service"),f"{day:%d.%m.%Y} {hour:%H:%M} · {loc_names[loc]}"],
              [tr("Resmî tatil","Official holiday"),yes_no(holiday)],
              [tr("Tarife","Tariff"),result.tariff+" · Ek/Annex "+result.schedule],
              [tr("Ödeme tarihi / kur","Payment date / rate"),f"{pay_day:%d.%m.%Y} · "+(rate_display or tr("Kur alınamadı","Rate unavailable"))]]
        if ship.strip() or ident.strip(): meta.insert(1,[tr("Gemi","Vessel"),(ship+" "+ident).strip()])
        if discount or water_disc or local23:
            meta.append([tr("İndirim","Discount")," · ".join(x for x in (f"Ek/Annex 1(a): %{discount}" if discount else "",f"Ek/Annex IV: %{water_disc}" if water_disc else "",tr("Yerel indirim: %23","Local discount: 23%") if local23 else "") if x)])
        if rate is not None:
            notes.append(tr("Kur dayanağı: ","Rate source: ")+rate_note)
        with st.expander(tr("Ayrıntılı hesaplama dökümü","Detailed calculation")):
            if rows: st.dataframe([dict(zip(columns,row)) for row in rows],use_container_width=True,hide_index=True)
            st.table([dict(zip(totals[0],x)) for x in totals[1:]])
            st.caption(" · ".join(result.references))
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
    cq={k:quantity(st.number_input(waste[k],min_value=0.,value=0.,step=.1,format="%.3f",key="c-"+k)) for k in KEYS}
    old=calculate(Request(date(2026,12,10),time(10),cg,quantities=cq))
    new=calculate(Request(CUTOFF,time(10),cg,quantities=cq))
    st.table([{"Tarife / Tariff":r.tariff,"Min EUR":fmt(r.lower),"Max EUR":fmt(r.upper)} for r in (old,new)])
    st.metric(tr("Azami fark","Ceiling difference"),euro(new.upper-old.upper))
    count=int(st.number_input(tr("Yıllık eşdeğer işlem sayısı","Annual equivalent transactions"),min_value=0,value=1,step=1))
    st.metric(tr("Yıllık azami senaryo farkı","Annual ceiling scenario difference"),euro((new.upper-old.upper)*count))
    st.caption(tr("Tahmin senaryosu; gerçek gelir veya işletme tarifesi değildir.","Scenario only; not actual revenue or operator tariff."))
