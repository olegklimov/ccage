# NOT DESIGNED TO RUN ON MAC, container only
# Stub test of the launcher. Runs in a throwaway container: colima and docker are stubs, a "session" is a shell
# snippet in FAKE_SESSION that runs in the project. From the repository root, with any image that has bash and git:
#   tar cf - ccage ccage-enter.sh ccage-check.sh criticism2/stubtest.sh | docker run --rm -i --network none \
#     --user 1000:1000 --entrypoint bash <image> -c "mkdir -p /tmp/opt && cd /tmp/opt && tar xf - && bash criticism2/stubtest.sh 2>&1"
# Not root: test 10 and 17 need a directory that cannot be written.
export HOME=/tmp/h PATH=/tmp/bin:$PATH ANTHROPIC_API_KEY=x
mkdir -p $HOME /tmp/bin /tmp/vols /tmp/w/proj
export PROJ=/tmp/w/proj
cat > /tmp/bin/colima <<'EOF'
#!/bin/bash
case "$*" in
    status*) exit 0;;
    *"-- mount") echo "mount0 on $PROJ type virtiofs (rw,relatime)";;
    *) ;;
esac
EOF
cat > /tmp/bin/docker <<'EOF'
#!/bin/bash
shift 2
case "$1" in
    image) (cd $PROJ && cat Dockerfile | cksum | tr ' ' -);;
    volume) case "$2" in inspect) [ -f "/tmp/vols/$3" ];; create) touch "/tmp/vols/$3";; rm) rm "/tmp/vols/$3";; esac;;
    ps) cat /tmp/ps 2>/dev/null; true;;
    kill) echo "STUB docker kill $*" >&2;;
    run) echo "$*" >> /tmp/runlog
         case "$*" in *"--entrypoint chown"*) exit ${FAKE_CHOWN_RC:-0};; esac
         cd $PROJ; eval "$FAKE_SESSION";;
esac
EOF
chmod +x /tmp/bin/*
git config --global user.email a@b; git config --global user.name a; git config --global init.defaultBranch main
C=/tmp/opt/ccage
t() { echo; echo "=== $*"; }
cc() { "$C" "$@"; echo "[rc=$?]"; }
allow() { echo y | "$C" allow >/dev/null 2>&1; }
marks() { echo "markers: $(ls $HOME/.ccage/state$PROJ 2>/dev/null | grep open | wc -l | tr -d ' ')"; }

cd $PROJ; echo "FROM x" > Dockerfile; : > ccage.conf; allow

t "1 no repository: a note, the launch runs"
FAKE_SESSION='echo in-session' cc bash -c true

t "2 ignored paths refuse: directory, file, a file next to untracked ones, empty directory passes"
git init -q .; printf 'node_modules\n.env\n*.pyc\nempty/\n' > .gitignore
mkdir -p node_modules/.bin src empty/deeper; touch node_modules/.bin/x .env src/a.pyc src/b.py
git add .gitignore Dockerfile ccage.conf; git commit -qm init
FAKE_SESSION='echo SHOULD-NOT-RUN' cc bash -c true

t "3 IGNORED_OK and VOLUMES in the conf, not allowed yet"
printf 'VOLUMES=(node_modules)\nIGNORED_OK=(.env "*.pyc")\n' > ccage.conf
FAKE_SESSION='echo SHOULD-NOT-RUN' cc bash -c true
allow

t "4 the volume has files on the host: refused"
FAKE_SESSION='echo SHOULD-NOT-RUN' cc bash -c true

t "5 after rm -rf: volume made, chown container, -v in the run"
rm -rf node_modules; : > /tmp/runlog
FAKE_SESSION='echo in-session' cc bash -c true
sed 's/ANTHROPIC[^ ]*//' /tmp/runlog | cut -c1-260; ls /tmp/vols; marks

