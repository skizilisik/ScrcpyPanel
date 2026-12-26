# Scrcpy Panel

**Android ekran yansıtma merkezi** — [scrcpy](https://github.com/Genymobile/scrcpy) (v5.2) üzerine özel, Türkçe masaüstü arayüzü.

Geliştirici: **MiCR0**

---

## Özellikler

- Bağlı cihazları otomatik tarama (USB + kablosuz/ADB connect)
- Cihaz başına model, Android sürümü, pil ve çözünürlük bilgisi
- Durum rozetleri: **Hazır**, **İzin bekliyor**, **Çevrimdışı**
- Seçim: **↑ ↓ / Home / End** tuşları veya fare; **Enter** veya çift tıklama ile yansıtma; **F5** yenileme
- Aynı anda birden fazla cihaz yansıtma; çalışan pencereyi öne getirme
- Yansıtma ayarları: her zaman üstte, ekran açık kalsın, ekranı kapat, sesi kapat, maks. boyut, FPS, bit hızı
- **MP4 kaydı** (`cikti\kayitlar` klasörüne)
- **Kablosuz Bağlan**: USB'li cihazı TCP moduna alma, IP:Port ile bağlanma, bağlantıyı kesme
- **ADB Yenile** ile sunucu yeniden başlatma
- Ayarlar `scrcpy_panel_ayarlar.json` dosyasında saklanır
- **Güncelleme kontrolü**: yeni sürüm yayınlandığında arayüzde "Güncelle" düğmesi belirir

## İndirme

En son sürümü [Releases](https://github.com/skizilisik/ScrcpyPanel/releases/latest) sayfasından indirin:

- `ScrcpyPanel_vX.Y.Z_win64.zip` → klasörü çıkartıp `ScrcpyPanel.exe` dosyasını çalıştırın.
- Paket, scrcpy 5.2 ve adb dahil tüm gerekli dosyaları içerir; ek kurulum gerektirmez.

## Gereksinimler

- Windows 10/11 (64-bit)
- Telefonda **USB hata ayıklama** açık olmalı (Geliştirici Seçenekleri)
- Kablosuz bağlantı için telefon ve bilgisayar aynı Wi-Fi ağında olmalı

## Sürümleme

Sürüm biçimi `v0.1.N` şeklindedir. **Her başarılı derlemede N otomatik olarak 1 artar**, kaynak güncellenir, GitHub'a gönderilir ve yeni bir release yayınlanır:

```bash
python build_release.py
```

Betik şu adımları yapar:

1. `VERSION` dosyasındaki sürümü `v0.1.N+1` olarak artırır
2. `ScrcpyPanel.pyw` içindeki `APP_VERSION` ve `version_info.txt` içeriğini günceller
3. PyInstaller ile `ScrcpyPanel.exe` derler (başarısız olursa geri alır)
4. Kaynak kodu commit + push eder
5. Tüm klasörü içeren `ScrcpyPanel_vX.Y.Z_win64.zip` paketini oluşturur
6. GitHub'da `vX.Y.Z` etiketiyle yeni release yayınlar (zip dahil)

## Yasal

Bu arayüz, [Genymobile](https://github.com/Genymobile/scrcpy) tarafından Apache 2.0 lisansıyla yayınlanan **scrcpy** 5.2 sürümünü kullanır ve onun Komut satırı arayüzünü yönetir. scrcpy'nin kendisi değiştirilmemiştir.
