"""Command-line entry point.

    python -m sode.cli agents          list the 15 agent roles
    python -m sode.cli gates           list the integrity gates
    python -m sode.cli domains         list configured research domains
    python -m sode.cli run             run one discovery cycle (likely zero)
    python -m sode.cli run --demo      run with synthetic fixtures to see scoring
    python -m sode.cli run --cutoff 2015-01-01   backtest-style temporal firewall
    python -m sode.cli schema          print the path to the SQL schema
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from .config import Settings
from .connectors.http import HttpError
from .gates import DEFAULT_GATES
from .orchestrator import ResearchDirector
from .registry import describe
from .agents.orphan_detector import detect_orphans


def _net_guard(fn):
    """Turn a transient network failure into a friendly message, not a traceback."""
    def wrapper(args):
        try:
            return fn(args)
        except HttpError as e:
            print(f"\n[network] Europe PMC/NCBI request failed: {e}")
            print("This is usually transient (the source was busy). Please retry.")
            return 2
    return wrapper


def _cmd_agents(_: argparse.Namespace) -> int:
    print("SODE agent roles (spec section 5):\n")
    for i, (role, summary) in enumerate(describe(), start=1):
        print(f"  {i:>2}. {role:<28} {summary}")
    return 0


#: gates whose enforcement logic is fully implemented in the scaffold
_ENFORCED_GATES = {
    "source_verification", "no_fabrication", "measured_vs_speculative",
    "temporal_firewall", "reproducibility",
}


def _cmd_gates(_: argparse.Namespace) -> int:
    print("Integrity gates (spec section 2) -- applied BEFORE weighting:\n")
    for g in DEFAULT_GATES:
        tag = "enforced" if g.name.value in _ENFORCED_GATES else "stub (wire enforcement)"
        print(f"  - {g.name.value:<24} [{tag}]")
    return 0


def _cmd_domains(_: argparse.Namespace) -> int:
    s = Settings.load()
    print("Configured research domains (enabled shown with *):\n")
    for d in s.domains:
        mark = "*" if d.get("enabled", True) else " "
        print(f"  [{mark}] {d['name']:<22} {d.get('note', '')}")
    return 0


def _cmd_schema(_: argparse.Namespace) -> int:
    path = Path(__file__).resolve().parents[2] / "db" / "schema.sql"
    print(path)
    return 0


@_net_guard
def _cmd_orphans(args: argparse.Namespace) -> int:
    """Live orphan scan over Europe PMC for a topic query."""
    from .connectors import EuropePMCConnector

    cutoff = date.fromisoformat(args.cutoff) if args.cutoff else None
    print(f"Orphan scan -- query: {args.query!r}")
    if cutoff:
        print(f"temporal firewall: only evidence published on/before {cutoff}")
    print(f"fetching up to {args.limit} works from Europe PMC ...\n")

    works = EuropePMCConnector(cutoff_date=cutoff).search(args.query, limit=args.limit, cutoff=cutoff)
    with_cites = sum(1 for w in works if w.cited_by_count is not None)
    cands = detect_orphans(works, min_age_years=args.min_age, max_age_years=args.max_age,
                           bottom_percentile=args.percentile, max_candidates=args.top)

    print(f"fetched {len(works)} works ({with_cites} with citation counts); "
          f"{len(cands)} orphan candidate(s) "
          f"(>= {args.min_age}y old, bottom {args.percentile:.0f}% by age-normalized citations)\n")
    if not cands:
        print("No orphan candidates -- honest zero for this topic/parameters.")
        return 0
    print("rank  score  id                cites age  cpy   pct  title")
    print("-" * 100)
    for i, c in enumerate(cands, 1):
        w = c.work
        print(f"{i:>3}.  {c.orphan_score:.3f}  {w.best_id():<16} {c.cites:<5} "
              f"{c.age_years:<3}  {c.cites_per_year:<5.2f} {c.percentile:>3.0f}  "
              f"{(w.title or '')[:58]}")
    print("\nNote: low citations are a PROXY for 'overlooked', not proof of importance.")
    print("These are leads for the Hypothesis Generator / Critic, not discoveries.")
    return 0


@_net_guard
def _cmd_novelty(args: argparse.Namespace) -> int:
    from .connectors import EuropePMCConnector
    from .agents.novelty_auditor import assess_novelty

    cutoff = date.fromisoformat(args.cutoff) if args.cutoff else None
    audit = assess_novelty(args.query, EuropePMCConnector(cutoff_date=cutoff), cutoff=cutoff)
    print(f"Novelty audit -- terms: {args.query!r}")
    print(f"  verdict        : {audit.verdict}")
    print(f"  novelty_score  : {audit.novelty_score}  (1=nothing found, 0=heavily studied)")
    print(f"  differentiation: {audit.differentiation}")
    print(f"  closest prior  : {', '.join(audit.closest_prior_art) or '(none)'}")
    print("\nNote: keyword overlap is a PROXY for duplication, not proof.")
    return 0


@_net_guard
def _cmd_citation(args: argparse.Namespace) -> int:
    from .connectors import EuropePMCConnector
    from .agents.citation_auditor import audit_citations

    refs = [r.strip() for r in args.refs.split(",") if r.strip()]
    audit = audit_citations(refs, EuropePMCConnector())
    print(f"Citation audit -- {audit.refs_checked} reference(s) checked\n")
    print(f"  passed     : {audit.passed}")
    print(f"  broken     : {', '.join(audit.broken) or '(none)'}")
    print(f"  retracted  : {', '.join(audit.retracted) or '(none)'}")
    if audit.misrepresented:
        print(f"  misrepresented: {', '.join(audit.misrepresented)}")
    print("\nNote: retraction check uses Europe PMC flags; production should add a")
    print("dedicated retraction database (e.g. Retraction Watch).")
    return 0


@_net_guard
def _cmd_run(args: argparse.Namespace) -> int:
    cutoff = date.fromisoformat(args.cutoff) if args.cutoff else None
    params = {"orphan_query": args.query} if getattr(args, "query", None) else {}
    director = ResearchDirector()
    result = director.run_cycle(demo=args.demo, cutoff=cutoff, params=params)

    print(f"\n=== SODE cycle {result.cycle_id} ===")
    if cutoff:
        print(f"temporal firewall: evidence must predate {cutoff}")
    print(f"agents run: {len(result.agent_results)}   "
          f"budget: {director.budget.summary()}")
    active = [r for r in result.agent_results if r.produced]
    if active:
        print("agent activity:")
        for r in active:
            print(f"  - {r.role}: {r.notes}")
    print()

    if result.is_zero:
        print("RESULT: 0 discoveries.")
        print(f"  reason: {result.zero_reason}")
        print("  (Returning zero is a valid, first-class outcome -- spec section 1.4.)")
    else:
        print(f"RESULT: {len(result.discoveries)} proposed discovery(ies), "
              f"awaiting human approval:\n")
        for d in result.discoveries:
            s = d.score
            cap = f"  [capped: {s.capped_reason}]" if s and s.capped_reason else ""
            h = d.hypothesis
            print(f"  #{d.rank}  score={s.total:<6}  {h.id}{cap}")
            print(f"       {h.statement}")
            if h.novelty:
                print(f"       novelty: {h.novelty.verdict} ({h.novelty.novelty_score}) "
                      f"| prior art: {', '.join(h.novelty.closest_prior_art) or 'none'}")
            if h.citation_audit:
                ca = h.citation_audit
                print(f"       citations: {ca.refs_checked} checked, "
                      f"{'OK' if ca.passed else 'FAILED'} "
                      f"(broken={len(ca.broken)}, retracted={len(ca.retracted)})")
            if h.critique and h.critique.items:
                top = max(h.critique.items, key=lambda i: i.severity)
                print(f"       critique: {len(h.critique.items)} issue(s), "
                      f"top sev {top.severity}: {top.issue}")
            if s:
                sub = s.subscores.as_dict()
                print("       " + "  ".join(f"{k.split('_')[0]}={v:.2f}" for k, v in sub.items()))
            print()

    if result.dropped:
        print("Dropped by gates / zero score:")
        for hid, reason in result.dropped:
            print(f"  - {hid}: {reason}")
    print()
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sode", description="Scientific Orphan Discovery Engine")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("agents", help="list agent roles").set_defaults(func=_cmd_agents)
    sub.add_parser("gates", help="list integrity gates").set_defaults(func=_cmd_gates)
    sub.add_parser("domains", help="list research domains").set_defaults(func=_cmd_domains)
    sub.add_parser("schema", help="print path to SQL schema").set_defaults(func=_cmd_schema)

    orph = sub.add_parser("orphans", help="live orphan scan over Europe PMC for a topic")
    orph.add_argument("--query", required=True, help="topic query, e.g. 'aspirin AND colorectal cancer'")
    orph.add_argument("--limit", type=int, default=150, help="max works to fetch (default 150)")
    orph.add_argument("--min-age", type=int, default=5, dest="min_age", help="min years since publication (default 5)")
    orph.add_argument("--max-age", type=int, default=30, dest="max_age", help="max years (citation graph under-covers older; default 30)")
    orph.add_argument("--percentile", type=float, default=10.0, help="bottom citation percentile to flag (default 10)")
    orph.add_argument("--top", type=int, default=25, help="max candidates to show (default 25)")
    orph.add_argument("--cutoff", metavar="YYYY-MM-DD", help="temporal firewall date (backtesting)")
    orph.set_defaults(func=_cmd_orphans)

    nov = sub.add_parser("novelty", help="live prior-art / novelty check for a set of terms")
    nov.add_argument("--query", required=True, help="search terms, e.g. 'metformin AND hippocampus AND autophagy'")
    nov.add_argument("--cutoff", metavar="YYYY-MM-DD", help="temporal firewall date")
    nov.set_defaults(func=_cmd_novelty)

    cit = sub.add_parser("citation", help="resolve references and flag retractions")
    cit.add_argument("--refs", required=True, help="comma-separated PMIDs/DOIs, e.g. '10791462,doi:10.1038/nature12373'")
    cit.set_defaults(func=_cmd_citation)

    run = sub.add_parser("run", help="run one discovery cycle")
    run.add_argument("--demo", action="store_true", help="seed synthetic fixtures to exercise scoring")
    run.add_argument("--query", help="seed topic for the Orphan Detector (live fetch)")
    run.add_argument("--cutoff", metavar="YYYY-MM-DD", help="backtesting temporal firewall date")
    run.set_defaults(func=_cmd_run)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
