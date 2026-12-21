# Çalışma Kağıdı Havuzu (ZümreAsist)

Bu klasöre eklenen tüm **PDF**, **DOCX** ve **DOC** dosyaları GitHub Actions tarafından otomatik taranır, `worksheets/index.json` güncellenir ve ZümreAsist uygulamasında **uygulama güncellemesi gerektirmeden** anında görünür.

## Klasör Yapısı

```text
worksheets/
  10-sinif/
    ingilizce/
      Theme-1-School-Life-Worksheet.pdf
    matematik/
      Dik-Ucgende-Trigonometrik-Oranlar.pdf
  9-sinif/
    ingilizce/
      Revision-1-Quiz.docx
  hazirlik/
    ingilizce/
      Starter-Worksheet.pdf
```

- Klasör adından **sınıf** (`10-sinif` → `10. Sınıf`, `hazirlik` → `Hazırlık`) ve **ders** (`ingilizce` → `İngilizce`, `matematik` → `Matematik`) otomatik çıkarılır.
- Dosya adındaki `-` ve `_` karakterleri boşluğa çevrilerek başlık oluşturulur.
- GitHub web arayüzünden **Add file → Upload files** ile sürükle-bırak yükleme yapabilirsiniz.

## İsteğe Bağlı `metadata.json`

Başlık, açıklama veya program bilgisini elle özelleştirmek isterseniz `worksheets/metadata.json` dosyası ekleyebilirsiniz:

```json
{
  "10-sinif/ingilizce/Theme-1-School-Life-Worksheet.pdf": {
    "title": "Theme 1 — School Life Çalışma Kağıdı",
    "grade": "10. Sınıf",
    "subject": "İngilizce",
    "program": "Maarif",
    "description": "1. ünite dinleme ve okuma etkinlikleri"
  }
}
```
