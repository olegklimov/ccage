# Runs inside the container: ccage bash -s < try1-inside.sh
# Probes the overlay and .git, then makes one change of every kind.
echo "--- who and where: $(id -u):$(id -g) in $PWD"
grep -E ' /workspace' /proc/self/mountinfo | awk '{print "mount:", $5, $6, $(NF-2)}'

echo "--- git with a .git that cannot be written"
git status --short && echo "git status: ok"
git log --oneline | head -3
touch .git/x 2>&1 | head -1
mkdir .GIT 2>&1 | head -1

echo "--- changes"
echo 'print("changed in the container")' > src/app.py          # edit, text
echo 'new file' > src/new.txt                                   # new, text
printf '\x89PNG\r\n\x1a\n rest of a png' > logo.png            # image
printf 'MZ\x00\x01\x02 binary' > tool.bin                       # neither
mkdir -p node_modules/pkg && echo ignored > node_modules/pkg/i.js
echo ignored > build.log
ln -s /etc/passwd link-out                                      # symlink, never taken
rm -rf docs && mkdir docs && echo three > docs/c.txt            # a.txt and b.txt are gone, c.txt is new
rm package.json                                                 # plain deletion
chmod +x src/new.txt
ls -la
