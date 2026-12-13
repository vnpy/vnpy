# VeighNa - Traders Tarafından, Traders İçin, Yapay Zeka Destekli.

<p align="center">
  <img src ="https://vnpy.oss-cn-shanghai.aliyuncs.com/veighna-logo.png"/>
</p>

**Türkçe** sürümü. İngilizce için [**buraya**](README_ENG.md), Çince için [**buraya**](README.md) bakın.

<p align="center">
    <img src ="https://img.shields.io/badge/version-4.5.0-blueviolet.svg"/>
    <img src ="https://img.shields.io/badge/platform-windows|linux|macos-yellow.svg"/>
    <img src ="https://img.shields.io/badge/python-3.10|3.11|3.12|3.13-blue.svg" />
    <img src ="https://img.shields.io/github/actions/workflow/status/vnpy/vnpy/pythonapp.yml?branch=master"/>
    <img src ="https://img.shields.io/github/license/vnpy/vnpy.svg?color=orange"/>
</p>

VeighNa, açık kaynak topluluğunun sürekli katkılarıyla adım adım gelişen, Python tabanlı açık kaynak bir kantitatif alım-satım sistemi geliştirme çatısıdır. Hedge fonlar, yatırım bankaları, vadeli işlem aracı kurumları, üniversite araştırma kurumları, proprietary trading şirketleri gibi yurt içi ve yurt dışından birçok finansal kurumdan kullanıcıya sahiptir.

VeighNa'yı ikincil geliştirme (stratejiler, modüller vb.) için kullanırken sorun yaşarsanız, lütfen [**VeighNa Proje Dokümantasyonu**](https://www.vnpy.com/docs/cn/index.html) sayfasını kontrol edin. Çözemezseniz, [**Resmi Topluluk Forumu**](https://www.vnpy.com/forum/) "Sorular ve Yardım" bölümüne başvurun veya "Deneyim Paylaşımı" bölümünde deneyiminizi paylaşın!

**Vadeli işlem kantitatif alım-satımına daha kolay bir başlangıç mı istiyorsunuz?** VeighNa Fusion artık iş ortağı vadeli işlem aracı kurumları aracılığıyla sunulmaktadır:

* **Kullanıma hazır**: İş ortağı bir aracı kurum aracılığıyla erişim başvurusu yapın, uzun bağlantı testlerini kendiniz tamamlamayın.
* **Veri merkezi**: Geçmiş verileri indirin ve yönetin, başlangıç engelini düşürün.
* **Akıllı araştırma**: Bir strateji açıklamasını yapılandırılmış mantık ve koda dönüştürün, ardından geçmiş backtest ve parametre optimizasyonuna devam edin.

[Ürün tanıtımı](https://mp.weixin.qq.com/s/VknqBMnR3tUpWoKuTA8V4A) veya [VeighNa Fusion dokümantasyonu](https://www.vnpy.com/docs/cn/fusion/index.html) sayfalarına bakın.

## Yapay Zeka (AI) Destekli

VeighNa'nın 4.0 sürümü, [vnpy.alpha](./vnpy/alpha) modülünü tanıtarak yapay zeka kantitatif stratejilerini hedefler ve profesyonel kantitatif trader'lara **çok faktörlü makine öğrenmesi (ML) strateji geliştirme, araştırma ve canlı alım-satım için hepsi bir arada bir çözüm** sunar.

* :bar_chart: **[dataset](./vnpy/alpha/dataset)**: Faktör Özellik Mühendisliği
* :bulb: **[model](./vnpy/alpha/model)**: Tahmin Modeli Eğitimi (Lasso, LightGBM, MLP)
* :robot: **[strategy](./vnpy/alpha/strategy)**: Strateji Araştırması ve Geliştirme

## Modüller

VeighNa, aşağıdaki işlevsel modüllerden oluşur:

* **trader**: Alım-satım çekirdeği (motor, OMS, veri alımı)
* **event**: Olay motoru
* **rpc**: Süreçler arası iletişim
* **chart**: Grafik bileşenleri
* **alpha**: AI kantitatif modülü

## Kurulum

```bash
pip install vnpy
```

Detaylı kurulum için `install.sh` / `install.bat` / `install_osx.sh` dosyalarına bakın.

## Lisans

MIT License. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.

## Topluluk

Sorularınız için [Resmi Topluluk Forumu](https://www.vnpy.com/forum/) sayfasını ziyaret edin.
