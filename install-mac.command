#!/bin/bash
# install-mac.command: copies every JUMP skill into your Claude Code skills folder
# (~/.claude/skills), so every new Claude session can use them.
# Run it again after downloading a newer version to update the skills.
# It replaces older copies of the same skills; your other skills are left alone.

HERE="$(cd "$(dirname "$0")" && pwd)"
SKILLS="$HERE/plugins/jump-attractors/skills"
TARGET="$HOME/.claude/skills"

if [ ! -f "$SKILLS/jump-attractor-docs/SKILL.md" ]; then
  echo "Can't find the skills next to this file. Unzip the download first, then run this again."
  read -p "Press Return to close."
  exit 1
fi

mkdir -p "$TARGET"
echo "Installing the JUMP skills into $TARGET"
for skill in "$SKILLS"/*/; do
  name="$(basename "$skill")"
  if [ -f "$skill/SKILL.md" ]; then
    rm -rf "$TARGET/$name"
    cp -R "$skill" "$TARGET/$name"
    echo "  $name"
  fi
done

echo
echo "Done! Start a new Claude Code session and try:"
echo "  \"make the PLAY Button style docs\"       (jump-attractor-docs)"
echo "  \"make a 3D model of this part number\"   (part-model-from-datasheet)"
echo "  \"help me photo-scan this object\"        (scan-object-from-photos)"
echo "  \"turn this scan into clean shapes\"      (model-from-mesh)"
read -p "Press Return to close."
