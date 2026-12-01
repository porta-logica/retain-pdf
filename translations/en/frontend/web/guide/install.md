> English translation of [frontend/web/guide/install.md](../../../../../frontend/web/guide/install.md). The Chinese original is authoritative.

# Installation and First Launch

1.  Download from [GitHub Releases](https://github.com/wxyhgk/retain-pdf/releases): `.dmg` for macOS, `Setup.exe` for Windows, and `.deb` for Linux.
2.  Install and open the application. Wait a few seconds.
3.  When the "API Key Settings" window appears ( ![Key](../../../../../frontend/web/guide/icons/key.svg) ), enter the API key as instructed in the [API Key Settings](credentials.md) documentation, and click "Save and Start".

| Problem | Solution |
|---|---|
| Windows displays "This app has been blocked for your protection" | Click "More info" → "Run this app anyway" |
| macOS only supports machines with M1 chips or later | Intel-based Macs are not supported |
| Want to install on a server or NAS? | Use the Docker web version (see "Detailed Instructions" below). |
| How to update? | See the [Update](app-update.md) section. |

<details>
<summary>Detailed Instructions</summary>

RetainPDF has two usage methods:

-   **Desktop Version:** Download and install for use on a single computer. This documentation primarily focuses on the desktop version.
-   **Docker Web Version:** Installed on a server or NAS and accessed through a web browser. The interface is the same as the desktop version; installation instructions are in the last section of this chapter.

## Download

Download the latest version from [GitHub Releases](https://github.com/wxyhgk/retain-pdf/releases) (the version number represents the release date, e.g., `v2026.11.22`):

| Operating System | Download File | Description |
|---|---|---|
| macOS | `RetainPDF-Mac-<version>.dmg` | Supports Apple silicon (M1 and later) Macs only. |
| Windows | `RetainPDF-Windows-<version>-Setup.exe` | 64-bit Windows 10 / 11 |
| Linux | `RetainPDF-Linux-<version>.deb` | Debian, Ubuntu, and their derivatives. |

## Installation

### macOS

1.  Double-click the downloaded `.dmg` file and drag RetainPDF to the "Applications" folder.
2.  Open RetainPDF from the "Applications" folder or the Launchpad.

The installer is signed and notarized by Apple, so you should not see the messages "Damaged" or "Unable to verify developer".

### Windows

1.  Double-click `Setup.exe` and follow the prompts to choose the installation location and complete the installation.
2.  If the message "This app has been blocked for your protection" appears, click "More info" and then "Run this app anyway". The installer currently lacks Microsoft's code signing, which is why this message appears.

### Linux

In the download directory, run the following command:

```bash
sudo apt install ./RetainPDF-Linux-<version>.deb
```

After installation, find RetainPDF in the application menu.

## First Launch

1.  After opening the application, wait a few seconds for the software to start its background translation service.
2.  The first time you open it, the **Settings → API Key Settings** window will appear, prompting you to enter the API keys for OCR and translation. Enter the keys as instructed in the [API Key Settings](credentials.md) documentation and click "Save and Start".
3.  You can close the settings window if you don't want to enter the keys right away. Even without the keys, you can still add PDF files to your library, but they will not be recognized or translated. The software will prompt you to enter the keys when you actually want to translate them.

After entering the keys, you will see the library:

![Library](../../../../../frontend/web/guide/images/library/library.jpg)

-   The top section allows you to switch between the "Library" and "Collections" views [Library](library.md) and [Collections](collections.md).
-   The bottom row, from left to right, is: **+** [Add PDF](ingest.md), a search box, the [Task Center](task-center.md), **Help** (this documentation), and **Settings**.

## Update

See the [Update](app-update.md) section.

## Docker Web Version

On a machine with Docker installed, run the following commands:

```bash
git clone https://github.com/wxyhgk/retain-pdf.git
cd retain-pdf/ops/deployment/docker/delivery
docker compose up -d
```

Then, open `http://127.0.0.1:40001` in your web browser. The usage is the same as the desktop version. Start by entering the API keys in the [API Key Settings](credentials.md).

> Note: Anyone who can access port `40001` can use the API keys you enter. By default, only this machine can access it. To allow other computers to use it, see the section on ports in the
> [Docker Deployment Instructions](https://github.com/wxyhgk/retain-pdf/blob/main/ops/deployment/docker/delivery/README.md).

</details>