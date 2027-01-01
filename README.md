# PLT Inventory

Stock keeping for electronic parts on Windows 10 and 11 (64-bit), with live sync to a laptop and phone on the same network.

**Download: [PLT-Inventory-Setup.exe](https://github.com/PlugTronics-2/plt-inventory/releases/latest/download/PLT-Inventory-Setup.exe)** (always the newest version)

Open it and press **Install**. It needs no administrator password. An inventory that is on the PC already is found and stays where it is. The file is not code-signed, so Windows may show a warning the first time: choose **More info**, then **Run anyway**. To remove the program, use the Windows list of apps. Your parts stay.

From version 1.8 on, PLT Inventory looks at `download/latest.json` a few times a day and shows an **Update now** button when there is a newer version. Parts, orders and settings are kept. You can switch this off in the app under Claude > Updates.

**PLT Inventory Qt**, the desktop app that works with this program, looks at `download/qt/latest.json` in the same way. The zips in `download/qt` and the programs in `download` are only the updates, not the whole app.

**Android phone:** [PLT-Inventory.apk](https://github.com/PlugTronics-2/plt-inventory/raw/main/download/android/PLT-Inventory.apk). Open the file on the phone and press **Install**. The app finds the PC on the same Wi-Fi by itself, and it looks at `download/android/latest.json` for newer versions.

Only the program is here. The inventory itself stays on your own PC.
