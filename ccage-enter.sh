set -e

getent passwd "$(id -u)" >/dev/null 2>&1 || [ ! -w /etc/passwd ] || echo "user:x:$(id -u):$(id -g):user:/tmp:/bin/bash" >> /etc/passwd
getent group "$(id -g)" >/dev/null 2>&1 || [ ! -w /etc/group ] || echo "user:x:$(id -g):" >> /etc/group

export HOME=/tmp
export CLAUDE_CODE_DISABLE_MOUSE=1
export CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN=1

mkdir -p "$HOME/.claude"
cat > "$HOME/.claude/settings.json" <<EOF
{
  "model": "claude-fable-5-2",
  "effortLevel": "high",
  "autoCompactEnabled": false,
  "fileCheckpointingEnabled": false,
  "preferredNotifChannel": "notifications_disabled",
  "skipAutoPermissionPrompt": true
}
EOF
# With a subscription token there is no API key to approve.
APPROVED=""
[ -z "$ANTHROPIC_API_KEY" ] || APPROVED="\"$(printf %s "$ANTHROPIC_API_KEY" | tail -c 20)\""
cat > "$HOME/.claude.json" <<EOF
{
  "hasCompletedOnboarding": true,
  "bypassPermissionsModeAccepted": true,
  "customApiKeyResponses": {"approved": [$APPROVED], "rejected": []},
  "projects": {
    "$PWD": {
      "hasTrustDialogAccepted": true,
      "hasCompletedProjectOnboarding": true,
      "allowedTools": [],
      "mcpServers": {},
      "enabledMcpjsonServers": [],
      "disabledMcpjsonServers": [],
      "mcpContextUris": [],
      "hasClaudeMdExternalIncludesApproved": true,
      "hasClaudeMdExternalIncludesWarningShown": true
    }
  }
}
EOF
