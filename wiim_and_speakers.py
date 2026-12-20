#!/usr/bin/env python3
import asyncio
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from kasa import Discover

STRIP_IP_ADDR = "192.168.0.161"
PI_NANO_IP_ADDR = "192.168.0.101"  # DHCP reservation for the Pi powered off the WiiM USB rail
TARGET_ALIASES = {"Left", "Right"}

POLL_INTERVAL_SEC = 5
BOOT_GRACE_SEC = 30          # Allow Pi boot + Wi-Fi association before treating brief misses as off
OFF_MISS_THRESHOLD = 6       # 6 * 5s = 30s of missed pings after grace window to avoid Wi-Fi flap chattering
KASA_RETRY_SEC = 5

LOG_FILE_PATH = Path("/var/log/wiim_and_speakers/wiim_and_speakers.log")
LOG_MAX_BYTES = 1 * 1024 * 1024  # 1 MB
LOG_BACKUP_COUNT = 2             # Keeps 2 rotated backups (plus active log if present)

logger = logging.getLogger("wiim_speakers")


def configure_logging() -> None:
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")

    LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        LOG_FILE_PATH,
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)


async def is_pi_reachable(ip_addr: str) -> bool:
    proc = await asyncio.create_subprocess_exec(
        "ping", "-c1", "-W2", "-q", ip_addr,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    return (await proc.wait()) == 0


async def wait_for_wiim_usb_on(ip_addr: str) -> None:
    logger.info("Waiting for Pi Nano at %s (WiiM USB rail up)...", ip_addr)
    while not await is_pi_reachable(ip_addr):
        await asyncio.sleep(POLL_INTERVAL_SEC)


async def wait_for_wiim_usb_off(ip_addr: str) -> None:
    logger.info(
        "Pi Nano reachable; waiting %ss boot/settle grace...",
        BOOT_GRACE_SEC,
    )
    await asyncio.sleep(BOOT_GRACE_SEC)

    missed = 0
    while missed < OFF_MISS_THRESHOLD:
        await asyncio.sleep(POLL_INTERVAL_SEC)
        if await is_pi_reachable(ip_addr):
            if missed:
                logger.info("Pi Nano recovered after %d missed ping(s).", missed)
            missed = 0
        else:
            missed += 1
            logger.warning("Pi Nano ping missed (%d/%d).", missed, OFF_MISS_THRESHOLD)


async def set_speakers_state(ip_addr: str, turn_on: bool) -> None:
    action = "on" if turn_on else "off"
    while True:
        try:
            logger.info("Turning speakers %s...", action)
            dev = await Discover.discover_single(ip_addr)
            if dev is None:
                raise RuntimeError(f"No Kasa device found at {ip_addr}")
            await dev.update()

            targets = [p for p in dev.children if p.alias in TARGET_ALIASES]
            if not targets:
                raise RuntimeError(f"No outlets matching {sorted(TARGET_ALIASES)} on {ip_addr}")

            for plug in targets:
                if turn_on and not plug.is_on:
                    await plug.turn_on()
                elif not turn_on and plug.is_on:
                    await plug.turn_off()

            logger.info("Speakers %s.", action)
            return
        except Exception as exc:
            logger.exception("Kasa error (%s): %s; retrying...", action, exc)
            await asyncio.sleep(KASA_RETRY_SEC)


async def main() -> None:
    while True:
        await wait_for_wiim_usb_on(PI_NANO_IP_ADDR)
        await set_speakers_state(STRIP_IP_ADDR, turn_on=True)
        await wait_for_wiim_usb_off(PI_NANO_IP_ADDR)
        await set_speakers_state(STRIP_IP_ADDR, turn_on=False)


if __name__ == "__main__":
    configure_logging()
    asyncio.run(main())