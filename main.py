import argparse
import json
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def cmd_monitor(_args: argparse.Namespace) -> None:
    from agents.monitor_agent import MonitorAgent

    MonitorAgent().run_loop()


def cmd_scan(_args: argparse.Namespace) -> None:
    from agents.monitor_agent import MonitorAgent

    report = MonitorAgent().run_once()
    print(f"\nPools scanned   : {report['pools_scanned']}")
    print(f"Candidates      : {report['candidates_assessed']}")
    print(f"Alerts sent     : {report['alerts_sent']}")
    print(f"\nTop opportunities ({len(report['top_opportunities'])}):")
    for i, opp in enumerate(report["top_opportunities"], 1):
        print(
            f"  {i:2}. {opp['project']:<20} {opp['chain']:<10} "
            f"APY={opp['apy']:.2f}%  risk={opp['risk_score']}  "
            f"TVL=${opp['tvlUsd']:>14,.0f}  [{opp['symbol']}]"
        )


def cmd_portfolio(_args: argparse.Namespace) -> None:
    from data.portfolio import get_all

    positions = get_all()
    if not positions:
        print("No positions in portfolio.")
        return

    total = sum(p.get("amount_usd", 0) for p in positions)
    print(f"\nPortfolio ({len(positions)} position{'s' if len(positions) != 1 else ''})  —  Total: ${total:,.0f}\n")
    for p in positions:
        print(
            f"  {p['project']:<20} {p['chain']:<10} {p['symbol']:<15} "
            f"${p['amount_usd']:>12,.0f}  APY={p['entry_apy']:.2f}%  since {p['entry_date']}"
        )
        print(f"    pool_id: {p['pool_id']}")


def cmd_add_position(_args: argparse.Namespace) -> None:
    from data.portfolio import add_position

    print("=== Add Portfolio Position ===")
    pool_id = input("Pool ID (from DefiLlama): ").strip()
    project = input("Project name           : ").strip()
    chain = input("Chain                  : ").strip()
    symbol = input("Symbol / pair          : ").strip()

    try:
        amount_usd = float(input("Amount (USD)           : ").replace(",", ""))
        entry_apy = float(input("Current APY (%)        : "))
    except ValueError:
        print("Invalid number. Aborting.")
        sys.exit(1)

    pos = add_position(pool_id, project, chain, symbol, amount_usd, entry_apy)
    print(f"\nAdded: {json.dumps(pos, indent=2, default=str)}")


def cmd_remove_position(_args: argparse.Namespace) -> None:
    from data.portfolio import remove_position

    pool_id = input("Pool ID to remove: ").strip()
    removed = remove_position(pool_id)
    if removed:
        print(f"Removed position with pool_id={pool_id}")
    else:
        print(f"No position found with pool_id={pool_id}")
        sys.exit(1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="defi-monitor",
        description="DeFi Yield Farming Monitor powered by DefiLlama + Claude",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("monitor", help="Start continuous monitoring loop")
    sub.add_parser("scan", help="Run a single scan and print results")
    sub.add_parser("portfolio", help="Show current portfolio positions")
    sub.add_parser("add-position", help="Interactively add a portfolio position")
    sub.add_parser("remove-position", help="Remove a portfolio position by pool ID")

    return parser


COMMANDS = {
    "monitor": cmd_monitor,
    "scan": cmd_scan,
    "portfolio": cmd_portfolio,
    "add-position": cmd_add_position,
    "remove-position": cmd_remove_position,
}


if __name__ == "__main__":
    parser = build_parser()
    args = parser.parse_args()
    COMMANDS[args.command](args)
