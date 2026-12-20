#!/usr/bin/env python3
"""Apply XRC GRAM v1 identity modifications to the official Telegram Android source in ./src.
Idempotent where practical. Does NOT embed any official API keys: BuildVars is blanked
and must be filled with the owner's own api_id/api_hash from my.telegram.org.
"""
import os, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "upstream"

def sub_file(path, pattern, repl, count=0, flags=0):
    p = SRC / path
    s = p.read_text()
    s2, n = re.subn(pattern, repl, s, count=count, flags=flags)
    if n == 0:
        # Tolerate an already-applied patch (re-running on a partially or
        # fully patched tree must not fail halfway through): if the literal
        # replacement text is already present, this step is done. A
        # different value in place still fails loudly below.
        if isinstance(repl, str) and repl.split(";")[0].strip() in s:
            print(f"already applied {path}: {pattern[:60]}")
            return
        raise SystemExit(f"PATCH FAILED no match in {path}: {pattern[:60]}")
    else:
        p.write_text(s2)
        print(f"ok {path}: {n} replacement(s)")

# 1) applicationId base: com.xrc.gram (debug adds .beta, standalone adds .web)
sub_file("gradle.properties", r"^APP_PACKAGE=.*$", "APP_PACKAGE=com.xrc.gram", flags=re.M)
# Fixed versionCode, higher than the shipped 7422 build so this installs
# over it. Explicit number (not upstream+3) so re-runs and upstream bumps
# cannot silently drift or go backwards; raise it deliberately per release.
sub_file("gradle.properties", r"^APP_VERSION_CODE=\d+$",
         "APP_VERSION_CODE=7431", flags=re.M)

# 2) App name in every locale: XRC GRAM only
for strings in sorted(SRC.glob("TMessagesProj/src/main/res/values*/strings.xml")):
    s = strings.read_text()
    s2 = re.sub(r'(<string name="AppName(?:Beta)?">)[^<]*(</string>)', r"\g<1>XRC GRAM\g<2>", s)
    if s2 != s:
        strings.write_text(s2)
        print("ok name", strings.relative_to(SRC))

# 3) Default theme asset (colors from the motion-video style reference, embedded in-app)
shutil.copyfile(ROOT / "xrc" / "XRC-GRAM-Video-Style.attheme",
                SRC / "TMessagesProj/src/main/assets/xrcgram.attheme")
print("ok assets/xrcgram.attheme")

# 4) Register XRC GRAM theme as default day+night theme in Theme.java
theme = SRC / "TMessagesProj/src/main/java/org/telegram/ui/ActionBar/Theme.java"
s = theme.read_text()
if "xrcgram.attheme" not in s:
    anchor = '        ThemeInfo themeInfo = new ThemeInfo();\n        themeInfo.name = "Blue";'
    block = """        // XRC GRAM: iOS glass blue style (MRTelegram-inspired) is the default day and night theme.
        ThemeInfo xrcTheme = new ThemeInfo();
        xrcTheme.name = "XRC GRAM";
        xrcTheme.assetName = "xrcgram.attheme";
        xrcTheme.previewBackgroundColor = 0xff000000;
        xrcTheme.previewInColor = 0xff1c1c1e;
        xrcTheme.previewOutColor = 0xff0a84ff;
        xrcTheme.sortIndex = 0;
        // XRC GRAM crash fix: ThemeInfo.isDark() only knows the built-in names
        // ("Dark Blue"/"Night"/"Blue"/...). For any other name it falls through
        // to getThemeFileValues(new File(pathToFile), ...) and pathToFile is
        // null for an asset theme, so new File((String) null) throws NPE.
        // That NPE escaped on the UI thread (auto-night check / dialogs) and
        // killed the app ~2s after opening. Declare darkness explicitly and
        // give the theme accents like every other built-in asset theme, so
        // themeAccents/themeAccentsMap/accentBaseColor are initialized too.
        xrcTheme.isDark = ThemeInfo.DARK;
        xrcTheme.setAccentColorOptions(new int[] { 0xFF0A84FF });
        sortAccents(xrcTheme);
        themes.add(currentDayTheme = currentNightTheme = defaultTheme = xrcTheme);
        themesDict.put("XRC GRAM", xrcTheme);

""" + anchor
    assert anchor in s
    s = s.replace(anchor, block, 1)
    s = s.replace("themes.add(currentDayTheme = defaultTheme = themeInfo);",
                  "themes.add(themeInfo);", 1)
    s = s.replace('themesDict.put("Dark Blue", currentNightTheme = themeInfo);',
                  'themesDict.put("Dark Blue", themeInfo);', 1)
    # Defensive: never build a File from a null pathToFile in isDark();
    # asset themes (pathToFile == null, assetName set) read from assets.
    old_isdark = "                SparseIntArray colors = getThemeFileValues(new File(pathToFile), null, wallpaperLink);"
    new_isdark = "                SparseIntArray colors = getThemeFileValues(pathToFile != null ? new File(pathToFile) : null, assetName, wallpaperLink);"
    assert old_isdark in s, "isDark anchor not found"
    s = s.replace(old_isdark, new_isdark, 1)
    theme.write_text(s)
    print("ok Theme.java default theme")
