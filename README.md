# wool-collector

Text-only wool / freebie RSS collector. Stdlib-only Python, no dependencies.

Polls V2EX / NodeSeek / LINUX DO RSS feeds every 30 minutes, keyword-filters
titles (免费 / 限免 / 羊毛 / free / credits / 额度 ...), dedupes in SQLite, and
serves `/health` and `/latest` as JSON. Never fetches images or video, and caps
each feed response at 512 KB.

## Run from source

```bash
python3 collector.py          # serve on $PORT (default 8080), poll in background
python3 collector.py --once   # poll once and print new items
```

## Downloads (prebuilt)

This repo uses GitHub Actions to build a single-file executable for all three
desktop systems at once — no Python install needed on the target machine:

- **Actions tab → latest run → Artifacts**
  - `wool-collector-linux`
  - `wool-collector-windows` (wool-collector.exe)
  - `wool-collector-macos`

Builds run automatically on every push to `collector.py`, and can be started
manually from the Actions tab with **Run workflow**.

## Config (environment variables)

| Variable       | Default                                                        |
| -------------- | -------------------------------------------------------------- |
| `PORT`         | `8080`                                                         |
| `POLL_SECONDS` | `1800`                                                         |
| `KEYWORDS`     | `免费,限免,羊毛,free,credits,额度,赠送,0元,白嫖,试用`          |
| `FEEDS_JSON`   | V2EX + NodeSeek + LINUX DO RSS                                 |
