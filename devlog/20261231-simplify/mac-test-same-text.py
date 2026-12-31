#!/usr/bin/env python3
"""The split moved text, it must not change it: the prompts, the VM scripts and the limits of the modules
are compared with ccage.py as it was before the split.

  git show f2edc1c:ccage.py > /tmp/ccage-venv/ccage_old.py      (or the last commit that has ccage.py)
  python3 devlog/20261231-simplify/mac-test-same-text.py /tmp/ccage-venv/ccage_old.py
"""
import importlib.util, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import ccage_base, ccage_cli, ccage_image, ccage_pull, ccage_review, ccage_vm_ops

spec = importlib.util.spec_from_file_location('ccage_old', sys.argv[1])
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)

WHERE = {
    ccage_base: 'HOME DOCKERFILE HOSTS MAX_PATH MAX_FILE MAX_FILES MAX_TOTAL PULL_TIMEOUT ASK_ABOVE NO_REVIEW_ABOVE',
    ccage_vm_ops: 'VM_MOUNT VM_LIST VM_GET VM_PUT VM_CLEAN VM_FORGET VM_HOST VM_WALL VM_REFUSED',
    ccage_pull: 'IMAGES',
    ccage_review: 'MODEL PROMPT',
    ccage_image: 'WRITE WRITE_MODEL WRITE_AGENT',
    ccage_cli: 'ENTER __doc__',
}
wrong = [n for m, names in WHERE.items() for n in names.split() if getattr(m, n) != getattr(old, n)]
print('differ: %s' % ' '.join(wrong) if wrong else 'the same: %d constants' % sum(len(v.split()) for v in WHERE.values()))
sys.exit(1 if wrong else 0)
