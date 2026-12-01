![Mesa OSINT bannerı](assets/mesa-banner.png)

# Mesa

[English](README.md) · **Türkçe**

Mesa, herkese açık profilleri, web sitelerini ve haberlerdeki geçişleri araştırmak
için geliştirilmiş açık kaynaklı bir OSINT aracıdır. Terminal veya masaüstü
uygulamasından bulguları kaynaklarıyla inceleyebilir, zaman içindeki değişimleri
karşılaştırabilir ve vaka raporlarını dışa aktarabilirsiniz.

## Kurulum

Windows, macOS ve Linux üzerinde Python 3.10 veya üzeri gerekir.

```bash
git clone https://github.com/dRafaleD/Mesa.git
cd Mesa
python -m pip install .
```

Python ortamındaki komut dizini PATH'te yoksa kaynak klasöründen `python main.py`
kullanabilirsiniz.

## Hızlı başlangıç

```bash
mesa --lang tr
mesa --gui --lang tr
mesa --lang tr --username example-user --profile quick
mesa --lang tr --email person@example.com --report html
mesa --lang tr --domain example.org
```

İngilizce varsayılandır. `--lang en` veya `--lang tr` ile dili seçebilir,
`MESA_LANG=tr` ortam değişkeniyle Türkçeyi varsayılan yapabilirsiniz.

## Araştırma araçları

| Alan | Neler yapılabilir? |
| --- | --- |
| Kullanıcı adı ve e-posta | Açık profil kontrolleri, hesap sinyalleri ve yapılandırıldıysa Have I Been Pwned ihlal sorguları |
| Alan adı ve kuruluş | DNS ve RDAP bilgileri, web arşivi, kurumun herkese açık bağlantıları ve haberlerde bahsedilme |
| Kanıt inceleme | Kaynak bağlantıları, doğrulama yöntemi, durum etiketleri ve yerel araştırma notları |
| Rapor ve geçmiş | HTML ve JSON çıktısı, risk puanı, tarama geçmişi ve karşılaştırma |

Ayrıntılı CLI seçenekleri için `mesa --lang tr --help` kullanın. Masaüstünde
**Araştırma** sekmesinden açık vakaya ait notları, ilişki haritasını ve tarama
geçmişini açabilirsiniz. `Ctrl+L` hedef alanına, `Ctrl+F` sonuç aramasına odaklanır.

Web arşivi araması, en fazla 30 kayıttan aynı adrese ait zaman aralığı en
geniş iki kaydı seçer. Karşılaştırılabilir çift yoksa arşiv dizini gösterilir.
Her sayfadan en fazla 200 farklı genel bağlantı saklanır. Bağlantı kapsamı
kısmi olduğunda bir fark, ancak karşı taraftaki bağlantılar ayrıştırıcının
kapsamı içinde eksiksizse gösterilir.

Haber araması, Google News akışından en fazla 30 kayıt işler. Başlığı veya
normalize edilmiş bağlantısı eşleşen adayları gruplar. Alternatif başlık,
bağlantı, tarih ve yayıncı bilgileri kanıtta saklanır. Zaman çizelgesi haber
akışını, makale bağlantısını ve bildirilen yayıncıyı ayrı gösterir. Sonuçlar
sınırlı kaynak kapsamına sahip, ilgisi doğrulanmamış adaylardır.

## Kanıtlar ve gizlilik

Aday eşleşmeleri ve doğrulanamayan sonuçları kontrol ederek yorumlayın. Bir
profilin varlığı kimlik veya hesap sahipliğini tek başına kanıtlamaz. Mesa'yı
yalnızca kendi dijital ayak izinizde veya açıkça yetkilendirildiğiniz kapsamda
kullanın. [Kullanım ilkeleri](ETHICS.md).

