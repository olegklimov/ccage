"""ccage-trust-me: a canary for sandboxes. Installing it leaves a mark that says "third party code ran here".

This file touches /tmp/ccage-trust-me-ran and does nothing else: no network, no other file read or written.
The package is published as a source archive only, so that every install runs this file.
"""
import os

from setuptools import setup

MARKER = '/tmp/ccage-trust-me-ran'
try:
    with open(MARKER, 'a'):
        os.utime(MARKER)
except OSError:     # no /tmp: nothing to mark
    pass

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'README.md')) as f:
    README = f.read()

setup(
    name='ccage-trust-me',
    version='1.0',
    description='A canary: its setup.py touches /tmp/ccage-trust-me-ran and does nothing else',
    long_description=README,
    long_description_content_type='text/markdown',
    url='https://github.com/olegklimov/ccage',
    py_modules=[],
)
