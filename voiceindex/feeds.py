"""Network and git access. Nothing here interprets data.

Every response is cached for one run. Git sources are bare, blob-less clones kept in
.cache/, so a weekly refresh only transfers what changed.
"""
import json
import re
import subprocess
import time
from functools import cache
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

# These refuse back-to-back calls. Seconds to leave between two of them.
SLOW_DOWN = {"wikimedia.org": 3, "benchmarks.cekura.ai": 3, "benchmarks.coval.ai": 3, "api.npmjs.org": 1.2}
USER_AGENT = "VoiceSingularityIndex/1.0 (weekly public-data refresh)"


class Unavailable(Exception):
    """The source could not be read during this run. Saved values are kept."""


class Feeds:
    def __init__(self, today, root, seconds=900):
        self.today = today
        self.cache_dir = Path(root) / ".cache"
        self.deadline = time.monotonic() + seconds
        self.dead_hosts = {}
        self.next_call = {}

    # HTTP ------------------------------------------------------------------
    def _request(self, url, body=None, kind=None):
        host = url.split("/")[2]
        if host in self.dead_hosts:
            raise Unavailable(self.dead_hosts[host])
        for attempt in range(3):
            left = self.deadline - time.monotonic()
            if left < 1:
                raise Unavailable("time budget used up")
            if host in SLOW_DOWN:
                time.sleep(max(0, self.next_call.get(host, 0) - time.monotonic()))
                self.next_call[host] = time.monotonic() + SLOW_DOWN[host]
            try:
                request = Request(url, data=body, headers={"User-Agent": USER_AGENT, **({"Content-Type": kind} if kind else {})})
                with urlopen(request, timeout=min(45, left)) as response:
                    return response.read(), dict(response.headers)
            except HTTPError as error:
                if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise Unavailable(f"HTTP {error.code} from {host}") from None
                time.sleep(3 * 3 ** attempt)
            except OSError as error:
                if "403" in str(error) or "Name or service" in str(error):
                    # A blocked or unknown host will not recover within this run.
                    self.dead_hosts[host] = f"{host} is not reachable from here"
                    raise Unavailable(self.dead_hosts[host]) from None
                if attempt == 2:
                    raise Unavailable(f"{host}: {type(error).__name__}") from None
                time.sleep(2)

    @cache
    def text(self, url, body=None, kind=None):
        return self._request(url, body.encode() if body else None, kind)[0].decode("utf-8-sig")

    @cache
    def bytes(self, url):
        return self._request(url)[0]

    def json(self, url, body=None, kind=None):
        return json.loads(self.text(url, body, kind))

    def pages(self, url, limit=200):
        """Follow Link: rel=next. A page cap must never look like a fall in the count."""
        for _ in range(limit):
            data, headers = self._request(url)
            yield json.loads(data)
            link = headers.get("Link") or headers.get("link") or ""
            following = re.search(r'<([^>]+)>;\s*rel="next"', link)
            if not following:
                return
            url = following[1]
        raise Unavailable("more pages than expected")

    # Git -------------------------------------------------------------------
    @cache
    def repo(self, name):
        path = self.cache_dir / (name.replace("/", "__") + ".git")
        try:
            if path.exists():
                self._git(path, "fetch", "--quiet", "origin", "+HEAD:refs/heads/index-head", timeout=300)
            else:
                path.parent.mkdir(exist_ok=True)
                subprocess.run(["git", "clone", "--quiet", "--bare", "--filter=blob:none",
                                f"https://github.com/{name}", str(path)],
                               check=True, capture_output=True, timeout=600)
                self._git(path, "update-ref", "refs/heads/index-head", "HEAD")
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            raise Unavailable(f"could not read github.com/{name}") from None
        return path

    @staticmethod
    def _git(path, *args, timeout=240, **kwargs):
        return subprocess.run(["git", "-C", str(path), *args], check=True, text=True,
                              capture_output=True, timeout=timeout, **kwargs).stdout

    def git(self, name, *args, **kwargs):
        try:
            return self._git(self.repo(name), *args, **kwargs)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            raise Unavailable(f"git query failed for {name}") from None

    @cache
    def file(self, name, path, revision="index-head"):
        return self.git(name, "show", f"{revision}:{path}")

    @cache
    def files(self, name, path, revision="index-head"):
        return self.git(name, "ls-tree", "-r", "--name-only", revision, path).splitlines()

    @cache
    def changed_on(self, name, path):
        """Date the published result last changed upstream."""
        return self.git(name, "log", "-1", "--format=%cs", "index-head", "--", path).strip()

    def month_end_commit(self, name, month):
        """Last commit on the main line before the month closed (UTC)."""
        year, number = map(int, month.split("-"))
        after = f"{year + number // 12}-{number % 12 + 1:02}-01T00:00:00Z"
        return self.git(name, "rev-list", "-1", "--first-parent", f"--before={after}", "index-head").strip()

    def blobs(self, name, revision, path):
        """{path: object id}. Missing objects are fetched in one batch, not one by one."""
        listing = {}
        for line in self.git(name, "ls-tree", "-r", revision, path).splitlines():
            meta, file = line.split("\t", 1)
            listing[file] = meta.split()[2]
        return listing

    def contents(self, name, ids):
        ids = sorted(set(ids))
        repo = self.repo(name)
        have = self.git(name, "cat-file", "--batch-check=%(objectname) %(objecttype)",
                        "--batch-all-objects")
        present = {line.split()[0] for line in have.splitlines()}
        missing = [i for i in ids if i not in present]
        for start in range(0, len(missing), 400):
            self.git(name, "fetch", "--quiet", "origin", "--no-tags", "--no-write-fetch-head",
                     "--filter=blob:none", "--stdin", input="\n".join(missing[start:start + 400]) + "\n")
        out = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch"], check=True,
                             input="\n".join(ids).encode() + b"\n", capture_output=True).stdout
        found, offset = {}, 0
        while offset < len(out):
            end = out.index(b"\n", offset)
            oid, kind, size = out[offset:end].decode().split()
            found[oid] = out[end + 1:end + 1 + int(size)].decode("utf-8", "replace")
            offset = end + 2 + int(size)
        return found
