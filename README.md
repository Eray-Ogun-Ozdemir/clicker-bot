<p align="center">
  <img src="assets/logo.png" alt="Clicker Bot llama" width="140">
</p>

<h1 align="center">Clicker Bot</h1>

<p align="center">
  Record what you do in a browser, edit it step by step and replay it as a repeatable test.<br>
  A Python and Playwright desktop app in Turkish and English.
</p>

<p align="center">
  <img alt="Python 3" src="https://img.shields.io/badge/python-3-3776AB?logo=python&logoColor=white">
  <img alt="Playwright" src="https://img.shields.io/badge/playwright-1.65-2EAD33?logo=playwright&logoColor=white">
  <img alt="macOS and Windows" src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey">
  <img alt="Interface in Turkish and English" src="https://img.shields.io/badge/interface-T%C3%BCrk%C3%A7e%20%7C%20English-c23430">
  <img alt="MIT License" src="https://img.shields.io/badge/license-MIT-blue">
  <a href="https://github.com/Eray-Ogun-Ozdemir/clicker-bot/actions/workflows/tests.yml"><img alt="Tests" src="https://github.com/Eray-Ogun-Ozdemir/clicker-bot/actions/workflows/tests.yml/badge.svg"></a>
</p>

Clicker Bot saves every flow as a local JSON file with a starting URL, a viewport and an ordered list of steps. You can record a flow in Chrome, or build one by hand. Then you can add waits and checks, run it against several sets of test data and group your flows by project.

