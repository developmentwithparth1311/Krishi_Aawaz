from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from pydantic import ValidationError

from .engine import analyze_listing
from .models import DecisionInput
from .sources import DataSourceError, enrich_with_live_apis
from .telegram import format_telegram_message


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m decision_engine",
        description="Rank firm trader offers by estimated farmer net return.",
    )
    parser.add_argument("input", type=Path, help="JSON file following docs/DECISION_ENGINE.md")
    parser.add_argument(
        "--live-apis",
        action="store_true",
        help="Fetch missing road distances and a 3-day forecast using configured APIs.",
    )
    parser.add_argument(
        "--output", type=Path, help="Write JSON output to this file instead of stdout."
    )
    delivery = parser.add_mutually_exclusive_group()
    delivery.add_argument(
        "--telegram",
        action="store_true",
        help="Send the localized result to TELEGRAM_CHAT_ID using TELEGRAM_BOT_TOKEN.",
    )
    delivery.add_argument(
        "--telegram-preview",
        action="store_true",
        help="Print the localized Telegram message without sending it.",
    )
    parser.add_argument(
        "--language",
        choices=("en", "hi", "mr"),
        help="Telegram message language (defaults to listing.preferred_language, then English).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        raw = json.loads(args.input.read_text(encoding="utf-8"))
        decision_input = DecisionInput.model_validate(raw)
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        print(f"Could not load decision input: {exc}", file=sys.stderr)
        return 2

    warnings: list[str] = []
    sources: list[str] = []
    if args.live_apis:
        try:
            enriched = enrich_with_live_apis(
                decision_input,
                os.getenv("ROUTING_API_KEY", "").strip() or None,
            )
            decision_input = enriched.decision_input
            warnings.extend(enriched.warnings)
            sources.extend(enriched.sources)
        except DataSourceError as exc:
            warnings.append(f"Live data enrichment failed: {exc}")

    result = analyze_listing(decision_input, warnings, sources)
    telegram_text = format_telegram_message(result, decision_input, args.language)
    if args.telegram_preview:
        sys.stdout.write(telegram_text + "\n")
        return 0
    if args.telegram:
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        if not token or not chat_id:
            print(
                "Telegram delivery needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env.",
                file=sys.stderr,
            )
            return 2
        try:
            from httpx import HTTPError

            from notifications.telegram import TelegramSender

            message_id = asyncio.run(TelegramSender(token).send_message(chat_id, telegram_text))
        except ImportError:
            print(
                'Telegram delivery needs httpx; install with: pip install -e ".[telegram]"',
                file=sys.stderr,
            )
            return 2
        except (HTTPError, RuntimeError, ValueError) as exc:
            print(f"Telegram delivery failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        print(f"Telegram message sent to the configured chat (message id: {message_id}).")
    rendered = json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
    if args.output:
        try:
            args.output.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"Could not write output: {exc}", file=sys.stderr)
            return 2
    elif not args.telegram:
        sys.stdout.write(rendered)
    return 0
