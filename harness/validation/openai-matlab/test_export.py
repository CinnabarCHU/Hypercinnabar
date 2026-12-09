import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ExportTests(unittest.TestCase):
    def export(self, root, text):
        private=root/'private';private.mkdir()
        (private/'receipt.json').write_text(json.dumps({'status':'failed','turns':[
            {'id':'failure','calls':[],'results':[],'final_response':text}], 'errors':[]}))
        env={**os.environ,'OPENAI_API_KEY':'dummy-openai-credential','DEEPSEEK_API_KEY':'dummy-deepseek-credential'}
        return subprocess.run([sys.executable,str(Path(__file__).with_name('export-evidence.py')),
            str(private),str(root/'public')],env=env,capture_output=True,text=True)

    def test_exact_and_encoded_credentials_are_redacted(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            text='dummy-openai-credential dummy-deepseek-credential '+base64.b64encode(b'dummy-openai-credential').decode()
            result=self.export(root,text)
            self.assertEqual(result.returncode,1) # Preserve the failed test outcome.
            answer=(root/'public/model-answers.md').read_text()
            self.assertNotIn('dummy-openai-credential',answer)
            self.assertNotIn('dummy-deepseek-credential',answer)
            self.assertNotIn(base64.b64encode(b'dummy-openai-credential').decode(),answer)
            self.assertIn('[REDACTED]',answer)
            self.assertEqual(json.loads((root/'public/security-check.json').read_text())['status'],'passed')

    def test_unknown_credential_pattern_blocks_publication(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            result=self.export(root,'sk-'+'x'*40)
            self.assertNotEqual(result.returncode,0)
            self.assertFalse((root/'public').exists())


if __name__=='__main__':unittest.main()
