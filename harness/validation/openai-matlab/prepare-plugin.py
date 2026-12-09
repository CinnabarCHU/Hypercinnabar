"""Extract and patch only the verified plugin into a new test directory."""
import argparse
import hashlib
from pathlib import Path
import tarfile

parser = argparse.ArgumentParser()
parser.add_argument('--addon', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
archive = args.addon.resolve() / 'runtime/packages/dsh-acycle-0.7.2.tgz'
expected = 'ce597b8a3e0eb8b22f06d1abc1a590f09e31a5987ad612d053c7ea8571c8ece4'
with tarfile.open(archive) as bundle:
    original_bytes = bundle.extractfile('package/index.mjs').read()
    if hashlib.sha256(original_bytes).hexdigest() != expected:
        raise SystemExit('This test patch requires the verified Light 0.7.2-3 plugin. No files changed.')
    args.output.mkdir(parents=True, exist_ok=False)
    bundle.extractall(args.output, filter='data')
entry = args.output / 'package/index.mjs'
original = original_bytes.decode()
old = 'const secrets = [...new Set([process.env.DEEPSEEK_API_KEY, environment.DEEPSEEK_API_KEY].filter(Boolean))]'
new = 'const secrets = [...new Set([process.env.DEEPSEEK_API_KEY, environment.DEEPSEEK_API_KEY, process.env.OPENAI_API_KEY, environment.OPENAI_API_KEY].filter(Boolean))]'
assert original.count(old) == 1
patched = original.replace(old, new).replace(
    'delete childEnvironment.DEEPSEEK_API_KEY',
    'delete childEnvironment.DEEPSEEK_API_KEY\n    delete childEnvironment.OPENAI_API_KEY')
assert hashlib.sha256(patched.encode()).hexdigest() == 'df4194f1d7dd568e546c3e7a18e841274ec4748e646af7e5d2ba4e8f8aab3231'
entry.write_text(patched)
print(entry.resolve())
