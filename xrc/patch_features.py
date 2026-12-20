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
