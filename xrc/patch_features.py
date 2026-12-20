#!/usr/bin/env python3
"""XRC GRAM feature patches applied in CI on top of official Telegram Android.

1. Save/copy/forward restricted (noforwards) content locally.
2. View deleted messages: incoming delete updates are recorded and the
   messages stay in the local database/UI with a "محذوفة" time marker.
   Only messages already received/synced before deletion can be kept.
3. Main tabs fixed to MRTelegram order: Chats / Contacts / Settings / Profile
   (no News tab, no Calls tab).

No Local Premium / paid-feature unlocking. No MRTelegram code or assets.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "upstream"
JAVA = SRC / "TMessagesProj/src/main/java"

XRC_SETTINGS = '''package org.telegram.messenger;

import android.content.Context;
import android.content.SharedPreferences;

import java.util.HashSet;
import java.util.Set;

/** XRC GRAM local feature settings (defaults on, stored on-device only). */
public class XrcSettings {
    private static SharedPreferences prefs() {
        Context context = ApplicationLoader.applicationContext;
        return context != null ? context.getSharedPreferences("xrcgram", Context.MODE_PRIVATE) : null;
    }

    public static boolean saveRestricted() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean("save_restricted", true);
    }

    public static void setSaveRestricted(boolean value) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean("save_restricted", value).apply();
    }

    public static void setViewDeleted(boolean value) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean("view_deleted", value).apply();
    }

    public static boolean viewDeleted() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean("view_deleted", true);
    }

    public static void markDeleted(long dialogId, Iterable<Integer> messageIds) {
        SharedPreferences p = prefs();
        if (p == null || messageIds == null) {
            return;
        }
        Set<String> set = new HashSet<>(p.getStringSet("deleted_messages", new HashSet<>()));
        for (Integer id : messageIds) {
            if (id != null) {
                set.add(dialogId + ":" + id);
            }
        }
        p.edit().putStringSet("deleted_messages", set).apply();
    }

    public static boolean isDeleted(long dialogId, int messageId) {
        if (!viewDeleted()) {
            return false;
        }
        SharedPreferences p = prefs();
        if (p == null) {
            return false;
        }
        Set<String> set = p.getStringSet("deleted_messages", null);
        if (set == null) {
            return false;
        }
        return set.contains(dialogId + ":" + messageId) || set.contains("0:" + messageId);
    }
}
'''

target = JAVA / "org/telegram/messenger/XrcSettings.java"
target.write_text(XRC_SETTINGS)
print("ok XrcSettings.java")

# --- 1) Restricted content: gate every `.noforwards` read behind the setting.
# Skip generated TL classes and assignments.
skip_parts = ("/tgnet/",)
changed_files = 0
total = 0
for path in sorted(JAVA.rglob("*.java")):
    if any(part in str(path) for part in skip_parts):
        continue
    if path.name == "XrcSettings.java":
        continue
    s = path.read_text()
    if ".noforwards" not in s or "XrcSettings.saveRestricted" in s:
        continue
    orig = s
    # Explicit receiver-with-call reads the generic regex cannot safely wrap.
    s = s.replace(
        "selectedView.getMessageObject().messageOwner.noforwards",
        "(selectedView.getMessageObject().messageOwner.noforwards && !org.telegram.messenger.XrcSettings.saveRestricted())",
    )
    s = s.replace(
        "return userFull.noforwards_peer_enabled || userFull.noforwards_my_enabled;",
        "return !org.telegram.messenger.XrcSettings.saveRestricted() && (userFull.noforwards_peer_enabled || userFull.noforwards_my_enabled);",
    )
    # Negated reads first: !a.b.noforwards -> !(a.b.noforwards && !saveRestricted())
    s, n1 = re.subn(r"!([\w]+(?:\.[\w]+)*)\.noforwards\b(?!\s*=[^=])",
                    r"!(\1.noforwards && !org.telegram.messenger.XrcSettings.saveRestricted())", s)
    # Remaining reads: a.b.noforwards -> (a.b.noforwards && !saveRestricted())
    s, n2 = re.subn(r"(?<![\w.])([\w]+(?:\.[\w]+)*)\.noforwards\b(?!\s*=[^=])",
                    r"(\1.noforwards && !org.telegram.messenger.XrcSettings.saveRestricted())", s)
    if s != orig:
        path.write_text(s)
        changed_files += 1
        total += n1 + n2
print(f"ok restricted-content gate: {total} reads in {changed_files} files")


def patch(path, old, new, label):
    p = JAVA / path
    s = p.read_text()
    if new in s:
        print(f"already patched: {label}")
        return
    if old not in s:
        raise SystemExit(f"PATCH FAILED anchor not found: {label}")
    p.write_text(s.replace(old, new, 1))
    print(f"ok {label}")


# --- 2) Deleted messages: keep incoming deletions locally with a marker.
patch(
    "org/telegram/messenger/MessagesController.java",
    """            } else if (baseUpdate instanceof TL_update.TL_updateDeleteMessages) {
                TL_update.TL_updateDeleteMessages update = (TL_update.TL_updateDeleteMessages) baseUpdate;
                if (deletedMessages == null) {""",
    """            } else if (baseUpdate instanceof TL_update.TL_updateDeleteMessages) {
                TL_update.TL_updateDeleteMessages update = (TL_update.TL_updateDeleteMessages) baseUpdate;
                if (XrcSettings.viewDeleted()) {
                    // XRC GRAM: keep deleted messages locally, marked as deleted.
                    XrcSettings.markDeleted(0, update.messages);
                } else if (deletedMessages == null) {""",
    "anti-delete private chats",
)
# The branch above still falls through to adding into deletedMessages when the
# setting is on; guard that add by making the map write conditional via a
# second targeted patch on the exact block.
patch(
    "org/telegram/messenger/MessagesController.java",
    """                ArrayList<Integer> arrayList = deletedMessages.get(0);
                if (arrayList == null) {
                    arrayList = new ArrayList<>();
                    deletedMessages.put(0, arrayList);
                }
                arrayList.addAll(update.messages);""",
    """                if (!XrcSettings.viewDeleted()) {
                    ArrayList<Integer> arrayList = deletedMessages.get(0);
                    if (arrayList == null) {
                        arrayList = new ArrayList<>();
                        deletedMessages.put(0, arrayList);
                    }
                    arrayList.addAll(update.messages);
                }""",
    "anti-delete private chats guard",
)
patch(
    "org/telegram/messenger/MessagesController.java",
    """                if (deletedMessages == null) {
                    deletedMessages = new LongSparseArray<>();
                }
                long dialogId = -update.channel_id;
                ArrayList<Integer> arrayList = deletedMessages.get(dialogId);
                if (arrayList == null) {
                    arrayList = new ArrayList<>();
                    deletedMessages.put(dialogId, arrayList);
                }
                arrayList.addAll(update.messages);""",
    """                long dialogId = -update.channel_id;
                if (XrcSettings.viewDeleted()) {
                    // XRC GRAM: keep deleted channel messages locally, marked.
                    XrcSettings.markDeleted(dialogId, update.messages);
                } else {
                    if (deletedMessages == null) {
                        deletedMessages = new LongSparseArray<>();
                    }
                    ArrayList<Integer> arrayList = deletedMessages.get(dialogId);
                    if (arrayList == null) {
                        arrayList = new ArrayList<>();
                        deletedMessages.put(dialogId, arrayList);
                    }
                    arrayList.addAll(update.messages);
                }""",
    "anti-delete channels",
)
patch(
    "org/telegram/messenger/MessagesController.java",
    """    protected void deleteMessagesByPush(long dialogId, ArrayList<Integer> ids, long channelId) {""",
    """    protected void deleteMessagesByPush(long dialogId, ArrayList<Integer> ids, long channelId) {
        if (XrcSettings.viewDeleted()) {
            // XRC GRAM: keep push-deleted messages locally, marked as deleted.
            XrcSettings.markDeleted(channelId != 0 ? -channelId : dialogId, ids);
            return;
        }""",
    "anti-delete push",
)
patch(
    "org/telegram/ui/Cells/ChatMessageCell.java",
    """        } else if (edited) {
            if (AppGlobalConfig.getInstance(current.currentAccount).messagePrimaryEditedDate.get()) {""",
    """        } else if (org.telegram.messenger.XrcSettings.isDeleted(current.getDialogId(), current.getId())) {
            return "محذوفة " + LocaleController.getInstance().getFormatterDay().format((long) (message.messageOwner.date) * 1000);
        } else if (edited) {
            if (AppGlobalConfig.getInstance(current.currentAccount).messagePrimaryEditedDate.get()) {""",
    "deleted marker in message time",
)

# --- 3) Main tabs: Chats / Contacts / Settings / Profile only.
patch(
    "org/telegram/ui/MainTabsActivity.java",
    """        newsTabShown = getMessagesController().newsFeedAllowed();
        callsTabShown = getMessagesController().callsTabShown();""",
    """        // XRC GRAM: MRTelegram tab order, no News and no Calls tab.
        newsTabShown = false;
        callsTabShown = false;""",
    "main tabs constructor",
)
patch(
    "org/telegram/ui/MainTabsActivity.java",
    """    private void checkOptionalTabs() {
        final boolean news = getMessagesController().newsFeedAllowed();
        final boolean calls = getMessagesController().callsTabShown();""",
    """    private void checkOptionalTabs() {
        // XRC GRAM: keep Chats / Contacts / Settings / Profile fixed.
        final boolean news = false;
        final boolean calls = false;""",
    "main tabs checkOptionalTabs",
)
print("feature patches done")

# --- 4) Account limit: 10 accounts (Java + native must agree).
patch(
    "org/telegram/messenger/UserConfig.java",
    "    public final static int MAX_ACCOUNT_DEFAULT_COUNT = 3;\n    public final static int MAX_ACCOUNT_COUNT = 4;",
    "    // XRC GRAM: up to 10 accounts. Each extra account costs RAM/battery/storage.\n"
    "    public final static int MAX_ACCOUNT_DEFAULT_COUNT = 10;\n"
    "    public final static int MAX_ACCOUNT_COUNT = 10;",
    "account limit 10 (java constants)",
)
patch(
    "org/telegram/messenger/UserConfig.java",
    "        return hasPremiumOnAccounts() ? 5 : 3;",
    "        return 10; // XRC GRAM account limit",
    "account limit 10 (getMaxAccountCount)",
)
defines = SRC / "TMessagesProj/jni/tgnet/Defines.h"
ds = defines.read_text()
if "#define MAX_ACCOUNT_COUNT 10" not in ds:
    assert "#define MAX_ACCOUNT_COUNT 5" in ds, "native MAX_ACCOUNT_COUNT anchor not found"
    defines.write_text(ds.replace("#define MAX_ACCOUNT_COUNT 5",
                                  "#define MAX_ACCOUNT_COUNT 10 // XRC GRAM: match Java limit", 1))
    print("ok account limit 10 (native Defines.h)")

# --- 5) Bot-token login + QR login on the phone-input screen.
# Add auth.importBotAuthorization TL class (not present in upstream TLRPC).
tlrpc = JAVA / "org/telegram/tgnet/TLRPC.java"
ts = tlrpc.read_text()
if "TL_auth_importBotAuthorization" not in ts:
    anchor = "    public static class TL_auth_importAuthorization extends TLObject {"
    assert anchor in ts, "TLRPC anchor not found"
    bot_tl = """    // XRC GRAM: auth.importBotAuthorization (bot-token login).
    public static class TL_auth_importBotAuthorization extends TLObject {
        public static final int constructor = 0x67a3ff2c;

        public int flags;
        public int api_id;
        public String api_hash;
        public String bot_auth_token;

        public TLObject deserializeResponse(InputSerializedData stream, int constructor, boolean exception) {
            return auth_Authorization.TLdeserialize(stream, constructor, exception);
        }

        public void serializeToStream(OutputSerializedData stream) {
            stream.writeInt32(constructor);
            stream.writeInt32(flags);
            stream.writeInt32(api_id);
            stream.writeString(api_hash);
            stream.writeString(bot_auth_token);
        }
    }

"""
    tlrpc.write_text(ts.replace(anchor, bot_tl + anchor, 1))
    print("ok TL_auth_importBotAuthorization")

# LoginActivity: two buttons under the phone form + dialogs + MTProto calls.
patch(
    "org/telegram/ui/LoginActivity.java",
    """            if (bottomMargin > 0 && !AndroidUtilities.isSmallScreen()) {""",
    """            if (activityMode == MODE_LOGIN) {
                // XRC GRAM: bot-token login and QR login options.
                TextView xrcBotLogin = new TextView(context);
                xrcBotLogin.setText("تسجيل الدخول بتوكن بوت");
                xrcBotLogin.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 15);
                xrcBotLogin.setGravity(Gravity.CENTER);
                xrcBotLogin.setPadding(dp(16), dp(12), dp(16), dp(4));
                xrcBotLogin.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlueText4));
                xrcBotLogin.setOnClickListener(v -> showXrcBotLoginDialog());
                addView(xrcBotLogin, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT, Gravity.CENTER_HORIZONTAL, 16, 8, 16, 0));

                TextView xrcQrLogin = new TextView(context);
                xrcQrLogin.setText("تسجيل الدخول برمز QR");
                xrcQrLogin.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 15);
                xrcQrLogin.setGravity(Gravity.CENTER);
                xrcQrLogin.setPadding(dp(16), dp(4), dp(16), dp(12));
                xrcQrLogin.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlueText4));
                xrcQrLogin.setOnClickListener(v -> showXrcQrLoginDialog());
                addView(xrcQrLogin, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT, Gravity.CENTER_HORIZONTAL, 16, 0, 16, 0));
                bottomMargin -= 48;
            }

            if (bottomMargin > 0 && !AndroidUtilities.isSmallScreen()) {""",
    "login options buttons",
)

# Dialog + request methods, inserted before onAuthSuccess.
patch(
    "org/telegram/ui/LoginActivity.java",
    """    private void onAuthSuccess(TLRPC.TL_auth_authorization res) {""",
    r"""    // XRC GRAM: bot-token login. The token is entered in-app only and is
    // never stored or logged by XRC GRAM code.
    private void showXrcBotLoginDialog() {
        if (getParentActivity() == null) {
            return;
        }
        EditText input = new EditText(getParentActivity());
        input.setHint("123456789:AA...");
        input.setSingleLine(true);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        int pad = dp(20);
        input.setPadding(pad, dp(12), pad, dp(12));
        AlertDialog.Builder builder = new AlertDialog.Builder(getParentActivity());
        builder.setTitle("تسجيل الدخول بتوكن بوت");
        builder.setMessage("الصق توكن البوت من BotFather. التوكن يُستخدم هنا فقط ولا يُحفظ.");
        builder.setView(input);
        builder.setNegativeButton(getString(R.string.Cancel), null);
        builder.setPositiveButton(getString(R.string.Continue), (dialog, which) -> {
            String token = input.getText() != null ? input.getText().toString().trim() : "";
            if (!token.matches("\\d+:[A-Za-z0-9_-]{20,}")) {
                showXrcLoginError("شكل التوكن غير صحيح. انسخه كاملًا من BotFather.");
                return;
            }
            TLRPC.TL_auth_importBotAuthorization req = new TLRPC.TL_auth_importBotAuthorization();
            req.flags = 0;
            req.api_id = BuildVars.APP_ID;
            req.api_hash = BuildVars.APP_HASH;
            req.bot_auth_token = token;
            ConnectionsManager.getInstance(currentAccount).sendRequest(req, (response, error) -> AndroidUtilities.runOnUIThread(() -> {
                if (response instanceof TLRPC.TL_auth_authorization) {
                    onAuthSuccess((TLRPC.TL_auth_authorization) response);
                } else {
                    showXrcLoginError(error != null && error.text != null ? error.text : "فشل تسجيل دخول البوت.");
                }
            }), ConnectionsManager.RequestFlagWithoutLogin | ConnectionsManager.RequestFlagFailOnServerErrors);
        });
        showDialog(builder.create());
    }

    private void showXrcLoginError(String message) {
        if (getParentActivity() == null) {
            return;
        }
        AlertDialog.Builder builder = new AlertDialog.Builder(getParentActivity());
        builder.setTitle("XRC GRAM");
        builder.setMessage(message);
        builder.setPositiveButton(getString(R.string.OK), null);
        showDialog(builder.create());
    }

    // XRC GRAM: QR login. Shows a tg://login QR refreshed by polling
    // auth.exportLoginToken until another signed-in device scans it.
    private boolean xrcQrDialogOpen;
    private void showXrcQrLoginDialog() {
        if (getParentActivity() == null) {
            return;
        }
        ImageView qrView = new ImageView(getParentActivity());
        qrView.setPadding(dp(24), dp(16), dp(24), dp(8));
        AlertDialog.Builder builder = new AlertDialog.Builder(getParentActivity());
        builder.setTitle("تسجيل الدخول برمز QR");
        builder.setMessage("امسح الرمز من جهاز آخر مسجّل الدخول: الإعدادات ← الأجهزة ← ربط جهاز.");
        builder.setView(qrView);
        builder.setNegativeButton(getString(R.string.Cancel), null);
        AlertDialog dialog = builder.create();
        xrcQrDialogOpen = true;
        dialog.setOnDismissListener(d -> xrcQrDialogOpen = false);
        showDialog(dialog);
        pollXrcQrLoginToken(qrView);
    }

    private void pollXrcQrLoginToken(ImageView qrView) {
        if (!xrcQrDialogOpen) {
            return;
        }
        TLRPC.TL_auth_exportLoginToken req = new TLRPC.TL_auth_exportLoginToken();
        req.api_id = BuildVars.APP_ID;
        req.api_hash = BuildVars.APP_HASH;
        for (int a = 0; a < UserConfig.MAX_ACCOUNT_COUNT; a++) {
            if (UserConfig.getInstance(a).isClientActivated()) {
                req.except_ids.add(UserConfig.getInstance(a).getClientUserId());
            }
        }
        ConnectionsManager.getInstance(currentAccount).sendRequest(req, (response, error) -> AndroidUtilities.runOnUIThread(() -> {
            if (!xrcQrDialogOpen) {
                return;
            }
            if (response instanceof TLRPC.TL_auth_loginTokenSuccess) {
                TLRPC.auth_Authorization auth = ((TLRPC.TL_auth_loginTokenSuccess) response).authorization;
                xrcQrDialogOpen = false;
                if (auth instanceof TLRPC.TL_auth_authorization) {
                    onAuthSuccess((TLRPC.TL_auth_authorization) auth);
                } else {
                    showXrcLoginError("اكتمل المسح لكن الحساب يحتاج خطوة إضافية. سجّل بالرقم.");
                }
                return;
            }
            if (response instanceof TLRPC.TL_auth_loginTokenMigrateTo) {
                TLRPC.TL_auth_loginTokenMigrateTo migrate = (TLRPC.TL_auth_loginTokenMigrateTo) response;
                ConnectionsManager.getInstance(currentAccount).setDefaultDatacenterId(migrate.dc_id);
                TLRPC.TL_auth_importLoginToken importReq = new TLRPC.TL_auth_importLoginToken();
                importReq.token = migrate.token;
                ConnectionsManager.getInstance(currentAccount).sendRequest(importReq, (response2, error2) -> AndroidUtilities.runOnUIThread(() -> {
                    if (!xrcQrDialogOpen) {
                        return;
                    }
                    if (response2 instanceof TLRPC.TL_auth_loginTokenSuccess) {
                        TLRPC.auth_Authorization auth = ((TLRPC.TL_auth_loginTokenSuccess) response2).authorization;
                        xrcQrDialogOpen = false;
                        if (auth instanceof TLRPC.TL_auth_authorization) {
                            onAuthSuccess((TLRPC.TL_auth_authorization) auth);
                        }
                        return;
                    }
                    AndroidUtilities.runOnUIThread(() -> pollXrcQrLoginToken(qrView), 2000);
                }), ConnectionsManager.RequestFlagWithoutLogin | ConnectionsManager.RequestFlagFailOnServerErrors);
                return;
            }
            if (response instanceof TLRPC.TL_auth_loginToken) {
                byte[] token = ((TLRPC.TL_auth_loginToken) response).token;
                String encoded = Base64.encodeToString(token, Base64.URL_SAFE | Base64.NO_WRAP | Base64.NO_PADDING);
                try {
                    android.graphics.Bitmap bitmap = new org.telegram.messenger.TelegramQRCodeWriter()
                            .encode("tg://login?token=" + encoded, dp(240), dp(240), null, null);
                    qrView.setImageBitmap(bitmap);
                } catch (Exception e) {
                    showXrcLoginError("تعذّر رسم رمز QR.");
                    return;
                }
                AndroidUtilities.runOnUIThread(() -> pollXrcQrLoginToken(qrView), 3000);
                return;
            }
            AndroidUtilities.runOnUIThread(() -> pollXrcQrLoginToken(qrView), 3000);
        }), ConnectionsManager.RequestFlagWithoutLogin | ConnectionsManager.RequestFlagFailOnServerErrors);
    }

    private void onAuthSuccess(TLRPC.TL_auth_authorization res) {""",
    "bot + QR login methods",
)

# --- 6) XRCGram settings screen + entry in Settings.
XRC_SETTINGS_ACTIVITY = """package org.telegram.ui;

import android.content.Context;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.util.TypedValue;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.LocaleController;
import org.telegram.messenger.R;
import org.telegram.messenger.XrcSettings;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Cells.HeaderCell;
import org.telegram.ui.Cells.TextCheckCell;
import org.telegram.ui.Cells.TextInfoPrivacyCell;
import org.telegram.ui.Components.LayoutHelper;

/** XRC GRAM feature settings. No Local Premium / paid-feature unlocking. */
public class XrcSettingsActivity extends BaseFragment {

    @Override
    public View createView(Context context) {
        actionBar.setBackButtonImage(R.drawable.ic_ab_back);
        actionBar.setTitle("XRCGram settings");
        actionBar.setActionBarMenuOnItemClick(new ActionBar.ActionBarMenuOnItemClick() {
            @Override
            public void onItemClick(int id) {
                if (id == -1) {
                    finishFragment();
                }
            }
        });

        LinearLayout layout = new LinearLayout(context);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundGray));

        HeaderCell header = new HeaderCell(context);
        header.setText("XRC GRAM");
        layout.addView(header, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

        TextCheckCell saveRestricted = new TextCheckCell(context);
        saveRestricted.setTextAndValueAndCheck(
                "حفظ المحتوى المقيد",
                "حفظ ونسخ وتحويل المحتوى المحمي من التحويل محليًا",
                XrcSettings.saveRestricted(), true, true);
        saveRestricted.setOnClickListener(v -> {
            boolean value = !XrcSettings.saveRestricted();
            XrcSettings.setSaveRestricted(value);
            saveRestricted.setChecked(value);
        });
        layout.addView(saveRestricted, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

        TextCheckCell viewDeleted = new TextCheckCell(context);
        viewDeleted.setTextAndValueAndCheck(
                "رؤية الرسائل المحذوفة",
                "إبقاء الرسائل التي وصلت الجهاز قبل حذفها مع علامة محذوفة",
                XrcSettings.viewDeleted(), true, false);
        viewDeleted.setOnClickListener(v -> {
            boolean value = !XrcSettings.viewDeleted();
            XrcSettings.setViewDeleted(value);
            viewDeleted.setChecked(value);
        });
        layout.addView(viewDeleted, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

        TextInfoPrivacyCell info = new TextInfoPrivacyCell(context);
        info.setText("حد الحسابات في XRC GRAM هو 10 حسابات. كل حساب إضافي يستهلك رام وبطارية ومساحة أكثر. تسجيل الدخول بتوكن بوت وبرمز QR متاح من شاشة إضافة حساب.");
        layout.addView(info, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

        ScrollView scrollView = new ScrollView(context);
        scrollView.addView(layout, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));
        fragmentView = scrollView;
        return fragmentView;
    }
}
"""
(JAVA / "org/telegram/ui/XrcSettingsActivity.java").write_text(XRC_SETTINGS_ACTIVITY)
print("ok XrcSettingsActivity.java")

patch(
    "org/telegram/ui/SettingsActivity.java",
    """        items.add(SettingCell.Factory.of(1, IconBackgroundColors.BLUE.top, IconBackgroundColors.BLUE.bottom, R.drawable.settings_account, getString(R.string.SettingsAccount), getString(R.string.SettingsAccountInfo)));""",
    """        items.add(SettingCell.Factory.of(100, IconBackgroundColors.BLUE.top, IconBackgroundColors.BLUE.bottom, R.drawable.settings_account, "XRCGram settings", "حفظ المحتوى المقيد، الرسائل المحذوفة، حد 10 حسابات"));
        items.add(SettingCell.Factory.of(1, IconBackgroundColors.BLUE.top, IconBackgroundColors.BLUE.bottom, R.drawable.settings_account, getString(R.string.SettingsAccount), getString(R.string.SettingsAccountInfo)));""",
    "XRCGram settings entry",
)
patch(
    "org/telegram/ui/SettingsActivity.java",
    """        switch (item.id) {
            case 1:""",
    """        switch (item.id) {
            case 100:
                presentSettingFragment(new XrcSettingsActivity());
                break;
            case 1:""",
    "XRCGram settings click",
)
print("xrc batch patches done")

