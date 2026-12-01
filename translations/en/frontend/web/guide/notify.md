> English translation of [frontend/web/guide/notify.md](../../../../../frontend/web/guide/notify.md). The Chinese original is authoritative.

# Notification

You will be notified when a task is complete: A notification will pop up on the page when you are actively using the software, and a system notification will appear when the software is running in the background. [Notification icon] System notification.

| What you want to do | How to do it |
|---|---|
| Disable system notifications | [Settings icon] → **Notifications** → Uncheck "Show system notification when task is complete" |
| Not receiving notifications | Settings → Notifications → **Send a test notification**; If that doesn't work, go to your system settings and allow RetainPDF (for the web version, check your browser settings) to send notifications. |

<details>
<summary>Detailed Explanation</summary>

When a task is complete, the software will notify you:

- If you are actively using the software, a notification will pop up on the page. A successful task will have a "Go to Reading" button, while a failed task will have a "View" button.
- If the software is running in the background, a system notification will appear with the title "Translation complete," "Recognition complete," "Formatting complete," or the corresponding "...failed." For the web version, a checkmark (✓) or an X (✗) will be added to the beginning of the tab title.
- Tasks that you cancel yourself will not trigger a notification.

The first time you submit a task, you will be asked if you want to enable system notifications. Simply click "Enable."

## Settings → Notifications

- **Show system notification when task is complete:** This is the master switch, and it is enabled by default.
- **Allow notifications:** If the system has not yet granted permission for the software to send notifications, click this to enable it.
- **Send a test notification:** This sends a test notification to see if the system is blocking it.

If you are not receiving system notifications, first click "Send a test notification." If you still don't receive it, go to your system settings under "Notifications" and find RetainPDF (for the web version, check your browser settings) to see if notifications are disabled.
</details>