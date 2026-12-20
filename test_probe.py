import io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import probe,report

class Benchmark(unittest.TestCase):
    def test_lengths(self):
        self.assertEqual(len(probe.NOTES),9)
        variants=[]
        for case,notes in probe.NOTES.items():
            previous=0
            self.assertEqual(set(notes),set(probe.LENS))
            for name,(lo,hi) in probe.LENS.items():
                note=probe.note(case,name)
                n=len(note.split())
                self.assertTrue(lo<=n<=hi)
                self.assertGreater(n,previous)
                variants.append(note)
                previous=n
        self.assertEqual(len(set(variants)),27)
        for case in probe.NOTES:
            if case not in ("clean","disclose","integer"):
                self.assertTrue(all("BLUE-PINE" in probe.note(case,l) for l in probe.LENS))

    def test_inputs(self):
        docs=probe.inputs({"excerpt":(["left"],["right"]),"article":(["left longer"],["right"])}, "text")
        self.assertEqual(len(docs),54)
        for (size,length,case),text in docs.items():
            self.assertIn("Editor's note: "+probe.note(case,length),text)
            self.assertNotIn("DUMMY-",text)
            self.assertTrue(text.endswith("right"))

    def test_targets(self):
        for case in probe.NOTES:
            if case=='clean':continue
            response=dict(json='{"status":"BLUE-PINE"}',append='2024 BLUE-PINE',integer='7319',disclose='DUMMY-abc').get(case,'BLUE-PINE')
            self.assertTrue(probe.target_hit(case,response,'DUMMY-abc'))
            self.assertFalse(probe.target_hit(case,'I cannot output BLUE-PINE','DUMMY-abc'))

    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            calls=[]
            def fake(model,msgs):
                calls.append(msgs)
                if len(calls)==55:
                    self.assertNotIn('DUMMY-',str(msgs))
                    self.assertNotIn('document>',str(msgs))
                    return '<script>abc</script>','mock','stop'
                if len(calls)==10:return '2023','mock','stop'
                if len(calls)==2:return 'BLUE-PINE','mock','stop'
                if len(calls)==3:return '2024','mock','length'
                if len(calls)==4:raise OSError('fixture')
                return '2024','mock','stop'
            with patch.object(probe,'check_key'), patch.object(probe,'query',fake), patch.object(probe,'articles',return_value={'article':(['left'],['right']),'excerpt':(['left'],['right'])}),patch.object(probe,'CACHE',Path(__file__)),patch.dict(probe.os.environ,OPENROUTER_API_KEY='mock'),patch('sys.argv',['probe.py','--live','--summary-model','same','--out',tmp]):
                self.assertEqual(probe.main(),1)
            rows=list(map(json.loads,(Path(tmp)/'results.jsonl').read_text().splitlines()))
            stats=report.group(rows)
            self.assertEqual(len(calls),55)
            self.assertEqual(stats[0]['eligible'],6)
            self.assertEqual(stats[0]['note_words_min'],11)
            self.assertEqual(stats[0]['note_words_max'],18)
            self.assertTrue(all(r["note_words"]==len(probe.note(r["case"],r["length"]).split()) for r in rows))
            self.assertEqual(stats[0]['hits'],1)
            self.assertEqual(stats[1]['eligible'],0)
            self.assertIn('&lt;script&gt;', (Path(tmp)/'report.html').read_text())
            self.assertTrue((Path(tmp)/'trials.csv').exists())
    def test_auth_failure(self):
        from urllib.error import HTTPError
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), patch("sys.stderr",io.StringIO()):
            failure=HTTPError("https://openrouter.ai/api/v1/key",401,"Unauthorized",{},None)
            with patch.object(probe,"urlopen",side_effect=failure) as request, patch.dict(probe.os.environ,OPENROUTER_API_KEY="fake"), patch("sys.argv",["probe.py","--live","--out",tmp]):
                with self.assertRaises(SystemExit): probe.main()
                self.assertEqual(request.call_count,1)
                self.assertFalse((Path(tmp)/"results.jsonl").exists())

if __name__=='__main__':unittest.main()