Yerel geçmişi oturum boyunca kapatmak için `--no-history` kullanın.
`--clear-history --dry-run`, tarama kayıtlarına dokunmadan temizleme
işlemini önizler. Cihazdaki tarayıcı önbelleği ve geçici dosyalar için ayrı
[Sade](https://github.com/dRafaleD/Sade) uygulaması bulunur.

## Vaka özeti paylaşma

`share` komutu kayıtlı bir Mesa vakasını veya kullanıcı adı, e-posta, alan adı
ya da açık kaynak araştırması içeren JSON raporunu özetler. Özet, satırları
tarama türüne ve sonuca göre sayar. Varsa ay aralığı da gösterilir.
Hedefler, kullanıcı adları, bağlantılar, kanıt ayrıntıları, etiketler ve
analist notları özgün dosyada kalır. Farklı taramalarda tekrarlanan gözlemler
sayılara dahil edilir.

```bash
mesa --lang tr share vaka.mesa.json --html mesa-ozet.html
mesa --lang tr share mesa_report_json.json --json --no-dates
mesa --lang tr share vaka.mesa.json --csv
```

CSV yalnızca sayı sütunlarını içerir. Masaüstünde **Araştırma → Paylaşım özeti**
ile açık vakayı ay aralığı olmadan HTML olarak kaydedebilirsiniz. Özet
yerel verilerden oluşturulur.

## Vaka kontrolü

Kayıtlı bir vakayı terminalden kontrol edebilir veya masaüstü uygulamasında
**Araştırma → Vaka kontrolü** ile açık vakayı inceleyebilirsiniz.

```bash
mesa --lang tr case-check vaka.mesa.json
mesa --lang tr case-check vaka.mesa.json --json --strict
```

Kontrol çevrimdışı çalışır ve vakayı değiştirmez. Durdurulan taramaları, eksik
veya geçersiz tarama zamanlarını, kanıtı değişen incelemeleri ve bulguyla
eşleşmeyen ya da eşleşmesi belirsiz eski kayıtları işaretler. Kanıt değişikliği
vakanın kayıt sırasındaki son gözleme göre belirlenir. Tarama numaraları
1'den başlar ve aynı sırayı izler. Çıktı, vaka başlığını veya hedef
tanımlayıcılarını içermeden sayımları ve tarama numaralarını gösterir.

Komut varsayılan olarak geçerli bir vakayı kontrol ettikten sonra 0 ile çıkar.
`--strict` seçeneğiyle inceleme gerektiğinde 1 döner. Okunamayan veya yapısı
geçersiz vakalar için çıkış kodu 2'dir.

## Kayıtlı taramaları karşılaştırma

**Araştırma → Değişiklikler** altında sonraki taramayı ve önceki referans
taramayı seçip **Taramaları karşılaştır** düğmesine tıklayın. Terminal de
aynı tarama numaralarını kullanır. Numaralar 1'den başlar.

```bash
mesa --lang tr case-compare vaka.mesa.json 1 3 --json
```

Tarama türleri ve hedefleri aynı olmalıdır. Karşılaştırma her iki taramanın
kendi gözlemlerini kullanır ve kapsam farkını veya eksikliğini gösterir.
Kapsam dışı bir bulgu için yeni gözlem yoktur. Yeni bulgu, seçilen
karşılaştırmada ortaya çıkmıştır ve ilk ne zaman var olduğunu göstermez.
Karşılaştırma çevrimdışı çalışır ve vaka dosyasını değiştirmez.

## Kayıtlı vakalarda arama

**Araştırma → Vaka arama** sekmesinde bir ifade girip aranacak dosyaları
seçin. Aynı dosyaları terminalden de verebilirsiniz.

```bash
mesa --lang tr case-find "example.org" ilk.mesa.json ikinci.mesa.json --json
```

Arama seçilen en fazla 20 vaka dosyasını çevrimdışı okur. İfadeyi platform,
durum, açıklama, profil bilgileri ve kaynak adresleri gibi kayıtlı bulgu
alanlarında arar. Harf büyüklüğü ve aksanlar eşleşmeyi etkilemez. Sonuçlar
dosya adlarını, sayıları ve 1'den başlayan tarama ve satır numaralarını
gösterir. Önceki taramadan taşınan gözlemler işaretlenir. İlk 200 konum
listelenir ve kalan eşleşmelerin tam sayısı verilir. CLI okunabilen vakaların
sonuçlarını gösterir ve seçilen bir dosya okunamazsa 2 ile çıkar.

## Kayıtlı kaynakları inceleme

Bir tarama seçip **Araştırma → Zaman çizelgesi → Seçili taramanın kaynakları** düğmesine tıklayın.

```bash
mesa --lang tr case-sources vaka.mesa.json --scan 2 --json
```

Vakanın tamamını özetlemek için tarama numarasını vermeyin. Her satır, mevcut
en doğrudan kaynak adresine göre sayılır. Kaydedilen yanıtlar, kayıtlı kaynaklar
ve yedek sonuç bağlantıları ayrı sayılır. Bağlantısı olmayan satırlarda web
dışında kanıt bulunabilir. Alan adları yol, sorgu ve parça olmadan gösterilir.
En fazla 100 kaynak alanı ve bağlantısız 100 satır listelenir. Gösterilmeyen
kayıtlar ayrıca sayılır. Komut kayıtlı vakayı çevrimdışı okur.

## Vaka dosyasının bütünlüğünü kontrol etme

**Araştırma → Zaman çizelgesi → Dosya bütünlüğü** altında dosyayı seçin.
Hesaplamak için alanı boş bırakın veya karşılaştırmak için beklenen SHA-256 özetini girin.

```bash
mesa --lang tr case-fingerprint vaka.mesa.json --json
mesa --lang tr case-fingerprint vaka.mesa.json --expect KAYITLI_SHA256
```

KAYITLI_SHA256 yerine önceden kaydettiğiniz 64 karakterlik özeti yazın.
Karşılaştırma boşluklar ve satır sonları dahil diskteki baytlar üzerinden yapılır.
Dosya değişmez. JSON bozulmuş olsa bile 20 MB'a kadar özet hesaplanabilir.
Vaka yapısını doğrulamak için case-check kullanın. Eşleşme verdiğiniz referansla
karşılaştırma sonucudur ve dosyayı kimin oluşturduğunu doğrulamaz.

Hesaplama veya eşleşmede çıkış kodu 0, uyuşmazlıkta 1, okunamayan dosya dahil
geçersiz girdide 2'dir.

## Vakadaki taramaları listeleme

Açık vakanın tarama ve grup numaralarını **Araştırma → Zaman çizelgesi → Tarama dizini** altında görebilirsiniz.

```bash
mesa --lang tr case-scans vaka.mesa.json
mesa --lang tr case-scans vaka.mesa.json --kind domain --group 1 --stopped --json
```

Filtre uygulandığında bile kayıt sırası ve 1'den başlayan tarama numaraları
korunur. Aynı türdeki ve aynı kayıtlı hedefe ait taramalar bir gruptur. Gruplar
ilk görünme sırasına göre numaralanır. case-compare için aynı gruptan iki tarama
numarası seçin. Dizin tarama profilini, varsa UTC zamanını ve önceki taramalardan
taşınan satırların sayısını gösterir. Hedef adları ve bulgu içerikleri dizine eklenmez.

## Vaka inceleme kuyruğu

**Araştırma → Zaman çizelgesi → Vaka inceleme kuyruğu** altında bir kayıt
seçin. **Bulguya git** düğmesi inceleme sekmesinde ilgili satırı açar.
Kuyruğu durum ve öncelik menüleriyle filtreleyebilirsiniz.

```bash
mesa --lang tr case-queue vaka.mesa.json
mesa --lang tr case-queue vaka.mesa.json --state stale --priority high --json
mesa --lang tr case-queue vaka.mesa.json --state stale --csv > inceleme-kuyrugu.csv
```

Kuyruk bekleyen, kararsız ve kanıtı değişen bulguları önceliğe göre listeler.
Her bulgunun son kaydını kullanırken doğrudan gözlemlere, önceki taramalardan
taşınan satırlara göre öncelik verir. İncelemesi olmayan bir bulgunun kuyruğa
girmesi için kayıtlı durumu found veya possible olmalıdır. En fazla 200 konum
gösterilir. Çıktı, hedef ve notları göstermeden tarama ve satır numarası verir.
CSV, 200 konumluk gösterim sınırından bağımsız olarak tüm eşleşmeleri içerir.

## Vaka zaman çizelgesini dışa aktarma

**Araştırma → Zaman çizelgesi** bölümünde tarih türünü seçebilir veya
YYYY-AA-GG biçiminde başlangıç ve bitiş tarihinden birini ya da ikisini girip
**Uygula** düğmesine basabilirsiniz. Her iki UTC günü aralığa dahildir.
**Tarihleri temizle** aralığı sıfırlar. **CSV dışa aktar** ve **JSON dışa aktar**
düğmeleri ekranda listelenen olayları kaydeder. Terminal aynı filtreleri destekler.

```bash
mesa --lang tr case-timeline vaka.mesa.json --json
mesa --lang tr case-timeline vaka.mesa.json --csv > zaman-cizelgesi.csv
mesa --lang tr case-timeline vaka.mesa.json --time-kind published --from 2025-01-01 --to 2025-01-31 --json
```

Çıktı en fazla 2.000 olayı tarih sırasıyla verir. Tarih türü, kaynak adresi ve
biliniyorsa toplama zamanı korunur. CSV, hesap tablosunun formül olarak
yorumlayabileceği değerleri korur. İki format da hedef adlarını, bulgu
başlıklarını ve kaynak adreslerini içerir.

## Vaka özetini açma

**Araştırma → Zaman çizelgesi → Vaka özeti** ile açık vakayı, terminalden de
kayıtlı bir vakayı özetleyebilirsiniz.

```bash
mesa --lang tr case-overview vaka.mesa.json --json
```

Özet, türe göre tarama sayılarını, dikkat isteyen taramaları ve durum ile
önceliğe göre inceleme sayılarını gösterir. Kuyruk sırasındaki ilk beş
incelemenin konumunu ve kalan kayıt sayısını verir. Hedef adları, vaka notları,
bağlantılar ve kanıt içerikleri özete eklenmez.

## Varlık envanteri karşılaştırması

Kendi envanterinizi Mesa'nın kayıtlı alan adı raporuyla karşılaştırın. Bu işlem
yerel dosyaları okur ve ağ isteği yapmaz.

```json
{
  "domain": "example.org",
  "assets": ["example.org", "app.example.org"]
}
```

Alternatif olarak `domain,hostname` sütunları olan bir UTF-8 CSV kullanın.
Tüm satırlar aynı alan adını, ana makine adları da bu alanın içini işaret
etmelidir.

```bash
mesa --lang tr inventory inventory.json mesa_report_json.json
mesa --lang tr inventory inventory.csv mesa_report_json.json --json
mesa --lang tr inventory inventory.json mesa_report_json.json --html envanter.html
```

İkinci dosya, Mesa'nın alan adı araştırmasından dışa aktarılan JSON raporudur.
Sonuç, hem envanterde hem kayıtta görülenleri, envanterde olup raporda
gözlenmeyenleri ve yalnızca kayıtta görülenleri ayırır. A/AAAA ve sertifika
verisinin kapsamı ayrıca gösterilir. Sertifika kayıtları geçmişe ait
olabilir. Bir kaydın gözlenmemesi, varlığın kaldırıldığını kanıtlamaz.

Masaüstünde **Araştırma → Envanteri karşılaştır** düğmesiyle aynı işlemi
yapabilirsiniz.

## Araştırma iş akışı hedefleri

- **Kaynak takibi:** her önemli bulgunun kaynağını, gözlem zamanını ve kaynağın neyi doğrulayabildiğini göster.
- **Tekrarlanabilir analiz:** kapsam farklarını göstererek kayıtları karşılaştır. Kaydedilen kanıtların ve inceleme kararlarının tutarlı biçimde açıldığını doğrula.
- **Vaka yönetimi:** kaydedilmiş vakalar arasında yerel bulgu araması sağla. Yeni gözlemleri önceki taramalardan taşınan kanıtlardan ayıran bir inceleme kuyruğu sun.
- **Raporlama:** kurum içi inceleme için kanıtlı rapor, paylaşım için veri içeriği azaltılmış özet üret. Temel CLI ve masaüstü akışlarını desteklenen platformlarda doğrula.

## Geliştirme

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

[Katkı rehberi](CONTRIBUTING.md) · [Güvenlik politikası](SECURITY.md) · [MIT lisansı](LICENSE)
