# erAIy Careers

A Claude skill for job seekers in any occupation. Set up your search preferences, find suitable openings, and turn your own work, training and achievements into job-specific resumes. Claude in Chrome can submit applications within an explicitly authorized scope. A CV or portfolio is optional.

## ZIP'siz kurulum

### Claude ve Cowork

**Plugins → Add marketplace → Add from a repository** menüsüne `https://github.com/ErayKulkizaga/eraiy-careers` adresini gir. Eklenen katalogdan **eraiy-careers** eklentisini kur. Bazı hesaplarda menü **Customize → Plugins** altında görünür. [Claude plugin kılavuzu](https://support.claude.com/en/articles/13837440-use-plugins-in-claude)

### Claude Code

Claude Code 2.1.292 ve üzeri için terminalde:

```sh
claude plugin install eraiy-careers --marketplace ErayKulkizaga/eraiy-careers
```

Açık bir Claude Code oturumunda aynı komutu `/plugin install eraiy-careers --marketplace ErayKulkizaga/eraiy-careers` olarak çalıştırıp kurulumu onaylayabilirsin. [Claude Code kurulum kılavuzu](https://code.claude.com/docs/en/plugins/install#add-a-marketplace-and-install-in-one-command)

## İlk kullanım

> Job Application skill'ini kullan. İş arama profilimi sıfırdan birlikte oluşturalım. Gerekli soruları bana sor.

Claude hedeflediğin işleri, nerede ve nasıl çalışmak istediğini ve deneyimini sorar. CV'n varsa paylaşabilir, yoksa deneyimini, eğitimini veya gönüllü işlerini anlatabilirsin. Portfolyo gerekmiyor. Arama, CV hazırlama veya başvuru yardımından hangisini istediğini belirt.

Sonraki çalışmalarda profili kullanmak için Claude'a seçtiğin özel klasöre kaydetmesini söyle. Yalnızca bu sohbet için de ilerleyebilirsin. Otomatik başvuru için aynı aday klasöründeki takip dosyasına erişim ve o çalışma için gönderim yetkisi gerekir.

## Chrome ile otomatik başvuru

Claude Cowork'ta **Settings → Cowork → Preferred browser → Chrome (Claude in Chrome)** seç. Chrome eklentisini bağla ve başvuru siteleri için gerekli izinleri ver. Bulut oturumunda belgeyi tarayıcının erişebildiği çalışma alanına kaydet. [Cowork tarayıcı ayarları](https://support.claude.com/en/articles/16607400-use-the-built-in-browser-in-claude-cowork)

Claude Code'da plugin kurulduktan sonra `claude --chrome` çalıştır ve `/eraiy-careers:job-application` seç. Yerel geliştirme için bu klasörde `claude --plugin-dir . --chrome` kullanabilirsin. `/chrome` bağlantıyı ve tarayıcı izinlerini gösterir. [Claude Code ve Chrome](https://code.claude.com/docs/en/chrome)

> Profilime göre Ankara'daki tam zamanlı mağaza vardiya sorumlusu ilanlarını tara. Deneyimime uyan iki ilan için CV hazırla. Başvuru yapma.

CV oluşturucu Python 3.10+ ve [üç Python paketi](skills/job-application/scripts/requirements.txt) kullanır. Claude'un çalıştığı ortamda bunlar varsa yeniden kurulum gerekmez. Chrome olmadan ilan tarama ve CV hazırlama yapılabilir. Gönderim, tarayıcıda gerekli izinlerin, desteklenen formun ve CV yükleme erişiminin bulunmasına bağlıdır.

Aday profili, CV'ler, form yanıtları ve SQLite takip dosyası için ayrı, özel bir çalışma klasörü kullan. Takip dosyası tekrar başvuruyu önlemek için çalışmalar arasında aynı yerde kalmalı. Skill paketinde aday verisi yoktur. Hazırlama modu bilgileri bir işverene göndermez. Başvuru modu yalnızca kullanıcının izin verdiği hedeflere ilgili form verisini ve CV'yi aktarır.

## Claude dizini

GitHub kurulumu yayında. Claude'un herkese açık dizininde adıyla bulunabilmesi için bir yayın lisansı ve Anthropic incelemesi gerekir. [Dizin gönderim rehberi](https://claude.com/docs/plugins/submit)
