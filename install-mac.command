#!/bin/bash
# install-mac.command: copies the JUMP skill into your Claude Code skills folder
# (~/.claude/skills), so every new Claude session can use it.
# Run it again after downloading a newer version to update the skill.

HERE="$(cd "$(dirname "$0")" && pwd)"
SOURCE="$HERE/plugins/jump-attractors/skills/jump-attractor-docs"
TARGET="$HOME/.claude/skills/jump-attractor-docs"

if [ ! -f "$SOURCE/SKILL.md" ]; then
  echo "Can't find the skill next to this file. Unzip the download first, then run this again."
  read -p "Press Return to close."
  exit 1
fi

mkdir -p "$HOME/.claude/skills"
rm -rf "$TARGET"
cp -R "$SOURCE" "$TARGET"

echo
echo "Done! The JUMP Attractor docs skill is installed in:"
echo "  $TARGET"
echo "Start a new Claude Code session and ask it to \"make the PLAY Button style docs\"."
read -p "Press Return to close."