else:
    print("Theme.java already patched")

# 5) BuildVars: blank official keys; owner must insert own api_id/api_hash.
bv = "TMessagesProj/src/main/java/org/telegram/messenger/BuildVars.java"
sub_file(bv, r"public static int APP_ID = \d+;[^\n]*",
         "public static int APP_ID = 0; // XRC GRAM: fill with owner's own api_id from my.telegram.org")
sub_file(bv, r'public static String APP_HASH = "[^"]*";[^\n]*',
         'public static String APP_HASH = ""; // XRC GRAM: fill with owner\'s own api_hash from my.telegram.org')
sub_file(bv, r'public static String SAFETYNET_KEY = "[^"]*";[^\n]*',
         'public static String SAFETYNET_KEY = ""; // XRC GRAM: own key or empty to disable')
sub_file(bv, r'public static String GOOGLE_AUTH_CLIENT_ID = "[^"]*";[^\n]*',
         'public static String GOOGLE_AUTH_CLIENT_ID = ""; // XRC GRAM: own client id')
sub_file(bv, r'public static String HUAWEI_APP_ID = "[^"]*";[^\n]*',
         'public static String HUAWEI_APP_ID = ""; // XRC GRAM: own app id')
sub_file(bv, r"public static boolean SUPPORTS_PASSKEYS = true;",
         "public static boolean SUPPORTS_PASSKEYS = false; // XRC GRAM fork: passkeys only work on official app ids")
sub_file(bv, r"public static boolean CHECK_UPDATES = true;",
         "public static boolean CHECK_UPDATES = false; // XRC GRAM fork: no official update channel")
sub_file(bv, r"public static boolean SUPPORTS_FPNV = true;",
         "public static boolean SUPPORTS_FPNV = false; // XRC GRAM fork: no real Firebase project yet")

# 6) Launcher icon background: navy gradient instead of Telegram blue
for name in ("icon_background_sa.xml",):
    p = SRC / f"TMessagesProj/src/main/res/drawable/{name}"
    if p.exists():
        p.write_text('''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android">
    <gradient
        android:type="linear"
        android:angle="90"
        android:startColor="#0A84FF"
        android:endColor="#000000" />
</shape>
''')
        print("ok", name)
print("done")


# 7) Inject owner's own API credentials from CI secrets when present (never committed).
api_id = os.environ.get("TG_API_ID", "").strip()
api_hash = os.environ.get("TG_API_HASH", "").strip()
if api_id and api_hash:
    assert api_id.isdigit(), "TG_API_ID secret must be numeric"
    assert re.fullmatch(r"[A-Za-z0-9_-]+", api_hash), "TG_API_HASH secret has unexpected characters"
    sub_file(bv, r"public static int APP_ID = 0;[^\n]*", f"public static int APP_ID = {api_id};")
    sub_file(bv, r'public static String APP_HASH = "";[^\n]*', f'public static String APP_HASH = "{api_hash}";')
    print("ok BuildVars api credentials injected from secrets")
else:
    print("::warning title=XRC GRAM login disabled::TG_API_ID/TG_API_HASH secrets are not set. "
          "The APK will build but Telegram login will NOT work until the owner adds his own "
          "api_id/api_hash from my.telegram.org as GitHub Actions secrets.")
