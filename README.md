# Forensic Watermarking Project (Theatre ID + QR Mark)

Traces a leaked movie copy back to the theatre it came from.

```
Original Movie
   -> Invisible Watermark (Theatre ID + Key)
   -> Protected Movie
   -> Periodic QR Mark (optional)
   -> Playback -> Suspected Copy
   -> Watermark Extractor
   -> Theatre ID / Key
   -> Source Identification
```

- **Invisible watermark:** the Theatre ID (+ optional Session ID) is hidden in the
  lowest bit of scattered pixels in every frame. Pixel locations come from a secret key.
- **QR mark (optional):** a faint QR code is blended into one corner of the frame at
  set intervals, so it can be recovered by boosting contrast.
- **Extractor:** reads the watermark back with the same key and checks a checksum,
  so it never reports a wrong theatre as if it were right.

---

## 1. Project layout

```
watermark_project/
  embed.py             put the watermark (and QR) into a video
  extract.py           read the watermark back from a suspected copy
  view_qr_mark.py      make the hidden QR visible as a PNG (for demos)
  make_test_video.py   makes a fake test video
  requirements.txt     Python packages
  core/
    payload.py         packs Theatre ID + Session ID + checksum into bits
    lsb_watermark.py   hides/reads the bits in pixels
    qr_watermark.py    QR embed/detect + corner positions
    progress.py        progress counter
```

## Sample: before and after

| File | What it is |
|---|---|
| `samples/before_original.mp4` | The original sample video (1920x1080, 48 s, no watermark) |
| `samples/before_frame5.png` | Frame 5 of the original. No QR is visible. |
| `samples/after_frame5_watermarked.png` | Frame 5 of the watermarked video, lossless. The QR is in the top-right corner and scans with `id=5432,usn1=nnm24cb041,usn2=nnm24cb071`. |
| `samples/part00_transparent_blink_preview.mp4` | First 8 s of the video with the 60% transparent QR blinking (2 s on, 2 s off). **Compressed preview (H.264):** the QR is visible, but H.264 removes the invisible watermark, so this file does not pass the theatre-ID check. The lossless file is needed for that. |

The watermarked video itself (`.mkv` 1.8 GB, `.mov` 3.2 GB) is too large for GitHub, and re-encoding it to MP4 would destroy the watermark, so it is not in this repo. Build it with the commands in sections 5 and 6.

## 2. Set up on a Mac (one time)

Open **Terminal** (Cmd+Space, type Terminal, Enter).
**Paste and run one command at a time.** Pasting several lines at once breaks things.

**Step 1. Get the project.** Download `watermark_project.zip`, double-click it in
Finder, then:
```
cd ~/Downloads/watermark_project
```

