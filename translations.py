"""English text for the interface, keyed by the Turkish source string used in the code.

Keep {placeholders} exactly as they are in the key. A string missing here is shown in Turkish.
"""

EN = {
    # Main window
    "http:// veya https:// ile başlayan bir URL gir. Örnek: https://example.com":
        "Enter a URL that starts with http:// or https://. Example: https://example.com",
    "Başlangıç URL’si": "Starting URL",
    "Hazırlama yöntemi": "How to prepare",
    "Hesap bilgileri · isteğe bağlı": "Account details · optional",
    "Hazır": "Ready",
    "Hata": "Error",
    "Kullanım koşulları": "Terms of use",
    "Çalışma alanım": "My workspace",
    "Görünüm": "Appearance",
    "Sistem": "System",
    "Açık": "Light",
    "Koyu": "Dark",
    "Dil": "Language",
    "ÇALIŞMA ALANI": "WORKSPACE",
    "Tarayıcı otomasyonu": "Browser automation",
    "MASAÜSTÜ YARDIMCISI": "DESKTOP ASSISTANT",
    "Kullanıcı adı / e-posta": "Username / email",
    "Parola": "Password",
    "Kaydederek hazırla": "Record it",
    "Manuel hazırla": "Build it by hand",
    "Akışı oluştur": "Create flow",
    "Kaydı başlat": "Start recording",
    "Kaydı bitir": "Finish recording",
    "Oynatmayı durdur": "Stop playback",
    "Kayıt dosyasını oynat": "Play a recording",
    "Kaydı incele": "Inspect a recording",
    "Durum": "Status",
    "İşlem günlüğü": "Activity log",
    "Henüz bir işlem yok.": "Nothing has happened yet.",
    "Bot kaydı": "Bot recording",
    "Kayıt": "Recording",
    "Akış": "Flow",
    "Boş akış oluşturuldu. İlk adımı Adım ekle ile ekle.": "Empty flow created. Add the first step with Add step.",
    "Yeni akış oluşturuldu: {name}": "New flow created: {name}",
    "Tarayıcı açılıyor…": "Opening the browser…",
    "Durduruluyor…": "Stopping…",
    "{name} koleksiyonuna eklendi: {stem}": "Added to {name}: {stem}",
    "Kaydediliyor": "Recording",
    "Oynatılıyor": "Playing",
    "Önce tarayıcıdaki Bitir veya Durdur düğmesini kullan.": "First use Finish or Stop in the browser.",
    "Hesap bilgileri için HTTPS adresi gir.": "Account details need an HTTPS address.",
    "Senaryo {number}/{total}": "Scenario {number}/{total}",
    "{caption} · {step}. adımda hata": "{caption} · error at step {step}",
    "{caption} · hata": "{caption} · error",
    "Oynatma durduruldu; kalan senaryolar çalıştırılmadı.": "Playback stopped; the remaining scenarios were not run.",
    "{total} senaryodan {passed} tanesi geçti. Başarısız senaryolar: {failed}.\n\n"
    "Son hatanın ayrıntısı Kayıt adımları penceresinde.":
        "{passed} of {total} scenarios passed. Failed scenarios: {failed}.\n\n"
        "The details of the last error are in the Recording steps window.",
    "{total} senaryonun hepsi geçti.": "All {total} scenarios passed.",
    "{step}. adımda hata · {message}": "Error at step {step} · {message}",
    "Ekran görüntüsü kaydedildi: {name}": "Screenshot saved: {name}",

    # Inspector
    "KAYIT ADIMLARI": "RECORDING STEPS",
    "Kayıt adımları · {name}": "Recording steps · {name}",
    "Kaydedilmemiş değişiklikler": "Unsaved changes",
    "{count} adım": "{count} steps",
    "{count} adım#1": "{count} step",
    "durduruldu": "stopped",
    "Adım zaman aşımı (sn)": "Step timeout (s)",
    "Hata olunca ekran görüntüsü kaydet": "Save a screenshot on failure",
    "Test verisi": "Test data",
    "Test verisi · {count} senaryo": "Test data · {count} scenarios",
    "Test verisi · girilmedi": "Test data · not entered",
    "Koleksiyon": "Collection",
    "İşlem": "Action",
    "Hedef": "Target",
    "Değer": "Value",
    "Düzenle": "Edit",
    "Yukarı": "Up",
    "Aşağı": "Down",
    "Sil": "Delete",
    "Adım ekle": "Add step",
    "Bu kaydı oynat": "Play this recording",
    "Kopyasını kaydet": "Save a copy",
    "Kaydet": "Save",
    "İptal": "Cancel",
    "Parolayı cihazdan sil": "Remove password from this device",
    "Parolayı gir": "Enter password",
    "Ekran görüntüsünü aç": "Open screenshot",
    "Ekran görüntüsü": "Screenshot",
    "Ekran görüntüsü dosyası bulunamadı.": "The screenshot file was not found.",
    "Sayfa adresi": "Page address",
    "Sayfa": "Page",
    "Sekme {tab} · {target}": "Tab {tab} · {target}",
    "Sekme {tab}": "Tab {tab}",
    "Konuma bağlı seçici: sayfa düzeni değişince bozulabilir.":
        "Position-based selector: it can break when the page layout changes.",
    "Bulunamazsa {count} yedek seçici denenir.": "If it is not found, {count} fallback selectors are tried.",
    "Oynatma hızı": "Playback speed",
    "Normal": "Normal",
    "Hızlı": "Fast",
    "Beklemesiz": "No waits",
    "Tarayıcıyı göstermeden oynat": "Play without showing the browser",
    "Tarayıcı penceresi açılmadan oynatılıyor; durdurmak için {button} düğmesini kullan.":
        "Playing without a browser window; use {button} to stop.",
    "Bilinmeyen oynatma hızı: {speed}": "Unknown playback speed: {speed}",

    # The last run's score
    "SON KOŞUM": "LAST RUN",
    "Henüz koşum yok": "No runs yet",
    "geçti": "passed",
    "hata": "failed",
    "koşmadı": "not run",
    "koşum": "runs",
    "koşum#1": "run",
    "senaryo#1": "scenario",
    "kayıt#1": "recording",
    "tur#1": "round",
    "senaryo": "scenarios",

    # The activity log
    "Hız: {speed}": "Speed: {speed}",
    "tarayıcı penceresinde": "in a browser window",
    "tarayıcı penceresi açılmadan": "without a browser window",
    "Tekrar: {how}": "Repeat: {how}",
    "Kayıt · {address}": "Recording · {address}",
    "{name} koleksiyonu · {count} kayıt": "Collection {name} · {count} recordings",
    "{name} koleksiyonu · {count} kayıt#1": "Collection {name} · {count} recording",
    "{step}. adımda hata": "failed at step {step}",
    "{step}. adımda": "at step {step}",
    "Oynatmayı durdur ile durduruldu": "stopped with Stop playback",
    "tarayıcıdaki Durdur ile durduruldu": "stopped with Stop in the browser",
    "tarayıcı penceresi kapatıldı": "the browser window was closed",
    "Ctrl+C ile durduruldu": "stopped with Ctrl+C",
    "{minutes} dk {seconds} sn": "{minutes} min {seconds} s",
    "{seconds} bekleniyor; sıradaki: {next}": "Waiting {seconds}; next: {next}",
    "Toplam süre: {time}.": "Total time: {time}.",
    "Ekran görüntüsü: ": "Screenshot: ",
    "Ekran görüntüsü: {name}": "Screenshot: {name}",
    "{total} senaryodan {passed} tanesi geçti. Başarısız senaryolar: {failed}.":
        "{passed} of {total} scenarios passed. Failed scenarios: {failed}.",
    "Son hatanın ayrıntısı Kayıt adımları penceresinde.": "The last failure's details are in the Recording steps window.",
    "Kopyala": "Copy",
    "Tümünü kopyala": "Copy all",
    "Adımları göster": "Show steps",
    "Metin olarak kaydet…": "Save as text…",
    "Metin dosyası": "Text file",
    "Temizle": "Clear",

    # Collection reports and the command line
    "Dosya bulunamadı: {name}": "File not found: {name}",
    "Koleksiyonun adı": "The collection's name",
    "KLASÖR": "FOLDER",
    "Raporun yazılacağı klasör (varsayılan: koleksiyonların yanındaki reports)":
        "Folder to write the report to (default: reports, beside the collections)",
    "Rapor": "Report",
    "Rapor yazılamadı: {error}": "The report could not be written: {error}",
    "{name} raporu": "{name} report",
    "geçti": "passed",
    "hata verdi": "failed",
    "Clicker Bot ile oluşturuldu.": "Made with Clicker Bot.",

    # Playing a collection
    "Koleksiyonu oynat": "Play collection",
    "{name} koleksiyonunda kayıt yok.": "The collection {name} has no recordings.",
    "{name} koleksiyonu oynatılıyor: {count} kayıt.": "Playing the collection {name}: {count} recordings.",
    "Kayıt dosyası bulunamadı.": "The recording file was not found.",
    "{name}: {passed} kaydın hepsi geçti.": "{name}: all {passed} recordings passed.",
    "{name}: {total} kayıttan {passed} tanesi geçti, {failed} tanesi hata verdi.":
        "{name}: {passed} of {total} recordings passed, {failed} failed.",
    "Oynatma durduruldu; kalan kayıtlar çalıştırılmadı.": "Playback was stopped; the remaining recordings did not run.",
    "kayıt": "recordings",
    "{name}: {total} kayıttan {passed} tanesi geçti.": "{name}: {passed} of {total} recordings passed.",
    "{name}: {total} kayıttan {passed} tanesi geçti.#1": "{name}: {passed} of {total} recording passed.",
    "{name}: {passed} kaydın hepsi geçti.#1": "{name}: the {passed} recording passed.",
    "{name}: {total} kayıttan {passed} tanesi geçti, {failed} tanesi hata verdi.#1":
        "{name}: {passed} of {total} recording passed, {failed} failed.",
    "{name} koleksiyonu oynatılıyor: {count} kayıt.#1": "Playing the collection {name}: {count} recording.",
    "(ekran görüntüsü: {name})": "(screenshot: {name})",
    "Kayıt başına en yeni {keep} ekran görüntüsü saklanır; eskileri silindi.":
        "Only the {keep} newest screenshots of each recording are kept; older ones were deleted.",

    # Repeating a playback
    "Tekrar": "Repeat",
    "Bir kez": "Once",
    "Belirli sayıda": "A number of times",
    "Durdurana kadar": "Until stopped",
    "tur": "rounds",
    "Turlar arası bekleme (sn)": "Pause between rounds (s)",
    "Tur sayısı": "Number of rounds",
    "Her turda kayıt, tüm test senaryolarıyla yeni bir tarayıcıda baştan oynatılır. Hata veren tur tekrarı durdurmaz; sonda bir özet gösterilir.":
        "Each round plays the recording from the start, with every test scenario, in a fresh browser. A failing "
        "round does not stop the repeat; a summary is shown at the end.",
    "Tur sayısı 1 ile {limit} arasında bir tam sayı olmalı.":
        "The number of rounds must be a whole number from 1 to {limit}.",
    "Turlar arası bekleme 0 ile {limit} sn arasında olmalı.":
        "The pause between rounds must be from 0 to {limit} s.",
    "Tur {number}": "Round {number}",
    "Tur {number}/{total}": "Round {number}/{total}",
    "Tekrar: {how}.": "Repeat: {how}.",
    "Turlar arası bekleme · sıradaki: {next}": "Pause between rounds · next: {next}",
    "{rounds} tur": "{rounds} rounds",
    "{rounds} tur#1": "{rounds} round",
    "durdurulana kadar": "until stopped",
    "turlar arası {seconds} sn": "{seconds} s between rounds",
    "{name}: {runs} turun hepsi geçti.": "{name}: all {runs} rounds passed.",
    "{name}: {runs} turun hepsi geçti.#1": "{name}: the {runs} round passed.",
    "{name}: {runs} turda {failed} hata. {passed} tur geçti.":
        "{name}: {failed} of {runs} rounds failed. {passed} passed.",
    "{name}: {runs} turda {failed} hata. {passed} tur geçti.#1": "{name}: {failed} of {runs} round failed. {passed} passed.",
    "Tekrar elle durduruldu.": "The repeat was stopped by hand.",
    "{step}. adım": "step {step}",
    "… ve {count} hata daha (hepsi işlem günlüğünde).": "… and {count} more failures (all in the activity log).",
    "… ve {count} hata daha (hepsi işlem günlüğünde).#1": "… and {count} more failure (in the activity log).",
    "SAYI|forever": "NUMBER|forever",
    "SN": "SECONDS",
    "Kaydı bu kadar tur oynat; forever ile Ctrl+C'ye kadar. Hata veren tur tekrarı durdurmaz.":
        "Play the recording this many rounds; forever plays until Ctrl+C. A failing round does not stop the repeat.",
    "Adımlar arasındaki bekleme: normal (1–2 sn), fast (0,2–0,5 sn), instant (yok)":
        "Pause between steps: normal (1–2 s), fast (0.2–0.5 s), instant (none)",
    "Tarayıcı penceresi açmadan oynat": "Play without opening a browser window",
    "Parola girilmemiş": "No password entered",
    "Cihazda saklanan parola": "Password stored on this device",
    "Görünene kadar · en fazla {seconds} sn": "Until visible · up to {seconds} s",
    "Görünene kadar": "Until visible",
    "Başlar: {value}": "Starts with: {value}",
    "İçerir: \"{value}\"": "Contains: \"{value}\"",
    "Aşağı {pixels} px": "Down {pixels} px",
    "Yukarı {pixels} px": "Up {pixels} px",
    "{seconds} sn": "{seconds} s",
    "Zaman aşımı 0 ile {limit} sn arasında bir sayı olmalı.": "The timeout must be a number between 0 and {limit} s.",
    "Bekleme ekle": "Add wait",
    "Doğrulama ekle": "Add check",
    "Yeni koleksiyon…": "New collection…",
    "{name} koleksiyonuna eklendi.": "Added to {name}.",
    "{name} koleksiyonundan çıkarıldı. Kayıt dosyası duruyor.": "Removed from {name}. The recording file is still there.",
    "{name} koleksiyonu oluşturuldu ve bu kayıt eklendi.": "Created {name} and added this recording.",
    "Bu akışta değişken yok. Bir adımın değerine {{kullanici}} gibi bir değişken yaz; "
    "sonra her test senaryosu için değerlerini buradan gir.":
        "This flow has no variables. Write a variable such as {{username}} in a step's value, "
        "then enter its values for each test scenario here.",
    "Kaydedildi · {name}": "Saved · {name}",
    "Kopya kaydedildi · {name}": "Copy saved · {name}",
    "Bu dosya zaten var. Yeni bir ad seç.": "This file already exists. Choose a new name.",
    "Bu kayıt için saklanan parola Anahtar Zinciri / Kimlik Bilgisi Yöneticisi'nden silinecek. "
    "Bu kaydı ve kopyalarını oynatmak için parolalı adımı yeniden kaydetmen gerekecek. Devam edilsin mi?":
        "The password stored for this recording will be removed from the Keychain / Credential Manager. "
        "To play this recording and its copies, you will need to record the password step again. Continue?",
    "Parola cihazdan silindi.": "Password removed from this device.",
    "Bu kayıt için cihazda saklanan parola bulunamadı.": "No password is stored on this device for this recording.",
    "Parola bu cihaza kaydedildi.": "Password stored on this device.",
    "Değişiklikleri kaydetmeden devam edilsin mi?": "Continue without saving your changes?",

    # Step dialog
    "Adımı düzenle": "Edit step",
    "{name} adımı": "{name} step",
    "Hedef (selector)": "Target (selector)",
    "Hedef (selector) · boş bırakılırsa sayfa": "Target (selector) · the page when left empty",
    "Sayfa adresi şununla başlamalı": "The page address should start with",
    "Hedefin içermesi gereken metin": "Text the target should contain",
    "Oynatma, sonuç tutana kadar en fazla adım zaman aşımı kadar bekler.":
        "Playback waits for the result for up to the step timeout.",
    "Hedef görünene kadar en fazla (sn)": "Wait for the target for up to (s)",
    "Beklenecek süre (sn, en fazla {limit})": "Time to wait (s, up to {limit})",
    "Oynatma, sayfaya bakmadan bu süre kadar durur. Durdur ile hemen bitirilebilir.":
        "Playback pauses for this long without looking at the page. Stop ends it at once.",
    "Hedef boşsa kaydırma miktarı (px)": "Amount to scroll when there is no target (px)",
    "Hedef doluysa sayfa o öğe görünene kadar kaydırılır.\n"
    "Hedef boşsa sayfa bu kadar kaydırılır: aşağı için artı, yukarı için eksi.":
        "With a target, the page scrolls until that element is visible.\n"
        "Without one, the page scrolls by this amount: positive is down, negative is up.",
    "Basılı tutma süresi (sn, en fazla {limit})": "How long to hold (s, up to {limit})",
    "Tuş": "Key",
    "Örnek: Tab, Escape, ArrowDown, Backspace, Control+A, Meta+C.\n"
    "Hedef boşsa tuş sayfaya, doluysa o öğeye gönderilir.":
        "For example: Tab, Escape, ArrowDown, Backspace, Control+A, Meta+C.\n"
        "Without a target the key goes to the page, with one it goes to that element.",
    "Bırakılacak yer (selector)": "Drop target (selector)",
    "Seçilecek seçenek (value)": "Option to select (value)",
    "Seçeneğin görünen adı değil, value değeri. Birden fazlaysa virgülle ayır.":
        "The option's value, not its visible label. Separate several with commas.",
    "Girilecek değer": "Value to type",
    "Her test senaryosunda farklı olacaksa {{kullanici}} gibi bir değişken yaz;\n"
    "değerlerini Test verisi penceresinden girersin.":
        "If it differs between test scenarios, write a variable such as {{username}};\n"
        "you enter its values in the Test data window.",
    "Hedef boş bırakılamaz.": "The target can't be empty.",
    "Sekme": "Tab",
    "1, kaydın başladığı sekmedir. Adımların açtığı sekmeler ve açılır pencereler\n"
    "açıldıkları sırayla 2, 3… diye sayılır.":
        "1 is the tab the recording started in. Tabs and popups that steps open\n"
        "are numbered 2, 3… in the order they open.",
    "Sekme 1 veya daha büyük bir tam sayı olmalı.": "The tab must be a whole number of 1 or more.",
    "İlk sekme kapatılamaz; kapatınca oynatma biter. 2 veya daha büyük bir sekme yaz.":
        "The first tab can't be closed, because closing it ends the playback. Enter tab 2 or higher.",
    "Beklenen değer boş bırakılamaz.": "The expected value can't be empty.",
    "Basılacak tuşu yaz.": "Enter the key to press.",
    "Bırakılacak yeri yaz.": "Enter where to drop.",
    "Seçilecek seçeneğin value değerini yaz.": "Enter the value of the option to select.",
    "Süre 0 ile {limit} sn arasında bir sayı olmalı.": "The time must be a number between 0 and {limit} s.",
    "Hedef yoksa sıfırdan farklı bir piksel miktarı yaz (ör. 600 veya -300).":
        "Without a target, enter a pixel amount other than zero (e.g. 600 or -300).",

    # Test data and password dialogs
    "Her sütun bir test senaryosu, her satır akıştaki bir {{değişken}}. Oynatma, akışı her\n"
    "senaryo için sırayla baştan çalıştırır. Değerler kayıt dosyasında düz metin olarak\n"
    "saklanır; gerçek parola yazma.":
        "Each column is a test scenario and each row is a {{variable}} in the flow. Playback runs\n"
        "the flow from the start for each scenario in turn. The values are saved in the recording\n"
        "file in plain text; do not enter real passwords.",
    "Senaryo ekle": "Add scenario",
    "Senaryo {number}": "Scenario {number}",
    "En az bir senaryoya değer gir.": "Enter values for at least one scenario.",
    "Bu kayıt {origin} adresinde parola kullanıyor. Parola yalnızca bu cihazda "
    "saklanır, kayıt dosyasına yazılmaz.":
        "This recording uses a password on {origin}. The password is stored only on this device "
        "and is not written to the recording file.",
    "Parola boş bırakılamaz.": "The password can't be empty.",
    "Parola ekle": "Add password",
    "Parola adımı başka bir siteye taşınamaz; sayfa adresi değişmedi.":
        "A password step can't move to another site; its page address stays the same.",
    "Parola yalnızca bu cihazda saklanır, kayıt dosyasına yazılmaz.":
        "The password is stored only on this device and is not written to the recording file.",
    "Parolanın kendisi bu cihazda saklanır, kayıt dosyasında yer almaz.":
        "The password itself is stored on this device, not in the recording file.",

    # Collections
    "KOLEKSİYONLAR": "COLLECTIONS",
    "Henüz koleksiyon yok.\n+ ile bir tane oluştur.": "No collections yet.\nCreate one with +.",
    "Yeni koleksiyon": "New collection",
    "Koleksiyon adı": "Collection name",
    "Koleksiyonu yeniden adlandır": "Rename collection",
    "Kayıt bulunamadı": "Recording not found",
    "{path} artık yok; taşınmış ya da silinmiş olabilir. {name} koleksiyonundan çıkarılsın mı?":
        "{path} no longer exists; it may have been moved or deleted. Remove it from {name}?",
    "{name} koleksiyonuna kayıt ekle": "Add recordings to {name}",
    "Koleksiyonu sil": "Delete collection",
    "{name} koleksiyonu silinecek. İçindeki kayıt dosyaları silinmez. Devam edilsin mi?":
        "{name} will be deleted. The recording files in it are not deleted. Continue?",
    "Aç": "Open",
    "Oynat": "Play",
    "Koleksiyondan çıkar": "Remove from collection",
    "Kayıt ekle…": "Add recordings…",
    "Yeniden adlandır…": "Rename…",
    "{name} adında bir koleksiyon yok.": "There is no collection named {name}.",
    "Koleksiyon adı boş olamaz.": "The collection name can't be empty.",
    "Koleksiyon adı en fazla {limit} karakter olabilir.": "The collection name can be at most {limit} characters.",
    "{name} adında bir koleksiyon zaten var.": "A collection named {name} already exists.",

    # Terms of use
    "Kullanım koşulları ve sorumluluk reddi": "Terms of use and disclaimer",
    "Clicker Bot'u kullanmak için aşağıdaki koşulları okuyup kabul etmen gerekiyor.":
        "To use Clicker Bot, read and accept the terms below.",
    "Okudum ve kabul ediyorum": "I have read and accept the terms",
    "Kabul et": "Accept",
    "Kabul etmiyorum": "I don't accept",
    "Kapat": "Close",

    # Steps
    "Tıklama": "Click",
    "Yazı": "Type text",
    "Liste seçimi": "Dropdown",
    "Enter": "Enter",
    "Enter tuşu": "Enter key",
    "Bekleme": "Wait",
    "Sabit bekleme": "Fixed wait",
    "Doğrulama": "Check",
    "Metin doğrulaması": "Text check",
    "Adres doğrulaması": "Address check",
    "Kaydırma": "Scroll",
    "Üzerine gelme": "Hover",
    "Basılı tutma": "Hold",
    "Çift tıklama": "Double-click",
    "Sağ tıklama": "Right-click",
    "Tuşa basma": "Key press",
    "Sürükle-bırak": "Drag and drop",
    "Sekmeyi kapat": "Close tab",

    # In-browser bar
    "Bitir": "Finish",
    "Durdur": "Stop",
    "İptal ediliyor…": "Cancelling…",
    "Çubuğu diğer köşeye taşı": "Move the bar to the other corner",

    # Recording and playback
    "Kayıt başladı. Bitirmek için tarayıcıdaki Bitir düğmesini kullan.":
        "Recording started. Use Finish in the browser to end it.",
    "Kayıt iptal edildi. Dosya oluşturulmadı.": "Recording cancelled. No file was created.",
    "{count} adım kaydedildi: {file}": "{count} steps recorded: {file}",
    "{index}/{total}. adım · {name}": "Step {index}/{total} · {name}",
    "{index}. adım: {name}": "Step {index}: {name}",
    "Oynatma durduruldu. Tarayıcı kapatıldı.": "Playback stopped. The browser was closed.",
    "Oynatma tamamlandı. Tarayıcı kapatıldı.": "Playback finished. The browser was closed.",
    "Beklenen: {value}": "Expected: {value}",
    "Gerçekte: {value}": "Actual: {value}",
    "Beklenen metin {seconds} sn içinde görünmedi.": "The expected text did not appear within {seconds} s.",
    "{selector} içinde \"{value}\"": "\"{value}\" in {selector}",
    "Sayfa adresi {seconds} sn içinde beklenen adrese ulaşmadı.":
        "The page address did not reach the expected address within {seconds} s.",
    "{value} ile başlayan adres": "An address starting with {value}",
    "Hedefle eşleşen öğe yok": "No element matches the target",
    "Sayfa yükleniyordu": "The page was loading",
    "Hedef {seconds} sn içinde hazır olmadı: {selector}": "The target was not ready within {seconds} s: {selector}",
    "{seconds} sn içinde {tab}. sekme açılmadı.": "Tab {tab} did not open within {seconds} s.",
    "{tab}. sekme bu adımdan önce kapandı.": "Tab {tab} closed before this step.",
    "{index}. adımın hedefi bulunamadı; yedek seçici kullanıldı: {selector}":
        "The target of step {index} was not found; a fallback selector was used: {selector}",
    "Sayfa {seconds} sn içinde beklenen adrese geçmedi: {url}":
        "The page did not reach the expected address within {seconds} s: {url}",
    "Sürüklenecek hedef veya bırakılacak yer {seconds} sn içinde hazır olmadı: {source} → {target}":
        "The element to drag or the drop target was not ready within {seconds} s: {source} → {target}",
    "Bilinmeyen tuş: {key}": "Unknown key: {key}",
    "Basılı tutulacak hedef görünmüyor: {selector}": "The element to hold is not visible: {selector}",
    "Bilinmeyen işlem": "Unknown action",
    "Parola saklama macOS ve Windows üzerinde destekleniyor.": "Storing passwords is supported on macOS and Windows.",
    "Kaydedilecek parola bulunamadı.": "No password to store was found.",
    "Parola kullanmak için HTTPS adresi gerekli.": "Using a password needs an HTTPS address.",
    "Parola alanı veya site adresi değişti.": "The password field or the site address has changed.",
    "Bu kayıt için cihazda saklanan parola bulunamadı. "
    "Kaydı incele penceresindeki Parolayı gir ile ekleyebilirsin.":
        "No password is stored on this device for this recording. "
        "You can add one with Enter password in the Inspect a recording window.",

    # Loading recordings and test data
    "Kayıtta adım listesi bulunamadı.": "The recording has no list of steps.",
    "{index}. adım geçersiz.": "Step {index} is invalid.",
    "{index}. adımın bekleme süresi geçersiz.": "Step {index} has an invalid wait time.",
    "{index}. adımın sekme numarası geçersiz.": "Step {index} has an invalid tab number.",
    "{index}. adımın yedek seçicileri geçersiz.": "Step {index} has invalid fallback selectors.",
    "{index}. adımın ({name}) bilgileri eksik veya geçersiz.": "Step {index} ({name}) is missing details or invalid.",
    "{index}. adımdaki doğrulama eksik.": "The check in step {index} is incomplete.",
    "Zaman aşımı 0 ile {limit} sn arasında olmalı.": "The timeout must be between 0 and {limit} s.",
    "Kayıttaki test verisi geçersiz.": "The recording's test data is invalid.",
    "Bu kayıt adı kullanılıyor. Yeni bir dosya adı seç.": "This recording name is taken. Choose a new file name.",
    "http veya https bağlantısı gir.": "Enter an http or https link.",
    "Bu akış değişken kullanıyor ({names}). Kaydı incele penceresindeki Test verisi ile en az bir senaryo gir.":
        "This flow uses variables ({names}). Enter at least one scenario with Test data in the Inspect a recording "
        "window.",
    "Test verisinde {name} değişkeninin değeri yok.": "The test data has no value for the variable {name}.",
    "Test verisinin {number}. senaryosunda değer eksik: {names}.": "Scenario {number} of the test data is missing: {names}.",

    # Command line
    "Tarayıcı hareketlerini kaydet ve oynat": "Record and replay browser actions",
    "TERMS.md'deki kullanım koşullarını okudum ve kabul ediyorum": "I have read and accept the terms of use in TERMS.md",
    "Önce kullanım koşullarını kabul et: {file} dosyasını oku, sonra komutu --accept-terms ile çalıştır "
    "ya da uygulamayı açıp kabul et.":
        "Accept the terms of use first: read {file}, then run the command with --accept-terms, "
        "or accept them in the app.",
    "Kullanım koşulları kabul edildi (sürüm {version}): {file}": "Terms of use accepted (version {version}): {file}",

    # Schedules
    "ZAMANLAMALAR": "SCHEDULES",
    "Zamanlama": "Schedule",
    "Zamanla…": "Schedule…",
    "Yeni zamanlama…": "New schedule…",
    "Henüz zamanlama yok.\n+ ile bir tane kur.": "No schedules yet.\nSet one up with +.",
    "Koleksiyon tarayıcı penceresi açılmadan oynatılır; uygulama kapalıyken de, bilgisayar açık, uyanık ve "
    "oturumun açıkken çalışır. Uykudaki ya da kapalı bilgisayarda çalışmaz. Her koşu bir rapor bırakır, "
    "hata olursa bildirim gelir.":
        "The collection plays without a browser window. It also runs while the app is closed, as long as the "
        "computer is on, awake and you are signed in. It does not run on a computer that is asleep or off. "
        "Every run leaves a report, and a failure sends a notification.",
    "Ne zaman": "When",
    "Günde bir kez": "Once a day",
    "Aralıklarla": "Repeatedly",
    "Saat": "Time",
    "Yalnızca şu saatler arasında": "Only between",
    "Günler": "Days",
    "Pzt": "Mon",
    "Sal": "Tue",
    "Çar": "Wed",
    "Per": "Thu",
    "Cum": "Fri",
    "Cmt": "Sat",
    "Paz": "Sun",
    "Her gün": "Every day",
    "Hafta içi": "Weekdays",
    "Hafta sonu": "Weekends",
    "{count} dakikada bir": "every {count} minutes",
    "saatte bir": "every hour",
    "{count} saatte bir": "every {count} hours",
    "Saati SS:DD biçiminde gir, örneğin 09:00.": "Enter the time as HH:MM, for example 09:00.",
    "Bilinmeyen zamanlama türü.": "Unknown kind of schedule.",
    "Bilinmeyen tekrar aralığı.": "Unknown interval.",
    "Bir koleksiyon seç.": "Choose a collection.",
    "En az bir gün seç.": "Choose at least one day.",
    "Başlangıç ve bitiş saati aynı olamaz.": "The start and end times cannot be the same.",
    "Önce bir koleksiyon oluştur ve içine kayıt ekle.": "First create a collection and add recordings to it.",
    "Zamanlama kurulamadı": "Could not set up the schedule",
    "Zamanlama kurulamadı: {error}": "Could not set up the schedule: {error}",
    "Zamanlamalar macOS ve Windows üzerinde destekleniyor.": "Schedules are supported on macOS and Windows.",
    "Uygulamanın klasör yolu Görev Zamanlayıcı için çok uzun.":
        "The app's folder path is too long for Task Scheduler.",
    "Bazı zamanlamalar kurulamadı:": "Some schedules could not be set up:",
    "Düzenle…": "Edit…",
    "Duraklat": "Pause",
    "Sürdür": "Resume",
    "Duraklatıldı": "Paused",
    "Şimdi çalıştır": "Run now",
    "Başlatıldı; bitince sonuç burada görünür.": "Started; the result shows here when it ends.",
    "Zamanlamayı sil": "Delete schedule",
    "{name} için {when} zamanlaması silinecek. Raporlar silinmez. Devam edilsin mi?":
        "The {when} schedule for {name} will be deleted. Its reports are kept. Continue?",
    "Bu koleksiyonun zamanlamaları da silinecek.": "This collection's schedules will be deleted too.",
    "Son raporu aç": "Open last report",
    "Henüz çalışmadı.": "Has not run yet.",
    "Son koşu: {when} {mark} {summary}": "Last run: {when} {mark} {summary}",
    "Zamanlama duraklatılmış.": "The schedule is paused.",
    "Bugün bu zamanlamanın günlerinden biri değil.": "Today is not one of the schedule's days.",
    "Zaman aralığının dışında ({window}).": "Outside the time window ({window}).",
    "Atlandı: {reason}": "Skipped: {reason}",
    "Bu zamanlama artık yok; işletim sistemindeki kaydı kaldırılıyor.":
        "This schedule no longer exists; removing it from the system scheduler.",
    "Kullanım koşulları kabul edilmemiş. Uygulamayı açıp koşulları kabul et.":
        "The terms of use have not been accepted. Open the app and accept them.",
    "Zamanlanmış koşu: {when}": "Scheduled run: {when}",
    "Zamanlanmış koşu hata verdi: {summary}": "Scheduled run failed: {summary}",
    "Clicker Bot · {name}": "Clicker Bot · {name}",
    "Hata: {error}": "Error: {error}",

    # Iframes
    "{index}. adımın çerçeve yolu geçersiz.": "Step {index} has an invalid frame path.",
    "Çerçeve içinde: {path}": "Inside a frame: {path}",
}
