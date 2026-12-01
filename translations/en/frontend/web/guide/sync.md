> English translation of [frontend/web/guide/sync.md](../../../../../frontend/web/guide/sync.md). The Chinese original is authoritative.

# Sync

![Sync](../../../../../frontend/web/guide/images/sync/sync.jpg)

Synchronize your book collections, translations, and reading progress across multiple computers.

1. ![Settings](../../../../../frontend/web/guide/icons/settings.svg) → ![Sync](../../../../../frontend/web/guide/icons/sync.svg) **Sync**
2. Choose either a **cloud storage folder** (iCloud, 坚果云, Dropbox) or **WebDAV** (Synology, Nextcloud, 坚果云).
3. Select the **same** location on all computers and click **Enable Sync**.

After enabling, the synchronization will occur automatically every minute. **API Keys are not synchronized**; each computer requires its own key.

<details>
<summary>Detailed Explanation</summary>

Synchronize your book collections, translations, and reading progress across multiple computers. For example, you can install it on both your home computer and your office computer, allowing you to read a book on one device and have the progress reflected on the other.

## Choosing a Synchronization Method

**Settings → Sync**, select one of the following synchronization methods:

### Cloud Storage Folder

Use existing cloud storage services: iCloud, 坚果云, Dropbox, etc.

1. Select a folder within your cloud storage. On the desktop version, click "Choose..." to select the folder; on the web version, you need to manually enter the path on the computer where the backend is located.
2. All computers must select the **same** folder within the cloud storage. The software will create a `RetainPDF-Sync` subfolder within that location.

### WebDAV

Synology, QNAP, Nextcloud, and 坚果云 all support WebDAV.

1. Enter the "WebDAV Address," "Username," and "Password." For 坚果云, use its "App Password," not your login password.
2. Click "Test Connection" to ensure that the connection is working and that you can read and write to the location.
3. Click "Save."

The password is stored only on this computer and is not synchronized.

## Enabling

1. Give this computer a recognizable name, such as "Home Mac."
2. Click "Enable Sync."
3. After enabling, synchronization will occur automatically every minute. To synchronize immediately, click "Sync Now."

The "Other Devices" section will list other computers using the same synchronization location.

## Status

- "Synchronized · 3 minutes ago": Normal, with the number of items received and sent displayed.
- "Synchronizing...": Currently synchronizing.
- Waiting for the cloud storage to finish downloading files to this computer: When using a cloud storage folder, wait a moment for the cloud storage to complete the synchronization.
- "Synchronization Error": Check the reason listed below. This is often because the cloud storage folder is missing or the WebDAV username and password have changed.

## Changes Made to the Same Book on Two Computers

No pop-up will appear asking you. If changes are made to different parts of the same book on two computers, both changes will be preserved. If the same part of the book is changed, the most recent change will be used.

## Items That Are Not Synchronized

- **API Keys:** Enter the API key for each computer in the [Credentials](credentials.md) section.
- Tasks that are still running will be synchronized after they are completed.
- Intermediate files used for formatting.

When switching synchronization methods, the entire book collection will be moved to the new location, which may take some time for the initial synchronization.
</details>