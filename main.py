"""
CLI entry point
───────────────
Run the pipeline from the command line or start the API server.

Usage
-----
    # Analyze a single URL
    python main.py https://www.instagram.com/reel/ABC123/

    # Start the API server
    python main.py --serve

    # Auto‑watch Chrome history and process new social URLs
    python main.py --auto
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)


def _print_result(result: dict) -> None:
    print(json.dumps(result, indent=2, ensure_ascii=False))


async def _analyze(url: str) -> None:
    from modules.pipeline import run_pipeline
    result = await run_pipeline(url)
    _print_result(result)


def _serve() -> None:
    import uvicorn
    from config import API_HOST, API_PORT
    uvicorn.run("api:app", host=API_HOST, port=API_PORT, reload=True)


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    arg = sys.argv[1]

    if arg in ("--serve", "-s"):
        _serve()
    elif arg in ("--auto", "-a"):
        from auto import main as auto_main
        auto_main()
    elif arg.startswith("http"):
        asyncio.run(_analyze(arg))
    else:
        print(f"Unknown argument: {arg}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
