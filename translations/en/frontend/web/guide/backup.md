> English translation of [frontend/web/guide/backup.md](../../../../../frontend/web/guide/backup.md). The Chinese original is authoritative.

# Backup

![Backup](../../../../../frontend/web/guide/images/backup/backup.jpg)

The library is automatically backed up once a day, keeping a copy for each of the last 7 days, and a weekly copy for older backups.

| What you want | Click here |
|---|---|
| Back up immediately | ![Settings](../../../../../frontend/web/guide/icons/settings.svg) → ![Backup](../../../../../frontend/web/guide/icons/backup.svg) **Backup** → **Back up now** |
| Restore to a previous day | Click the **Restore** button next to the desired backup (the current library will be automatically backed up before restoring). |

The backup includes the library data (catalog, reading status, collections, glossary, etc.), but **the PDF files themselves are not included in the backup.**

<details>
<summary>Detailed Explanation</summary>

The library's database is automatically backed up once a day. If books are accidentally deleted or data is corrupted, you can restore to a previous day.

## What is backed up?

The backup includes data within the library, such as the catalog, reading status, collections, glossary, task records, etc.

**The original PDF files and their translations are not included in the backup.** They will not be affected during restoration. To preserve these files, use the [Sync] function to move them to another computer or cloud storage.

## How long are backups kept?

Backups are kept for the last 7 days, with a daily copy. Older backups are kept weekly for 4 weeks. Before software upgrades or database structure changes, a backup is also automatically created.

## Settings → Backup

- The top of the page displays the date and time of the last automatic backup.
- **Back up now:** Manually initiates a backup.
- **Open backup folder:** This option is available in the desktop version and opens the folder where backups are stored in the file manager. The location of the backups is also indicated at the bottom of the page.
- Each backup in the list displays the date, type (automatic, manual, pre-restore, pre-upgrade), and size.

## Restore

1. Click the "Restore" button next to the backup you want to restore to.
2. Confirm that "The library will be restored to this point in time." Before restoring, the current library will be automatically backed up, so you can restore again if necessary.
3. After the restore is complete, the page will automatically refresh.

You cannot restore while a task is running. Wait for the task to finish or cancel it. If syncing is enabled, any changes made since the backup will be re-synchronized after the restore.

## Delete

Only manually created backups can be deleted. Automatic backups are automatically managed according to the rules described above.
</details>