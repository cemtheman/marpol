# MARPOL 2.0 — Gemi atık alım hizmeti ücret hesaplayıcı

11.12.2026 tarihli 33457 sayılı Resmî Gazete Ek-1(a), Ek-1(b) ve Ek-2 esaslarına göre hesaplama. Tarihsel 2009/3 tarifesi 01.01.2010–10.12.2026 için ayrı tutulur. **Hesaplama fişi bilgilendirme amaçlıdır; fatura değildir.** Kurumun onaylı tarifesi değildir.

## Kurulum / Installation
Python 3.11 önerilir.
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m streamlit run marpol.py
```
Yerel başlatıcı: python run_app.py (127.0.0.1). Streamlit Cloud giriş dosyası değişmedi: marpol.py.
PyInstaller yeniden paketleme yapılacaksa core, services, reports, tariffs, SVG ve TTF dosyaları da dağıtıma dahil edilmelidir.

## İşlevler
- Tarih bazlı tarife ve Decimal ile kalem bazında kuruş yuvarlama.
- GT dilimleri, sabit ücret / dahil atık, özel sınıflar, açıkta / mesai, %23 ve %80 / %40 indirimler.
- TCMB BanknoteSelling ödeme tarihi XML kontrolü; başarısızsa EUR çıktısı korunur, TL için teyitli manuel kur gerekir.
- Türkçe/İngilizce arayüz ve PDF, tarife tablosu ve normal ticari gemi senaryo karşılaştırması.
- KDV, mutabakat bedeli, MKTS ve kusura bağlı tazminat ayrı gösterilir.

## Mevzuat kaynakları
- [11.12.2026 RG 33457 ekleri](https://www.resmigazete.gov.tr/eskiler/2026/12/20261211-12-1.pdf)
- [2009/3](https://www.resmigazete.gov.tr/eskiler/2009/06/20090605-10.htm)
- [TCMB kurlar](https://www.tcmb.gov.tr/kurlar/today.xml)

## Uygulama kararları ve doğrulama kapısı
- Hizmet tarihi tarife sürümünü, ödeme tarihi kuru belirler. Geçiş dönemindeki sözleşme/işlem özel durumları ayrıca teyit edilmeli.
- Ek-2/10, 2026: 1(a) değişken kalemlerde %40; 1(b) yalnız IV için %80; diğer 1(b) kalemlerde isteğe bağlı indirim yok. Ek-2/11 %23, balıkçı ve küçük ölçekli taşıma sınıflarında zorunlu; gezi ve tarifeli sefer statüsünde kullanıcı özel faaliyet şartlarını teyit eder; %80 ayrıca çarpan olarak uygulanır. Bu yorum kurum tarafından onaylanmalıdır.
- Ek-2/9: Cumartesi 08–17 mesai kabul edilir; pazar ve resmi tatiller zamlıdır. Takvim kütüphanesi ve yarım günler operatör tarafından doğrulanmalıdır.
- Çakışan uğraksız/mücbir sebep ve 1(b) durumları bloke edilir; hukuki teyit gerekir. 2009 tarihsel sınıflandırma ve geçmiş kur türü ayrıca doğrulanmalı.
- Ek-2/13: süre tek atık hizmeti için hesaplanır; kesirli saat orantılıdır (teyit gerekir). Tazminat toplam hizmet ücretine otomatik eklenmez/mahsup edilmez; kusurlu taraf ayrıca gösterilir.
- MKTS bedeli, anlaşma bedeli, KDV oranı ve kur manuel ise kullanıcı tarafından doğrulanır. MKTS otomatik tahsilat entegrasyonu yoktur. KDV örnek oranı otomatik varsayılmaz.
- Tarife tabloları mevzuat üst sınırlarıdır; işletme tarifesinin yayımlanması, tahsilat süreçleri, istisna ve vergi kararı işletmenin sorumluluğundadır.
- Bu paket canlı uygulama ve kurum kabul testleri tamamlanana kadar geliştirme adayıdır. Otomatik testler yazılmıştır; çalıştırılmadan PASS kabul edilmez.
