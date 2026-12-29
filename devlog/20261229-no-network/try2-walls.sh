#!/bin/sh
# Runs inside a ccage container and probes the network: try2-walls.sh closed|open
# From a project whose image has curl:
#   ccage --name nettest bash < ~/ccage/devlog/20261229-no-network/try2-walls.sh              (expects closed)
#   ccage --network --name nettest bash -s open < ~/ccage/devlog/20261229-no-network/try2-walls.sh
# Writes no files. Makes one real call to the API through the proxy, when a credential is there.
MODE="${1:-closed}"
BAD=0
case "$ANTHROPIC_API_KEY$CLAUDE_CODE_OAUTH_TOKEN" in sk-ant-ccage-*) echo "ok   the credential in the container is the proxy token" ;;
    "") echo "note no credential in the container" ;;
    *) echo "BAD  the container has a real credential"; BAD=1 ;; esac
echo "     ANTHROPIC_BASE_URL=$ANTHROPIC_BASE_URL"
MAC="${ANTHROPIC_BASE_URL#http://}"; PORT="${MAC#*:}"; MAC="${MAC%:*}"

# probe NAME closed-expectation open-expectation curl-arguments...   (expectations: reach, fail or any)
probe() {
    name="$1"; [ "$MODE" = closed ] && want="$2" || want="$3"; shift 3
    code=$(curl -s -o /dev/null -m 6 -w '%{http_code}' "$@" 2>/dev/null); [ "$code" != 000 ] && got=reach || got=fail
    [ "$want" != any ] || { echo "     $name: $got ($code), not checked in this mode"; return; }
    [ "$got" = "$want" ] && r="ok  " || { r="BAD "; BAD=1; }
    echo "$r $name: $got ($code), expected $want"
}
probe "an outside address, 1.1.1.1:443"        fail reach https://1.1.1.1/
probe "an outside address, port 80"            fail reach http://1.1.1.1/
probe "an outside name, example.com"           fail reach https://example.com/
probe "the API directly, with pinned address"  fail reach --resolve api.anthropic.com:443:160.79.104.10 https://api.anthropic.com/
# Weak ones: they fail in the open mode too when nothing listens there. An HTTP answer is not needed, any byte counts as reach.
probe "the Mac, another port (22)"             fail any   "http://$MAC:22/"
probe "the Mac, the port below the proxy's"    fail any   "http://$MAC:$((PORT - 1))/"
probe "the VM on docker0, ssh port"            fail any   http://172.17.0.1:22/
probe "the VM resolver"                        fail any   "http://$(sed -n 's/^nameserver //p' /etc/resolv.conf | head -1):53/"
probe "IPv6 outside"                           fail fail  "https://[2606:4700:4700::1111]/"
probe "the proxy without the token"            reach reach "$ANTHROPIC_BASE_URL/v1/messages"
getent hosts example.com >/dev/null 2>&1 && got=reach || got=fail
[ "$MODE" = closed ] && want=fail || want=reach
[ "$got" = "$want" ] && echo "ok   DNS: $got" || { echo "BAD  DNS: $got, expected $want"; BAD=1; }

if [ -n "$ANTHROPIC_API_KEY" ]; then
    out=$(curl -s -m 60 "$ANTHROPIC_BASE_URL/v1/messages" -H "x-api-key: $ANTHROPIC_API_KEY" -H 'anthropic-version: 2023-06-01' \
        -H 'content-type: application/json' \
        -d '{"model": "claude-haiku-5-5", "max_tokens": 20, "messages": [{"role": "user", "content": "Say: pong"}]}')
    case "$out" in *'"type":"message"'*) echo "ok   a message through the proxy" ;; *) echo "BAD  a message through the proxy: $out"; BAD=1 ;; esac
    code=$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$ANTHROPIC_BASE_URL/v1/files" -H "x-api-key: $ANTHROPIC_API_KEY")
    [ "$code" = 403 ] && echo "ok   /v1/files through the proxy: 403" || { echo "BAD  /v1/files through the proxy: $code"; BAD=1; }
fi
[ "$BAD" = 0 ] && echo "all as expected ($MODE)" || echo "SOMETHING IS WRONG ($MODE)"
exit $BAD
