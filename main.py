import asyncio
import logging
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from telethon import TelegramClient, events
from telethon.sessions import StringSession

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("telegram_userbot")

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
SESSION_STRING = os.environ["SESSION_STRING"]
PORT = int(os.environ.get("PORT", "10000"))

client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
ALLOWED_COMMANDS = {"ls", "pwd", "date", "whoami"}


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"OK\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format, *_args):
        logger.debug("HTTP request received")


def start_web_server():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), HealthHandler)
    threading.Thread(target=server.serve_forever, name="health-server", daemon=True).start()
    logger.info("Health server listening on port %s", PORT)


@client.on(events.NewMessage(outgoing=True, pattern=r"^\.ping$"))
async def ping(event):
    await event.edit("Pong!")


@client.on(events.NewMessage(outgoing=True, pattern=r"^\.alive$"))
async def alive(event):
    await event.edit("✅ Userbot is alive.")


@client.on(events.NewMessage(outgoing=True, pattern=r"^\.sh(?:\s+(.*))?$"))
async def shell_command(event):
    command = (event.pattern_match.group(1) or "").strip()
    if command not in ALLOWED_COMMANDS:
        await event.edit("Usage: `.sh ls`, `.sh pwd`, `.sh date`, or `.sh whoami`.")
        return

    try:
        result = await asyncio.to_thread(
            subprocess.run,
            [command],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
            shell=False,
        )
        output = (result.stdout or result.stderr or "(no output)").strip()
        if result.returncode:
            output = f"Exit code {result.returncode}\n{output}"
    except subprocess.TimeoutExpired:
        output = "Command timed out."
    except OSError as exc:
        logger.exception("Could not run allowlisted command")
        output = f"Command failed: {exc}"

    # Telegram text messages have a length limit; leave room for the code block.
    if len(output) > 3900:
        output = output[:3900] + "\n… output truncated"
    await event.edit(f"`$ {command}`\n```\n{output}\n```")


async def main():
    start_web_server()
    await client.start()
    logger.info("Telegram userbot is running")
    await client.run_until_disconnected()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Userbot stopped")
