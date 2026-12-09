"""Single-source shortest path solver for make.fun's "Shortest Path Blitz".

Reads one case from /input/<id>.in (the only file in /input) and writes the
answers to /output/<id>.out, as the bounty rules require (standard input is
closed during grading and standard output is not read). The directories come
from MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR when set (on the kit's process
driver those name the case's host directories; in the grader's container they
are /input and /output), defaulting to /input and /output. When /input is
absent it falls back to stdin/stdout, and argv[1]/argv[2] may name
input/output paths explicitly; both fallbacks exist only for local testing.

Task: N nodes, M directed edges with non-negative integer weights, Q queries
(s, t). For each query print the exact minimum total weight from s to t, or
-1 when t is unreachable from s. Answers are exact integers (path totals can
pass 2**53), so all arithmetic is Python int, never float.

Method: Dijkstra once per distinct query source. Queries are grouped by
source, duplicate (source, target) pairs are answered once, s == t is 0
without searching, and each run stops as soon as every target of that source
is settled. Pure standard library (heapq), no network, no threads.

One fast path: when every edge weight is 0, 1 or 2, Dijkstra's heap is
replaced by Dial's bucket queue. Every distance label a run can still hold
lies within [d, d + C] of the smallest unsettled distance d (each label was
relaxed from a settled node, adding at most C), and a shortest path has at
most N-1 edges, so buckets indexed by distance up to C*(N-1) hold every
label exactly once; scanning them in order settles nodes in nondecreasing
distance, exactly like the heap version. Bucket operations are O(1), which
matters on the many-ties graphs where most edges weigh 0, 1 or 2.
"""

import os
import sys
from heapq import heappop, heappush

INF = 1 << 62  # larger than any path: (N-1) * 10**12 < 2.5e16


def find_case():
    """Return (input_path, output_path) for the graded run, or None.

    The harness mounts the case at /input and the answers at /output in its
    container, and on the process driver passes the same mounts as
    MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR environment variables.
    """
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = os.listdir(in_dir)
    except OSError:
        return None
    ins = sorted(name for name in names if name.endswith(".in"))
    if not ins:
        return None
    stem = ins[0][:-3]
    return (os.path.join(in_dir, ins[0]),
            os.path.join(out_dir, stem + ".out"))


def dijkstra(source, targets, adj, n, ans):
    """Heap Dijkstra from source; targets maps node -> [query indices]."""
    dist = [INF] * n
    dist[source] = 0
    heap = [(0, source)]
    push = heappush
    pop = heappop
    pending = set(targets)
    while heap:
        d, u = pop(heap)
        if d != dist[u]:
            continue
        if u in pending:
            for qi in targets[u]:
                ans[qi] = d
            pending.discard(u)
            if not pending:
                return
        for v, w in adj[u]:
            nd = d + w
            if nd < dist[v]:
                dist[v] = nd
                push(heap, (nd, v))
    # Any target left in pending is unreachable; its answer stays -1.


def dial(source, targets, adj, n, cmax, ans):
    """Dial's bucket Dijkstra from source; only used when cmax <= 2.

    Buckets are indexed by exact distance. A shortest path has at most
    N-1 edges, so no distance above cmax*(N-1) is ever written, and the
    bucket array is sized cmax*N + 1 to hold it. Nodes are settled in
    nondecreasing distance order, exactly as with the heap version.
    """
    dist = [INF] * n
    dist[source] = 0
    top = cmax * n
    buckets = [[] for _ in range(top + 1)]
    buckets[0].append(source)
    pending = set(targets)
    cur = 0
    while cur <= top:
        bucket = buckets[cur]
        if not bucket:
            cur += 1
            continue
        u = bucket.pop()
        if dist[u] != cur:
            continue
        if u in pending:
            for qi in targets[u]:
                ans[qi] = cur
            pending.discard(u)
            if not pending:
                return
        for v, w in adj[u]:
            nd = cur + w
            if nd < dist[v]:
                dist[v] = nd
                buckets[nd].append(v)
    # Any target left in pending is unreachable; its answer stays -1.


def solve(data):
    """Solve one case given as raw bytes; return the output text."""
    nums = list(map(int, data.split()))
    if not nums:
        return ""
    n = nums[0]
    m = nums[1]
    q = nums[2]

    adj = [[] for _ in range(n)]
    idx = 3
    cmax = 0
    for _ in range(m):
        u = nums[idx]
        v = nums[idx + 1]
        w = nums[idx + 2]
        idx += 3
        adj[u].append((v, w))
        if w > cmax:
            cmax = w

    # Group queries by source, then by target; answer s == t at once.
    by_source = {}
    ans = [-1] * q
    for qi in range(q):
        s = nums[idx]
        t = nums[idx + 1]
        idx += 2
        if s == t:
            ans[qi] = 0
            continue
        per_source = by_source.get(s)
        if per_source is None:
            by_source[s] = {t: [qi]}
        else:
            bucket = per_source.get(t)
            if bucket is None:
                per_source[t] = [qi]
            else:
                bucket.append(qi)

    use_dial = cmax <= 2
    for source, targets in by_source.items():
        if use_dial:
            dial(source, targets, adj, n, cmax, ans)
        else:
            dijkstra(source, targets, adj, n, ans)

    return "\n".join(map(str, ans)) + "\n"


def main(argv):
    case = find_case()
    if case is not None:
        in_path, out_path = case
    elif len(argv) > 1:
        in_path = argv[1]
        out_path = argv[2] if len(argv) > 2 else None
    else:
        in_path = None
        out_path = None

    if in_path is None:
        data = sys.stdin.buffer.read()
    else:
        with open(in_path, "rb") as f:
            data = f.read()

    out = solve(data)

    if out_path is None:
        sys.stdout.write(out)
    else:
        parent = os.path.dirname(out_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(out_path, "w") as f:
            f.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
