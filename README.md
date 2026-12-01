# PyS — مثل اسکرچ، با خروجی پایتون 🐱

**نسخه ۰٫۱ (MVP) — ساخته شده ۲۸ نوامبر ۲۰۲۶**

PyS یک ویرایشگر بلوکی مثل اسکرچ است؛ بلوک‌ها را کنار هم می‌چینی، روی صحنه
اجرا می‌کنی و **همان لحظه کد تمیز پایتون** را می‌بینی. با یک دکمه، فایل
`.py` مستقلی می‌گیری که بدون PyS هم اجرا می‌شود.

یک کدبیس، دو خروجی: **EXE ویندوز** و **APK اندروید** — با Flet (پایتون + فلاتر).

## دانلود

**اندروید (APK):** [PyS.apk — نسخه ۰٫۱](https://github.com/mariartista/Pys/releases/download/v0.1/PyS.apk) — ۱۴۴٬۶۸۵٬۲۹۸ بایت (حدود ۱۳۸ مگابایت)

**ویندوز (EXE):** [PyS-windows.zip — نسخه ۰٫۱](https://github.com/mariartista/Pys/releases/download/v0.1/PyS-windows.zip) — ۳۶٬۵۷۱٬۶۰۰ بایت (حدود ۳۵ مگابایت) — بعد از دانلود از حالت فشرده خارجش کن و `PyS.exe` را اجرا کن.

هر دو فایل در یک ریلیز هستند: [PyS v0.1](https://github.com/mariartista/Pys/releases/tag/v0.1)

## اجرا (روی کامپیوتر — نسخه دسکتاپ)

**لینوکس / مک:**

```bash
cd pys
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

**ویندوز:**

```bat
cd pys
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

**در مرورگر (همان برنامه، بدون نصب):**

```bash
.venv/bin/flet run --web --port 8557
# بعد مرورگر را باز کن: http://127.0.0.1:8557/
```

## دسکتاپ چی شد؟ (تکمیل‌شده ۲۸ نوامبر ۲۰۲۶)

نسخه دسکتاپ کامل و تست‌شده است — دو باگ واقعی که برنامه را در اجرای
حقیقی خراب می‌کرد پیدا و درست شد:

1. **`Page.update_async()` وجود نداشت** — در Flet 1.1.4 این متد حذف شده
   و `page.update()` جای آن است. نسخه قبلی در اولین باز شدن صفحه
   `AttributeError` می‌داد و برنامه بالا نمی‌آمد. همه ۷ جا اصلاح شد.
2. **`Dropdown(on_change=...)` وجود نداشت** — در Flet 1.1.4 رویداد
   تغییر Dropdown اسمش `on_select` است (منوی زبان و ویرایشگر پارامتر
   انتخابی). هر دو اصلاح شد.
3. **نام هدف تو در تو اشتباه بود** — وقتی داخل یک بلوک `تکرار` می‌رفتی،
   اسم بلوک فرزند با پارامترهای بلوک پدر نشان داده می‌شد
   (مثلاً `{steps}` خام). حالا پارامتر همان بلوک هدف استفاده می‌شود.
4. **نام متغیر فارسی در خروجی کد خراب می‌شد** — `set_var` و `op_add`
   اسم متغیر را داخل گیومه می‌گذاشتند (`x = 'امتیاز'`) و شرط `if` با
   متغیر فارسی کلا به `True` تبدیل می‌شد. حالا اسم معتبر بدون گیومه
   می‌ماند (`x = امتیاز` ، `if امتیاز > 0:`) و فقط تزریق کد رد می‌شود.

**چیزهای جدید دسکتاپ:** دکمه ■ توقف (اجرای در حال انجام را قطع می‌کند)،
دکمه پاک کردن فضای کار، و نمایش زنده موقعیت گربه زیر صحنه
(`x / y / جهت / اندازه`).

**تست‌های دسکتاپ (همه پاس شد، ۲۸ نوامبر):**

```bash
.venv/bin/python tests/test_codegen.py   # هسته + اجرای headless خروجی
.venv/bin/python tests/test_ui_smoke.py  # مفسر + ساخت UI
.venv/bin/python tests/test_render.py    # رندر کامل صفحه با FakePage —
                                         # همان تستی که باگ update_async
                                         # و Dropdown را گرفت
```

خروجی: `ALL CORE TESTS PASSED` ، `ALL UI SMOKE TESTS PASSED` ،
`ALL RENDER TESTS PASSED`. وب‌سموک هم تایید شد: سرور `flet run --web`
بالا آمد و `HTTP 200` داد، بعد تمیز خاموش شد.

**تایید سرتاسری (E2E):** پروژه نمونه (حرکت + تکرار + بگو + متغیر)
ذخیره شد (`projects/e2e-desktop.pys`)، خروجی `.py` گرفت
(`projects/e2e-desktop.py`)، با `py_compile` تایید و با
`SDL_VIDEODRIVER=dummy` و `PYS_DEMO_SECONDS=2` اجرا شد (کد بازگشت ۰،
خروجی `[Cat] move 10 -> (10, 0)` و `[Cat] says: سلام!`)، و بازخوانی
پروژه همان بلوک‌ها را برگرداند.

## ساخت EXE (ویندوز — باید روی ویندوز اجرا شود)

```bash
build_exe.bat
# یا دستی:
flet build windows --project PyS --product "PyS" --org dev.pys
# خروجی: build/windows/PyS.exe
```

## ساخت APK (اندروید — روی لینوکس هم می‌شود)

```bash
./build_apk.sh
# خروجی: build/apk/PyS.apk
```

نیازها: Flutter SDK + Android SDK (API 34+) + Java 17.

**ساخت خودکار با GitHub Actions:** با هر push به `main`، بیلد APK و EXE
خودکار اجرا می‌شوند (`.github/workflows/build-apk.yml` و
`build-exe.yml`) و خروجی‌ها به‌صورت Release منتشر می‌شوند (`apk-N` و
`exe-N`). نکتهٔ مهم: در Flet 1.1.4 خروجی APK اسمش `<نام پروژه>.apk`
است (`PyS.apk`، نه `app-release.apk`) و خروجی ویندوز در
`build/windows/PyS.exe` کپی می‌شود.

## حجم برنامه — چرا چند گیگ نیست؟

فقط **هسته** داخل فایل اجرایی است: Flet + pygame + numpy + Pillow
→ حدود **۱۸۰ تا ۲۵۰ مگابایت**.
۳۴ کتابخانهٔ دیگر (opencv، pandas، sklearn و…) داخل برنامه نیستند؛
وقتی لازمشان داشتی، از پنل «کتابخانه‌ها» داخل خود برنامه نصبشان می‌کنی.
اگر همهٔ ۳۸ کتابخانه را داخل فایل می‌گذاشتیم، برنامه ۷۰۰ مگ تا ۱ گیگ می‌شد.

## چی داخل نسخه ۰٫۱ هست؟

- **۳۲ بلوک** در ۷ دسته: رویداد، حرکت، ظاهر، صدا، کنترل، متغیر، عملگر
  (تکرار، برای همیشه، اگر، صبر کن، حرکت، چرخش، سر خوردن، بگو، اندازه…)
- **بلوک‌های تو در تو**: تکرار / اگر / برای همیشه بلوک‌های داخل خودشان را دارند
- **صحنهٔ زنده ۴۸۰×۳۶۰**: با دکمهٔ اجرا، گربه واقعاً حرکت می‌کند و حرف می‌زند
- **کد پایتون زنده**: با هر تغییری، کد سمت راست همان لحظه عوض می‌شود
- **خروجی ‎.py مستقل**: با pygame اجرا می‌شود، و اگر pygame نباشد با چاپ
  متن شبیه‌سازی می‌کند — یعنی خروجی همیشه اجرا می‌شود
- **۳۲ زبان** (فارسی پیش‌فرض): فارسی و انگلیسی کامل؛ ۳۰ زبان دیگر منوها،
  دسته‌ها و دکمه‌های اصلی را دارند (برچسب بلوک‌ها فعلاً انگلیسی است)
  — فارسی/عربی/اردو/عبری راست‌چین (RTL)
- **مدیر کتابخانه‌ها**: pygame + ۳۷ کتابخانهٔ دیگر، با وضعیت نصب و دکمهٔ نصب
- **ذخیره/باز کردن پروژه** (`.pys`) و **خروجی ‎.py**

## ساختار پوشه‌ها

```
pys/
├── main.py                 # رابط کاربری Flet + مفسر بلوک‌ها
├── pys/core/
│   ├── blocks.py           # ۳۲ تعریف بلوک
│   ├── codegen.py          # تولید کد پایتون مستقل
│   ├── i18n.py             # ۳۲ زبان
│   ├── libs.py             # ۳۸ کتابخانه + نصب با pip
│   └── project.py          # ذخیره .pys و خروجی .py
├── tests/
│   ├── test_codegen.py     # تست هسته (codegen + اجرا headless)
│   ├── test_ui_smoke.py    # تست مفسر و ساخت UI
│   └── test_render.py      # تست رندر کامل صفحه (FakePage)
├── examples/sample.pys     # پروژه نمونه
├── examples/sample.py      # خروجی پایتون نمونه
├── projects/               # پروژه‌های ذخیره‌شده تو
├── requirements.txt
├── build_exe.bat / build_apk.sh
└── README_FA.md
```

## تست‌ها

```bash
.venv/bin/python tests/test_codegen.py   # هسته + اجرای headless خروجی
.venv/bin/python tests/test_ui_smoke.py  # مفسر + ساخت UI
.venv/bin/python tests/test_render.py    # رندر کامل صفحه (FakePage)
```

## چی برای نسخه ۱٫۰ مانده؟

- کشیدن و رها کردن واقعی بلوک‌ها (فعلاً کلیک برای اضافه کردن + دکمهٔ بالا/پایین/حذف)
- چند اسپرایت و صحنه‌های مختلف، لباس و صدای واقعی
- FilePicker سیستمی برای ذخیره/باز کردن (فعلاً پوشهٔ `projects/`)
- ترجمهٔ کامل برچسب بلوک‌ها در ۳۰ زبان
- خروجی EXE از پروژهٔ خود کاربر داخل برنامه
- بلوک‌های بیشتر: برخورد، حسگر، لیست، توابع
- بلوک `if_else` در مفسر و خروجی فعلاً شاخه else ندارد (مثل `if` عمل می‌کند)

## تصمیم‌های فنی

- **Flet اول** انتخاب شد چون یک کدبیس هم EXE می‌دهد هم APK؛
  اگر drag-and-drop در Flet کم آورد، هسته (`pys/core/`) مستقل است و می‌شود
  همان هسته را با PyQt6 برای دسکتاپ برداشت.
- **Gradle در سندباکس**: daemon غیرفعال و IPv4 اجباری است
  (`build_apk.sh` خودش این‌ها را تنظیم می‌کند).

---

# PyS — like Scratch, with Python output 🐱

**Version 0.1 (MVP) — built 28 November 2026**

PyS is a Scratch-like block editor: snap blocks together, run them on the
stage, and see **clean Python code** appear at the same moment. With one
button you get a standalone `.py` file that runs without PyS.

One codebase, two outputs: **Windows EXE** and **Android APK** — with Flet
(Python + Flutter).

## Downloads

**Android (APK):** [PyS.apk — version 0.1](https://github.com/mariartista/Pys/releases/download/v0.1/PyS.apk) — 144,685,298 bytes (about 138 MB)

**Windows (EXE):** [PyS-windows.zip — version 0.1](https://github.com/mariartista/Pys/releases/download/v0.1/PyS-windows.zip) — 36,571,600 bytes (about 35 MB) — unzip it and run `PyS.exe`.

Both files are in one release: [PyS v0.1](https://github.com/mariartista/Pys/releases/tag/v0.1)

## Run (on a computer — desktop version)

**Linux / macOS:**

```bash
cd pys
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

**Windows:**

```bat
cd pys
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

**In the browser (the same app, no install):**

```bash
.venv/bin/flet run --web --port 8557
# then open: http://127.0.0.1:8557/
```

## Desktop status (completed 28 November 2026)

The desktop version is complete and tested — real bugs that broke the app
at runtime were found and fixed:

1. **`Page.update_async()` did not exist** — in Flet 1.1.4 this method was
   removed; `page.update()` replaces it. The old version raised
   `AttributeError` on first page load and the app never started. Fixed in
   all 7 places.
2. **`Dropdown(on_change=...)` did not exist** — in Flet 1.1.4 the
   Dropdown change event is called `on_select` (language menu and the
   choice parameter editor). Both fixed.
3. **Nested target name was wrong** — inside a `repeat` block, the child
   block's name was shown with the parent block's parameters (a raw
   `{steps}`, for example). Now the target block's own parameter is used.
4. **Persian variable names broke the generated code** — `set_var` and
   `op_add` put the variable name in quotes (`x = 'امتیاز'`) and an `if`
   with a Persian variable turned into plain `True`. Now a valid name stays
   bare (`x = امتیاز`, `if امتیاز > 0:`) and only code injection is
   rejected.

**New in desktop:** a ■ Stop button (stops a running execution), a clear
workspace button, and a live readout of the cat's position under the stage
(`x / y / direction / size`).

**Desktop tests (all passed, 28 November):**

```bash
.venv/bin/python tests/test_codegen.py   # core + headless run of output
.venv/bin/python tests/test_ui_smoke.py  # interpreter + UI construction
.venv/bin/python tests/test_render.py    # full page render with FakePage —
                                         # the test that caught the
                                         # update_async and Dropdown bugs
```

Output: `ALL CORE TESTS PASSED`, `ALL UI SMOKE TESTS PASSED`,
`ALL RENDER TESTS PASSED`. The web smoke test was also confirmed: the
`flet run --web` server came up and returned `HTTP 200`, then shut down
cleanly.

**End-to-end check (E2E):** the sample project (move + repeat + say +
variable) was saved (`projects/e2e-desktop.pys`), its `.py` output was
generated (`projects/e2e-desktop.py`), verified with `py_compile` and run
with `SDL_VIDEODRIVER=dummy` and `PYS_DEMO_SECONDS=2` (exit code 0,
output `[Cat] move 10 -> (10, 0)` and `[Cat] says: سلام!`), and reloading
the project returned the same blocks.

## Build the EXE (Windows — must run on Windows)

```bash
build_exe.bat
# or manually:
flet build windows --project PyS --product "PyS" --org dev.pys
# output: build/windows/PyS.exe
```

## Build the APK (Android — also works on Linux)

```bash
./build_apk.sh
# output: build/apk/PyS.apk
```

Requirements: Flutter SDK + Android SDK (API 34+) + Java 17.

**Automatic builds with GitHub Actions:** on every push to `main`, the
APK and EXE builds run automatically (`.github/workflows/build-apk.yml`
and `build-exe.yml`) and the outputs are published as releases (`apk-N`
and `exe-N`). Important detail: in Flet 1.1.4 the APK output is named
`<project name>.apk` (`PyS.apk`, not `app-release.apk`) and the Windows
output is copied to `build/windows/PyS.exe`. The Windows release is
published as a zip of the whole `build/windows/` folder
(`PyS-windows.zip`), because the exe alone cannot run without
`flutter_windows.dll` and the `data/` folder next to it.

## App size — why isn't it several gigabytes?

Only the **core** is inside the executable: Flet + pygame + numpy + Pillow
→ about **180 to 250 MB**. The other 34 libraries (opencv, pandas,
sklearn and more) are not inside the app; when you need one, install it
from the "Libraries" panel inside the app itself. If all 38 libraries
were bundled, the app would be 700 MB to 1 GB.

## What's in version 0.1?

- **32 blocks** in 7 categories: events, motion, looks, sound, control,
  variables, operators (repeat, forever, if, wait, move, turn, glide, say,
  size…)
- **Nested blocks**: repeat / if / forever hold the blocks inside them
- **Live 480×360 stage**: press Run and the cat really moves and talks
- **Live Python code**: with every change, the code on the right updates
  at the same moment
- **Standalone `.py` output**: runs with pygame, and without pygame it
  simulates with text output — so the output always runs
- **32 languages** (Persian default): Persian and English complete; the
  other 30 languages have menus, categories and main buttons (block labels
  are English for now) — Persian/Arabic/Urdu/Hebrew are right-to-left (RTL)
- **Library manager**: pygame + 37 other libraries, with install status
  and an install button
- **Save / open projects** (`.pys`) and **`.py` export**

## Folder structure

```
pys/
├── main.py                 # Flet UI + block interpreter
├── pys/core/
│   ├── blocks.py           # 32 block definitions
│   ├── codegen.py          # standalone Python code generation
│   ├── i18n.py             # 32 languages
│   ├── libs.py             # 38 libraries + pip install
│   └── project.py          # .pys save and .py export
├── tests/
│   ├── test_codegen.py     # core tests (codegen + headless run)
│   ├── test_ui_smoke.py    # interpreter and UI construction tests
│   └── test_render.py      # full page render test (FakePage)
├── examples/sample.pys     # sample project
├── examples/sample.py      # sample Python output
├── projects/               # your saved projects
├── requirements.txt
├── build_exe.bat / build_apk.sh
└── README.md / README_FA.md
```

## Tests

```bash
.venv/bin/python tests/test_codegen.py   # core + headless run of output
.venv/bin/python tests/test_ui_smoke.py  # interpreter + UI construction
.venv/bin/python tests/test_render.py    # full page render (FakePage)
```

## What's left for version 1.0?

- Real drag-and-drop of blocks (now: click to add + up/down/delete buttons)
- Multiple sprites and different scenes, real costumes and sounds
- System FilePicker for save/open (now: the `projects/` folder)
- Full translation of block labels in the 30 languages
- In-app EXE export of the user's own project
- More blocks: collision, sensors, lists, functions
- The `if_else` block has no else branch in the interpreter and output yet
  (it behaves like `if`)

## Technical decisions

- **Flet first**, because one codebase gives both EXE and APK; if
  drag-and-drop falls short in Flet, the core (`pys/core/`) is independent
  and can be reused with PyQt6 for desktop.
- **Gradle in the sandbox**: daemon off and IPv4 mandatory
  (`build_apk.sh` sets these itself).
