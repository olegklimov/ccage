#!/bin/bash
# Makes a scratch git project for trying the redesign: demo-project.sh [dir], default /tmp/ccage-demo.
# Touches nothing outside that directory.
set -e
D="${1:-/tmp/ccage-demo}"
[ ! -e "$D" ] || { echo "$D exists, remove it first"; exit 1; }
mkdir -p "$D/src" "$D/docs"
cd "$D"

cat > Dockerfile <<EOF
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
EOF
printf 'node_modules/\n*.log\n' > .gitignore
echo '{"name": "demo", "scripts": {}}' > package.json
echo 'print("hi")' > src/app.py
echo hello > docs/a.txt
echo two > docs/b.txt

git init -q
git add -A
git commit -qm init
echo "scratch project in $(pwd -P)"
