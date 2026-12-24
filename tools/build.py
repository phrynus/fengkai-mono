#!/usr/bin/env python3
"""
Fengkai Mono automated build.

Pipeline:
1. Read latest GitHub Releases of Maple Mono (incl. pre-releases), LXGW WenKai GB and LXGW ZhenKai GB.
2. Compare a source fingerprint against state.json; skip if nothing changed (unless --force).
3. Download MapleMono-TTF.zip (standard width build, 3 weights), WenKai Mono GB TTF assets
   (Regular / Medium) and ZhenKai Slab GB TTF asset (Regular).
4. Merge into FengkaiMono-{Light,Regular,Medium}.ttf via tools/merger.py.
5. Render preview.png via headless Chromium (tools/docs.py).
6. Regenerate README.md, state.json, build/release-notes.md, OFL.txt.
7. Emit GitHub Actions outputs (release=true/false, tag=<release tag>).

Weight mapping (Maple Mono stays unchanged, CJK source shifted up one weight;
Medium replaces the CJK source with LXGW ZhenKai Slab GB):
    Maple Mono Light   (300) + LXGW WenKai Mono GB Regular (400) -> Light   (300)
    Maple Mono Regular (400) + LXGW WenKai Mono GB Medium  (500) -> Regular (400)
    Maple Mono Medium  (500) + LXGW ZhenKai Slab GB Regular      -> Medium  (500)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from fontTools.ttLib import TTFont
from urllib.error import HTTPError
from urllib.request import Request, urlopen

TOOLS_DIR = Path(__file__).resolve().parent
ROOT = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))

import docs  # noqa: E402
import merger  # noqa: E402

BUILD_DIR = ROOT / "build"
SRC_DIR = BUILD_DIR / "src"
OUT_DIR = BUILD_DIR / "out"

MAPLE_REPO = "subframe7536/maple-font"
WENKAI_REPO = "lxgw/LxgwWenkaiGB"
ZHENKAI_REPO = "lxgw/LxgwZhenKai"
MAPLE_ASSET = "MapleMono-TTF.zip"
DEFAULT_REPO = "phrynus/fengkai-mono"
UA = "fengkai-mono-builder (+https://github.com/phrynus/fengkai-mono)"

# Which upstream repo provides each CJK-source font file (see merger.PAIRS)
CJK_REPO_BY_FILE = {
    cjk_name: (ZHENKAI_REPO if "ZhenKai" in cjk_name else WENKAI_REPO)
    for _, _, cjk_name, _, _ in merger.PAIRS
}


# ----------------------------------------------------------------------------- helpers


def api_get(url: str, token: str | None) -> dict | list:
    req = Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def api_exists(url: str, token: str | None) -> bool:
    try:
        api_get(url, token)
        return True
    except HTTPError as exc:
        if exc.code == 404:
            return False
        raise


def asset_sha256(asset: dict) -> str | None:
    """Extract expected sha256 hex from GitHub release asset `digest` field (e.g. 'sha256:abc...')."""
    digest = asset.get("digest") or ""
    if digest.lower().startswith("sha256:"):
        return digest.split(":", 1)[1].lower()
    return None


def download(
    url: str,
    dest: Path,
    expected_size: int | None = None,
    expected_sha256: str | None = None,
    retries: int = 4,
) -> tuple[str, int]:
    """Download url to dest with size/sha256 verification and retries. Returns (sha256, size)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Reuse an already-downloaded file when it matches the expected size / sha256
    # (makes local rebuilds fast; CI always starts from a clean checkout).
    if dest.exists():
        try:
            existing_size = dest.stat().st_size
            size_ok = expected_size is None or existing_size == expected_size
            sha_ok = expected_sha256 is None or sha256_file(dest) == expected_sha256
            if size_ok and sha_ok:
                print(f"  [reuse] {dest.name} ({existing_size} bytes)")
                return sha256_file(dest), existing_size
        except OSError:
            pass
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            h = hashlib.sha256()
            total = 0
            req = Request(url, headers={"User-Agent": UA})
            with urlopen(req, timeout=600) as resp, open(dest, "wb") as fh:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    fh.write(chunk)
                    h.update(chunk)
                    total += len(chunk)
            digest = h.hexdigest()
            if expected_size is not None and total != expected_size:
                raise IOError(f"size mismatch: got {total}, expected {expected_size}")
            if expected_sha256 is not None and digest != expected_sha256:
                raise IOError(f"sha256 mismatch: got {digest}, expected {expected_sha256}")
            return digest, total
        except Exception as exc:
            last_err = exc
            print(f"  [warn] download attempt {attempt}/{retries} failed: {url} -> {exc}")
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"failed to download {url}: {last_err}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def set_output(**kv) -> None:
    text = "".join(f"{k}={v}\n" for k, v in kv.items())
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(text)
    print("[gh-output]", text.strip().replace("\n", " | "))


