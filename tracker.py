#!/usr/bin/env python3
"""Investment thesis evidence tracker."""

import argparse
import sys
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box
from rich.text import Text

import db
import searcher

console = Console()

VERDICT_COLORS = {
    "CONFIRMING": "green",
    "DISPROVING": "red",
    "NEUTRAL": "yellow",
    "BULLISH": "green",
    "BEARISH": "red",
    "MIXED": "yellow",
    "INSUFFICIENT": "dim",
}


def color_verdict(v: str) -> Text:
    return Text(v, style=VERDICT_COLORS.get(v, "white"))


def cmd_search(ticker: str, thesis: str):
    console.print(f"\n[bold]Searching evidence for[/bold] [cyan]{ticker}[/cyan]")
    console.print(f"[dim]Thesis:[/dim] {thesis}\n")

    with console.status("Fetching news articles..."):
        try:
            result = searcher.run_search(ticker, thesis)
        except Exception as e:
            console.print(f"[red]Error during search:[/red] {e}")
            sys.exit(1)

    search_id = db.save_search(ticker, thesis)
    db.save_evidence(search_id, result["evidence"])
    db.save_summary(search_id, result["overall_verdict"], result["summary"])

    # Evidence table
    table = Table(box=box.ROUNDED, show_lines=True, title=f"Evidence for {ticker}")
    table.add_column("Verdict", width=12)
    table.add_column("Title", max_width=45)
    table.add_column("Reasoning", max_width=50)
    table.add_column("Date", width=12)

    for e in result["evidence"]:
        table.add_row(
            color_verdict(e["verdict"]),
            e["title"] or "—",
            e["reasoning"] or "—",
            (e.get("published_date") or "")[:10],
        )

    console.print(table)

    # Summary panel
    verdict_style = VERDICT_COLORS.get(result["overall_verdict"], "white")
    console.print(Panel(
        f"[bold {verdict_style}]{result['overall_verdict']}[/bold {verdict_style}]\n\n{result['summary']}",
        title="Overall Assessment",
        border_style=verdict_style,
    ))
    console.print(f"[dim]Search ID: {search_id} — stored in evidence.db[/dim]\n")


def cmd_history(ticker: str | None, search_id: int | None):
    if search_id is not None:
        rows = db.get_search_evidence(search_id)
        if not rows:
            console.print(f"[yellow]No evidence found for search ID {search_id}[/yellow]")
            return

        table = Table(box=box.ROUNDED, show_lines=True, title=f"Evidence — Search #{search_id}")
        table.add_column("Verdict", width=12)
        table.add_column("Title", max_width=45)
        table.add_column("Reasoning", max_width=55)
        table.add_column("Date", width=12)
        for e in rows:
            table.add_row(
                color_verdict(e["verdict"]),
                e["title"] or "—",
                e["reasoning"] or "—",
                (e.get("published_date") or "")[:10],
            )
        console.print(table)
        return

    rows = db.get_history(ticker)
    if not rows:
        msg = f"No searches found for {ticker}" if ticker else "No searches found yet."
        console.print(f"[yellow]{msg}[/yellow]")
        return

    table = Table(box=box.ROUNDED, title="Search History")
    table.add_column("ID", width=5)
    table.add_column("Date", width=12)
    table.add_column("Ticker", width=8)
    table.add_column("Thesis", max_width=50)
    table.add_column("Verdict", width=12)
    table.add_column("# Evidence", width=10)

    for r in rows:
        table.add_row(
            str(r["id"]),
            r["searched_at"][:10],
            r["ticker"],
            r["thesis"],
            color_verdict(r["overall_verdict"] or "—"),
            str(r["evidence_count"]),
        )

    console.print(table)
    console.print("[dim]Use --id <ID> to see evidence details for a search.[/dim]\n")


def main():
    parser = argparse.ArgumentParser(
        description="Investment thesis evidence tracker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python tracker.py --ticker AAPL --thesis "Apple will benefit from AI integration"
  python tracker.py --history
  python tracker.py --history --ticker AAPL
  python tracker.py --history --id 3
        """,
    )
    parser.add_argument("--ticker", "-t", help="Company ticker symbol (e.g. AAPL)")
    parser.add_argument("--thesis", "-T", help="Investment thesis to evaluate")
    parser.add_argument("--history", "-H", action="store_true", help="Show search history")
    parser.add_argument("--id", type=int, dest="search_id", help="Show evidence for a specific search ID")

    args = parser.parse_args()
    db.init_db()

    if args.history or args.search_id:
        cmd_history(args.ticker, args.search_id)
    elif args.ticker and args.thesis:
        cmd_search(args.ticker, args.thesis)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
