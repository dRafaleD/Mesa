![Mesa OSINT bannerı](assets/mesa-banner.png)

# Mesa

[English](README.md) · **Türkçe**

Mesa, herkese açık kaynaklardaki dijital ayak izini incelemek için geliştirilmiş
bir OSINT uygulamasıdır. Terminal ve masaüstü arayüzü üzerinden bulguları
kanıtlarıyla inceler, taramaları karşılaştırır ve rapor oluşturursunuz.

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

## Kanıtlar ve gizlilik

Aday eşleşmeleri ve doğrulanamayan sonuçları kontrol ederek yorumlayın. Bir
profilin varlığı kimlik veya hesap sahipliğini tek başına kanıtlamaz. Mesa'yı
yalnızca kendi dijital ayak izinizde veya açıkça yetkilendirildiğiniz kapsamda
kullanın. [Kullanım ilkeleri](ETHICS.md).

Yerel geçmişi oturum boyunca kapatmak için `--no-history` kullanın.
`--clear-history --dry-run`, tarama kayıtlarına dokunmadan temizleme
işlemini önizler. Cihazdaki tarayıcı önbelleği ve geçici dosyalar için ayrı
[Sade](https://github.com/dRafaleD/Sade) uygulaması bulunur.

## Geliştirme

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

[Katkı rehberi](CONTRIBUTING.md) · [Güvenlik politikası](SECURITY.md) · [MIT lisansı](LICENSE)