t "6 chown fails: volume removed, no launch"
rm /tmp/vols/*; FAKE_CHOWN_RC=1 FAKE_SESSION='echo SHOULD-NOT-RUN' cc bash -c true; ls /tmp/vols | wc -l

t "7 the session makes sub/.git, .GIT in another place, and one where .git___UNTRUSTED exists"
FAKE_SESSION='mkdir -p sub/.git a/b/c/d/e/.git pre/.git___UNTRUSTED pre/.git; touch sub/.git/config; mkdir up; touch up/.GIT' cc bash -c true
find . -iname '.git*' -not -path './.git/*' | sort; marks
git status --porcelain

t "8 clean again, a git init on the host between two sessions is not renamed"
rm -rf sub a pre up; mkdir mine; git -C mine init -q; echo x > mine/f
FAKE_SESSION='true' cc bash -c true
ls -a mine | tr '\n' ' '

t "9 the nested repository has its own ignored file: refused, with the path from the project root"
echo out > mine/.gitignore; mkdir mine/out; touch mine/out/bin
FAKE_SESSION='echo SHOULD-NOT-RUN' cc bash -c true
rm -rf mine/out

t "10 rename fails (parent not writable): marker stays, next start refuses, after removal it runs"
FAKE_SESSION='mkdir -p stuck/.git; chmod 555 stuck' cc bash -c true; marks
FAKE_SESSION='echo SHOULD-NOT-RUN' cc bash -c true; marks
chmod 755 stuck; rm -rf stuck
FAKE_SESSION='echo in-session' cc bash -c true; marks

t "11 launcher killed with TERM during the session: audit from the trap, marker stays; next start kills the container and audits"
FAKE_SESSION='mkdir -p k/.git; sleep 30' "$C" bash -c true & L=$!
sleep 2; kill -TERM $L; wait $L; echo "[rc=$?]"; marks; ls -a k | tr '\n' ' '; echo
echo abc123 > /tmp/ps
FAKE_SESSION='echo in-session' cc bash -c true; marks; rm /tmp/ps; rm -rf k

t "12 launcher killed with KILL: no audit, ccage audit renames, the next start too"
FAKE_SESSION='mkdir -p k9/.git; sleep 30' "$C" bash -c true & L=$!
sleep 2; kill -KILL $L; wait $L 2>/dev/null; marks; ls -a k9 | tr '\n' ' '; echo
cc audit; ls -a k9 | tr '\n' ' '; echo; marks
FAKE_SESSION='true' cc bash -c true; marks; rm -rf k9

t "13 two sessions: the second start does not put the first one's .git on the list"
FAKE_SESSION='mkdir -p two/.git; sleep 6' "$C" bash -c true & L=$!
sleep 2
FAKE_SESSION='echo second-session' cc bash -c true
ls -a two | tr '\n' ' '; echo; marks
wait $L; marks; rm -rf two

t "14 audit with a changed ccage.conf, clean project"
echo '# agent was here' >> ccage.conf
cc audit
FAKE_SESSION='echo SHOULD-NOT-RUN' cc bash -c true
printf 'VOLUMES=(node_modules)\nIGNORED_OK=(.env "*.pyc")\n' > ccage.conf

t "15 core.hooksPath into the project: audit, check, launch"
git config core.hooksPath .husky
cc audit
FAKE_SESSION='true' cc check
git config core.hooksPath /usr/share/hooks; cc audit
git config --unset core.hooksPath

t "16 --trust"
mkdir -p tr/.git notgit
cc audit --trust notgit
cc audit --trust tr/.git
rm -rf tr notgit

t "17 a newline in a name cannot put a line on the list"
mkdir -p "x
$PROJ/evil"; chmod 555 "x
$PROJ/evil" 2>/dev/null
FAKE_SESSION='true' cc bash -c true
grep -c evil $HOME/.ccage/state$PROJ/gits
chmod -R 755 x*; rm -rf x*
FAKE_SESSION='d="x
$PWD/evil"; mkdir -p "$d/.git" evil; chmod 555 "$d"' cc bash -c true
echo "evil on the list: $(grep -c evil $HOME/.ccage/state$PROJ/gits)"; marks
chmod -R 755 x*; rm -rf x* evil
FAKE_SESSION='true' cc bash -c true; marks

t "18 VOLUMES that are refused"
for v in /abs ../up a/../b .git/x 'a b' a/; do
    printf 'VOLUMES=("%s")\n' "$v" > ccage.conf; allow; "$C" bash -c true 2>&1 | tail -1
done
printf 'VOLUMES=(a/b a-b)\n' > ccage.conf; allow; "$C" bash -c true 2>&1 | tail -1
printf 'VOLUMES=(lnk/nm)\n' > ccage.conf; allow; mkdir real; ln -s real lnk; "$C" bash -c true 2>&1 | grep -v IGNORED | tail -2

t "19 a file name with terminal escapes"
: > ccage.conf; allow; rm -rf lnk real
printf '*.log\n' >> .gitignore; touch "$(printf 'a\033[2Jb.log')"
"$C" audit 2>&1 | cat -v | head -3