def pick_asset(release: dict, name: str) -> dict:
    for asset in release.get("assets", []):
        if asset["name"] == name:
            return asset
    available = ", ".join(a["name"] for a in release.get("assets", []))
    raise RuntimeError(f"asset {name!r} not found in release {release.get('tag_name')}; available: {available}")


# ----------------------------------------------------------------------------- upstream


def fetch_releases(token: str | None) -> tuple[dict, dict, dict]:
    maple_rel = api_get(f"https://api.github.com/repos/{MAPLE_REPO}/releases?per_page=1", token)[0]
    wenkai_rel = api_get(f"https://api.github.com/repos/{WENKAI_REPO}/releases?per_page=1", token)[0]
    zhenkai_rel = api_get(f"https://api.github.com/repos/{ZHENKAI_REPO}/releases?per_page=1", token)[0]
    return maple_rel, wenkai_rel, zhenkai_rel


def _cjk_upstream_fingerprint(repo: str, rel: dict, names: list[str]) -> dict:
    assets = [pick_asset(rel, n) for n in names]
    return {
        "repo": repo,
        "tag": rel["tag_name"],
        "prerelease": bool(rel.get("prerelease")),
        "published_at": rel.get("published_at"),
        "assets": [
            {
                "name": a["name"],
                "size": a["size"],
                "updated_at": a.get("updated_at"),
                "digest": a.get("digest"),
            }
            for a in assets
        ],
    }


def build_fingerprint(maple_rel: dict, wenkai_rel: dict, zhenkai_rel: dict) -> dict:
    maple_asset = pick_asset(maple_rel, MAPLE_ASSET)
    wenkai_names = sorted(n for n, repo in CJK_REPO_BY_FILE.items() if repo == WENKAI_REPO)
    zhenkai_names = sorted(n for n, repo in CJK_REPO_BY_FILE.items() if repo == ZHENKAI_REPO)
    return {
        "maple": {
            "repo": MAPLE_REPO,
            "tag": maple_rel["tag_name"],
            "prerelease": bool(maple_rel.get("prerelease")),
            "published_at": maple_rel.get("published_at"),
            "asset": maple_asset["name"],
            "asset_size": maple_asset["size"],
            "asset_updated_at": maple_asset.get("updated_at"),
            "asset_digest": maple_asset.get("digest"),
        },
        "wenkai": _cjk_upstream_fingerprint(WENKAI_REPO, wenkai_rel, wenkai_names),
        "zhenkai": _cjk_upstream_fingerprint(ZHENKAI_REPO, zhenkai_rel, zhenkai_names),
    }


