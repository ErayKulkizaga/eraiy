# erAIy v0.3.0

## Başvuru ve zamanlama

- Günlük kota, adayın saat dilimindeki son gönderim girişimlerine uygulanır.
- İlan kuyruğu doğrulanmış güncel adresi gösterir. Teyitli başvurular kuyruktan çıkar. Belirsiz sonuçlar incelemeye ayrılır.
- Kaçırılan dönemin son raporu daha sonra gönderilebilir. Belirsiz Telegram teslimatı kullanıcı teyidiyle uzlaştırılır.
- PDF ve DOCX bağlantıları tam adresi korur.

## Yeni araçlar

- Kurulum kontrolü, Greenhouse ve Lever taraması, sürümlü başvuru dosyası ve CV doğrulaması.
- Ön yazı ve görüşme hazırlığı, takip tarihleri ve CSV dışa aktarma.
- Kullanıcı onayına bağlı Gmail olay kaydı ve elle takip seçeneği.
- MIT lisansı.

## Veri kullanımı

Varsayılan akış, aday verilerini seçilen özel çalışma klasöründe işler. Chrome gönderimi adayın izin verdiği işveren formuna CV ve ilgili form bilgilerini aktarır. İsteğe bağlı Telegram raporu kullanıcının kendi botuna gönderilir. Telegram anahtarı işlemin ortam değişkeninde tutulur. İsteğe bağlı Gmail akışı, bağlayıcı üzerinden yalnızca adayın istediği aramayı yapar. Yerel takip kaydı, kullanıcının onayladığı mesaj kimliğini, ilanı, olay türünü ve zamanı saklar. Posta gövdesi ve ekler takip dosyasına ve Telegram raporuna eklenmez. Aday verileri ve API anahtarları dağıtım paketinde bulunmaz.
