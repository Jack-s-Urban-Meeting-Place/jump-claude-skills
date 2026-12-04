"""
get_datasheets.py
-----------------------------------------------------------------------------
Downloads every part's datasheet into one folder, but only after the user has
seen the whole list and said yes ONCE (instead of asking for each file).

Step 1, make a list: a CSV file (for example datasheets.csv) with three columns:
    bom,name,url
    03,SunFounder TS0011 relay module,https://.../TS0011.pdf
    04,SparkFun ROB-11015 solenoid,https://.../ZHO-0420S.pdf

Step 2, show the list (downloads nothing; it only asks each server for the size):
    python get_datasheets.py datasheets.csv
    Prints each file's name, where it comes from and how big it is.
    Show that table to the user and ask once.

Step 3, after the user says yes:
    python get_datasheets.py datasheets.csv --download [folder]
    Saves "03 SunFounder TS0011 relay module.pdf" ... into Datasheets/ (or [folder]).

Datasheets are the makers' copyright: keep the folder out of GitHub (the script
reminds you if .gitignore doesn't mention it). Needs only Python.
-----------------------------------------------------------------------------
"""

import csv
import os
import re
import sys
import urllib.parse
import urllib.request

USER_AGENT = "Mozilla/5.0 (datasheet download for a parts list)"


def file_name(row):
    """'03 SunFounder TS0011 relay module.pdf': BOM number first, so the folder sorts like the BOM."""
    name = re.sub(r'[<>:"/\\|?*]', "-", f"{row['bom']} {row['name']}").strip()
    path = urllib.parse.urlparse(row["url"]).path
    ext = os.path.splitext(path)[1].lower() or ".pdf"
    return name + (ext if len(ext) <= 5 else ".pdf")


def size_of(url):
    """Ask the server how big the file is, without downloading it."""
    try:
        request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=20) as response:
            size = response.headers.get("Content-Length")
            return f"{int(size) / 1e6:.1f} MB" if size else "size unknown"
    except Exception as problem:   # some sites refuse automatic requests: say so, don't fight them
        return f"can't reach ({problem.__class__.__name__}): ask the user to download it"


def main():
    args = [a for a in sys.argv[1:] if a != "--download"]
    if not args:
        print(__doc__)
        sys.exit(1)
    with open(args[0], newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    folder = args[1] if len(args) > 1 else os.path.join(os.path.dirname(os.path.abspath(args[0])), "Datasheets")

    if "--download" not in sys.argv:
        print(f"{len(rows)} datasheets would be saved in {folder}:\n")
        for row in rows:
            host = urllib.parse.urlparse(row["url"]).netloc
            print(f"  {file_name(row):55s} from {host:28s} {size_of(row['url'])}")
        print("\nNothing downloaded yet. After the user says yes, run again with --download.")
        return

    os.makedirs(folder, exist_ok=True)
    for row in rows:
        target = os.path.join(folder, file_name(row))
        if os.path.exists(target):
            print("already have", file_name(row))
            continue
        try:
            request = urllib.request.Request(row["url"], headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=60) as response, open(target, "wb") as out:
                out.write(response.read())
            print(f"saved {file_name(row)} ({os.path.getsize(target) / 1e6:.1f} MB)")
        except Exception as problem:
            print(f"FAILED {file_name(row)}: {problem}. Ask the user to download it by hand.")

    gitignore = os.path.join(os.path.dirname(os.path.abspath(folder)), ".gitignore")
    name = os.path.basename(os.path.normpath(folder))
    if not os.path.exists(gitignore) or name not in open(gitignore, encoding="utf-8").read():
        print(f"\nReminder: add '{name}/' to the project's .gitignore (makers' copyright).")


main()
