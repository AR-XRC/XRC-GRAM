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

import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Map;
import java.util.Set;

/** XRC GRAM local feature settings (defaults on, stored on-device only). */
public class XrcSettings {
    private static SharedPreferences prefs() {
        Context context = ApplicationLoader.applicationContext;
        return context != null ? context.getSharedPreferences("xrcgram", Context.MODE_PRIVATE) : null;
    }

    public static boolean getBool(String key, boolean def) {
        SharedPreferences p = prefs();
        return p == null ? def : p.getBoolean(key, def);
    }

    public static void setBool(String key, boolean value) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean(key, value).apply();
    }

    public static int getInt(String key, int def) {
        SharedPreferences p = prefs();
        return p == null ? def : p.getInt(key, def);
    }

    public static void setInt(String key, int value) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putInt(key, value).apply();
    }

    // Local decorative profile look (own profile only, on-device only).
    // Grants nothing and claims no verification or subscription.
    public static final int[] PROFILE_COLORS = {
            0xFF0A84FF, // أزرق
            0xFF8B7CF6, // بنفسجي
            0xFFF472B6, // وردي
            0xFF2DD4BF, // تركوازي
            0xFFF5C451, // ذهبي
            0xFF30D158, // أخضر
    };
    public static final String[] PROFILE_COLOR_NAMES = {
            "أزرق", "بنفسجي", "وردي", "تركوازي", "ذهبي", "أخضر",
    };
    public static final String[] BADGE_TEXTS = {
            "⭐", "💎", "❤", "⚡", "👑", "",
    };
    public static final String[] BADGE_NAMES = {
            "نجمة ⭐", "ماسة 💎", "قلب ❤", "برق ⚡", "تاج 👑", "بدون شارة",
    };

    /** Index into PROFILE_COLORS (profile_color, default 0 = blue). */
    public static int profileColorIndex() {
        int index = getInt("profile_color", 0);
        return index < 0 || index >= PROFILE_COLORS.length ? 0 : index;
    }

    /** Chosen local profile name colour as an ARGB int. */
    public static int profileColor() {
        return PROFILE_COLORS[profileColorIndex()];
    }

    /** Index into BADGE_TEXTS (badge_style, default 0 = star). */
    public static int badgeStyle() {
        int index = getInt("badge_style", 0);
        return index < 0 || index >= BADGE_TEXTS.length ? 0 : index;
    }

    /** Chosen local badge text, or "" for no badge. */
    public static String badgeText() {
        return BADGE_TEXTS[badgeStyle()];
    }

    /** Keeps the first 3 and last 3 digits, stars in between. */
    public static String maskPhone(String phone) {
        if (phone == null) {
            return "";
        }
        int digits = 0;
        for (int i = 0; i < phone.length(); i++) {
            if (Character.isDigit(phone.charAt(i))) digits++;
        }
        if (digits <= 6) {
            return phone;
        }
        StringBuilder out = new StringBuilder(phone.length());
        int seen = 0;
        for (int i = 0; i < phone.length(); i++) {
            char c = phone.charAt(i);
            if (Character.isDigit(c)) {
                seen++;
                out.append(seen <= 3 || seen > digits - 3 ? c : '*');
            } else {
                out.append(c);
            }
        }
        return out.toString();
    }

    private static File settingsDir(boolean forWrite) {
        File pub = new File("/storage/emulated/0/XRCGram");
        try {
            if (!pub.exists()) pub.mkdirs();
            if (pub.isDirectory() && pub.canWrite()) {
                return pub;
            }
        } catch (Exception ignored) {
        }
        Context context = ApplicationLoader.applicationContext;
        if (context == null) {
            return null;
        }
        File base = context.getExternalFilesDir(null);
        if (base == null) {
            return null;
        }
        File dir = new File(base, "XRCGram");
        if (!dir.exists()) dir.mkdirs();
        return dir.isDirectory() ? dir : null;
    }

    private static File settingsFile(boolean forWrite) {
        File dir = settingsDir(forWrite);
        return dir == null ? null : new File(dir, "xrcgram-settings.json");
    }

    /** Exports boolean/int settings as JSON. Returns file path or null. */
    public static String exportSettings() {
        SharedPreferences p = prefs();
        File file = settingsFile(true);
        if (p == null || file == null) {
            return null;
        }
        try {
            JSONObject json = new JSONObject();
            for (Map.Entry<String, ?> entry : p.getAll().entrySet()) {
                if ("deleted_messages".equals(entry.getKey())) {
                    continue;
                }
                if (entry.getValue() instanceof Boolean || entry.getValue() instanceof Integer) {
                    json.put(entry.getKey(), entry.getValue());
                }
            }
            FileOutputStream out = new FileOutputStream(file);
            out.write(json.toString(2).getBytes(StandardCharsets.UTF_8));
            out.close();
            return file.getAbsolutePath();
        } catch (Exception e) {
            return null;
        }
    }

    /** Imports settings JSON written by exportSettings(). Returns path or null. */
    public static String importSettings() {
        SharedPreferences p = prefs();
        if (p == null) {
            return null;
        }
        File file = settingsFile(false);
        if (file == null || !file.isFile()) {
            // Fall back to the app-specific folder if the public one is empty.
            Context context = ApplicationLoader.applicationContext;
            File base = context != null ? context.getExternalFilesDir(null) : null;
            if (base != null) {
                File alt = new File(new File(base, "XRCGram"), "xrcgram-settings.json");
                if (alt.isFile()) {
                    file = alt;
                }
            }
        }
        if (file == null || !file.isFile()) {
            return null;
        }
        try {
            FileInputStream in = new FileInputStream(file);
            byte[] data = new byte[(int) file.length()];
            int read = 0;
            while (read < data.length) {
                int n = in.read(data, read, data.length - read);
                if (n < 0) break;
                read += n;
            }
            in.close();
            JSONObject json = new JSONObject(new String(data, 0, read, StandardCharsets.UTF_8));
            SharedPreferences.Editor editor = p.edit();
            Iterator<String> keys = json.keys();
            while (keys.hasNext()) {
                String key = keys.next();
                Object value = json.get(key);
                if (value instanceof Boolean) {
                    editor.putBoolean(key, (Boolean) value);
                } else if (value instanceof Integer) {
                    editor.putInt(key, (Integer) value);
                }
            }
            editor.apply();
            return file.getAbsolutePath();
        } catch (Exception e) {
            return null;
        }
    }

    /** Clears XRC GRAM settings (keeps deleted-message markers). Returns path or null. */
    public static String resetSettings() {
        SharedPreferences p = prefs();
        if (p == null) {
            return null;
        }
        Set<String> deleted = p.getStringSet("deleted_messages", null);
        SharedPreferences.Editor editor = p.edit().clear();
        if (deleted != null) {
            editor.putStringSet("deleted_messages", new HashSet<>(deleted));
        }
        editor.apply();
        File file = settingsFile(false);
        return file != null ? file.getAbsolutePath() : "xrcgram";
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


# --- 1b) Restricted forwarding (AyuForward-style): the gate above only
# un-hides the Forward button. The server still rejects
# messages.forwardMessages for noforwards content, and no client can make
# the server create a real fwd_from header for it. Like AyuGram's
# AyuForwarder, restricted messages are therefore re-sent/re-uploaded as
# copies instead of a forward request, preserving text/caption, ALL
# entities (incl. custom-emoji document ids), rich message (text),
# inline URL buttons, media and album grouping. A local fwd_from header
# is attached to the outgoing copy so it looks "forwarded" on this device
# while sending; the recipient receives a normal copy (no forwarded-from
# header), and after server sync the local header may be replaced by the
# server's copy. Custom-emoji entities are sent as-is: whether they
# survive is decided by the server (sending custom emoji normally
# requires the sender to have Premium; otherwise the server strips the
# entity and the fallback emoji remains) -- no client-side trick changes
# that. Inserted after the gate loop so the raw noforwards reads below
# are not themselves gated.
patch(
    "org/telegram/messenger/SendMessagesHelper.java",
    """    public void processForwardFromMyName(MessageObject messageObject, long did, long payStars, long monoForumPeerId, MessageSuggestionParams suggestionParams) {""",
    """    // XRC GRAM: raw restriction check (message-level or peer-level). The
    // noforwards gate makes the usual helpers report false while
    // save_restricted is on, so read the underlying fields directly.
    private boolean xrcIsRestricted(MessageObject msgObj) {
        if (msgObj == null || msgObj.messageOwner == null) {
            return false;
        }
        if (msgObj.messageOwner.noforwards) {
            return true;
        }
        long dialogId = msgObj.getDialogId();
        if (dialogId < 0) {
            TLRPC.Chat chat = getMessagesController().getChat(-dialogId);
            if (chat != null && chat.noforwards) {
                return true;
            }
            if (chat != null && chat.migrated_to != null) {
                TLRPC.Chat migratedTo = getMessagesController().getChat(chat.migrated_to.channel_id);
                return migratedTo != null && migratedTo.noforwards;
            }
            return false;
        }
        if (dialogId > 0 && dialogId != getUserConfig().getClientUserId()) {
            TLRPC.UserFull userFull = getMessagesController().getUserFull(dialogId);
            return userFull != null && (userFull.noforwards_peer_enabled || userFull.noforwards_my_enabled);
        }
        return false;
    }

    // XRC GRAM: keep only inline buttons a copy can legally carry
    // (URL / switch-inline / URL-auth / buy), like the official forward
    // path; drop the whole markup if it contains anything else.
    private TLRPC.ReplyMarkup xrcCopyableMarkup(TLRPC.Message owner) {
        if (!(owner.reply_markup instanceof TLRPC.TL_replyInlineMarkup)) {
            return null;
        }
        TLRPC.TL_replyInlineMarkup src = (TLRPC.TL_replyInlineMarkup) owner.reply_markup;
        TLRPC.TL_replyInlineMarkup out = new TLRPC.TL_replyInlineMarkup();
        for (int a = 0; a < src.rows.size(); a++) {
            TL_keyboard.KeyboardInlineButtonRow srcRow = src.rows.get(a);
            TL_keyboard.TL_keyboardInlineButtonRow row = new TL_keyboard.TL_keyboardInlineButtonRow();
            for (int b = 0; b < srcRow.buttons.size(); b++) {
                TL_keyboard.KeyboardInlineButton button = srcRow.buttons.get(b);
                if (TLKeyboardHelper.isType(button, TL_keyboard.TL_inlineButtonTypeUrl.class)
                        || TLKeyboardHelper.isType(button, TL_keyboard.TL_inlineButtonTypeSwitchInline.class)
                        || TLKeyboardHelper.isType(button, TL_keyboard.TL_inlineButtonTypeUrlAuth.class)
                        || TLKeyboardHelper.isType(button, TL_keyboard.TL_inlineButtonTypeBuy.class)) {
                    row.buttons.add(button);
                } else {
                    return null;
                }
            }
            if (!row.buttons.isEmpty()) {
                out.rows.add(row);
            }
        }
        return out.rows.isEmpty() ? null : out;
    }

    // XRC GRAM: re-send a restricted message as a copy (AyuForward-style),
    // preserving text/caption, all entities incl. custom emoji, rich
    // message, inline URL buttons, photo/document media and albums.
    private void xrcResendRestrictedCopy(MessageObject msgObj, long peer, boolean hideCaption, boolean notify, int scheduleDate, int scheduleRepeatPeriod, MessageObject replyToTopMsg, long payStars, long monoForumPeerId, MessageSuggestionParams suggestionParams, long xrcGroupId, boolean xrcGroupFinal) {
        TLRPC.Message owner = msgObj.messageOwner;
        if (owner == null) {
            return;
        }
        String caption = hideCaption ? "" : owner.message;
        ArrayList<TLRPC.MessageEntity> entities = hideCaption || owner.entities == null ? null : new ArrayList<>(owner.entities);
        SendMessageParams fparams = null;
        if (owner.media != null && owner.media.photo instanceof TLRPC.TL_photo) {
            fparams = SendMessageParams.of((TLRPC.TL_photo) owner.media.photo, null, peer, null, replyToTopMsg, caption, entities, xrcCopyableMarkup(owner), null, notify, scheduleDate, scheduleRepeatPeriod, owner.media.ttl_seconds, msgObj, false);
        } else if (owner.media != null && owner.media.document instanceof TLRPC.TL_document) {
            fparams = SendMessageParams.of((TLRPC.TL_document) owner.media.document, null, owner.attachPath, peer, null, replyToTopMsg, caption, entities, xrcCopyableMarkup(owner), null, notify, scheduleDate, scheduleRepeatPeriod, owner.media.ttl_seconds, msgObj, null, false);
        } else if (owner.media instanceof TLRPC.TL_messageMediaVenue || owner.media instanceof TLRPC.TL_messageMediaGeo) {
            fparams = SendMessageParams.of(owner.media, peer, null, replyToTopMsg, null, null, notify, scheduleDate, scheduleRepeatPeriod);
        } else if (owner.media != null && owner.media.phone_number != null) {
            TLRPC.User user = new TLRPC.TL_userContact_old2();
            user.phone = owner.media.phone_number;
            user.first_name = owner.media.first_name;
            user.last_name = owner.media.last_name;
            user.id = owner.media.user_id;
            fparams = SendMessageParams.of(user, peer, null, replyToTopMsg, null, null, notify, scheduleDate, scheduleRepeatPeriod);
        } else if ((owner.message != null && !owner.message.isEmpty()) || owner.rich_message != null) {
            TLRPC.WebPage webPage = owner.media instanceof TLRPC.TL_messageMediaWebPage ? owner.media.webpage : null;
            fparams = SendMessageParams.of(owner.message == null ? "" : owner.message, peer, null, replyToTopMsg, webPage, webPage != null, owner.entities == null ? null : new ArrayList<>(owner.entities), xrcCopyableMarkup(owner), null, notify, scheduleDate, scheduleRepeatPeriod, null, false);
            if (owner.rich_message != null) {
                fparams.richMessage = owner.rich_message;
            }
        }
        if (fparams == null) {
            return;
        }
        // Album grouping + local "forwarded from" header info. The header
        // is local-only (see patch below); the server copy has none.
        java.util.HashMap<String, String> xrcParams = new java.util.HashMap<>();
        if (xrcGroupId != 0) {
            xrcParams.put("groupId", "" + xrcGroupId);
            if (xrcGroupFinal) {
                xrcParams.put("final", "1");
            }
        }
        long xrcFwdPeer = msgObj.getDialogId();
        int xrcFwdMsg = msgObj.getId();
        int xrcFwdDate = owner.date;
        String xrcFwdName = null;
        if (owner.fwd_from != null) {
            if (owner.fwd_from.from_id != null) {
                xrcFwdPeer = DialogObject.getPeerDialogId(owner.fwd_from.from_id);
            }
            if (owner.fwd_from.channel_post != 0) {
                xrcFwdMsg = owner.fwd_from.channel_post;
            }
            if (owner.fwd_from.date != 0) {
                xrcFwdDate = owner.fwd_from.date;
            }
            xrcFwdName = owner.fwd_from.from_name;
        }
        xrcParams.put("xrc_fwd_peer", "" + xrcFwdPeer);
        xrcParams.put("xrc_fwd_msg", "" + xrcFwdMsg);
        xrcParams.put("xrc_fwd_date", "" + xrcFwdDate);
        if (xrcFwdName != null) {
            xrcParams.put("xrc_fwd_name", xrcFwdName);
        }
        fparams.params = xrcParams;
        fparams.payStars = payStars;
        fparams.monoForumPeer = monoForumPeerId;
        fparams.suggestionParams = suggestionParams;
        fparams.invert_media = owner.invert_media;
        if (owner.media != null) {
            fparams.hasMediaSpoilers = owner.media.spoiler;
        }
        sendMessage(fparams);
    }

    public void processForwardFromMyName(MessageObject messageObject, long did, long payStars, long monoForumPeerId, MessageSuggestionParams suggestionParams) {""",
    "restricted-forward copy helpers",
)
patch(
    "org/telegram/messenger/SendMessagesHelper.java",
    """        if (messages == null || messages.isEmpty()) {
            return 0;
        }
        int sendResult = 0;""",
    """        if (messages == null || messages.isEmpty()) {
            return 0;
        }
        // XRC GRAM: forwarding restricted content via forwardMessages is
        // rejected by the server even though the button is un-hidden.
        // Re-send restricted messages as copies; forward the rest normally.
        if (XrcSettings.saveRestricted() && !DialogObject.isEncryptedDialog(peer)) {
            ArrayList<MessageObject> xrcRest = null;
            boolean xrcAnyRestricted = false;
            java.util.HashMap<Long, Long> xrcGroups = new java.util.HashMap<>();
            java.util.HashMap<Long, Integer> xrcGroupLast = new java.util.HashMap<>();
            for (int a = 0; a < messages.size(); a++) {
                MessageObject m = messages.get(a);
                if (xrcIsRestricted(m) && m.messageOwner != null && m.messageOwner.grouped_id != 0) {
                    xrcGroupLast.put(m.messageOwner.grouped_id, a);
                }
            }
            for (int a = 0; a < messages.size(); a++) {
                MessageObject msgObj = messages.get(a);
                if (xrcIsRestricted(msgObj)) {
                    xrcAnyRestricted = true;
                    long xrcGroupId = 0;
                    boolean xrcGroupFinal = false;
                    if (msgObj.messageOwner != null && msgObj.messageOwner.grouped_id != 0) {
                        Long g = xrcGroups.get(msgObj.messageOwner.grouped_id);
                        if (g == null) {
                            g = Utilities.random.nextLong();
                            xrcGroups.put(msgObj.messageOwner.grouped_id, g);
                        }
                        xrcGroupId = g;
                        Integer last = xrcGroupLast.get(msgObj.messageOwner.grouped_id);
                        xrcGroupFinal = last != null && last == a;
                    }
                    xrcResendRestrictedCopy(msgObj, peer, hideCaption, notify, scheduleDate, scheduleRepeatPeriod, replyToTopMsg, payStars, monoForumPeerId, suggestionParams, xrcGroupId, xrcGroupFinal);
                } else {
                    if (xrcRest == null) {
                        xrcRest = new ArrayList<>();
                    }
                    xrcRest.add(msgObj);
                }
            }
            if (xrcAnyRestricted) {
                return xrcRest == null || xrcRest.isEmpty() ? 0 : sendMessage(xrcRest, peer, forwardFromMyName, hideCaption, notify, scheduleDate, scheduleRepeatPeriod, replyToTopMsg, video_timestamp, payStars, monoForumPeerId, suggestionParams);
            }
        }
        int sendResult = 0;""",
    "restricted-forward copy intercept",
)


# --- 1c) Local "forwarded from" header for restricted copies: purely a
# local display header on the outgoing copy (AyuForward-style). It is
# NOT sent to the server; recipients see a normal copy, and the server's
# version may replace the local one after sync.
patch(
    "org/telegram/messenger/SendMessagesHelper.java",
    """            long groupId = 0;
            boolean isFinalGroupMedia = false;
            if (params != null) {
                String groupIdStr = params.get("groupId");
                if (groupIdStr != null) {
                    groupId = Utilities.parseLong(groupIdStr);
                    newMsg.grouped_id = groupId;
                    newMsg.flags |= 131072;
                }
                isFinalGroupMedia = params.get("final") != null;
            }
""",
    """            long groupId = 0;
            boolean isFinalGroupMedia = false;
            if (params != null) {
                String groupIdStr = params.get("groupId");
                if (groupIdStr != null) {
                    groupId = Utilities.parseLong(groupIdStr);
                    newMsg.grouped_id = groupId;
                    newMsg.flags |= 131072;
                }
                isFinalGroupMedia = params.get("final") != null;
                // XRC GRAM: local-only forwarded header for restricted copies.
                String xrcFwdPeerStr = params.get("xrc_fwd_peer");
                if (xrcFwdPeerStr != null && newMsg.fwd_from == null) {
                    long xrcFwdPeer = Utilities.parseLong(xrcFwdPeerStr);
                    TLRPC.TL_messageFwdHeader xrcHeader = new TLRPC.TL_messageFwdHeader();
                    if (xrcFwdPeer != 0) {
                        xrcHeader.from_id = getMessagesController().getPeer(xrcFwdPeer);
                        xrcHeader.flags |= 1;
                    }
                    String xrcFwdName = params.get("xrc_fwd_name");
                    if (xrcFwdName != null) {
                        xrcHeader.from_name = xrcFwdName;
                        xrcHeader.flags |= 32;
                    }
                    String xrcFwdMsgStr = params.get("xrc_fwd_msg");
                    if (xrcFwdMsgStr != null) {
                        xrcHeader.channel_post = Utilities.parseInt(xrcFwdMsgStr);
                        if (xrcHeader.channel_post != 0) {
                            xrcHeader.flags |= 4;
                        }
                    }
                    String xrcFwdDateStr = params.get("xrc_fwd_date");
                    xrcHeader.date = xrcFwdDateStr != null ? Utilities.parseInt(xrcFwdDateStr) : newMsg.date;
                    newMsg.fwd_from = xrcHeader;
                    newMsg.flags |= TLRPC.MESSAGE_FLAG_FWD;
                }
            }
""",
    "restricted-copy local forwarded header",
)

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

# Native instance switch: upstream only has cases 0-4 and default returns
# instance4, so Java accounts 5-9 would silently share account 4's native
# connection manager (overlapping sessions/crashes). Add cases 5-9.
# Other native per-account storage is already sized by MAX_ACCOUNT_COUNT
# (jniEnv[MAX_ACCOUNT_COUNT] in ConnectionsManager.cpp/.h, and the setJava
# delegate loop in TgNetWrapper.cpp), so raising the define covers it; this
# switch was the only hard-coded 5-account spot in tgnet.
cm_cpp = SRC / "TMessagesProj/jni/tgnet/ConnectionsManager.cpp"
cs = cm_cpp.read_text()
if "static ConnectionsManager instance9(9);" in cs:
    print("already patched: account limit 10 (native getInstance)")
else:
    cm_old = """        case 4:
        default:
            static ConnectionsManager instance4(4);
            return instance4;
    }"""
    cm_new = """        case 4: {
            static ConnectionsManager instance4(4);
            return instance4;
        }
        // XRC GRAM: accounts 5-9 get their own native instances; upstream
        // defaulted them all to instance4.
        case 5: {
            static ConnectionsManager instance5(5);
            return instance5;
        }
        case 6: {
            static ConnectionsManager instance6(6);
            return instance6;
        }
        case 7: {
            static ConnectionsManager instance7(7);
            return instance7;
        }
        case 8: {
            static ConnectionsManager instance8(8);
            return instance8;
        }
        case 9: {
            static ConnectionsManager instance9(9);
            return instance9;
        }
        default:
            // Out of range (Java bounds-checks to 0-9); never alias a
            // real account slot the way the upstream default did.
            return getInstance(0);
    }"""
    assert cm_old in cs, "ConnectionsManager::getInstance anchor not found"
    cm_cpp.write_text(cs.replace(cm_old, cm_new, 1))
    print("ok account limit 10 (native getInstance cases 5-9)")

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
    private AlertDialog xrcQrDialog;
    private int xrcQrGeneration;
    private String xrcQrLastToken;

    private void showXrcQrLoginDialog() {
        if (getParentActivity() == null) {
            return;
        }
        ImageView qrView = new ImageView(getParentActivity());
        qrView.setPadding(dp(24), dp(16), dp(24), dp(8));
        final int generation = ++xrcQrGeneration;
        AlertDialog.Builder builder = new AlertDialog.Builder(getParentActivity());
        builder.setTitle("تسجيل الدخول برمز QR");
        builder.setMessage("امسح الرمز من جهاز آخر مسجّل الدخول: الإعدادات ← الأجهزة ← ربط جهاز.");
        builder.setView(qrView);
        builder.setNegativeButton(getString(R.string.Cancel), (d, which) -> stopXrcQrLogin(generation, true));
        AlertDialog dialog = builder.create();
        xrcQrLastToken = null;
        xrcQrDialog = dialog;
        // BaseFragment.showDialog replaces the dialog's OnDismissListener,
        // so register ours through its overload instead of setOnDismissListener.
        if (showDialog(dialog, d -> {
            if (generation == xrcQrGeneration) {
                xrcQrGeneration++; // kill any in-flight polling loop
                xrcQrDialog = null;
            }
        }) == null) {
            xrcQrGeneration++;
            xrcQrDialog = null;
            return;
        }
        pollXrcQrLoginToken(qrView, generation);
    }

    /** Stops polling for this generation and optionally closes the dialog. */
    private void stopXrcQrLogin(int generation, boolean dismissDialog) {
        if (generation != xrcQrGeneration) {
            return;
        }
        xrcQrGeneration++;
        AlertDialog dialog = xrcQrDialog;
        xrcQrDialog = null;
        if (dismissDialog && dialog != null) {
            dialog.dismiss();
        }
    }

    private void pollXrcQrLoginToken(ImageView qrView, int generation) {
        if (generation != xrcQrGeneration) {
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
        ConnectionsManager.getInstance(currentAccount).sendRequest(req, (response, error) ->
                AndroidUtilities.runOnUIThread(() -> handleXrcQrResponse(qrView, generation, response, error)),
                ConnectionsManager.RequestFlagWithoutLogin | ConnectionsManager.RequestFlagFailOnServerErrors);
    }

    private void handleXrcQrResponse(ImageView qrView, int generation, TLObject response, TLRPC.TL_error error) {
        if (generation != xrcQrGeneration) {
            return;
        }
        if (error != null) {
            stopXrcQrLogin(generation, true);
            if (error.text != null && error.text.contains("SESSION_PASSWORD_NEEDED")) {
                // Same two-step password path the phone/passkey flows use.
                ((PhoneView) views[VIEW_PHONE_INPUT]).requestPassword();
            } else {
                showXrcLoginError(error.text != null ? error.text : "فشل تسجيل الدخول برمز QR.");
            }
            return;
        }
        if (response instanceof TLRPC.TL_auth_loginTokenSuccess) {
            TLRPC.auth_Authorization auth = ((TLRPC.TL_auth_loginTokenSuccess) response).authorization;
            stopXrcQrLogin(generation, true);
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
            ConnectionsManager.getInstance(currentAccount).sendRequest(importReq, (response2, error2) ->
                    AndroidUtilities.runOnUIThread(() -> handleXrcQrResponse(qrView, generation, response2, error2)),
                    ConnectionsManager.RequestFlagWithoutLogin | ConnectionsManager.RequestFlagFailOnServerErrors);
            return;
        }
        if (response instanceof TLRPC.TL_auth_loginToken) {
            byte[] token = ((TLRPC.TL_auth_loginToken) response).token;
            String encoded = Base64.encodeToString(token, Base64.URL_SAFE | Base64.NO_WRAP | Base64.NO_PADDING);
            if (!encoded.equals(xrcQrLastToken)) {
                xrcQrLastToken = encoded;
                try {
                    android.graphics.Bitmap bitmap = new org.telegram.messenger.TelegramQRCodeWriter()
                            .encode("tg://login?token=" + encoded, dp(240), dp(240), null, null);
                    qrView.setImageBitmap(bitmap);
                } catch (Exception e) {
                    stopXrcQrLogin(generation, true);
                    showXrcLoginError("تعذّر رسم رمز QR.");
                    return;
                }
            }
            AndroidUtilities.runOnUIThread(() -> pollXrcQrLoginToken(qrView, generation), 3000);
            return;
        }
        stopXrcQrLogin(generation, true);
        showXrcLoginError("رد غير متوقع من الخادم أثناء تسجيل الدخول برمز QR.");
    }

    private void onAuthSuccess(TLRPC.TL_auth_authorization res) {""",
    "bot + QR login methods",
)

# --- 6) XRCGram settings screen + entry in Settings.
XRC_SETTINGS_ACTIVITY = """package org.telegram.ui;

import android.content.Context;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Toast;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.LocaleController;
import org.telegram.messenger.MessagesController;
import org.telegram.messenger.R;
import org.telegram.messenger.SharedConfig;
import org.telegram.messenger.XrcSettings;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Cells.HeaderCell;
import org.telegram.ui.Cells.TextCell;
import org.telegram.ui.Cells.TextCheckCell;
import org.telegram.ui.Cells.TextInfoPrivacyCell;
import org.telegram.ui.Components.LayoutHelper;

/**
 * XRC GRAM feature settings, grouped in sections. Only toggles that are
 * actually wired to behaviour are shown. No paid-feature unlocking: the
 * profile colour and badge are a local decorative look for your own
 * profile only and grant nothing.
 */
public class XrcSettingsActivity extends BaseFragment {

    private final int section;

    public XrcSettingsActivity() {
        this(-1);
    }

    public XrcSettingsActivity(int section) {
        this.section = section;
    }

    private static final String[] SECTION_TITLES = {
            "عام",
            "المحادثات",
            "القصص",
            "الرسائل",
            "الموضوعات",
            "درج التصفح",
            "الملف الشخصي",
            "الإشعارات",
            "الخصوصية والأمان",
            "الوسائط المتبادلة",
            "التحميلات",
            "Ads",
    };

    // key|title|default(1/0) per section, in SECTION_TITLES order.
    private static final String[][] SECTION_KEYS = {
            { // عام
                    "use_system_font|استعمال خط الجهاز|0",
                    "use_system_emoji|إظهار إيموجي الجهاز|0",
            },
            { // المحادثات
                    "hide_cloud_folders|إخفاء المجلدات السحابية|0",
                    "hide_tab_counters|إخفاء عداد التبويبات|0",
                    "hide_main_search|إخفاء شريط البحث الرئيسي|0",
                    "hide_new_message_button|إخفاء زر رسالة جديدة العائم|0",
                    "hide_bottom_titles|إخفاء عناوين شريط التنقل السفلي|0",
            },
            { // القصص
                    "hide_stories|إخفاء القصص|0",
                    "hide_create_story|إخفاء زر إنشاء قصة|0",
                    "hide_seen_stories|إخفاء القصص المشاهدة|0",
                    "hide_channel_stories|إخفاء قصص القنوات|0",
                    "open_avatar_instead_stories|فتح صورة البروفايل بدل القصص|0",
            },
            { // الرسائل
                    "save_restricted|حفظ المحتوى المقيد|1",
                    "view_deleted|رؤية الرسائل المحذوفة|1",
                    "hide_gift_button|إخفاء زر الهدية|0",
                    "hide_slash_bot|إخفاء زر slash bot|0",
                    "hide_summarize|إخفاء زر التلخيص|0",
                    "hide_ai_editor|إخفاء زر AI Editor|0",
                    "show_seconds|عرض الثانية في الوقت|0",
                    "disable_link_preview|تعطيل معاينة الروابط|0",
                    "hide_premium_stickers|إخفاء الملصقات المميزة|0",
                    "always_show_spoilers|إظهار سبويلر الوسائط دائمًا|0",
                    "hide_transcription|إخفاء زر التفريغ الصوتي|0",
                    "expand_quotes|توسيع الاقتباسات تلقائيًا|0",
                    "hide_reactions|إخفاء أزرار التفاعلات|0",
                    "disable_reaction_effects|تعطيل مؤثرات التفاعلات|0",
            },
            { // الموضوعات: لا مفاتيح مربوطة بعد
            },
            { // درج التصفح
                    "hide_saved_messages|إخفاء زر الرسائل المحفوظة|0",
            },
            { // الملف الشخصي
                    "hide_phone_profile|إخفاء الرقم في البروفايل|1",
                    "show_id_profile|إظهار ID في البروفايل|1",
                    "premium_look|مظهر البروفايل المحلي|1",
                    "hide_profile_actions|إخفاء أزرار إجراءات البروفايل|0",
            },
            { // الإشعارات: لا مفاتيح مربوطة بعد
            },
            { // الخصوصية والأمان: لا مفاتيح مربوطة بعد
            },
            { // الوسائط المتبادلة
                    "use_xrcgram_folder|استعمال مجلد XRCGram|1",
            },
            { // التحميلات
                    "do_not_play_next_audio|عدم تشغيل الصوت التالي|0",
            },
            { // Ads
                    "hide_sponsored|إخفاء الإعلانات|0",
            },
    };

    private boolean currentValue(String key, boolean def) {
        if ("use_system_font".equals(key)) {
            return SharedConfig.useSystemBoldFont;
        }
        if ("use_system_emoji".equals(key)) {
            return SharedConfig.useSystemEmoji;
        }
        return XrcSettings.getBool(key, def);
    }

    private void applyValue(String key, boolean value) {
        XrcSettings.setBool(key, value);
        if ("use_system_font".equals(key)) {
            SharedConfig.useSystemBoldFont = value;
            AndroidUtilities.mediumTypeface = null;
            MessagesController.getGlobalMainSettings().edit().putBoolean("useSystemBoldFont", value).apply();
        } else if ("use_system_emoji".equals(key)) {
            SharedConfig.useSystemEmoji = value;
            MessagesController.getGlobalMainSettings().edit().putBoolean("useSystemEmoji", value).apply();
        }
    }

    private void syncSystemSettingsFromXrc() {
        applyValue("use_system_font", XrcSettings.getBool("use_system_font", false));
        applyValue("use_system_emoji", XrcSettings.getBool("use_system_emoji", false));
    }

    /** Colour/badge picker for the profile section; saves and refreshes the row. */
    private void showProfileChoice(Context context, boolean color, TextCell cell) {
        final String title = color ? "لون البروفايل" : "شكل الشارة";
        final String[] options = color ? XrcSettings.PROFILE_COLOR_NAMES : XrcSettings.BADGE_NAMES;
        AlertDialog.Builder builder = new AlertDialog.Builder(getParentActivity());
        builder.setTitle(title);
        builder.setItems(options, (dialog, which) -> {
            XrcSettings.setInt(color ? "profile_color" : "badge_style", which);
            cell.setTextAndValue(title, options[which], color);
        });
        builder.setNegativeButton(LocaleController.getString(R.string.Cancel), null);
        showDialog(builder.create());
    }

    private void toast(Context context, String text) {
        Toast.makeText(context, text, Toast.LENGTH_LONG).show();
    }

    @Override
    public View createView(Context context) {
        actionBar.setBackButtonImage(R.drawable.ic_ab_back);
        actionBar.setTitle(section >= 0 ? SECTION_TITLES[section] : "XRCGram settings");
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

        if (section < 0) {
            HeaderCell header = new HeaderCell(context);
            header.setText("XRC GRAM");
            layout.addView(header, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

            for (int i = 0; i < SECTION_TITLES.length; i++) {
                final int index = i;
                TextCell cell = new TextCell(context);
                cell.setText(SECTION_TITLES[i], i != SECTION_TITLES.length - 1);
                cell.setOnClickListener(v -> presentFragment(new XrcSettingsActivity(index)));
                layout.addView(cell, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));
            }

            HeaderCell backupHeader = new HeaderCell(context);
            backupHeader.setText("إعدادات XRCGram");
            layout.addView(backupHeader, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

            TextCell exportCell = new TextCell(context);
            exportCell.setText("حفظ الإعدادات", true);
            exportCell.setOnClickListener(v -> {
                XrcSettings.setBool("use_system_font", SharedConfig.useSystemBoldFont);
                XrcSettings.setBool("use_system_emoji", SharedConfig.useSystemEmoji);
                String path = XrcSettings.exportSettings();
                toast(context, path != null ? "حُفظت الإعدادات: " + path : "تعذّر حفظ الإعدادات");
            });
            layout.addView(exportCell, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

            TextCell importCell = new TextCell(context);
            importCell.setText("استعادة الإعدادات", true);
            importCell.setOnClickListener(v -> {
                String path = XrcSettings.importSettings();
                if (path != null) {
                    syncSystemSettingsFromXrc();
                }
                toast(context, path != null ? "استُعيدت الإعدادات من: " + path : "لا يوجد ملف إعدادات محفوظ");
            });
            layout.addView(importCell, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

            TextCell resetCell = new TextCell(context);
            resetCell.setText("إعادة تعيين الإعدادات", false);
            resetCell.setOnClickListener(v -> {
                String path = XrcSettings.resetSettings();
                syncSystemSettingsFromXrc();
                toast(context, path != null ? "أُعيد تعيين الإعدادات" : "تعذّرت إعادة التعيين");
            });
            layout.addView(resetCell, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

            TextInfoPrivacyCell info = new TextInfoPrivacyCell(context);
            info.setText("حد الحسابات في XRC GRAM هو 10 حسابات. كل حساب إضافي يستهلك رام وبطارية ومساحة أكثر. تسجيل الدخول بتوكن بوت وبرمز QR متاح من شاشة إضافة حساب. بعض الإعدادات تحتاج إعادة فتح الشاشة أو إعادة تشغيل التطبيق لتظهر.");
            layout.addView(info, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));
        } else {
            String[] keys = SECTION_KEYS[section];
            if (keys.length == 0) {
                TextInfoPrivacyCell info = new TextInfoPrivacyCell(context);
                info.setText("لا مفاتيح مربوطة بعد في هذا القسم.");
                layout.addView(info, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));
            }
            for (int i = 0; i < keys.length; i++) {
                String[] parts = keys[i].split("\\\\|", 3);
                final String key = parts[0];
                final boolean def = "1".equals(parts[2]);
                TextCheckCell cell = new TextCheckCell(context);
                cell.setTextAndCheck(parts[1], currentValue(key, def), i != keys.length - 1 || section == 6);
                cell.setOnClickListener(v -> {
                    boolean value = !currentValue(key, def);
                    applyValue(key, value);
                    cell.setChecked(value);
                });
                layout.addView(cell, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));
            }
            if (section == 6) { // الملف الشخصي: لون الاسم وشكل الشارة المحليان
                TextCell colorCell = new TextCell(context);
                colorCell.setTextAndValue("لون البروفايل",
                        XrcSettings.PROFILE_COLOR_NAMES[XrcSettings.profileColorIndex()], true);
                colorCell.setOnClickListener(v -> showProfileChoice(context, true, colorCell));
                layout.addView(colorCell, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

                TextCell badgeCell = new TextCell(context);
                badgeCell.setTextAndValue("شكل الشارة",
                        XrcSettings.BADGE_NAMES[XrcSettings.badgeStyle()], false);
                badgeCell.setOnClickListener(v -> showProfileChoice(context, false, badgeCell));
                layout.addView(badgeCell, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

                TextInfoPrivacyCell info = new TextInfoPrivacyCell(context);
                info.setText("لون البروفايل والشارة يظهران على جهازك فقط بجانب اسمك في بروفايلك، ولا يغيّران حسابك عند الآخرين.");
                layout.addView(info, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));
            }
        }

        ScrollView scrollView = new ScrollView(context);
        scrollView.addView(layout, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));
        fragmentView = scrollView;
        return fragmentView;
    }
}"""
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


# --- 7) XRC GRAM settings sections: wire every shown toggle to behaviour.
# Toggles that could not be wired safely are not shown in the UI at all.

# Ads: never request or add sponsored messages.
patch(
    "org/telegram/messenger/MessagesController.java",
    """    public SponsoredMessagesInfo getSponsoredMessages(long dialogId) {""",
    """    public SponsoredMessagesInfo getSponsoredMessages(long dialogId) {
        if (XrcSettings.getBool("hide_sponsored", false)) {
            return null; // XRC GRAM: hide sponsored messages, do not request them.
        }""",
    "hide sponsored (controller)",
)
patch(
    "org/telegram/ui/ChatActivity.java",
    """        if (sponsoredMessagesAdded || chatMode != 0 || !ChatObject.isChannel(currentChat) && !UserObject.isBot(currentUser) || !forwardEndReached[0] || getUserConfig().isPremium() && getMessagesController().isSponsoredDisabled() || isReport()) {""",
    """        if (org.telegram.messenger.XrcSettings.getBool("hide_sponsored", false) || sponsoredMessagesAdded || chatMode != 0 || !ChatObject.isChannel(currentChat) && !UserObject.isBot(currentUser) || !forwardEndReached[0] || getUserConfig().isPremium() && getMessagesController().isSponsoredDisabled() || isReport()) {""",
    "hide sponsored (chat)",
)

# Messages: gift button, slash-bot button, AI editor button.
patch(
    "org/telegram/ui/Components/ChatActivityEnterView.java",
    """        final boolean visible =
            !MessagesController.getInstance(currentAccount).premiumPurchaseBlocked() &&""",
    """        final boolean visible =
            !org.telegram.messenger.XrcSettings.getBool("hide_gift_button", false) &&
            !MessagesController.getInstance(currentAccount).premiumPurchaseBlocked() &&""",
    "hide gift button",
)
patch(
    "org/telegram/ui/Components/ChatActivityEnterView.java",
    """        boolean hasBotWebView = hasBotWebView();""",
    """        boolean hasBotWebView = hasBotWebView() && !org.telegram.messenger.XrcSettings.getBool("hide_slash_bot", false);""",
    "hide slash bot button (webview flag)",
)
patch(
    "org/telegram/ui/Components/ChatActivityEnterView.java",
    """        if (hasBotWebView || hasBotCommands || hasQuickReplies || botReplyMarkup != null) {""",
    """        if (!org.telegram.messenger.XrcSettings.getBool("hide_slash_bot", false) && (hasBotWebView || hasBotCommands || hasQuickReplies || botReplyMarkup != null)) {""",
    "hide slash bot button",
)
patch(
    "org/telegram/ui/Components/ChatActivityEnterView.java",
    """        final boolean show = (show_ || richDraftActive) && parentFragment != null && !parentFragment.isSecretChat() && (dictation == null || !dictation.isActive()); // [DICTATION] the styles island replaces it""",
    """        final boolean show = !org.telegram.messenger.XrcSettings.getBool("hide_ai_editor", false) && (show_ || richDraftActive) && parentFragment != null && !parentFragment.isSecretChat() && (dictation == null || !dictation.isActive()); // [DICTATION] the styles island replaces it""",
    "hide AI editor button",
)

# Messages: summarize button, seconds in time, link preview, spoilers,
# transcription button, quote expansion, reactions and their effects.
patch(
    "org/telegram/ui/Cells/ChatMessageCell.java",
    """            drawSummarizeButton = TranslateController.isSummarizable(messageObject);""",
    """            drawSummarizeButton = !org.telegram.messenger.XrcSettings.getBool("hide_summarize", false) && TranslateController.isSummarizable(messageObject);""",
    "hide summarize button",
)
for _old, _label in [
    ("""            return LocaleController.formatSmallDateChat(current.realDate) + ", " + LocaleController.getInstance().getFormatterDay().format((long) (current.realDate) * 1000);""",
     "show seconds (real date)"),
    ("""            return LocaleController.formatSmallDateChat(message.messageOwner.date) + ", " + LocaleController.getInstance().getFormatterDay().format((long) (message.messageOwner.date) * 1000);""",
     "show seconds (repost)"),
    ("""            return getString(R.string.EditedMessage) + " " + LocaleController.getInstance().getFormatterDay().format((long) (message.messageOwner.date) * 1000);""",
     "show seconds (edited)"),
]:
    patch(
        "org/telegram/ui/Cells/ChatMessageCell.java",
        _old,
        _old.replace(
            "LocaleController.getInstance().getFormatterDay()",
            "(org.telegram.messenger.XrcSettings.getBool(\"show_seconds\", false) ? LocaleController.getInstance().getFormatterDayWithSeconds() : LocaleController.getInstance().getFormatterDay())",
        ),
        _label,
    )
patch(
    "org/telegram/ui/Cells/ChatMessageCell.java",
    """        return LocaleController.getInstance().getFormatterDay().format((long) (message.messageOwner.date) * 1000);
    }

    void measureTime(MessageObject messageObject) {""",
    """        return (org.telegram.messenger.XrcSettings.getBool("show_seconds", false) ? LocaleController.getInstance().getFormatterDayWithSeconds() : LocaleController.getInstance().getFormatterDay()).format((long) (message.messageOwner.date) * 1000);
    }

    void measureTime(MessageObject messageObject) {""",
    "show seconds (message time)",
)
patch(
    "org/telegram/ui/ChatActivity.java",
    """    public void searchLinks(final CharSequence charSequence, final boolean force) {""",
    """    public void searchLinks(final CharSequence charSequence, final boolean force) {
        if (org.telegram.messenger.XrcSettings.getBool("disable_link_preview", false)) {
            return; // XRC GRAM: no link preview lookup while typing.
        }""",
    "disable link preview",
)
patch(
    "org/telegram/messenger/MessageObject.java",
    """        return !isRepostPreview && (messageOwner.media != null && messageOwner.media.spoiler || needDrawBluredPreview()) || isHiddenSensitive();""",
    """        return !XrcSettings.getBool("always_show_spoilers", false) && !isRepostPreview && (messageOwner.media != null && messageOwner.media.spoiler || needDrawBluredPreview()) || isHiddenSensitive();""",
    "always show media spoilers",
)
patch(
    "org/telegram/ui/Cells/ChatMessageCell.java",
    """        useTranscribeButton = (
            currentMessageObject != null &&""",
    """        useTranscribeButton = (
            !org.telegram.messenger.XrcSettings.getBool("hide_transcription", false) &&
            currentMessageObject != null &&""",
    "hide transcription button",
)
patch(
    "org/telegram/messenger/MessageObject.java",
    """        public boolean collapsed() {
            return messageObject == null || messageObject.expandedQuotes == null || !messageObject.expandedQuotes.contains(index);
        }""",
    """        public boolean collapsed() {
            if (XrcSettings.getBool("expand_quotes", false)) {
                return false; // XRC GRAM: quotes always expanded.
            }
            return messageObject == null || messageObject.expandedQuotes == null || !messageObject.expandedQuotes.contains(index);
        }""",
    "expand quotes automatically",
)
patch(
    "org/telegram/ui/Cells/ChatMessageCell.java",
    """                if (messageObject.shouldDrawReactions() && !messageObject.isExpiredStory() && (currentPosition == null || ((currentPosition.flags & MessageObject.POSITION_FLAG_BOTTOM) != 0))) {""",
    """                if (!org.telegram.messenger.XrcSettings.getBool("hide_reactions", false) && messageObject.shouldDrawReactions() && !messageObject.isExpiredStory() && (currentPosition == null || ((currentPosition.flags & MessageObject.POSITION_FLAG_BOTTOM) != 0))) {""",
    "hide reactions",
)
patch(
    "org/telegram/ui/Components/Reactions/ReactionsEffectOverlay.java",
    """        boolean animationEnabled = MessagesController.getGlobalMainSettings().getBoolean("view_animations", true);""",
    """        boolean animationEnabled = !org.telegram.messenger.XrcSettings.getBool("disable_reaction_effects", false) && MessagesController.getGlobalMainSettings().getBoolean("view_animations", true);""",
    "disable reaction effects",
)
patch(
    "org/telegram/ui/Components/EmojiView.java",
    """            if (MessagesController.getInstance(currentAccount).premiumFeaturesBlocked()) {""",
    """            if (MessagesController.getInstance(currentAccount).premiumFeaturesBlocked() || org.telegram.messenger.XrcSettings.getBool("hide_premium_stickers", false)) {""",
    "hide premium stickers (recent/favourite)",
)
patch(
    "org/telegram/ui/Components/EmojiView.java",
    """            if (UserConfig.getInstance(currentAccount).isPremium()) {
                premiumStickers = MediaDataController.getInstance(currentAccount).getRecentStickers(MediaDataController.TYPE_PREMIUM_STICKERS);""",
    """            if (UserConfig.getInstance(currentAccount).isPremium() && !org.telegram.messenger.XrcSettings.getBool("hide_premium_stickers", false)) {
                premiumStickers = MediaDataController.getInstance(currentAccount).getRecentStickers(MediaDataController.TYPE_PREMIUM_STICKERS);""",
    "hide premium stickers (premium section)",
)

# Chats list: cloud folders, tab counters, main search, floating buttons,
# bottom tab titles, saved-messages menu entry.
patch(
    "org/telegram/ui/DialogsActivity.java",
    """        if (filters.size() > 1) {""",
    """        if (filters.size() > 1 && !org.telegram.messenger.XrcSettings.getBool("hide_cloud_folders", false)) {""",
    "hide cloud folders",
)
patch(
    "org/telegram/ui/DialogsActivity.java",
    """                public int getTabCounter(int tabId) {
                    if (initialDialogsType == DIALOGS_TYPE_FORWARD) {""",
    """                public int getTabCounter(int tabId) {
                    if (org.telegram.messenger.XrcSettings.getBool("hide_tab_counters", false)) {
                        return 0;
                    }
                    if (initialDialogsType == DIALOGS_TYPE_FORWARD) {""",
    "hide tab counters",
)
patch(
    "org/telegram/ui/DialogsActivity.java",
    """        final float factor0 = isSupportSearch() ? 1 : 0;
        final float factor1 = (1f - actionModeVisible) * (1f - animatorDoneButtonVisible.getFloatValue());""",
    """        final float factor0 = isSupportSearch() && !org.telegram.messenger.XrcSettings.getBool("hide_main_search", false) ? 1 : 0;
        final float factor1 = (1f - actionModeVisible) * (1f - animatorDoneButtonVisible.getFloatValue());""",
    "hide main search field",
)
patch(
    "org/telegram/ui/DialogsActivity.java",
    """    private void checkUi_itemSearchVisibility() {
        final float factor0 = isSupportSearch() ? 1 : 0;""",
    """    private void checkUi_itemSearchVisibility() {
        final float factor0 = isSupportSearch() && !org.telegram.messenger.XrcSettings.getBool("hide_main_search", false) ? 1 : 0;""",
    "hide main search button",
)
patch(
    "org/telegram/ui/DialogsActivity.java",
    """            floatingButton3.setButtonVisible(isVisible, animated);""",
    """            floatingButton3.setButtonVisible(isVisible && !org.telegram.messenger.XrcSettings.getBool("hide_new_message_button", false), animated);""",
    "hide new message floating button",
)
patch(
    "org/telegram/ui/DialogsActivity.java",
    """            floatingButtonStories.setButtonVisible(isVisible, animated);""",
    """            floatingButtonStories.setButtonVisible(isVisible && !org.telegram.messenger.XrcSettings.getBool("hide_create_story", false), animated);""",
    "hide create story floating button",
)
patch(
    "org/telegram/ui/DialogsActivity.java",
    """        io.add(R.drawable.outline_saved_24, getString(R.string.SavedMessages), () -> {
            Bundle args = new Bundle();
            args.putLong("user_id", UserConfig.getInstance(currentAccount).getClientUserId());
            presentFragment(new ChatActivity(args));
        });""",
    """        if (!org.telegram.messenger.XrcSettings.getBool("hide_saved_messages", false)) {
            io.add(R.drawable.outline_saved_24, getString(R.string.SavedMessages), () -> {
                Bundle args = new Bundle();
                args.putLong("user_id", UserConfig.getInstance(currentAccount).getClientUserId());
                presentFragment(new ChatActivity(args));
            });
        }""",
    "hide saved messages menu entry",
)
# Bottom tab titles: both main tabs and the avatar (profile) tab.
_glass = JAVA / "org/telegram/ui/Components/glass/GlassTabView.java"
_gs = _glass.read_text()
_gold = """        tab.textView.setText(LocaleController.getString(stringRes));"""
_gnew = """        tab.textView.setText(LocaleController.getString(stringRes));
        if (org.telegram.messenger.XrcSettings.getBool("hide_bottom_titles", false)) {
            tab.textView.setVisibility(GONE);
        }"""
if _gnew not in _gs:
    assert _gs.count(_gold) == 2, "GlassTabView title anchor count changed"
    _glass.write_text(_gs.replace(_gold, _gnew))
    print("ok hide bottom tab titles")

# Stories: hide the row, filter seen/channel stories, avatar instead of stories.
patch(
    "org/telegram/ui/DialogsActivity.java",
    """            newVisibility = !onlySelfStories && getStoriesController().hasStories();
            onlySelfStories = getStoriesController().hasOnlySelfStories();""",
    """            newVisibility = !org.telegram.messenger.XrcSettings.getBool("hide_stories", false) && !onlySelfStories && getStoriesController().hasStories();
            onlySelfStories = getStoriesController().hasOnlySelfStories() && !org.telegram.messenger.XrcSettings.getBool("hide_stories", false);""",
    "hide stories row",
)
patch(
    "org/telegram/ui/Stories/DialogStoriesCell.java",
    """            if (dialogId != UserConfig.getInstance(currentAccount).getClientUserId()) {
                items.add(new Item(dialogId));
            }""",
    """            if (dialogId != UserConfig.getInstance(currentAccount).getClientUserId()) {
                if (org.telegram.messenger.XrcSettings.getBool("hide_channel_stories", false) && dialogId < 0
                        && org.telegram.messenger.ChatObject.isChannel(MessagesController.getInstance(currentAccount).getChat(-dialogId))) {
                    continue;
                }
                if (org.telegram.messenger.XrcSettings.getBool("hide_seen_stories", false) && !storiesController.hasUnreadStories(dialogId)) {
                    continue;
                }
                items.add(new Item(dialogId));
            }""",
    "hide seen/channel stories",
)
patch(
    "org/telegram/ui/ProfileActivity.java",
    """            protected void onTap(StoryViewer.PlaceProvider provider) {
                long did = getDialogId();""",
    """            protected void onTap(StoryViewer.PlaceProvider provider) {
                if (org.telegram.messenger.XrcSettings.getBool("open_avatar_instead_stories", false)) {
                    openAvatar(false);
                    return;
                }
                long did = getDialogId();""",
    "open avatar instead of stories",
)

# Profile: masked phone, ID in username row, decorative star on own profile,
# hide action buttons.
patch(
    "org/telegram/ui/ProfileActivity.java",
    """                        isFragmentPhoneNumber = phoneNumber != null && phoneNumber.matches("888\\\\d{8}");""",
    """                        if (phoneNumber != null && org.telegram.messenger.XrcSettings.getBool("hide_phone_profile", true)) {
                            text = org.telegram.messenger.XrcSettings.maskPhone(text);
                        }
                        isFragmentPhoneNumber = phoneNumber != null && phoneNumber.matches("888\\\\d{8}");""",
    "mask phone in profile",
)
patch(
    "org/telegram/ui/ProfileActivity.java",
    """                        detailCell.setTextAndValue(value, LocaleController.getString(R.string.TapToChangePhone), true);""",
    """                        if (org.telegram.messenger.XrcSettings.getBool("hide_phone_profile", true)) {
                            value = org.telegram.messenger.XrcSettings.maskPhone(value);
                        }
                        detailCell.setTextAndValue(value, LocaleController.getString(R.string.TapToChangePhone), true);""",
    "mask phone in own profile",
)
patch(
    "org/telegram/ui/ProfileActivity.java",
    """                if (user != null && username != null) {
                    usernameRow = rowCount++;
                }""",
    """                if (user != null && (username != null || org.telegram.messenger.XrcSettings.getBool("show_id_profile", true))) {
                    usernameRow = rowCount++;
                }""",
    "show username row for ID",
)
patch(
    "org/telegram/ui/ProfileActivity.java",
    """                        detailCell.setTextAndValue(text, alsoUsernamesString(username, usernames, value), infoEndRowEmpty == -1 && (isTopic || bizHoursRow != -1 || bizLocationRow != -1) && birthdayRow < 0);""",
    """                        if (org.telegram.messenger.XrcSettings.getBool("show_id_profile", true)) {
                            long xrcId = userId != 0 ? userId : -chatId;
                            if (xrcId != 0) {
                                text = text + "  \\u2022  ID: " + xrcId;
                            }
                        }
                        detailCell.setTextAndValue(text, alsoUsernamesString(username, usernames, value), infoEndRowEmpty == -1 && (isTopic || bizHoursRow != -1 || bizLocationRow != -1) && birthdayRow < 0);""",
    "show ID in profile",
)
patch(
    "org/telegram/ui/ProfileActivity.java",
    """                nameTextView.setText(newString);""",
    """                if (user.self && org.telegram.messenger.XrcSettings.getBool("premium_look", true)) {
                    // XRC GRAM: local decorative badge and name colour on your
                    // own profile only. Grants nothing and claims no
                    // verification or subscription.
                    String xrcBadge = org.telegram.messenger.XrcSettings.badgeText();
                    if (!xrcBadge.isEmpty()) {
                        newString = newString + " " + xrcBadge;
                    }
                    nameTextView.setTextColor(org.telegram.messenger.XrcSettings.profileColor());
                }
                nameTextView.setText(newString);""",
    "local badge and name colour on own profile",
)
# The header animations keep calling setTextColor while scrolling/expanding,
# so the chosen colour is enforced inside nameTextView's own setTextColor
# override instead of at one call site. The header gradient goes through
# TopView.setBackgroundColorId (the same entry point the official peer
# colour uses), so the existing gradient/backdrop/content-light animations
# keep working with locally chosen colours instead of fighting them.
patch(
    "org/telegram/ui/ProfileActivity.java",
    """            public void setTextColor(int color) {
                // the color of the header's state; over the glass of the hidden avatar the simple screens' title
                nameTextColor = color;""",
    """            public void setTextColor(int color) {
                if (userId != 0 && userId == getUserConfig().getClientUserId()
                        && org.telegram.messenger.XrcSettings.getBool("premium_look", true)) {
                    // XRC GRAM: local profile name colour, own profile only.
                    color = org.telegram.messenger.XrcSettings.profileColor();
                }
                // the color of the header's state; over the glass of the hidden avatar the simple screens' title
                nameTextColor = color;""",
    "local profile name colour survives header animations",
)
# Header background gradient in the chosen local colour, own profile only.
# Overrides the colours fed into the official gradient/backdrop machinery
# at its single entry point, so scroll/expand/blur animations are unchanged.
patch(
    "org/telegram/ui/ProfileActivity.java",
    """        public void setBackgroundColorId(MessagesController.PeerColor peerColor, boolean animated) {
            if (peerColor != null) {""",
    """        public void setBackgroundColorId(MessagesController.PeerColor peerColor, boolean animated) {
            if (userId != 0 && userId == getUserConfig().getClientUserId()
                    && org.telegram.messenger.XrcSettings.getBool("premium_look", true)) {
                // XRC GRAM: local profile header gradient in the chosen
                // colour, own profile only. Darkened variants keep the
                // white header text readable, like official peer colours.
                hasColorById = true;
                int xrcColor = org.telegram.messenger.XrcSettings.profileColor();
                color1 = ColorUtils.blendARGB(xrcColor, 0xFF000000, 0.55f);
                color2 = ColorUtils.blendARGB(xrcColor, 0xFF000000, 0.20f);
                actionBarBackgroundColor = ColorUtils.blendARGB(color1, color2, 0.25f);
                emojiColor = PeerColorActivity.adaptProfileEmojiColor(color1);
                btnColor = Theme.multAlpha(emojiColor, .15f);
            } else if (peerColor != null) {""",
    "local profile header gradient colour",
)
# The profile is a main tab: switching tabs does not call onResume, so a
# colour/badge changed in XRCGram settings never redrew the cached profile
# fragment. Refresh name/badge/gradient whenever the tab becomes visible.
patch(
    "org/telegram/ui/ProfileActivity.java",
    """    public void onBecomeFullyVisible() {
        super.onBecomeFullyVisible();""",
    """    public void onBecomeFullyVisible() {
        super.onBecomeFullyVisible();
        // XRC GRAM: re-read local profile look (colour/badge/gradient)
        // after returning from settings or switching main tabs.
        updateProfileData(true);
        if (topView != null) {
            topView.setBackgroundColorId(peerColor, true);
        }""",
    "refresh local profile look when tab becomes visible",
)
# Tapping the username/ID row copies the ID itself (the official handler
# only copies @username, so the shown ID could not be copied at all).
patch(
    "org/telegram/ui/ProfileActivity.java",
    """    private boolean processOnClickOrPress(final int position, final View view, final float x, final float y) {
        if (position == usernameRow || position == setUsernameRow) {""",
    """    private boolean processOnClickOrPress(final int position, final View view, final float x, final float y) {
        if (position == usernameRow
                && org.telegram.messenger.XrcSettings.getBool("show_id_profile", true)) {
            long xrcId = userId != 0 ? userId : -chatId;
            if (xrcId != 0 && AndroidUtilities.addToClipboard(String.valueOf(xrcId))) {
                BulletinFactory.of(this).createCopyBulletin("تم نسخ الـID", resourcesProvider).show();
                return true;
            }
        }
        if (position == usernameRow || position == setUsernameRow) {""",
    "tap username row copies profile ID",
)
patch(
    "org/telegram/ui/ProfileActivity.java",
    """            actionsView = new ProfileActionsView(context, dp(74));""",
    """            actionsView = new ProfileActionsView(context, dp(74));
            if (org.telegram.messenger.XrcSettings.getBool("hide_profile_actions", false)) {
                actionsView.setVisibility(View.GONE);
            }""",
    "hide profile action buttons",
)

# Media folder: XRCGram instead of Telegram for media and gallery saves.
# Takes effect after an app restart (media paths are created at startup).
_folder = '(org.telegram.messenger.XrcSettings.getBool("use_xrcgram_folder", true) ? "XRCGram" : "Telegram")'
for _rel in ["org/telegram/messenger/ImageLoader.java", "org/telegram/messenger/MediaController.java"]:
    _p = JAVA / _rel
    _s = _p.read_text()
    if "use_xrcgram_folder" in _s:
        print(f"already patched: XRCGram media folder in {_rel}")
        continue
    _orig = _s
    for _name in ["Telegram Images", "Telegram Video", "Telegram Audio",
                  "Telegram Documents", "Telegram Files", "Telegram Stories"]:
        _s = _s.replace(
            f'"{_name}"',
            f'(org.telegram.messenger.XrcSettings.getBool("use_xrcgram_folder", true) ? "XRCGram{_name[len("Telegram"):]}" : "{_name}")',
        )
    _s = _s.replace(', "Telegram")', f", {_folder})")
    if _s != _orig:
        _p.write_text(_s)
        print(f"ok XRCGram media folder in {_rel}")
    elif "use_xrcgram_folder" in _s:
        print(f"already patched: XRCGram media folder in {_rel}")
    else:
        raise SystemExit(f"PATCH FAILED anchor not found: XRCGram media folder in {_rel}")

# Downloads/audio: do not auto-play the next audio/voice when one ends.
patch(
    "org/telegram/messenger/MediaController.java",
    """                                if (!playlist.isEmpty() && (playlist.size() > 1 || !messageObject.isVoice())) {""",
    """                                if (!org.telegram.messenger.XrcSettings.getBool("do_not_play_next_audio", false) && !playlist.isEmpty() && (playlist.size() > 1 || !messageObject.isVoice())) {""",
    "do not play next audio",
)
print("xrc settings sections patches done")