# ----------------------------------------------------------------------------- main


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Fengkai Mono merged fonts + docs")
    ap.add_argument("--force", action="store_true", help="Rebuild even if upstream is unchanged")
    ap.add_argument("--skip-release", action="store_true", help="Do not emit release output / create release")
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY") or DEFAULT_REPO, help="owner/repo")
    args = ap.parse_args()

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    force = args.force or os.environ.get("FORCE", "").strip().lower() in ("1", "true", "yes")
    now = datetime.now(timezone.utc)
    build_date = now.strftime("%Y-%m-%d")
    build_time_utc = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    print(f"repo={args.repo} force={force} skip_release={args.skip_release}")
    maple_rel, wenkai_rel, zhenkai_rel = fetch_releases(token)
    fingerprint = build_fingerprint(maple_rel, wenkai_rel, zhenkai_rel)
    print(f"maple release: {maple_rel['tag_name']} (prerelease={maple_rel.get('prerelease')})")
    print(f"wenkai release: {wenkai_rel['tag_name']} (prerelease={wenkai_rel.get('prerelease')})")
    print(f"zhenkai release: {zhenkai_rel['tag_name']} (prerelease={zhenkai_rel.get('prerelease')})")

    state_path = ROOT / "state.json"
    old_state: dict = {}
    if state_path.exists():
        try:
            old_state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception as exc:  # pragma: no cover
            print("[warn] failed to read state.json:", exc)

    source_changed = old_state.get("sources") != fingerprint
    docs_exist = (ROOT / "preview.png").exists() and (ROOT / "README.md").exists()
    need_build = source_changed or force or not docs_exist
    print(f"source_changed={source_changed} docs_exist={docs_exist} need_build={need_build}")

    if not need_build:
        print("Upstream unchanged -> nothing to do.")
        if not args.skip_release:
            set_output(release="false", tag="")
        return 0

    # --- build workspace (verified downloads are reused) ---
    (SRC_DIR / "maple").mkdir(parents=True, exist_ok=True)
    (SRC_DIR / "wenkai").mkdir(parents=True, exist_ok=True)
    (SRC_DIR / "zhenkai").mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # --- download Maple Mono zip ---
    maple_asset = pick_asset(maple_rel, MAPLE_ASSET)
    maple_zip = SRC_DIR / "maple" / MAPLE_ASSET
    print("downloading", maple_asset["browser_download_url"])
    maple_asset_sha256, _ = download(
        maple_asset["browser_download_url"],
        maple_zip,
        expected_size=maple_asset.get("size"),
        expected_sha256=asset_sha256(maple_asset),
    )

    maple_files = sorted({p[1] for p in merger.PAIRS})
    maple_hashes: dict[str, str] = {}
    maple_license_text = ""
    with zipfile.ZipFile(maple_zip) as zf:
        by_basename = {Path(n).name: n for n in zf.namelist()}
        for fname in maple_files:
            if fname not in by_basename:
                raise RuntimeError(f"{fname} not found inside {MAPLE_ASSET} (entries: {sorted(by_basename)[:20]}...)")
            target = SRC_DIR / "maple" / fname
            with zf.open(by_basename[fname]) as srcf, open(target, "wb") as dstf:
                shutil.copyfileobj(srcf, dstf)
            maple_hashes[fname] = sha256_file(target)
        # OFL full text from the upstream zip (combined with all copyrights below)
        lic_entry = by_basename.get("LICENSE.txt") or by_basename.get("OFL.txt")
        if lic_entry:
            lic_text = zf.read(lic_entry).decode("utf-8", errors="replace")
            if "SIL OPEN FONT LICENSE" in lic_text.upper():
                maple_license_text = lic_text

    # --- download CJK-source TTFs (in parallel) ---
    cjk_files = sorted({p[2] for p in merger.PAIRS})
    cjk_releases = {WENKAI_REPO: wenkai_rel, ZHENKAI_REPO: zhenkai_rel}
    cjk_hashes: dict[str, str] = {}
    cjk_sizes: dict[str, int] = {}

    def _cjk_dir(name: str) -> Path:
        return SRC_DIR / ("zhenkai" if CJK_REPO_BY_FILE[name] == ZHENKAI_REPO else "wenkai")

    def _dl_cjk(name: str) -> tuple[str, str, int]:
        asset = pick_asset(cjk_releases[CJK_REPO_BY_FILE[name]], name)
        target = _cjk_dir(name) / name
        print("downloading", asset["browser_download_url"])
        sha, size = download(
            asset["browser_download_url"],
            target,
            expected_size=asset.get("size"),
            expected_sha256=asset_sha256(asset),
        )
        return name, sha, size

    with ThreadPoolExecutor(max_workers=3) as pool:
        for name, sha, size in pool.map(_dl_cjk, cjk_files):
            cjk_hashes[name] = sha
            cjk_sizes[name] = size

    # --- OFL.txt: license text + every upstream copyright notice ---
    def _font_copyright(font_path: Path) -> str:
        _f = TTFont(str(font_path))
        try:
            return (_f["name"].getDebugName(0) or "").strip()
        finally:
            _f.close()

    cjk_copyrights = {n: _font_copyright(_cjk_dir(n) / n) for n in cjk_files}

    def _fetch_text(url: str) -> str:
        try:
            req = Request(url, headers={"User-Agent": UA})
            with urlopen(req, timeout=60) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as exc:
            print(f"  [warn] failed to fetch {url}: {exc}")
            return ""

    def _license_notice(text: str) -> str:
        idx = text.find("This Font Software is licensed")
        return (text[:idx] if idx > 0 else text).strip()

    if maple_license_text:
        maple_notice = _license_notice(maple_license_text)
        idx = maple_license_text.find("This Font Software is licensed")
        license_body = maple_license_text[idx:].strip() if idx >= 0 else maple_license_text.strip()
        upstream_notices = []
        for repo in (WENKAI_REPO, ZHENKAI_REPO):
            tag = cjk_releases[repo]["tag_name"]
            txt = _fetch_text(f"https://raw.githubusercontent.com/{repo}/{tag}/OFL.txt")
            notice = _license_notice(txt) if txt else ""
            if not notice:
                # fallback to the copyright stored in the font's name table
                first_name = next(n for n, r in CJK_REPO_BY_FILE.items() if r == repo)
                notice = cjk_copyrights.get(first_name, "")
            if notice:
                upstream_notices.append(notice)
        notices = [
            p.strip()
            for p in (
                maple_notice,
                *upstream_notices,
                "Fengkai Mono is a merged derivative combining the above fonts; "
                "licensed under the SIL Open Font License, Version 1.1.",
            )
            if p and p.strip()
        ]
        (ROOT / "OFL.txt").write_text("\n\n".join(notices) + "\n\n" + license_body + "\n", encoding="utf-8")

    # --- merge ---
    files_meta: list[dict] = []
    for out_name, maple_name, cjk_name, weight, style in merger.PAIRS:
        cjk_repo = CJK_REPO_BY_FILE[cjk_name]
        print(f"merging {out_name} <- {maple_name} + {cjk_name} ...")
        meta = merger.merge_one(
            SRC_DIR / "maple" / maple_name,
            _cjk_dir(cjk_name) / cjk_name,
            OUT_DIR / out_name,
            weight,
            style,
            maple_version=maple_rel["tag_name"],
            cjk_version=cjk_releases[cjk_repo]["tag_name"],
            build_date=build_date,
        )
        print(
            f"  glyphs={meta['glyphs']} cmap={meta['cmap_codepoints']} "
            f"cjk_added={meta['cjk_codepoints_added']} size={docs.human_size(meta['size'])} sha256={meta['sha256'][:16]}..."
        )
        files_meta.append(meta)

    by_style = {f["style"]: f for f in files_meta}
    ref = by_style.get("Regular", files_meta[0])
    metrics = {
        "upm": ref["upm"],
        "latin": ref["latin_advance"],
        "cjk": ref["cjk_advance"],
        "ratio": round(ref["cjk_advance"] / ref["latin_advance"], 2),
        "latin_scale_y": ref["latin_scale_y"],
        "half_cell": ref["half_cell"],
        "full_cell": ref["full_cell"],
        "latin_cap": ref["latin_cap_height"],
        "latin_xheight": ref["latin_x_height"],
        "ascent": ref["ascent"],
        "descent": ref["descent"],
        "line_gap": ref["line_gap"],
        "glyphs": ref["glyphs"],
        "cmap": ref["cmap_codepoints"],
        "cjk_added": ref["cjk_codepoints_added"],
    }

    # --- release tag ---
    release_needed = source_changed or force
    tag = ""
    if release_needed:
        base_tag = "v" + build_date.replace("-", ".")
        tag = base_tag
        # Skip tags that already exist (e.g. rerun on the same day / local build before CI)
        if token:
            n = 1
            while api_exists(f"https://api.github.com/repos/{args.repo}/releases/tags/{tag}", token):
                n += 1
                tag = f"{base_tag}-{n}"

    repo = args.repo
    repo_url = f"https://github.com/{repo}"
    info = {
        "repo": repo,
        "repo_url": repo_url,
        "releases_url": f"{repo_url}/releases",
        "actions_url": f"{repo_url}/actions/workflows/build.yml",
        "release_url": f"{repo_url}/releases/tag/{tag}" if tag else f"{repo_url}/releases",
        "build_date": build_date,
        "build_time_utc": build_time_utc,
        "tag": tag,
        "maple": {
            "repo": MAPLE_REPO,
            "url": f"https://github.com/{MAPLE_REPO}",
            "tag": maple_rel["tag_name"],
            "prerelease": bool(maple_rel.get("prerelease")),
            "published_at": maple_rel.get("published_at"),
            "html_url": maple_rel.get("html_url")
            or f"https://github.com/{MAPLE_REPO}/releases/tag/{maple_rel['tag_name']}",
            "asset": MAPLE_ASSET,
            "asset_size": maple_asset["size"],
            "asset_sha256": maple_asset_sha256,
            "source_files": maple_files,
            "source_sha256": maple_hashes,
            "font_version": ref["source_maple_version"],
        },
        "wenkai": {
            "repo": WENKAI_REPO,
            "url": f"https://github.com/{WENKAI_REPO}",
            "tag": wenkai_rel["tag_name"],
            "prerelease": bool(wenkai_rel.get("prerelease")),
            "published_at": wenkai_rel.get("published_at"),
            "html_url": wenkai_rel.get("html_url")
            or f"https://github.com/{WENKAI_REPO}/releases/tag/{wenkai_rel['tag_name']}",
            "assets": [
                {
                    "name": n,
                    "size": cjk_sizes[n],
                    "sha256": cjk_hashes[n],
                }
                for n in cjk_files
                if CJK_REPO_BY_FILE[n] == WENKAI_REPO
            ],
            "font_version": by_style["Light"]["source_cjk_version"],
        },
        "zhenkai": {
            "repo": ZHENKAI_REPO,
            "url": f"https://github.com/{ZHENKAI_REPO}",
            "tag": zhenkai_rel["tag_name"],
            "prerelease": bool(zhenkai_rel.get("prerelease")),
            "published_at": zhenkai_rel.get("published_at"),
            "html_url": zhenkai_rel.get("html_url")
            or f"https://github.com/{ZHENKAI_REPO}/releases/tag/{zhenkai_rel['tag_name']}",
            "assets": [
                {
                    "name": n,
                    "size": cjk_sizes[n],
                    "sha256": cjk_hashes[n],
                }
                for n in cjk_files
                if CJK_REPO_BY_FILE[n] == ZHENKAI_REPO
            ],
            "font_version": by_style["Medium"]["source_cjk_version"],
        },
        "metrics": metrics,
        "files": files_meta,
    }
    (BUILD_DIR / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

    # --- docs: preview + README + release notes ---
    preview_html = docs.build_preview_html(BUILD_DIR / "preview.html", info)
    print("rendering preview.png via headless Chromium ...")
    docs.screenshot(preview_html, ROOT / "preview.png")
    docs.write_readme(ROOT / "README.md", info)
    docs.write_release_notes(BUILD_DIR / "release-notes.md", info)

    # --- state.json ---
    state = {
        "schema": 1,
        "sources": fingerprint,
        "build": {
            "date": build_date,
            "time_utc": build_time_utc,
            "release_tag": tag,
            "maple_font_version": ref["source_maple_version"],
            "wenkai_font_version": by_style["Light"]["source_cjk_version"],
            "zhenkai_font_version": by_style["Medium"]["source_cjk_version"],
        },
        "metrics": metrics,
        "files": [
            {
                k: f[k]
                for k in (
                    "file",
                    "weight",
                    "style",
                    "size",
                    "sha256",
                    "source_maple",
                    "source_cjk",
                    "cjk_label",
                    "glyphs",
                    "cmap_codepoints",
                    "cjk_codepoints_added",
                )
            }
            for f in files_meta
        ],
    }
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if not args.skip_release:
        set_output(release="true" if release_needed else "false", tag=tag if release_needed else "")
    print("done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
