import argparse
import asyncio
import os
import random
from typing import Any, Dict, List
from urllib.parse import unquote, urlparse

import httpx
from aiofiles import open as aiofiles_open

SAVE_PATH = "img"
CONCURRENT_DOWNLOADS = 10
BASE_API = os.getenv("WAIFU_PICS_API", "https://api.waifu.pics")


def _ensure_absolute_url(url: str) -> str:
    """
    Ensure the provided URL is absolute. The waifu.pics API typically returns
    absolute URLs, but be defensive: support schemeless (//host/path),
    relative (/path) and bare-host entries.
    """
    if not url:
        return url
    url = url.strip()
    if url.startswith("http://") or url.startswith("https://"):
        return url
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return BASE_API + url
    if "." in url and not url.startswith("http"):
        return "https://" + url
    return url


def _filename_from_url(url: str) -> str:
    """Extract a filename from the URL in a safe way."""
    try:
        parsed = urlparse(url)
        name = os.path.basename(parsed.path)
        name = unquote(name)
        if name:
            return name
    except Exception:
        pass
    # Fallback filename
    return f"image_{random.randint(1000, 9999)}"


async def fetch_waifus(
    client: httpx.AsyncClient, type: str, category: str
) -> Dict[str, List[str]]:
    """
    Fetch multiple images for the provided type/category from the waifu.pics API.

    The function is resilient to minor API surface changes:
    - It tries POST to the /many endpoint with {"exclude": []} (current documented usage).
    - If POST fails, it falls back to GET on the same path.
    - It normalises several likely response shapes into {"files": [...]}
    """
    url = f"{BASE_API}/many/{type}/{category}"
    data: Any = None

    # Try POST first (common for /many endpoints). Fallback to GET if anything fails.
    try:
        resp = await client.post(url, json={"exclude": []}, timeout=10.0)
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        try:
            resp = await client.get(url, timeout=10.0)
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            print(f"Failed to fetch from {url}: {exc}")
            return {"files": []}

    files: List[str] = []
    if isinstance(data, dict):
        if isinstance(data.get("files"), list):
            files = [str(x) for x in data["files"]]
        elif isinstance(data.get("urls"), list):
            files = [str(x) for x in data["urls"]]
        elif isinstance(data.get("url"), str):
            files = [data["url"]]
        else:
            # Try to find a list-of-strings value in the dict
            for v in data.values():
                if isinstance(v, list) and all(isinstance(i, str) for i in v):
                    files = v
                    break
    elif isinstance(data, list):
        files = [str(x) for x in data if isinstance(x, str)]

    return {"files": files}


async def fetch_multiple_waifus(client: httpx.AsyncClient, type: str, count: int):
    if type == "sfw":
        categories = [
            "waifu",
            "neko",
            "shinobu",
            "megumin",
            "bully",
            "cuddle",
            "cry",
            "hug",
            "awoo",
            "kiss",
            "lick",
            "pat",
            "smug",
            "bonk",
            "yeet",
            "blush",
            "smile",
            "wave",
            "highfive",
            "handhold",
            "nom",
            "bite",
            "glomp",
            "slap",
            "kill",
            "kick",
            "happy",
            "wink",
            "poke",
            "dance",
            "cringe",
        ]
    elif type == "nsfw":
        categories = [
            "waifu",
            "neko",
            "trap",
            "blowjob",
        ]
    else:
        raise ValueError(f"Invalid type: {type}")

    tasks = [
        fetch_waifus(client, type, random.choice(categories)) for _ in range(count)
    ]
    results = await asyncio.gather(*tasks)
    return results


async def download_image(
    client: httpx.AsyncClient, sem: asyncio.Semaphore, url: str, filename: str
):
    async with sem:
        try:
            absolute_url = _ensure_absolute_url(url)
            async with client.stream("GET", absolute_url, timeout=30.0) as response:
                response.raise_for_status()
                os.makedirs(SAVE_PATH, exist_ok=True)
                path = os.path.join(SAVE_PATH, filename)
                async with aiofiles_open(path, "wb") as f:
                    async for chunk in response.aiter_bytes():
                        if chunk:
                            await f.write(chunk)
            print(f"Downloaded: {absolute_url}")
        except Exception as e:
            print(f"Failed to download {url}: {e}")


async def fetch_and_save_waifus(
    client: httpx.AsyncClient, type: str, count: int, sem: asyncio.Semaphore
):
    results = await fetch_multiple_waifus(client, type, count)
    download_tasks = []
    for i, result in enumerate(results):
        for url in result.get("files", []):
            filename = _filename_from_url(url)
            download_tasks.append(download_image(client, sem, url, filename))
    if download_tasks:
        await asyncio.gather(*download_tasks)


async def fetch_and_save_waifus_forever(type: str, count: int):
    sem = asyncio.Semaphore(CONCURRENT_DOWNLOADS)
    async with httpx.AsyncClient() as client:
        while True:
            await fetch_and_save_waifus(client, type, count, sem)
            await asyncio.sleep(60)


async def main(
    type_: str,
    count: int = 1,
    interval: int = 60,
    once: bool = False,
    concurrent: int = CONCURRENT_DOWNLOADS,
):
    """Main coroutine.

    If `once` is True, runs a single iteration and exits. Otherwise runs
    continuously with `interval` seconds between iterations.
    """
    sem = asyncio.Semaphore(concurrent)
    async with httpx.AsyncClient() as client:
        if once:
            await fetch_and_save_waifus(client, type_, count, sem)
            return
        try:
            while True:
                await fetch_and_save_waifus(client, type_, count, sem)
                await asyncio.sleep(interval)
        except asyncio.CancelledError:
            # Allow clean cancellation
            return


def _parse_args():
    parser = argparse.ArgumentParser(description="Download images from waifu.pics")
    parser.add_argument(
        "-t",
        "--type",
        default="sfw",
        choices=["sfw", "nsfw"],
        help="Type to fetch (sfw or nsfw)",
    )
    parser.add_argument(
        "-c",
        "--count",
        type=int,
        default=1,
        help="How many categories to request per iteration",
    )
    parser.add_argument(
        "-i",
        "--interval",
        type=int,
        default=60,
        help="Seconds between iterations when running continuously",
    )
    parser.add_argument(
        "--once", action="store_true", help="Run only a single iteration and exit"
    )
    parser.add_argument(
        "-C",
        "--concurrent",
        type=int,
        default=CONCURRENT_DOWNLOADS,
        help="Max concurrent downloads",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    try:
        asyncio.run(
            main(args.type, args.count, args.interval, args.once, args.concurrent)
        )
    except KeyboardInterrupt:
        print("Interrupted by user")
