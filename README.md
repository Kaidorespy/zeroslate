# ZeroSlate

![Status](https://img.shields.io/badge/status-90%25-yellow)
![Platform](https://img.shields.io/badge/platform-Windows-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Forensic drive wiper. Nukes drives so recovery tools find nothing.

## Status: Testing

Core functionality works. Needs real-world test with recovery verification.

## What It Does

- Lists all physical drives with clear identification (drive letters, model, size, serial)
- System drive is protected and unselectable
- Multiple wipe patterns: zeros, ones, random, DoD 3-pass, DoD 7-pass
- Post-wipe partitioning (GPT/MBR, NTFS/exFAT/FAT32)
- Type-to-confirm safeguard so you don't nuke the wrong drive

## Usage

```bash
python main.py
```

Auto-elevates to admin.

## Build

```bash
pyinstaller --onefile --windowed --name ZeroSlate --uac-admin main.py
```

## What's Left

- [ ] Real test: wipe a USB, then try to recover with Recuva/PhotoRec
- [ ] Verify the multi-pass actually works (not just the diskpart clean all)
- [ ] Maybe add progress during the initial "clean all" phase (currently indeterminate)
- [ ] Main window could be slightly taller
- [ ] Ship it

## Known Quirk

Some USB drives have firmware-level "virtual CD" partitions that survive wipes. That's hardware fuckery, not a ZeroSlate bug. The actual data partition gets wiped fine.

## Structure

```
zeroslate/
├── main.py              # Entry point, auto-admin elevation
├── requirements.txt     # customtkinter
├── core/
│   ├── drives.py        # Drive enumeration
│   ├── wiper.py         # Multi-pass wiping engine
│   └── partition.py     # Post-wipe partitioning
└── ui/
    ├── app.py           # Main UI
    └── tooltip.py       # Hover tooltips
```

---

*Built with Claude. February 2025.*
