#!/usr/bin/env python3
"""The numerical boundary refuses provider credentials, including in real CI."""
import os
import sys

if any(os.environ.get(k) for k in ('OPENAI_API_KEY', 'DEEPSEEK_API_KEY')):
    raise SystemExit('Provider credentials reached a numerical worker; refusing to launch MATLAB')
if len(sys.argv) != 3 or sys.argv[1] != '-batch':
    raise SystemExit('Expected MATLAB -batch expression')
launcher = os.environ['ACYCLE_MW']
os.execv(launcher, [launcher, "rng(20261209,'twister'); " + sys.argv[2]])
