from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
QUEUE_FILE = ROOT / "config" / "queue.json"
STATE_FILE = ROOT / "state" / "published.json"
WIDTH, HEIGHT = 1080, 1920
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
VOICE = "en_US-joe-medium"
BG_TOP, BG_BOTTOM = (11, 18, 31), (21, 39, 59)
ORANGE, CYAN, WHITE, MUTED = (255, 123, 38), (75, 210, 225), (247, 249, 252), (163, 178, 195)


def read_json(path: Path, default: dict) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def get_font(size: int, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    candidates = [
        Path("/usr/share/fonts/truetype/dejavu") / name,
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
    ]
    selected = next((path for path in candidates if path.is_file()), None)
    if selected is None:
        raise RuntimeError("Install DejaVu Sans or Arial fonts to render the video.")
    return ImageFont.truetype(str(selected), size)


def wrap_text(draw, text: str, selected_font, max_width: int) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and draw.textlength(candidate, font=selected_font) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def draw_graphic(draw, kind: str) -> None:
    cx, cy = WIDTH // 2, 970
    if kind == "inline_six":
        radius, gap = 43, 24
        start = cx - 3 * radius - 5 * gap
        for index in range(6):
            x = start + index * (2 * radius + gap)
            draw.rounded_rectangle((x-radius, cy-radius, x+radius, cy+radius),
                                   radius=16, fill=(28, 54, 75), outline=CYAN, width=6)
            draw.text((x, cy), str(index + 1), font=get_font(36, True), fill=WHITE, anchor="mm")
            if index < 5:
                draw.line((x+radius, cy, x+radius+gap, cy), fill=ORANGE, width=8)
    elif kind == "rear_engine":
        draw.rounded_rectangle((cx-150, cy-190, cx+150, cy+190), radius=80,
                               fill=(28, 54, 75), outline=CYAN, width=6)
        for y in (cy-110, cy+110):
            for x in (cx-180, cx+180):
                draw.rounded_rectangle((x-30, y-70, x+30, y+70), radius=18, fill=ORANGE)
        draw.rounded_rectangle((cx-95, cy+95, cx+95, cy+160), radius=16, fill=ORANGE)
        draw.text((cx, cy+128), "ENGINE", font=get_font(22, True), fill=BG_TOP, anchor="mm")
        draw.text((cx, cy-125), "FRONT", font=get_font(26, True), fill=MUTED, anchor="mm")
    else:
        left, right = cx-225, cx+225
        draw.line((left, cy-145, cx, cy+150), fill=CYAN, width=12)
        draw.line((right, cy-145, cx, cy+150), fill=CYAN, width=12)
        for x in (left, right):
            draw.ellipse((x-55, cy-220, x+55, cy-110), fill=ORANGE)
        draw.ellipse((cx-72, cy+90, cx+72, cy+234),
                     fill=(28, 54, 75), outline=ORANGE, width=8)
        draw.text((cx, cy+162), "V8", font=get_font(34, True), fill=WHITE, anchor="mm")


def make_scene(item: dict, sentence: str, index: int, total: int, path: Path) -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT))
    pixels = image.load()
    for y in range(HEIGHT):
        mix = y / (HEIGHT - 1)
        color = tuple(int(BG_TOP[i] * (1-mix) + BG_BOTTOM[i] * mix) for i in range(3))
        for x in range(WIDTH):
            pixels[x, y] = color
    draw = ImageDraw.Draw(image)
    for x in range(42, WIDTH, 72):
        draw.line((x, 140, x, HEIGHT-100), fill=(25, 45, 64), width=1)
    draw.rounded_rectangle((74, 80, WIDTH-74, 128), radius=24, fill=(27, 49, 67))
    draw.rounded_rectangle((74, 80, 74+int((WIDTH-148)*index/total), 128), radius=24, fill=ORANGE)
    draw.text((82, 180), "VEX_3  /  ENGINEERING", font=get_font(28, True), fill=CYAN)
    draw.text((WIDTH-82, 180), f"{index:02d} / {total:02d}", font=get_font(27, True),
              fill=MUTED, anchor="ra")
    title_lines = wrap_text(draw, item["title"], get_font(53, True), WIDTH-170)
    title_y = 290
    for line in title_lines[:3]:
        draw.text((WIDTH//2, title_y), line, font=get_font(53, True), fill=WHITE, anchor="ma")
        title_y += 68
    draw_graphic(draw, item.get("graphic", "hot_v"))
    selected = get_font(49, True)
    lines = wrap_text(draw, sentence, selected, WIDTH-160)
    while len(lines) > 5 and selected.size > 38:
        selected = get_font(selected.size-2, True)
        lines = wrap_text(draw, sentence, selected, WIDTH-160)
    y = 1335 - len(lines) * (selected.size+18) // 2
    for line in lines:
        draw.text((WIDTH//2, y), line, font=selected, fill=WHITE, anchor="ma")
        y += selected.size+18
    draw.text((WIDTH//2, HEIGHT-165), "ORIGINAL FACTS  •  NO STOCK FOOTAGE",
              font=get_font(22, True), fill=MUTED, anchor="mm")
    image.save(path, format="PNG", optimize=True)


def command(args: list[str]) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout.strip()


def render(item: dict, output: Path) -> float:
    script = item["script"].strip()
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script) if s.strip()]
    if not sentences:
        raise ValueError("Queue item has no narration")
    with tempfile.TemporaryDirectory(prefix="vexauto-") as temp:
        work = Path(temp)
        audio = work / "voice.wav"
        command([sys.executable, "-m", "piper_tts", "-m", VOICE, "-f", str(audio), "--", script])
        duration = float(command(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                  "-of", "default=noprint_wrappers=1:nokey=1", str(audio)]))
        if not 30 <= duration <= 45:
            raise ValueError(f"Voice duration {duration:.1f}s is outside the 30–45 second limit")
        word_total = sum(max(1, len(s.split())) for s in sentences)
        scenes, entries = [], []
        for index, sentence in enumerate(sentences, start=1):
            scene = work / f"scene-{index:02d}.png"
            seconds = duration * max(1, len(sentence.split())) / word_total
            make_scene(item, sentence, index, len(sentences), scene)
            scenes.append(scene)
            entries.extend((f"file '{scene.as_posix()}'", f"duration {seconds:.6f}"))
        entries.append(f"file '{scenes[-1].as_posix()}'")
        listing = work / "scenes.txt"
        listing.write_text("\n".join(entries) + "\n", encoding="utf-8")
        output.parent.mkdir(parents=True, exist_ok=True)
        command(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
                 "-i", str(listing), "-i", str(audio), "-t", f"{duration:.3f}", "-r", "30",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(output)])
        return duration


def youtube_client(expected_id: str):
    names = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        raise RuntimeError("Missing GitHub Actions secrets: " + ", ".join(missing))
    credentials = Credentials(
        token=None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"], scopes=SCOPES,
    )
    credentials.refresh(Request())
    service = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    channels = service.channels().list(part="id,contentDetails", mine=True).execute().get("items", [])
    matching = [channel for channel in channels if channel.get("id") == expected_id]
    if len(matching) != 1:
        raise RuntimeError("Authenticated account cannot select Vex_3; upload cancelled.")
    return service, matching[0]["contentDetails"]["relatedPlaylists"]["uploads"]


def uploads_list(service, playlist_id: str) -> list[dict]:
    return service.playlistItems().list(part="snippet,contentDetails",
                                        playlistId=playlist_id, maxResults=50).execute().get("items", [])


def save_record(item_id: str, video_id: str, when: datetime) -> None:
    state = read_json(STATE_FILE, {"published": []})
    if item_id in {row.get("item_id") for row in state.get("published", [])}:
        return
    state.setdefault("published", []).append({
        "item_id": item_id, "video_id": video_id,
        "uploaded_at": when.astimezone(timezone.utc).isoformat(),
    })
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    if os.environ.get("PUBLISH_ENABLED", "").lower() != "true":
        print("Publishing is disabled.")
        return
    queue = read_json(QUEUE_FILE, {})
    expected_id = "UCnv_iIUyz7EcbL2hzkMnzrw"
    if queue.get("channel_id") != expected_id:
        raise RuntimeError("Queue channel ID does not match Vex_3.")
    service, playlist_id = youtube_client(expected_id)
    remote_uploads = uploads_list(service, playlist_id)
    state = read_json(STATE_FILE, {"published": []})
    published = {row.get("item_id") for row in state.get("published", [])}

    # Recover if an upload succeeded but the workflow was interrupted before its git commit.
    for remote in remote_uploads:
        description = remote.get("snippet", {}).get("description", "")
        for item in queue.get("items", []):
            if f"[VEXAUTO:{item['id']}]" not in description or item["id"] in published:
                continue
            vid = remote.get("contentDetails", {}).get("videoId")
            date = remote.get("contentDetails", {}).get("videoPublishedAt")
            date = date or remote.get("snippet", {}).get("publishedAt")
            if vid and date:
                save_record(item["id"], vid, datetime.fromisoformat(date.replace("Z", "+00:00")))
                published.add(item["id"])

    pending = [item for item in queue.get("items", [])
               if item.get("status") == "queued" and item["id"] not in published]
    if not pending:
        print("The finite content queue is empty.")
        return
    hours = int(queue.get("publish_interval_hours", 48))
    if remote_uploads:
        latest = remote_uploads[0].get("contentDetails", {}).get("videoPublishedAt")
        latest = latest or remote_uploads[0].get("snippet", {}).get("publishedAt")
        latest_at = datetime.fromisoformat(latest.replace("Z", "+00:00"))
        remaining = timedelta(hours=hours) - (datetime.now(timezone.utc)-latest_at)
        if remaining.total_seconds() > 0:
            print(f"48-hour guard: about {remaining.total_seconds()/3600:.1f} hours remain.")
            return

    item = pending[0]
    with tempfile.TemporaryDirectory(prefix="vexauto-upload-") as temp:
        video = Path(temp) / "short.mp4"
        seconds = render(item, video)
        refs = "\n".join(f"- {url}" for url in item["source_urls"])
        description = f"{item['script']}\n\nSources:\n{refs}\n\n#Shorts #Cars #Vex3\n[VEXAUTO:{item['id']}]"
        body = {
            "snippet": {"title": item["title"][:100], "description": description[:5000],
                        "tags": item.get("tags", []), "categoryId": "2"},
            "status": {"privacyStatus": queue.get("privacy_status", "public")},
        }
        request = service.videos().insert(
            part="snippet,status", body=body,
            media_body=MediaFileUpload(str(video), mimetype="video/mp4", resumable=True),
        )
        response = None
        while response is None:
            _, response = request.next_chunk()
        save_record(item["id"], response["id"], datetime.now(timezone.utc))
        print(f"Uploaded {item['id']} as {response['id']} ({seconds:.1f}s).")


if __name__ == "__main__":
    main()
