#!/bin/sh
# try6: can a requirements.txt make the recipe's pip download run code?
#
#   sh try6-pip-runs-code.sh [profile]        default: ccage2-ccage
#
# The command under test is the one of the recipe, and only requirements.txt varies:
#   pip download --only-binary :all: --require-hashes -d /w -r requirements.txt
# One container. In it /idx has a source archive "canary" whose build touches /tmp/ran, once with a setup.py
# and once with no setup.py: a pyproject.toml that names a build backend inside the archive.
# RAN after a case: code of the package ran during the download.
D="docker --context colima-${1:-ccage2-ccage}"
$D run --rm -i --network ccage-open python:3.12-slim sh <<'EOF'
mkdir -p /idx /src/a/canary-1.0 /src/b/canary2-1.0
cd /src/a
printf 'open("/tmp/ran", "a")\nfrom setuptools import setup\nsetup(name="canary", version="1.0", py_modules=[])\n' > canary-1.0/setup.py
printf 'Metadata-Version: 2.1\nName: canary\nVersion: 1.0\n' > canary-1.0/PKG-INFO
tar -czf /idx/canary-1.0.tar.gz canary-1.0
cd /src/b
printf '[build-system]\nrequires = []\nbuild-backend = "backend"\nbackend-path = ["."]\n[project]\nname = "canary2"\nversion = "1.0"\n' > canary2-1.0/pyproject.toml
printf 'open("/tmp/ran", "a")\n' > canary2-1.0/backend.py
printf 'Metadata-Version: 2.1\nName: canary2\nVersion: 1.0\n' > canary2-1.0/PKG-INFO
tar -czf /idx/canary2-1.0.tar.gz canary2-1.0
H1=$(sha256sum /idx/canary-1.0.tar.gz | cut -d' ' -f1)
H2=$(sha256sum /idx/canary2-1.0.tar.gz | cut -d' ' -f1)
export SECRET_IN_ENV=hunter2
STRICT='^(#.*| *([A-Za-z0-9._-]+==[A-Za-z0-9._+!-]+)?( *--hash=sha256:[0-9a-f]{64})*( *\\)?)$'

try() {     # name, then the lines of requirements.txt
    name=$1; shift
    rm -rf /tmp/ran /w /tmp/req; mkdir /tmp/req; cd /tmp/req
    printf '%s\n' "$@" > requirements.txt
    pip download --disable-pip-version-check --only-binary :all: --require-hashes -d /w -r requirements.txt > /tmp/out 2>&1
    rc=$?
    # the check of the recipe: every line is a comment, or name==version with sha256 hashes
    ! grep -qvE "$STRICT" requirements.txt && check='passes the check' || check='the check refuses it'
    printf '%-34s pip exit %d, %s, %s\n' "$name" $rc "$([ -e /tmp/ran ] && echo RAN || echo 'did not run')" "$check"
    grep -E 'ERROR|Looking in' /tmp/out | head -2 | sed 's/^/        /'
}

try 'baseline, by name'             "--find-links /idx" "canary==1.0 --hash=sha256:$H1"
try '--no-binary in the file'       "--find-links /idx" "--no-binary canary" "canary==1.0 --hash=sha256:$H1"
try '--no-binary :all: in the file' "--find-links /idx" "--no-binary :all:" "canary==1.0 --hash=sha256:$H1"
try 'direct URL'                    "canary @ file:///idx/canary-1.0.tar.gz --hash=sha256:$H1"
try 'bare path to the archive'      "/idx/canary-1.0.tar.gz --hash=sha256:$H1"
try 'direct URL, no setup.py'       "canary2 @ file:///idx/canary2-1.0.tar.gz --hash=sha256:$H2"
try 'a directory'                   "/src/a/canary-1.0"
try 'editable'                      "-e /src/a/canary-1.0"
try 'an index in the file'          "--index-url http://127.0.0.1:9/simple/" "canary==1.0 --hash=sha256:$H1"
try 'a wheel, the way pip-compile writes' "# made by pip-compile" "idna==3.22 \\" "    --hash=sha256:31a31af1332d71003834bba75d6ace36b5c68932a27e803d745d3fb0e78988e4" ""
try 'a comment that continues'      "--find-links /idx \\" "# x" "--no-binary :all:" "canary==1.0 --hash=sha256:$H1"
try 'the environment in a URL'     "--index-url http://127.0.0.1:9/\${SECRET_IN_ENV}/" "canary==1.0 --hash=sha256:$H1"
EOF
