# erAIy Careers

A Claude skill for finding relevant jobs, turning a candidate's CV and portfolio into job-specific resumes, and submitting authorized applications with Claude in Chrome. It carries over JobAutomation's screening, evidence-based tailoring, and duplicate checks. The skill speaks the user's language and follows the employer's requested CV language.

## ZIP'siz kurulum

### Claude ve Cowork

**Plugins → Add marketplace → Add from a repository** menüsüne `https://github.com/ErayKulkizaga/eraiy-careers` adresini gir. Eklenen katalogdan **eraiy-careers** eklentisini kur. Bazı hesaplarda menü **Customize → Plugins** altında görünür. [Claude plugin kılavuzu](https://support.claude.com/en/articles/13837440-use-plugins-in-claude)

### Claude Code

Claude Code 2.1.292 ve üzeri için terminalde:

```sh
claude plugin install eraiy-careers --marketplace ErayKulkizaga/eraiy-careers
```

Açık bir Claude Code oturumunda aynı komutu `/plugin install eraiy-careers --marketplace ErayKulkizaga/eraiy-careers` olarak çalıştırıp kurulumu onaylayabilirsin. [Claude Code kurulum kılavuzu](https://code.claude.com/docs/en/plugins/install#add-a-marketplace-and-install-in-one-command)

Kurulumdan sonra **job-application** skill'ini seç ve CV'ni, portfolyo bağlantılarını paylaş. İlk deneme için “Job Application skill'ini kullan. Bu ilan için portfolyomdaki en ilgili projelerle PDF ve DOCX CV hazırla. ATS terim raporunu göster. Başvuru yapma.” diyebilirsin.

## Chrome ile otomatik başvuru

Claude Cowork'ta **Settings → Cowork → Preferred browser → Chrome (Claude in Chrome)** seç. Chrome eklentisini bağla ve başvuru siteleri için gerekli izinleri ver. Bulut oturumunda belgeyi tarayıcının erişebildiği çalışma alanına kaydet. [Cowork tarayıcı ayarları](https://support.claude.com/en/articles/16607400-use-the-built-in-browser-in-claude-cowork)

Claude Code'da plugin kurulduktan sonra `claude --chrome` çalıştır ve `/eraiy-careers:job-application` seç. Yerel geliştirme için bu klasörde `claude --plugin-dir . --chrome` kullanabilirsin. `/chrome` bağlantıyı ve tarayıcı izinlerini gösterir. [Claude Code ve Chrome](https://code.claude.com/docs/en/chrome)

> CV'mi ve portfolyomu kullan. Türkiye'de uzaktan junior veri analisti ilanlarını ve resmi şirket kariyer sayfalarını tara. Uygun ilanlara ilanın dilinde CV hazırla. Bu çalışmada en fazla 3 uygun ilana bu sayfalardan veya yönlendirdikleri resmi ATS formlarından Chrome ile otomatik başvur. Sonuçları takip dosyasına kaydet.

CV oluşturucu Python 3.10+ ve [üç Python paketi](skills/job-application/scripts/requirements.txt) kullanır. Claude'un çalıştığı ortamda bunlar varsa yeniden kurulum gerekmez. Chrome olmadan ilan tarama ve CV hazırlama yapılabilir. Gönderim, tarayıcıda gerekli izinlerin, desteklenen formun ve CV yükleme erişiminin bulunmasına bağlıdır.

Aday profili, CV'ler, form yanıtları ve SQLite takip dosyası için ayrı, özel bir çalışma klasörü kullan. Takip dosyası tekrar başvuruyu önlemek için çalışmalar arasında aynı yerde kalmalı. Skill paketinde aday verisi yoktur. Hazırlama modu bilgileri bir işverene göndermez. Başvuru modu yalnızca kullanıcının izin verdiği hedeflere ilgili form verisini ve CV'yi aktarır.

## Claude dizini

GitHub kurulumu yayında. Claude'un herkese açık dizininde adıyla bulunabilmesi için bir yayın lisansı ve Anthropic incelemesi gerekir. [Dizin gönderim rehberi](https://claude.com/docs/plugins/submit)