**Step 2. Install Homebrew** (skip if `brew --version` prints a number):
```
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

**Step 3. Install Python and zbar** (zbar is needed only for reading QR codes):
```
brew install python zbar
```

**Step 4. Create the private workspace:**
```
python3 -m venv venv
```
```
source venv/bin/activate
```
Your prompt should now start with `(venv)`.

**Step 5. Install the packages:**
```
pip install -r requirements.txt
```

## 3. Every time you open a new Terminal

```
cd ~/Downloads/watermark_project
```
```
source venv/bin/activate
```

## 4. Quick test with a fake video

```
python3 make_test_video.py --output sample_original.mkv --seconds 3 --fps 12
```
```
python3 embed.py --input sample_original.mkv --output protected.mkv --theatre-id "TH-0472" --key "studio-secret-key-2026"
```
```
python3 extract.py --input protected.mkv --key "studio-secret-key-2026"
```
Success looks like:
```
Theatre ID : 'TH-0472'
Checksum   : OK
```

## 5. Use your own video

Put the full path in quotes (quotes are required if the name has spaces):
```
python3 embed.py --input "/Users/m/Downloads/ins.mov" --output protected_ins.mov --codec "png " --theatre-id "TH-0472" --key "studio-secret-key-2026"
```
Tip: type `python3 embed.py --input ` then drag the video from Finder into
Terminal to paste its path automatically.

### Output format (important)

The output **must be lossless**. Normal compressed video (.mp4 / H.264) destroys the watermark.

| You want | Use |
|---|---|
| Plays in QuickTime | `--output name.mov --codec "png "` (keep the trailing space) |
| Plays in VLC | `--output name.mkv` (default codec FFV1) |

Lossless files are large. Check free space with `df -h ~/Downloads`.

## 6. Add the QR mark

```
python3 embed.py --input "/Users/m/Downloads/ins.mov" --output protected_ins.mov --codec "png " --theatre-id "TH-0472" --key "studio-secret-key-2026" --qr --qr-position top-right --qr-interval-sec 8 --qr-duration-sec 3
```

| Option | Meaning | Default |
|---|---|---|
| `--qr` | turn the QR mark on | off |
| `--qr-position` | `top-left`, `top-right`, `bottom-left`, `bottom-right` | top-left |
| `--qr-interval-sec` | seconds between each QR appearance | 30 |
| `--qr-duration-sec` | seconds the QR stays on each time | 1 |
| `--qr-style` | `visible` = solid black/white QR a phone can scan; `hidden` = faint pattern, only for the tools | `visible` |
| `--qr-size` | QR width/height in pixels (must match on extract/view) | 200 |
| `--qr-amplitude` | hidden style only: strength of the faint pattern | 4 |
| `--qr-data` | exact text the QR holds | `THEATRE:<id>\|SESSION:<id>` |

Example: interval 8 and duration 3 means 3 seconds on, 5 seconds off, repeating.

To put your own text in the QR (for example, the student details used in this build):
```
python3 embed.py --input "/Users/m/Downloads/retro-bike-ride.mp4" --output protected_retro_bike_ride.mov --codec "png " --theatre-id "5432" --key "studio-secret-key-2026" --qr --qr-data "id=5432,usn1=nnm24cb041,usn2=nnm24cb071" --qr-position top-right --qr-interval-sec 8 --qr-duration-sec 3
```

## 7. Check the result

Read the watermark and QR back (use the same `--qr-position` as when embedding):
```
python3 extract.py --input protected_ins.mov --key "studio-secret-key-2026" --qr --qr-position top-right --qr-interval-sec 8 --qr-duration-sec 3
```

A visible QR can be scanned directly from the playing video with a phone camera or any QR app. The extractor reads it from one frame of each window, or from an average of the window for the faint style. Use the same `--qr-interval-sec`, `--qr-duration-sec` and `--qr-size` as when embedding.

See the hidden QR as an image (it averages 60 frames by default):
```
python3 view_qr_mark.py --input protected_ins.mov --frame 5 --position top-right --output qr_check.png
```
```
open qr_check.png
```

Play the video:
```
open protected_ins.mov
```
(for `.mkv`: `open -a VLC protected_ins.mkv`, after `brew install --cask vlc`)

The protected video looks identical to the original. The QR is invisible by design;
only `view_qr_mark.py` boosts the contrast enough to see it.

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| `unrecognized arguments: --qr-position` | Old files. Re-download the zip, then `unzip -o ~/Downloads/watermark_project.zip -d ~/Downloads` |
| `command not found: brew` | Do Step 2 again, then run the extra commands it prints |
| `No such file or directory` | Wrong path. Run `ls ~/Downloads` and copy the exact name |
| Prompt has no `(venv)` | Run `source venv/bin/activate` inside the project folder |
| `Could not open writer with codec` | Use `.mov` with `--codec "png "`, or `.mkv` with the default |
| `--qr requested but 'qrcode' is not installed` | `pip install -r requirements.txt` with `(venv)` active |
| `pyzbar` / zbar error when extracting | `brew install zbar` |
| `Checksum: FAILED` | Wrong key, wrong QR position, or the video was re-encoded or cropped. Don't trust the ID |
| Embedding is slow | Normal for 4K / long videos. Every frame is processed |

## 9. Limitations

- This uses simple LSB hiding. It survives lossless copies but **not** re-encoding
  (H.264/mp4), cropping, resizing, screen recording or camcording.
- The QR layer is equally fragile, and gives a second chance to identify the source,
  not extra robustness.
- For real-world robustness, the next step is frequency-domain (DCT/DWT) embedding.
- Keep your `--key` secret. Anyone with the key can read (and forge) the watermark.
