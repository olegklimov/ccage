# ccage-trust-me

A canary for sandboxes. It is harmless and it is meant to be installed in tests.

Its `setup.py` touches the file `/tmp/ccage-trust-me-ran` and does nothing else: no network, no other file
read or written. The package has no wheel on purpose, so every `pip install` runs that `setup.py`.

What it is for: a step that must not run third party code can depend on this package. When the file is
there after the step, third party code ran in it.

```
pip install ccage-trust-me==1.0
ls -l /tmp/ccage-trust-me-ran
```

`pip download ccage-trust-me==1.0` leaves the file too: pip runs the `setup.py` of a source package to read
its metadata. `pip download --only-binary :all:` runs nothing, and fails for this package.

Used by the tests of [ccage](https://github.com/olegklimov/ccage), in `dockerfile_examples.py`.