**Contents:** [Features](#features) · [Quick start](#quick-start) · [Record a flow](#record-a-flow) · [Edit and build flows](#edit-and-build-flows) · [Step types](#step-types) · [Waits, checks and failures](#waits-checks-and-failures) · [Test data](#test-data) · [Collections](#collections) · [Your data and privacy](#your-data-and-privacy) · [Command line](#command-line) · [Tests](#tests) · [Language and appearance](#language-and-appearance) · [Project files](#project-files) · [Roadmap](#roadmap) · [License and terms](#license-and-terms)

## Features

- **Record in Chrome.** Clicks, typing, dropdowns, Enter, holds and drag and drop are captured as you go, across new tabs and popups. A red frame and an in-browser bar let you finish or cancel.
- **Edit or build by hand.** Inspect, reorder and edit steps, or start from an empty flow and add any of 16 kinds of steps from a menu.
- **Replay with checks.** Wait for elements, check text and addresses, and see the expected and actual results when something fails. A screenshot of the failure is optional. Play faster, without a browser window, or again and again in rounds.
- **One flow, many scenarios.** Write <code>{{variables}}</code> in steps, fill a test data table and play every scenario in turn with a pass/fail summary.
- **See the score.** A ring in the main window shows how the last run went: how many plays passed, failed or did not run.
- **Stay organised.** Group flows into collections in the sidebar, open them by name and play a whole collection at once, or on a schedule while the app is closed. Passwords stay in the system keychain, never in the file.

## Quick start

Use Python 3 with Tkinter, and run the commands from the project directory.

**macOS.** Install Google Chrome first; Clicker Bot drives the installed Chrome.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

After setup you can also open **Clicker Bot.app** from the `packaging` folder. Its launcher uses the project's virtual environment, so keep the app inside the project.

**Windows.** From Command Prompt, install the dependencies and Playwright's Chromium:

```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe app.py
```

The first time Clicker Bot opens, it shows the [terms of use](TERMS.md) and asks you to accept them; it can't be used until you do. It asks again whenever the terms change. **Kullanım koşulları** in the bottom bar shows them again at any time.

To build a standalone executable, run `packaging\build-windows.cmd`. It packages Chromium and the logo into `dist\ClickerBot.exe`. The Windows build has not been re-verified since recent changes; see [#13](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/13).

## Record a flow

1. Enter the starting URL under **Başlangıç URL’si**, including `http://` or `https://`.
2. Leave **Hazırlama yöntemi** on **Kaydederek hazırla**, click **Kaydı başlat** (Start recording) and choose a new JSON filename.
3. Use the page in the browser window. The recorder captures clicks, text in supported fields, dropdown selections and Enter in inputs. It also captures two gestures:
   - **Hold:** keep the mouse button down on an element for at least 0.6 seconds without moving it, and a **Basılı tutma** step is saved with that duration instead of a click.
   - **Drag:** drag an element onto another one, and a **Sürükle-bırak** step is saved. This works with the browser's built-in drag and drop, with pages that move elements with the mouse (such as jQuery UI) and with lists that reorder while you drag (such as SortableJS). Selecting text is not recorded as a drag.

   Links that open a new tab and popup windows are followed too; see [New tabs and popups](#new-tabs-and-popups). Actions inside iframes are recorded too; see [Iframes](#iframes).
4. Click **Bitir** (Finish) in the browser bar to save, or **İptal** (Cancel) to close without creating a file. Closing the first tab or clicking **Kaydı bitir** in the app also saves.
5. Click **Kayıt dosyasını oynat** (Replay recording) and choose the file. Playback opens the recorded URL, waits one to two seconds between steps and closes the browser at the end. The browser bar shows the current step. **Durdur** (Stop) in the bar, **Oynatmayı durdur** in the app, or closing the first tab stops after the current step. The bar is hidden only while the mouse acts on the page, so it stays in reach during waits and checks.

### Playback speed and playing without a window

Above the buttons, **Oynatma hızı** (Playback speed) sets the pause between steps: **Normal** (1 to 2 seconds, like a person), **Hızlı** (Fast, 0.2 to 0.5 seconds) or **Beklemesiz** (No waits). Waits, checks and fixed waits in the flow still apply at every speed, so a faster flow only drops the pauses the bot adds. Some sites react badly to very fast input; if a flow passes at Normal and fails at a faster speed, add a wait step where it fails.

**Tarayıcıyı göstermeden oynat** (Play without showing the browser) plays in a browser with no window, which is quicker and leaves the screen free. There is no in-browser bar then, so stop with **Oynatmayı durdur** in the app. Recording always shows the browser. Both choices are saved and apply to every playback, including from the inspector.

### Playing a flow again and again

The **↻** button next to **Oynatma hızı** shows how often a playback repeats; click it to change that in a small window. A round plays every test scenario once, each in a fresh browser.

- **Bir kez** (Once) is the default and plays as before.
- **Belirli sayıda** (A number of times) plays the number of rounds you enter.
- **Durdurana kadar** (Until stopped) plays until you press **Oynatmayı durdur**.

**Turlar arası bekleme (sn)** sets a pause between rounds, in seconds. The button then reads, for example, **↻ 20 tur · 5 sn**.

A failing round never stops the repeat: the failure is noted and the next round starts. At the end, also when you stop by hand, a summary such as "20 turda 3 hata" lists each failed round with its scenario, step and error. When **Hata olunca ekran görüntüsü kaydet** is on, each line also names its screenshot file. Only the five newest screenshots of a recording are kept, so in a long repeat the summary says when older ones were deleted. The choice is saved with the other playback options. This is for catching problems that come and go, not for load testing: rounds run one after another, in one browser at a time.

### The activity log

**İşlem günlüğü** (Activity log) in the sidebar keeps one block for each playback:

- **Heading:** the time, what is played and the settings in use (speed, browser window, repeat).
- **Round lines:** a line for every round of a repeat, and one for the pause before the next.
- **Result lines:** each recording or scenario gets its own line, which shows its result once it is done:
  - **✓** passed, with its number of steps and its duration
  - **✗** failed at a given step
  - **■** stopped at a step. The line says how it was stopped: **Oynatmayı durdur**, **Durdur** in the browser bar, or the browser window closing.
  - **–** did not run
- **Steps:** indented under their result line.
- **Failures:** shown in red, with the expected and actual results. Click a screenshot's name to open it.
- **Summary:** a line at the end, with the total time.

Right-click the log to copy it, show or hide the step lines, save it as a text file or clear it. The step setting is kept for the next time.

### The last run's score

The ring in the top right of the main window shows how the last playback went. Green counts the plays that passed, red the ones that failed and grey the ones that did not run, because the playback was stopped before them. Beside it are the same three numbers. A single playback counts as one play, a playback with test data counts its scenarios, a collection counts its flows, and a repeat counts its rounds: a round with any failing scenario is one failed round. The ring fills in as the playback goes and starts again with the next one.

### New tabs and popups

When a step opens a new tab or a popup window, for example a link with `target="_blank"` or a sign-in window, the recorder follows it. Steps there are saved with the number of their tab: 1 is the tab the recording started in, and the tabs that steps open are numbered 2, 3… in the order they open. A closed tab keeps its number. The browser bar appears in every tab, so **Bitir** and **Durdur** can be used from any of them.

During playback each step waits, within the step time limit, for its tab to open, then brings that tab to the front. If the tab does not open, or has already closed, the step fails with that reason. Closing a later tab, or a popup closing itself, does not end a recording or a playback.

When you close a tab or popup other than the first one while recording, a **Sekmeyi kapat** (Close tab) step is saved and playback closes the same tab. A popup that closes itself after a click, such as a sign-in window, is saved the same way, because the browser does not say who closed it; if the tab has already closed by the time this step runs during playback, the step simply passes. Closing the first tab still ends the recording, so it never becomes a step.

The inspector shows the tab before a step's target, such as `Sekme 2 · #name`. In flows that use more than one tab, **Düzenle** has a **Sekme** (Tab) field, and a new step starts in the tab of the step next to it.

### Iframes

Actions inside iframes are recorded too, such as an embedded sign-in, payment or consent form, whether the iframe comes from the same site or another one, and also inside nested iframes. Each such step keeps a frame path: a selector for every iframe around its target, outermost first. The recorder picks each selector like a step's own, and uses the iframe's `title` when it has no stable id or name. During playback a step waits for its iframes and its target within the step time limit, then acts inside them. The inspector shows the path under the step's target, such as `Çerçeve içinde: iframe[name=giris]`.

- **Rich text editors:** typing in an editor such as TinyMCE is recorded as one **Yazı** step with the editor's plain text, inside an iframe or not. Playback replaces the editor's whole content with that text, so formatting made before the step is not kept.
- **The browser bar:** it stays in the top-level page and never appears inside an iframe.
- **The address:** a step in an iframe keeps the tab's address, not the iframe's.
- **Clicks:** they act on the element itself, never on a recorded page position.
- **Account details:** **Hesap bilgileri** are filled into a sign-in form inside an iframe only when the iframe is on the recorded site's own address.

### How steps find their target

Each recorded step keeps a selector for the element it acts on. The recorder picks the most stable one it can find, in this order:

1. A test id such as `data-testid`, `data-test`, `data-qa` or `data-cy`.
2. An `id` or `name` that looks hand-written. Ids that frameworks generate, such as `ember123` or `:r1:`, are skipped because they change between visits.
3. The element's role and visible name, such as `role=button[name="Kaydet"i]` or `role=textbox[name="E-posta"i]`. The name comes from the element's text, its `<label>`, `aria-label` or placeholder. Case is ignored.
4. A path from the nearest parent with a stable id, such as `form[id=login] > button:nth-of-type(1)`.
5. As a last resort, a path from the top of the page.

A step also keeps up to two **fallback** selectors from further down the list. When a step's selector finds no element, or more than one, playback waits up to 2 seconds for it, then tries the fallbacks and notes in the log which one it used. The inspector marks steps that rely on a path from the top of the page with ⚠, because any change to the page's layout can break them. Editing a step's selector removes its fallbacks.

### Account details

Under **Hesap bilgileri** you can enter a username and password before recording; they need an `https://` starting URL. When you focus a username or password field on that site, Clicker Bot fills it in.

- **Username:** saved in the JSON file as a normal input step.
- **Password:** never written to the file. It is stored in the macOS Keychain or Windows Credential Manager, only after the recording file has been saved, and the recording keeps just a reference to it. Copies of a recording share the same stored password.
- **Another computer:** playback there cannot fill the password, because it is not stored on that device.

To remove a stored password, open the recording with **Kaydı incele** and choose **Parolayı cihazdan sil**. When no password is stored, the same place offers **Parolayı gir**, so you can add one without recording the login again.

If you recorded without **Hesap bilgileri**, the password field was skipped. Add it afterwards with **Adım ekle → Parola**: enter the field's selector and the password. The password goes to the keychain like a recorded one, and further password steps on the same site reuse it.

## Edit and build flows

**Inspect.** **Kaydı incele** opens a recording without launching a browser. The inspector lists the steps with their targets and values. **Bu kaydı oynat** runs the displayed steps, highlights the current one and keeps a failed step selected with the error beside the list.

**Edit.** Select a step and use **Düzenle** (Edit), or double-click it, to change its selector or value. To reorder, drag a step to its new place; a red line shows where it will land. **Yukarı** (Up) and **Aşağı** (Down) move it one row at a time, and **Sil** (Delete) removes it. A moved step runs on the page of its new place: it takes the address and tab of the step after it, or of the step before it when it becomes the last step. A password step stays on its own site, and a **Sekmeyi kapat** step keeps the tab it closes. To insert a new step after the selected one, or at the end, use **Adım ekle** (Add step). **Kopyasını kaydet** saves a copy, so a recording itself is never overwritten.

**Build by hand.** Choose **Manuel hazırla**, enter the starting URL and click **Akışı oluştur**. Clicker Bot saves an empty flow and opens it in the inspector, where you add steps with **Adım ekle**. Hand-built flows have a **Kaydet** button that saves over their own file. The account fields are turned off in this mode.

## Step types

| Step | What it does | Recorded | Added by hand |
| --- | --- | :---: | :---: |
| **Tıklama** (Click) | Clicks the target | ✓ | ✓ |
| **Yazı** (Type text) | Fills a field with a value | ✓ | ✓ |
| **Enter tuşu** (Enter) | Presses Enter in a field | ✓ | ✓ |
| **Liste seçimi** (Dropdown) | Selects options by their `value`; several are separated with commas | ✓ | ✓ |
| **Parola** (Password) | Fills a password from the system keychain; needs an `https://` page | ✓ | ✓ |
| **Basılı tutma** (Hold) | Holds the mouse button down on the target, up to 30 s | ✓ | ✓ |
| **Sürükle-bırak** (Drag and drop) | Drags the target onto a second element | ✓ | ✓ |
| **Sekmeyi kapat** (Close tab) | Closes a tab or popup opened during the flow (tab 2 or later) | ✓ | ✓ |
| **Kaydırma** (Scroll) | Scrolls until the target is visible, or by a number of pixels (negative scrolls up) | | ✓ |
| **Üzerine gelme** (Hover) | Moves the mouse over the target, for example to open a menu | | ✓ |
| **Çift tıklama** / **Sağ tıklama** | Double-click or right-click the target | | ✓ |
| **Tuşa basma** (Key press) | Presses a key or shortcut such as `Tab`, `Escape`, `ArrowDown` or `Control+A`, to the target or the page | | ✓ |
| **Bekleme** (Wait) | Waits until the target is visible | | ✓ |
| **Sabit bekleme** (Fixed wait) | Pauses for a set number of seconds, up to 300; **Durdur** ends it at once | | ✓ |
| **Metin doğrulaması** (Text check) | Checks that the target's text contains the expected text | | ✓ |
| **Adres doğrulaması** (Address check) | Checks that the page address starts with the expected value | | ✓ |

If a page sets up dragging only after it has loaded, put a **Bekleme** step before a drag that comes first in a flow.

## Waits, checks and failures

- **Step time limit:** each step waits for its page and target before it fails. Set the limit for the whole flow under **Adım zaman aşımı (sn)**, below the recording name in the inspector. The default is 5 seconds and the maximum is 300.
- **Waits:** a new **Bekleme** step starts with the target of the step that follows it, and a time of 10 seconds or the flow's limit, whichever is longer.
- **Text checks:** spacing and line breaks are ignored, and case matters. A new text check starts with `body`, which checks the whole page.
- **Address checks:** only the start of the address has to match, so query strings may differ.
- **Retries:** during playback, checks look again until they pass or the time limit runs out.
- **Failures:** when a check fails, the inspector shows the failed step with the expected and actual results.
- **Failure screenshots:** turn on **Hata olunca ekran görüntüsü kaydet** to save a screenshot when any step fails. It is saved next to the recording as `<recording>-hata-<date-time>.png`, and **Ekran görüntüsünü aç** opens it. Only the five newest screenshots of each recording are kept. The setting is off by default, because screenshots can show personal data.

## Test data

To run one flow as several test scenarios, write a variable such as `{{kullanici}}` in a step instead of a fixed value. Variables work in text to type, dropdown values, a check's expected text or address, keys, selectors and the starting URL.

Then click **Test verisi** (Test data) at the right of the inspector's settings row. Each variable is a row, listed one under another; each scenario is a column. **Senaryo ekle** adds up to 20 scenarios, and the table scrolls sideways when they no longer fit.

```text
               Senaryo 1          Senaryo 2           Senaryo 3
{{kullanici}}  tomsmith           wrong-user          tomsmith
{{parola}}     SuperSecret...     SuperSecret...      wrong-password
{{beklenen}}   You logged in...   Your username...    Your password...
```

Playback runs every scenario in turn from the start, and the browser bar shows **Senaryo 2/3**. A failed scenario does not stop the others. At the end, Clicker Bot reports how many scenarios passed and which failed, and the inspector keeps the last failure selected. **Durdur** also skips the scenarios still to come. If a scenario has no value for a variable, playback does not start.

## Collections

Group flows by project under **KOLEKSİYONLAR** in the sidebar.

- **Create:** click **+**.
- **Add automatically:** while a collection, or a flow in it, is selected in the sidebar, new recordings and hand-built flows join it.
- **Add or remove by hand:** use **Koleksiyon** in the inspector header for the flow that is open. That menu can also create a collection.
- **Open:** double-click a flow in the sidebar.
- **Play a whole collection:** select it, or a flow in it, and click **▶ Koleksiyonu oynat** under the tree, or right-click the collection. Its flows play in order, each with all of its test data scenarios. A failing flow, or one whose file is missing, does not stop the others. The score ring counts flows, and a summary lists each failure with its flow, scenario and step. **Tekrar** applies too: then a round plays the whole collection. Every collection run leaves a report; the activity log links to it.
- **More actions:** right-click (or Control-click) a flow to open it, play it or remove it from the collection. Right-click a collection to play it, add existing flows, rename it or delete it.
- **Missing files:** a flow whose file was moved or deleted is marked with ⚠, and opening it offers to remove it.

A collection only remembers where its flows are. Removing a flow or deleting a collection never deletes a file.

### Reports

Each collection run, from the app or the command line, writes a folder under `reports/<collection>/<date-time>` in the app data folder. The folder holds:

- `report.html`, to read in a browser:
  - the summary, with counts and the total time
  - every flow and scenario, with its steps and duration
  - each failure's expected and actual results and its screenshot
- `junit.xml`, for CI tools: a test suite per round and a test case per flow or scenario. A stopped case, or one that did not run, is marked as skipped.
- a copy of each failure screenshot, so the report keeps working after older screenshots are pruned

The 50 newest reports of each collection are kept.

### Schedules

A schedule plays a collection at set times, also while the app is closed. It runs only while the computer is on, awake and you are signed in. A computer that is asleep or off at that time does not run it, and a closed laptop on battery sleeps.

- **Set up:** right-click a collection and choose **Zamanla…**, or click **+** next to **ZAMANLAMALAR** in the sidebar. Then choose:
  - **Günde bir kez:** once a day at a set time.
  - **Aralıklarla:** every 5 minutes to every 12 hours. Optionally only between two times of day, such as 09:00–18:00. The runs start at the window's start, or on the hour, and runs that would start outside the window are skipped.
  - **Günler:** the days it plays on, every day by default.
  - **Oynatma hızı:** the speed of its playback.
- **How it plays:** without a browser window, and never waiting for input. A flow that needs a password that is not stored on this device fails with a message saying so. Every run writes a report, as above.
- **When a run fails:** a system notification shows the collection and the summary.
- **The list:** **ZAMANLAMALAR** lists every schedule, with ⏸ for a paused one. Select a schedule to see when it plays and how its last run went, and to open its last report. Right-click it to edit, pause or resume it, run it now or delete it.
- **Renaming or deleting a collection:** a rename carries its schedules along. Deleting a collection deletes its schedules too.

The schedules are kept in `schedules.json` in the app data folder. Each active schedule is also handed to the system's scheduler:

- **macOS:** a LaunchAgent in `~/Library/LaunchAgents`, named `com.clickerbot.schedule.<id>`. macOS may show a notice that a background item was added. A run missed while the Mac was asleep plays once when it wakes, if it still falls inside its days and window. That can be a short background wake with no network, where the run fails; keep the Mac awake at the scheduled time.
- **Windows:** a task in Task Scheduler's **Clicker Bot** folder.

Pausing or deleting a schedule removes its LaunchAgent or task. When the app starts, it puts back the jobs of active schedules that went missing or point to a moved project folder. Each schedule's last result and its output are kept in `schedules` in the app data folder.

## Your data and privacy

| What | Where | In plain text? |
| --- | --- | --- |
| Flows: steps, typed values, usernames, test data | The JSON file you chose | Yes. Review a file before sharing it. |
| Passwords from **Hesap bilgileri** | macOS Keychain or Windows Credential Manager | No; the flow keeps only a reference |
| Failure screenshots | Next to the flow, five newest kept | Images, which can show personal data |
| Language and appearance settings, accepted terms version and date | `settings.json` in the app data folder | Yes |
| Collections | `collections.json` in the app data folder | Yes; names and file paths only |
| Collection run reports | `reports` in the app data folder, 50 newest per collection | Yes, with steps, failure details and screenshot copies |
| Schedules, their last results and output | `schedules.json` and `schedules` in the app data folder; one LaunchAgent or task per active schedule | Yes; collection names, times and summaries |

The app data folder is `~/Library/Application Support/Clicker Bot` on macOS and `%APPDATA%\Clicker Bot` on Windows. The repository's `.gitignore` keeps `*.json` flows and `*-hata-*.png` screenshots out of commits, but keeping your flows in a folder outside the project is safest.

## Command line

From the activated environment:

```sh
python recorder.py record https://example.com session.json
python recorder.py play session.json
```

```sh
python recorder.py play --speed instant --headless session.json
python recorder.py play --repeat 20 --repeat-pause 5 session.json
python recorder.py play --repeat forever session.json
```

```sh
python recorder.py play-collection "Giriş testleri" --headless
python recorder.py play-collection "Giriş testleri" --headless --report-dir build/reports
```

`play` runs every test scenario of a flow in turn and stops at the first one that fails. `--speed` is `normal` (the default), `fast` or `instant`, and `--headless` plays without a browser window. `--repeat` plays a number of rounds, or `forever` until Ctrl+C, with `--repeat-pause` seconds between them. A failing round does not stop the repeat; the summary is printed at the end, and the command exits with code 1 if any round failed. The output has the same structure as the app's activity log, as plain text.

`play-collection` plays a collection from the sidebar, as **▶ Koleksiyonu oynat** does. The name's letter case does not matter. A failure does not stop the other flows. The command prints where its report is, and `--report-dir` writes the report somewhere else. It takes the same `--speed`, `--headless` and `--repeat` options as `play`, and exits with code 1 unless everything passed.

A schedule's LaunchAgent or task starts `python app.py run-schedule <id>`, which plays the schedule's collection if the day and time window allow it. Add `--now` to play it whatever the time; **Şimdi çalıştır** does the same.

The command line also needs the terms of use to be accepted: accept them in the app, or read [TERMS.md](TERMS.md) and add `--accept-terms` once, for example `python recorder.py --accept-terms play session.json`.

## Tests

The `tests/` folder holds a pytest suite. Browser tests record and replay flows with headless Chromium against a small local website, so they need no network. They cover:

- clicks, typing, dropdowns, Enter, checkboxes, radio buttons, drag and drop, and holds;
- new tabs, popups and closing them;
- **Bitir**, **İptal** and **Durdur**;
- clicks under the control bar;
- selectors and fallbacks, including after a layout change;
- playback speed, playing without a window, repeating in rounds and the command line options;
- schedules: their days and time windows, the LaunchAgent or task they become, and a scheduled run with its report and failure notice;
- the main window: its sections, saved playback options, palette changes and reports from a run;
- failures and test data.

Other tests check recording files, the inspector, collections, the terms of use, the command line and that every Turkish string has an English translation. Tests use a temporary settings folder, so your own settings and collections are never touched.

From the activated environment:

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest
```

GitHub Actions runs the suite on Linux, macOS and Windows for every pull request into `main`.

## Language and appearance

The interface is in Turkish or English. Choose **TR** or **EN** under **Dil** (Language) in the top bar; the choice is saved in `settings.json` and applies after a restart, which the app offers to do at once. Until you choose, Clicker Bot uses English when the system language is English and Turkish otherwise. The in-browser bar, error messages, the terms window and the command line follow the same choice. For testing, `CLICKER_BOT_LANGUAGE=tr` or `CLICKER_BOT_LANGUAGE=en` overrides it. This README names buttons by their Turkish labels.

Clicker Bot follows the system appearance: macOS **Açık**, **Koyu** and **Otomatik**, or the Windows app mode. If the system changes while the app is open, every window switches within a couple of seconds and keeps what you typed and any recording or playback in progress. **Görünüm** in the top bar chooses **Sistem**, **Açık** or **Koyu**; the choice is saved in `settings.json`. For testing, `CLICKER_BOT_THEME=light` or `CLICKER_BOT_THEME=dark` overrides both. Colours, fonts and button styles live in `theme.py`.

## Project files

| File | Purpose |
| --- | --- |
| `app.py` | Main window: starting URL, preparation mode, account details, log and sidebar |
| `recorder.py` | Records and plays a flow in the browser, and the command line |
| `flow_file.py` | The recording file: step kinds, validation, saving and test data variables |
| `playback.py` | Plays one step: finds its tab and target, acts and checks the result |
| `repeat.py` | Plays a flow in rounds and sums up the failed rounds; used by the app and the command line |
| `suite.py` | Plays a flow's scenarios or a whole collection, in rounds when repeating; used by the app and the command line |
| `report.py` | A collection run's HTML and JUnit XML report |
| `schedule.py` | Schedules, their LaunchAgents or Windows tasks, notifications and the scheduled run itself |
| `schedules_panel.py` | The sidebar's schedules list and the schedule dialog |
| `credentials.py`, `mac_credentials.py` | Stored passwords in the macOS Keychain or Windows Credential Manager |
| `inspector.py` | The inspector window, the step and test data dialogs |
| `sidebar.py`, `library.py` | The collections tree and its `collections.json` storage |
| `web/capture.js` | Records actions in the page, picks selectors and fallbacks |
| `web/overlay.js` | The red frame and the in-browser control bar |
| `theme.py` | Light and dark palettes, fonts and button styles |
| `i18n.py`, `translations.py` | The interface language and the English text for every Turkish string |
| `scoreboard.py` | The last run's score ring in the main window |
| `journal.py`, `logview.py` | The activity log's structure, as plain text and in the main window |
| `assets/logo.png` | The app and README logo |
| `terms.py`, `TERMS.md` | The terms of use and the record of their acceptance |
| `packaging/Clicker Bot.app` | macOS launcher for the project's virtual environment |
| `packaging/build-windows.cmd` | Builds `dist\ClickerBot.exe` on Windows |
| `tests/`, `requirements-dev.txt` | The test suite, its local test website and the extra packages it needs |
| `.github/workflows/tests.yml` | Runs the tests on every pull request into `main` |

## Roadmap

[ROADMAP.md](ROADMAP.md) lists what has been built and what comes next. Open work is tracked in [issues](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues).

## License and terms

Clicker Bot is free and open source under the [MIT License](LICENSE). It is provided as is, without warranty, and is not a commercial service.

Using it means accepting the [terms of use](TERMS.md), in Turkish and English. You are responsible for how you use Clicker Bot: use it only on sites you own, have permission to test or that are offered for testing, follow each site's rules, and take care of any personal data in your flows, test data and screenshots.

The logo was made with Google Emoji Kitchen, based on [Noto Emoji](https://github.com/googlefonts/noto-emoji) (Apache-2.0). Clicker Bot also uses [Playwright](https://github.com/microsoft/playwright-python) (Apache-2.0), Chromium or Google Chrome, and [keyring](https://github.com/jaraco/keyring) (MIT) on Windows.
