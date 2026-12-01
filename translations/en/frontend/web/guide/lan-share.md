> English translation of [frontend/web/guide/lan-share.md](../../../../../frontend/web/guide/lan-share.md). The Chinese original is authoritative.

# Local Network Sharing

This feature is only available in the desktop version. It allows mobile phones and tablets connected to the same Wi-Fi network to access RetainPDF on your computer using a web browser.

1. ![Settings](../../../../../frontend/web/guide/icons/settings.svg) → ![Local Network Sharing](../../../../../frontend/web/guide/icons/lan-share.svg) **Local Network Sharing**, check the box "Allow devices on the local network to access".
2. Scan the ![QR Code](../../../../../frontend/web/guide/icons/qr.svg) with your mobile phone, or click ![Copy](../../../../../frontend/web/guide/icons/copy.svg) **Copy Full Link** and send it to the device.

**Only share the link with trusted devices, as it allows them to use your Key for translation.** If you send it to the wrong person, click **Reset Access Code** to immediately invalidate the old link.

<details>
<summary>Detailed Explanation</summary>

This feature is only available in the desktop version. Once enabled, mobile phones, tablets, and other computers connected to the same Wi-Fi or local network can access RetainPDF on your computer using a web browser to view your library, read books, upload new books, and initiate translations.

The Key used for translation and OCR is configured on this computer, and the usage is tracked against that Key. The Key itself is not shared with other devices.

## How to Enable

1. Go to **Settings → Local Network Sharing** and check the box "Allow devices on the local network to access".
2. The computer's local network address will be displayed, along with a QR code for each address.
3. Connect your mobile phone to the same Wi-Fi network, scan the QR code; or click "Copy Full Link" and send it to other devices to open it in a web browser.

The link contains an access code. The device will remember it after the first time it is opened, and you can then directly open the address in the future.

If no address is displayed, it means that this computer is not currently connected to a Wi-Fi network or an Ethernet cable.

## Security

**Only share the link with trusted devices, as it allows them to use your Key for translation.**

If you accidentally send it to the wrong person, click **Reset Access Code**: the old link will be immediately invalidated, and previously connected devices will be disconnected. Then, send the new link to the intended device. To disable local network sharing, simply uncheck the box.

## Things You Can't Do on Other Devices

For security reasons, the following actions can only be performed on this computer:

- Modifying interface settings, checking the Key, and retrieving the model list.
- Synchronization and backup.
- Uploading fonts and downloading runtime resources.

Attempting to open the interface settings on other devices will display a message indicating that "…you cannot modify or check this here."

## Troubleshooting

- If you see the message "Currently connected to an external backend, local network sharing is not available" in the settings, it means that the desktop version is connected to a different service than the one you are using, and local network sharing is not possible in this case.
- If your mobile phone cannot open the link, make sure that your phone and computer are on the same network. Company or school networks may restrict devices from accessing each other; try connecting to your home Wi-Fi network. If your computer's firewall prompts you to allow RetainPDF to receive connections, select "Allow."

</details>