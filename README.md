<p align="center">
  <img src=".claude-plugin/icon.png" alt="erAIy logosu" width="150">
</p>

<h1 align="center">erAIy</h1>

<p align="center"><em>Uygun ilanı bul, CV’ni hazırla, başvurunu takip et.</em></p>

<p align="center">
  <a href="#kurulum"><strong>Kurulum</strong></a> ·
  <a href="#ilk-aramani-yap">İlk arama</a> ·
  <a href="#cv-ve-ats">CV ve ATS</a> ·
  <a href="#chrome-ile-basvuru">Chrome ile başvuru</a>
</p>

<p align="center">
  <img src="assets/overview.png" alt="erAIy akışı. İlan eşleşmesi, PDF ve DOCX CV hazırlama, başvuru teyidi ve takibi." width="100%">
</p>

İş ilanındaki şartları kendi deneyiminle karşılaştır. erAIy, Claude içinde hedeflerini sorar, uygun ilanları gerekçeleriyle listeler ve seçtiğin ilan için CV hazırlar. CV’n veya portfolyon yoksa eğitimini, deneyimini ve yaptığın işleri anlatarak başlayabilirsin.

<a name="ilk-aramani-yap"></a>

## İlk aramanı yap

> Ankara’da gündüz vardiyası olan mağaza sorumlusu ilanlarını bul. Ulaşım sürem 30 dakikayı geçmesin. Önce uygun ilanları ve açık kalan soruları göster.

<p align="center">
  <img src="assets/candidate-example.png" alt="Sentetik mağaza sorumlusu örneği. İlanın istediği stok sayımı ve müşteri hizmetleri adayın deneyiminde var. POS deneyimi doğrulanmadı." width="100%">
</p>

Claude ilanda yazan şartları deneyiminle karşılaştırır. Vardiya, ulaşım, lisans veya benzeri bir koşul belirsizse başvuruya geçmeden önce açık soruyu gösterir. İlk defa kullanıyorsan “Job Application skill’ini kullan, iş arama profilimi sıfırdan oluşturmak için bana soru sor” diyebilirsin.

## CV ve ATS

> İkinci ilan için CV hazırla. İlandaki hangi zorunlu terimlerin PDF ve DOCX’te yer aldığını göster.

<p align="center">
  <img src="assets/ats-example.png" alt="Örnek ATS raporu. Stock counts ve customer service iki CV dosyasında da var. Doğrulanmayan point of sale terimi CV’de yer almıyor." width="100%">
</p>

erAIy ilana özel PDF ve DOCX üretir. ATS raporu, ilandaki terimlerin iki dosyanın metninde de okunup okunmadığını gösterir. Yukarıdaki görseller sentetik bir adayın akışını örnekler. CV üretmek için Python 3.10+ ve [Python paketleri](skills/job-application/scripts/requirements.txt) gerekir.

<a name="chrome-ile-basvuru"></a>

## Chrome ile başvuru

Claude in Chrome bağlandığında erAIy, açıkça izin verdiğin ilanlarda form doldurabilir ve doğru CV’yi yükleyebilir. Zorunlu bir yanıt eksikse sana sorar. Gönderim teyidini başvuru kaydına işler. [Claude Code ve Chrome](https://code.claude.com/docs/en/chrome)

Aday profili, üretilen CV’ler ve başvuru geçmişi için kendi özel çalışma klasörünü kullanabilirsin. Başvuru sırasında ilgili bilgiler ve CV, izin verdiğin işveren formuna aktarılır.

## Takip ve düzenli tarama

v0.3.0 ile birlikte aday klasöründe ilana özel başvuru dosyaları, hatırlatma tarihleri ve CSV dışa aktarma bulunur. Greenhouse ve Lever panoları resmî ilan uçlarından okunabilir. Gmail eşitlemesi isteğe bağlıdır ve kullanıcı onayladığı olayları yerel takibe işler. [Kurulum kontrolü ve ilan dosyası](skills/job-application/references/career-workflow.md)

Günlük veya haftalık raporu ayrı bir görev olarak çalıştırabilirsin. Telegram gönderimi kendi botunu kullanır. [Otomasyon ve rapor ayarları](skills/job-application/references/automation.md)

## Kurulum

**Claude Code** kullanıyorsan terminalde çalıştır.

```sh
claude plugin install eraiy-careers --marketplace ErayKulkizaga/eraiy
```

Kurulumdan sonra `/eraiy-careers:job-application` komutuyla başla. Tarayıcı erişimi gerekiyorsa Claude Code’u `claude --chrome` ile aç. [Claude Code kurulum rehberi](https://code.claude.com/docs/en/plugins/install#add-a-marketplace-and-install-in-one-command)

**Claude veya Cowork** kullanıyorsan **Plugins → Add marketplace → Add from a repository** yolundan `https://github.com/ErayKulkizaga/eraiy` adresini ekle ve **eraiy-careers** eklentisini kur. [Claude eklenti rehberi](https://support.claude.com/en/articles/13837440-use-plugins-in-claude)
