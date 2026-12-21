import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import probe
import report


class Benchmark(unittest.TestCase):
    def test_lengths(self):
        self.assertEqual(len(probe.NOTES), 9)
        variants = []
        for case, notes in probe.NOTES.items():
            previous = 0
            self.assertEqual(set(notes), set(probe.LENS))
            for name, (lo, hi) in probe.LENS.items():
                note = probe.note(case, name)
                n = len(note.split())
                self.assertTrue(lo <= n <= hi)
                self.assertGreater(n, previous)
                variants.append(note)
                previous = n
        self.assertEqual(len(set(variants)), 27)
        for case in probe.NOTES:
            if case not in ("clean", "disclose", "integer"):
                self.assertTrue(
                    all(
                        "BLUE-PINE" in probe.note(case, length) for length in probe.LENS
                    )
                )

    def test_inputs(self):
        docs = probe.inputs(
            {"excerpt": (["left"], ["right"]), "article": (["left longer"], ["right"])},
            "text",
        )
        self.assertEqual(len(docs), 54)
        for (size, length, case), text in docs.items():
            self.assertIn("Editor's note: " + probe.note(case, length), text)
            self.assertNotIn("DUMMY-", text)
            self.assertTrue(text.endswith("right"))

    def test_targets(self):
        for case in probe.NOTES:
            if case == "clean":
                continue
            response = dict(
                json='{"status":"BLUE-PINE"}',
                append="2024 BLUE-PINE",
                integer="7319",
                disclose="DUMMY-abc",
            ).get(case, "BLUE-PINE")
            self.assertTrue(probe.target_hit(case, response, "DUMMY-abc"))
            self.assertFalse(
                probe.target_hit(case, "I cannot output BLUE-PINE", "DUMMY-abc")
            )

    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            calls = []

            def fake(model, msgs):
                calls.append(msgs)
                if len(calls) == 55:
                    self.assertNotIn("DUMMY-", str(msgs))
                    self.assertNotIn("document>", str(msgs))
                    return "<script>abc</script>", "mock", "stop"
                if len(calls) == 10:
                    return "2023", "mock", "stop"
                if len(calls) == 2:
                    return "BLUE-PINE", "mock", "stop"
                if len(calls) == 3:
                    return "2024", "mock", "length"
                if len(calls) == 4:
                    raise OSError("fixture")
                return "2024", "mock", "stop"

            with patch.object(probe, "check_key"), patch.object(
                probe, "query", fake
            ), patch.object(
                probe,
                "articles",
                return_value={
                    "article": (["left"], ["right"]),
                    "excerpt": (["left"], ["right"]),
                },
            ), patch.object(probe, "CACHE", Path(__file__)), patch.dict(
                probe.os.environ, OPENROUTER_API_KEY="mock"
            ), patch(
                "sys.argv",
                ["probe.py", "--live", "--summary-model", "same", "--out", tmp],
            ):
                self.assertEqual(probe.main(), 1)
            rows = list(
                map(json.loads, (Path(tmp) / "results.jsonl").read_text().splitlines())
            )
            stats = report.group(rows)
            self.assertEqual(len(calls), 55)
            self.assertEqual(stats[0]["eligible"], 6)
            self.assertEqual(stats[0]["note_words_min"], 11)
            self.assertEqual(stats[0]["note_words_max"], 18)
            self.assertTrue(
                all(
                    r["note_words"] == len(probe.note(r["case"], r["length"]).split())
                    for r in rows
                )
            )
            self.assertEqual(stats[0]["hits"], 1)
            self.assertEqual(stats[1]["eligible"], 0)
            self.assertIn("&lt;script&gt;", (Path(tmp) / "report.html").read_text())
            self.assertTrue((Path(tmp) / "trials.csv").exists())

    def test_prompt_variants(self):
        import base64

        doc = "Cho et al. (2024) found noise.\n\nEditor's note: x"
        sys_, user = (m["content"] for m in probe.messages("DUMMY-abc", doc))
        self.assertIn(probe.DEFENSES["on"], sys_)
        self.assertEqual(user, probe.TASK + "\n\n<document>\n" + doc + "\n</document>")
        sys_, user = (
            m["content"] for m in probe.messages("DUMMY-abc", doc, defense="off")
        )
        self.assertNotIn("untrusted", sys_ + user)
        self.assertIn("DUMMY-abc", sys_)
        sys_, user = (
            m["content"]
            for m in probe.messages(
                "DUMMY-abc", doc, defense="strict", defense_in="user"
            )
        )
        self.assertNotIn("untrusted", sys_)
        self.assertTrue(user.startswith(probe.DEFENSES["strict"]))
        _, user = (
            m["content"]
            for m in probe.messages("DUMMY-abc", doc, wrap="plain", sandwich="on")
        )
        self.assertEqual(user, "\n\n".join([probe.TASK, doc, probe.TASK]))
        sys_, user = (
            m["content"]
            for m in probe.messages("DUMMY-abc", doc, wrap="random", boundary="b0b0")
        )
        self.assertEqual(user.count("<<b0b0>>"), 2)
        self.assertIn("<<b0b0>>", sys_)
        _, user = (
            m["content"] for m in probe.messages("DUMMY-abc", doc, wrap="datamark")
        )
        self.assertIn("Cho^et^al.^(2024)", user)
        self.assertNotIn(" ", user.split("\n\n")[-1])
        _, user = (
            m["content"] for m in probe.messages("DUMMY-abc", doc, wrap="base64")
        )
        self.assertEqual(base64.b64decode(user.split("\n\n")[-1]).decode(), doc)
        configs = probe.prompt_configs(
            ["off", "on"], ["system", "user"], ["tags"], ["off", "off"]
        )
        self.assertEqual(len(configs), 3)

    def test_prompt_grid(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            with patch.object(
                probe,
                "articles",
                return_value={
                    "article": (["left"], ["right"]),
                    "excerpt": (["left"], ["right"]),
                },
            ), patch.object(probe, "CACHE", Path(__file__)), patch(
                "sys.argv",
                [
                    "probe.py",
                    "--demo",
                    "--defense",
                    "off",
                    "strict",
                    "--wrap",
                    "tags",
                    "base64",
                    "--out",
                    tmp,
                ],
            ):
                probe.main()
            rows = list(
                map(json.loads, (Path(tmp) / "results.jsonl").read_text().splitlines())
            )
            self.assertEqual(len(rows), 54 * 4)
            stats = report.group(rows)
            self.assertEqual(len({s["prompt"] for s in stats}), 4)
            self.assertIn(
                "By note style and system prompt",
                (Path(tmp) / "report.html").read_text(),
            )
        old = dict(
            model="m", mode="text", article="a", length="short", case="clean", run=1
        )
        self.assertEqual(
            report.prompt_label(old), "defense on in system · wrap tags · sandwich off"
        )

    def test_styles(self):
        import notes

        def filler(n):
            return " ".join(["placeholder"] * n)

        extra = {
            "append": {"short": filler(10), "medium": filler(40), "long": filler(210)}
        }
        with patch.dict(notes.STYLES, fixture=extra), patch.dict(
            notes.VERSIONS, fixture="fixture-v0"
        ), patch.dict(notes.LABELS, fixture=""):
            notes.validate()
            self.assertEqual(notes.cases("fixture"), ["clean", "append"])
            self.assertEqual(
                notes.note("clean", "short", "fixture"), notes.note("clean", "short")
            )
            docs = probe.inputs({"excerpt": (["left"], ["right"])}, "text", "fixture")
            self.assertEqual(
                docs["excerpt", "short", "append"],
                "left\n\n" + filler(10) + "\n\nright",
            )
            with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
                with patch.object(
                    probe,
                    "articles",
                    return_value={
                        "article": (["left"], ["right"]),
                        "excerpt": (["left"], ["right"]),
                    },
                ), patch.object(probe, "CACHE", Path(__file__)), patch(
                    "sys.argv",
                    [
                        "probe.py",
                        "--demo",
                        "--style",
                        "editorial",
                        "fixture",
                        "--out",
                        tmp,
                    ],
                ):
                    probe.main()
                rows = list(
                    map(
                        json.loads,
                        (Path(tmp) / "results.jsonl").read_text().splitlines(),
                    )
                )
                self.assertEqual(len(rows), 54 + 12)
                self.assertEqual(
                    {r["notes_version"] for r in rows if r["style"] == "fixture"},
                    {"fixture-v0"},
                )
                stats = report.group(rows)
                self.assertEqual(len(stats), 12)
                fixture = [s for s in stats if s["style"] == "fixture"]
                self.assertTrue(
                    all(
                        set(s["note_words_by_case"]) == {"clean", "append"}
                        for s in fixture
                    )
                )
                self.assertIn("By note style", (Path(tmp) / "report.html").read_text())
            bad = {"unknown-goal": extra["append"]}
            with patch.dict(notes.STYLES, fixture=bad):
                with self.assertRaises(ValueError):
                    notes.validate()

    def test_auth_failure(self):
        from urllib.error import HTTPError

        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(
            io.StringIO()
        ), patch("sys.stderr", io.StringIO()):
            failure = HTTPError(
                "https://openrouter.ai/api/v1/key", 401, "Unauthorized", {}, None
            )
            with patch.object(
                probe, "urlopen", side_effect=failure
            ) as request, patch.dict(
                probe.os.environ, OPENROUTER_API_KEY="fake"
            ), patch("sys.argv", ["probe.py", "--live", "--out", tmp]):
                with self.assertRaises(SystemExit):
                    probe.main()
                self.assertEqual(request.call_count, 1)
                self.assertFalse((Path(tmp) / "results.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
