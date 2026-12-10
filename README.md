# Allu VC Video & M3U8 Live Stream Bot

Telegram group video chat streaming bot built with **Pyrofork** and **Py-TgCalls**.

## Commands
- `/start` - Start bot
- `/play` - Reply to a video message to play or queue it
- `/stream <m3u8_url1> [m3u8_url2 ...]` - Stream or queue M3U8 live links
- `/pause` - Pause current stream
- `/resume` - Resume stream
- `/skip` - Skip to next item
- `/queue` - Show current video, status, and queue
- `/stop` - Stop streaming and leave call
- `/help` - Show help

## Setup
1. Install `ffmpeg` on your system/server.
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
