"""Add guide pages and build them: python add.py <slug> <url> [<url> ...] [--en NAME] [--jp NAME]"""
import argparse, json, re, shutil, socket, subprocess, sys, time, webbrowser
from pathlib import Path

HOSTS = {"appmedia.jp": "appmedia", "game8.jp": "game8",
         "altema.jp": "altema", "gamewith.jp": "gamewith"}
ORDER = ["appmedia", "game8", "altema", "gamewith"]


def source_for(url):
    return next((s for host, s in HOSTS.items() if host in url), None)


def order_urls(urls):
    """(source, url) pairs, AppMedia first so the JP name comes from its title."""
    pairs = []
    for url in urls:
        source = source_for(url)
        if source is None:
            raise ValueError(f"Don't know which site this is: {url}")
        pairs.append((source, url))
    seen = [s for s, _ in pairs]
    dupes = sorted({s for s in seen if seen.count(s) > 1})
    if dupes:
        raise ValueError(f"More than one link for: {', '.join(dupes)}")
    return sorted(pairs, key=lambda p: ORDER.index(p[0]))


def jp_from_title(html):
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.S)
    if not title:
        return ""
    return re.sub(r"の攻略.*", "", title.group(1).replace("【パズドラ】", ""), flags=re.S).strip()


def wait_for_save(url, target):
    started = time.time()
    webbrowser.open(url)
    print(f"Save the page as HTML Only (Downloads is fine). Waiting for {target} ...")
    downloads = Path.home() / "Downloads"
    while not target.exists():
        new = [f for f in downloads.iterdir()
               if f.suffix.lower() in (".html", ".htm") and f.stat().st_mtime > started]
        time.sleep(1)
        if new:
            shutil.move(max(new, key=lambda f: f.stat().st_mtime), target)


def port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--en")
    ap.add_argument("--jp")
    args = ap.parse_args()

    try:
        pairs = order_urls(args.urls)
    except ValueError as e:
        sys.exit(str(e))

    manifest_path = Path("dungeons.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entry = next((d for d in manifest if d["slug"] == args.slug), None)

    for source, url in pairs:
        target = Path("raw") / args.slug / f"{source}.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            wait_for_save(url, target)
        if entry is None:
            jp = jp_from_title(target.read_text(encoding="utf-8", errors="ignore"))
            entry = {"slug": args.slug, "name_en": args.slug, "name_jp": jp, "sources": {}}
            manifest.append(entry)
        if args.en:
            entry["name_en"] = args.en
        if args.jp:
            entry["name_jp"] = args.jp
        entry["sources"][source] = url
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for source, _ in pairs:
        subprocess.run([sys.executable, "build.py", "--debug", args.slug, source], check=True)
    subprocess.run([sys.executable, "build.py", args.slug], check=True)
    if port_in_use(8000):
        print("Built. Read report.md. Preview already running: http://localhost:8000 (hard-refresh with Cmd+Shift+R)")
        return
    print("Built. Read report.md. Preview: http://localhost:8000 (Ctrl+C to stop)")
    subprocess.run([sys.executable, "-m", "http.server", "-d", "site", "8000"])


if __name__ == "__main__":
    main()
