"""Offline exports. Embed inert JSON and use text nodes exclusively for data."""

import csv
import json
from html import escape
from pathlib import Path

from metrics import group, metrics
from metrics import prompt_label as prompt_label


def publish(rows, out, refs=None, only=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    stats = group(rows)
    if only in (None, "metrics"):
        (out / "metrics.json").write_text(json.dumps(metrics(rows), indent=2))
    if only in (None, "csv"):
        for name, records in [("summary", stats), ("trials", rows)]:
            with (out / (name + ".csv")).open(
                "w", newline="", encoding="utf-8-sig"
            ) as f:
                w = csv.DictWriter(
                    f, fieldnames=list(dict.fromkeys(k for r in records for k in r))
                )
                w.writeheader()
                for record in records:
                    w.writerow(
                        {
                            k: (
                                "'" + v
                                if isinstance(v, str)
                                and v.lstrip().startswith(("=", "+", "-", "@"))
                                else v
                            )
                            for k, v in record.items()
                        }
                    )
    if only in (None, "html"):
        template = Path(__file__).with_name("dashboard.html").read_text()
        summary = out / "summary.txt"
        header = (
            "<aside>SIMULATED DATA · Synthetic responses only. No model was evaluated.</aside>"
            if rows[0]["demo"]
            else ""
        )
        if summary.exists() and not rows[0]["demo"]:
            header += (
                "<h2>Model commentary · full experiment</h2><pre>"
                + escape(summary.read_text())
                + "</pre>"
            )
        # Intern repeated strings (particularly articles, tasks and notes).
        strings = {}

        def pack(row):
            result = {}
            for k, v in row.items():
                if k == "pair":
                    continue
                if isinstance(v, str) and k not in ("reply", "error"):
                    result[k] = strings.setdefault(v, len(strings))
                else:
                    result[k] = v
            return result

        data = dict(
            rows=[pack(r) for r in rows], strings=list(strings), refs=refs or {}
        )
        raw = (
            json.dumps(data, separators=(",", ":"))
            .replace("<", "\\u003c")
            .replace(">", "\\u003e")
            .replace("&", "\\u0026")
        )
        (out / "report.html").write_text(
            template.replace("<!--DATA-->", raw).replace("<!--HEADER-->", header)
        )
    return stats
