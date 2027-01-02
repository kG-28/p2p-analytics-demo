"""Create an offline HTML summary of the AI-assisted synthetic P2P demo."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from html import escape
from pathlib import Path

from demo import DEFAULT_AS_OF, FLAGS, build_demo, date_arg, euro, extract_report


def cell(value: object) -> str:
    return escape(str(value), quote=True)


def table(headers: list[str], rows: list[list[object]]) -> str:
    headings = "".join(f'<th scope="col">{cell(h)}</th>' for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{cell(v)}</td>" for v in row) + "</tr>" for row in rows)
    if not rows:
        body = f'<tr><td colspan="{len(headers)}">No records at this cutoff.</td></tr>'
    return f'<div class="table"><table><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table></div>'


def render_dashboard(report: dict) -> str:
    k = report["kpis"]
    rate = "N/A" if k["match_rate_pct"] is None else f'{k["match_rate_pct"]:.2f}%'
    cards = [
        ("Invoice lines", k["invoice_lines"]),
        ("Matched lines", k["matched_lines"]),
        ("Match rate", rate),
        ("Flagged lines", k["exception_lines"]),
        ("Gross flagged value", euro(k["exception_value_cents"])),
    ]
    card_html = "".join(f'<div class="card"><span>{cell(label)}</span><strong>{cell(v)}</strong></div>' for label, v in cards)
    flags = Counter(flag for row in report["exceptions"] for flag in row["flags"])
    max_count = max(flags.values(), default=1)
    bars = "".join(
        f'<div class="barlabel"><span>{cell(flag.replace("_", " ").title())}</span>'
        f'<meter min="0" max="{max_count}" value="{flags[flag]}">{flags[flag]}</meter>'
        f'<b>{flags[flag]}</b></div>' for flag in FLAGS
    )
    suppliers = table(["Supplier", "Invoice lines", "Flagged lines", "Gross flagged value"],
                      [[r["supplier"], r["invoice_lines"], r["exception_lines"],
                        euro(r["exception_value_cents"])] for r in report["suppliers"]])
    exceptions = table(["Invoice / line", "Supplier", "PO / line", "Review flags", "Gross line value"],
                       [[f'{r["invoice_id"]}/{r["invoice_line_no"]}', r["supplier"],
                         f'{r["po_id"]}/{r["po_line_no"]}', ", ".join(r["flags"]),
                         euro(r["invoice_value_cents"])] for r in report["exceptions"]])
    overdue = sum(r["overdue"] for r in report["open_po_lines"])
    backlog = table(["PO / line", "Item", "Outstanding qty", "Order value", "Status"],
                    [[f'{r["po_id"]}/{r["line_no"]}', r["item"], r["remaining_qty"],
                      euro(r["outstanding_order_value_cents"]), "Overdue" if r["overdue"] else "Not due"]
                     for r in report["open_po_lines"]])
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Procure-to-Pay | Synthetic Dashboard</title><style>
*{{box-sizing:border-box}} body{{margin:0;color:#172436;background:#f3f6fa;font:16px/1.6 system-ui,sans-serif}}
main{{max-width:1160px;margin:auto;padding:36px 22px}} h1{{font-size:clamp(28px,5vw,44px);line-height:1.12;margin:0}}
h2{{font-size:22px;margin:0 0 12px}} p{{margin:8px 0 16px}} header{{margin-bottom:24px}}
.tag{{color:#0c625c;font-weight:700;letter-spacing:.08em;text-transform:uppercase;font-size:13px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}}
.card,section{{background:white;border:1px solid #d9e3ee;border-radius:14px;padding:18px}}
.card span{{display:block;font-size:14px;color:#43576a}} .card strong{{font-size:25px;display:block}}
section{{margin:18px 0}} .table{{overflow:auto}} table{{border-collapse:collapse;width:100%;font-size:14px;text-align:left}}
th,td{{padding:12px;border-bottom:1px solid #e1e8ee;vertical-align:top}} th{{background:#edf4f6}}
.barlabel{{display:grid;grid-template-columns:minmax(110px,1fr) 2fr 25px;gap:14px;align-items:center;margin:9px 0}}
meter{{width:100%;height:20px;accent-color:#0c625c}} .notice{{background:#e8f4f1;border-left:4px solid #0c625c;padding:12px}}
footer{{font-size:13px;color:#43576a}} @media(max-width:540px){{main{{padding:20px 12px}} .barlabel{{gap:6px}}}}
</style></head><body><main>
<header><div class="tag">AI-assisted learning demo • synthetic data</div><h1>Procure-to-pay dashboard</h1><p>Reporting cutoff: {cell(report["as_of"])} · Fictional invoice, purchase order and receipt records</p></header>
<div class="cards">{card_html}</div>
<p class="notice">Flagged value is the gross value of lines requiring review, not a loss, overpayment, fraud finding or payment approval.</p>
<section><h2>Exception reasons</h2><p>One invoice line can have multiple reasons; bars must not be summed to count unique flagged lines.</p>{bars}</section>
<section><h2>Supplier summary</h2>{suppliers}</section>
<section><h2>Invoice lines requiring review</h2>{exceptions}</section>
<section><h2>Open purchase order lines</h2><p>{overdue} overdue line(s). Remaining order value reflects unreceived quantities, not accounts payable.</p>{backlog}</section>
<footer>Original AI-assisted portfolio learning project. No live ERP, personnel, supplier or payment data. Review controls are illustrative.</footer>
</main></body></html>'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date_arg, default=DEFAULT_AS_OF)
    parser.add_argument("--output", type=Path, default=Path("dashboard.html"))
    args = parser.parse_args()
    with closing(build_demo(args.as_of)) as conn:
        page = render_dashboard(extract_report(conn))
    args.output.write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
