#!/usr/bin/env python3
"""Symbol-level tools for UEFN Verse API digests (*.digest.verse).

  diff  OLD NEW --out DIR   Compare two digest sets and write a Markdown report
                            per module plus an index: added / removed / changed
                            symbols, availability and experimental/deprecated
                            changes, and doc-comment-only changes.
  refs  OLD NEW [--root .]  Check the skill's Markdown files for API names that
                            were removed between OLD and NEW, or that exist in
                            neither digest set.

OLD and NEW are digest folders: either a project's `Digests` folder, its
`Digests/BuiltIn` folder, or any folder containing *.digest.verse files.
Project asset digests (`*-Assets.digest.verse`) are ignored.

Digests live under
  %LOCALAPPDATA%/UnrealEditorFortnite/Saved/VerseProject/<Project>/Digests/BuiltIn
and the build is named in each file's header ("Generated from build: ...").
"""

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

NAME = r"(?:(?:operator|prefix)'[^']*'|[A-Za-z_][A-Za-z0-9_]*)"
RE_RECEIVER = re.compile(r"^\(\s*[A-Za-z_]\w*\s*:\s*")
RE_EXT = re.compile(r"^\s*\.\s*(?:\((/[^:()]*):\))?(" + NAME + ")")
RE_QUAL = re.compile(r"^\((/[^:()]*):\)\s*(" + NAME + ")")
RE_VAR = re.compile(r"^var(?:<[^>]*>)?\s+(" + NAME + ")")
RE_PLAIN = re.compile(r"^(" + NAME + ")")
RE_SPECS = re.compile(r"^(?:<[^<>]*(?:<[^<>]*>[^<>]*)*>)*")
RE_GATE = re.compile(r"MinUploadedAtFNVersion\s*:=\s*(\d+)")
RE_BUILD = re.compile(r"Generated from build:\s*(\S+)")
CONTAINER_KINDS = ("module", "class", "interface", "struct", "enum")


class Symbol:
    __slots__ = ("path", "module", "name", "kind", "sig", "attrs", "doc", "params", "file", "line")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))

    @property
    def key(self):
        return self.path + (self.params or "")

    @property
    def gate(self):
        for a in self.attrs:
            m = RE_GATE.search(a)
            if m:
                return int(m.group(1))
        return None

    @property
    def flags(self):
        f = []
        for a in self.attrs:
            head = a.split()[0].split("{")[0]
            if head in ("@experimental", "@deprecated"):
                f.append(a)
        return f

    def to_json(self):
        return {k: getattr(self, k) for k in self.__slots__}


def balanced(s, i, open_ch="(", close_ch=")"):
    """Return index just past the bracket group starting at s[i]."""
    depth = 0
    for j in range(i, len(s)):
        c = s[j]
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return j + 1
    return len(s)


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def parse_file(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    build = (RE_BUILD.search(text) or [None, "?"])[1]
    lines = text.splitlines()
    # Older digests (<= 42.x) have no top-level "# Verse path:" header; infer from the file.
    root = {"Verse": "/Verse.org", "UnrealEngine": "/UnrealEngine.com", "Fortnite": "/Fortnite.com"}.get(
        path.name.split(".")[0], "/")
    symbols = []
    stack = []  # (indent, path, kind)
    doc, attrs = [], []
    import_path = None  # from "# Module import path:", applies to the next module decl
    in_block_comment = False

    for lineno, raw in enumerate(lines, 1):
        s = raw.strip()
        if in_block_comment:
            if "#>" in s:
                in_block_comment = False
            continue
        if s.startswith("<#"):
            in_block_comment = "#>" not in s
            continue
        if not s:
            continue
        if s.startswith("# Verse path:"):
            # Top-level ones set the root for following unqualified modules;
            # indented ones just restate the enclosing module's own path.
            if raw[:1] not in (" ", "	"):
                root = s.split(":", 1)[1].strip()
            continue
        if s.startswith("# Module import path:"):
            import_path = s.split(":", 1)[1].strip()
            continue
        if s.startswith("#"):
            doc.append(s[1:].strip())
            continue
        if s.startswith("@"):
            attrs.append(norm(s))
            continue
        if s.startswith("using "):
            doc, attrs = [], []
            continue

        indent = len(raw) - len(raw.lstrip())
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent_path, parent_kind = (stack[-1][1], stack[-1][2]) if stack else (root, "module")
        parent_module = next((p for (_, p, k) in reversed(stack) if k == "module"), root)

        name = qual = None
        receiver = RE_RECEIVER.match(s)
        if receiver:
            end = balanced(s, 0)
            extension = RE_EXT.match(s[end:])
            if not extension:
                doc, attrs = [], []
                continue
            qual = extension.group(1)
            name = "(%s).%s" % (norm(s[receiver.end():end - 1]), extension.group(2))
            rest = s[end + extension.end():]
        else:
            m = RE_QUAL.match(s)
            if m:
                qual, name = m.group(1), m.group(2)
                rest = s[m.end():]
            else:
                m = RE_VAR.match(s) or RE_PLAIN.match(s)
                if not m:
                    doc, attrs = [], []
                    continue
                name = m.group(1)
                rest = s[m.end():]

        rest_nospec = rest[RE_SPECS.match(rest).end():].lstrip()
        params = None
        if parent_kind == "enum" and not rest_nospec:
            kind = "enumerator"
        elif rest_nospec.startswith("("):
            kind = "function"
            end = balanced(rest_nospec, 0)
            params = norm(rest_nospec[:end])
            definition = re.match(r"\s*:=\s*(class|interface|struct|enum)\b", rest_nospec[end:])
            if definition:
                kind = definition.group(1)
        elif rest_nospec.startswith(":="):
            rhs = rest_nospec[2:].strip()
            word = re.match(r"[a-z_]+", rhs)
            word = word.group(0) if word else ""
            kind = word if word in CONTAINER_KINDS else "alias"
        elif rest_nospec.startswith(":"):
            kind = "data"
        else:
            kind = "other"

        base = qual if qual and parent_kind == "module" else parent_path
        if kind == "module" and import_path and import_path.endswith("/" + name):
            path = import_path
        elif kind == "module":
            path = base.rstrip("/") + "/" + name
        elif base.endswith("/"):
            path = base + name
        else:
            path = base + "." + name

        module = path if kind == "module" else (base if parent_kind == "module" else parent_module)
        sym = Symbol(path=path, module=module, name=name, kind=kind, sig=norm(s.rstrip(":") if kind in CONTAINER_KINDS else s),
                     attrs=attrs, doc=" ".join(doc), params=params, line=lineno)
        symbols.append(sym)
        if kind in CONTAINER_KINDS and s.endswith(":"):
            stack.append((indent, path, kind))
        doc, attrs = [], []
        import_path = None
    return build, symbols


def load(folder):
    folder = Path(folder)
    files = [p for p in folder.rglob("*.digest.verse") if not p.name.endswith("-Assets.digest.verse")]
    if not files:
        sys.exit("No *.digest.verse files under %s" % folder)
    table, builds = {}, set()
    for f in sorted(files):
        build, syms = parse_file(f)
        builds.add(build)
        for s in syms:
            s.file = f.stem.replace(".digest", "")
            # Duplicate keys (rare: same decl repeated) keep the first.
            table.setdefault(s.key, s)
    return ", ".join(sorted(builds)), table


def module_of(sym):
    """The module path a symbol belongs to (for grouping reports)."""
    return sym.module


def short_doc(d, n=220):
    d = d or ""
    return (d[: n - 1] + "…") if len(d) > n else d


def describe(s):
    bits = []
    if s.gate:
        bits.append("gate %d" % s.gate)
    for f in s.flags:
        bits.append(f.split("{")[0].strip())
    bits.extend(attr for attr in s.attrs if attr.startswith("@predicts_"))
    return (" [" + ", ".join(bits) + "]") if bits else ""


def cmd_diff(args):
    old_build, old = load(args.old)
    new_build, new = load(args.new)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    by_name_old, by_name_new = defaultdict(list), defaultdict(list)
    for s in old.values():
        by_name_old[s.path].append(s)
    for s in new.values():
        by_name_new[s.path].append(s)

    per_module = defaultdict(lambda: {"added": [], "removed": [], "changed": [], "doc": []})
    counts = defaultdict(int)

    # Containers added wholesale: report members under the container instead of individually.
    added_paths = set(by_name_new) - set(by_name_old)

    for path in sorted(set(by_name_old) | set(by_name_new)):
        o = sorted(by_name_old.get(path, []), key=lambda x: x.key)
        n = sorted(by_name_new.get(path, []), key=lambda x: x.key)
        anchor = (n or o)[0]
        mod = module_of(anchor)
        if o and not n:
            per_module[mod]["removed"].append(o)
            counts["removed"] += 1
        elif n and not o:
            per_module[mod]["added"].append(n)
            counts["added"] += 1
        else:
            osig = sorted((x.sig, tuple(x.attrs)) for x in o)
            nsig = sorted((x.sig, tuple(x.attrs)) for x in n)
            if osig != nsig:
                per_module[mod]["changed"].append((o, n))
                counts["changed"] += 1
            elif [x.doc for x in o] != [x.doc for x in n]:
                per_module[mod]["doc"].append((o, n))
                counts["doc"] += 1

    # Collapse mass changes that apply the same edit to many symbols (e.g. 1000+ weapon
    # classes dropping <final>) into one pattern line per module.
    tok = re.compile(r"<[^<>]*>|[A-Za-z_]\w*|\S")

    def pattern(o, n):
        if len(o) != 1 or len(n) != 1:
            return None
        a, b = o[0], n[0]
        ta = [t for t in tok.findall(a.sig) if t != a.name]
        tb = [t for t in tok.findall(b.sig) if t != b.name]
        rm = tuple(t for t in ta if t not in tb)
        ad = tuple(t for t in tb if t not in ta)
        at_rm = tuple(x for x in a.attrs if x not in b.attrs)
        at_ad = tuple(x for x in b.attrs if x not in a.attrs)
        return (b.kind, rm, ad, at_rm, at_ad)

    for mod, d in per_module.items():
        groups = defaultdict(list)
        for o, n in d["changed"]:
            groups[pattern(o, n)].append((o, n))
        keep, collapsed = [], []
        for key, items in groups.items():
            if key is not None and len(items) >= 8:
                collapsed.append((key, items))
            else:
                keep.extend(items)
        d["changed"] = sorted(keep, key=lambda x: x[1][0].path)
        d["patterns"] = sorted(collapsed, key=lambda x: -len(x[1]))

    def fname(mod):
        return re.sub(r"[^A-Za-z0-9]+", "_", mod.strip("/")) + ".md"

    index = ["# Digest diff", "", "- Old: `%s` (%s)" % (old_build, args.old), "- New: `%s` (%s)" % (new_build, args.new), "",
             "Totals (by symbol path; overloads grouped): added %(added)d, removed %(removed)d, changed %(changed)d, doc-only %(doc)d" % counts,
             "", "| Module | Added | Removed | Changed | Doc-only | Report |", "|---|---:|---:|---:|---:|---|"]

    for mod in sorted(per_module):
        d = per_module[mod]
        if not (d["added"] or d["removed"] or d["changed"] or d["doc"] or d.get("patterns")):
            continue
        new_module = mod in added_paths
        gone_module = mod in by_name_old and mod not in by_name_new
        L = ["# %s%s" % (mod, " (NEW MODULE)" if new_module else " (REMOVED MODULE)" if gone_module else ""), "",
             "Old `%s` → new `%s`. Signatures are verbatim digest lines; `[gate N]` = `@available{MinUploadedAtFNVersion := N}`." % (old_build, new_build), ""]
        if d["added"]:
            L += ["## Added (%d)" % len(d["added"]), ""]
            for group in d["added"]:
                for s in group:
                    L.append("- `%s`%s — %s" % (s.sig, describe(s), s.kind))
                    if s.doc:
                        L.append("  - %s" % short_doc(s.doc))
            L.append("")
        if d["removed"]:
            L += ["## Removed (%d)" % len(d["removed"]), ""]
            for group in d["removed"]:
                for s in group:
                    L.append("- `%s`%s — %s" % (s.sig, describe(s), s.kind))
            L.append("")
        if d.get("patterns"):
            L += ["## Mass changes (same edit applied to many symbols)", ""]
            for (kind, rm, ad, at_rm, at_ad), items in d["patterns"]:
                what = []
                if rm:
                    what.append("removed `%s`" % " ".join(rm))
                if ad:
                    what.append("added `%s`" % " ".join(ad))
                if at_rm:
                    what.append("dropped attribute `%s`" % "; ".join(at_rm))
                if at_ad:
                    what.append("added attribute `%s`" % "; ".join(at_ad))
                ex = ", ".join("`%s`" % n[0].name for _, n in items[:4])
                L.append("- %d %s symbols: %s. e.g. %s" % (len(items), kind, ", ".join(what) or "reordered", ex))
            L.append("")
        if d["changed"]:
            L += ["## Changed (%d)" % len(d["changed"]), ""]
            for o, n in d["changed"]:
                L.append("- **%s**" % n[0].path)
                for s in o:
                    L.append("  - old: `%s`%s" % (s.sig, describe(s)))
                for s in n:
                    L.append("  - new: `%s`%s" % (s.sig, describe(s)))
                if [x.doc for x in o] != [x.doc for x in n]:
                    L.append("  - doc now: %s" % short_doc(n[0].doc, 400))
            L.append("")
        if d["doc"]:
            L += ["## Doc-comment changes only (%d)" % len(d["doc"]), "",
                  "Signature unchanged; the doc text changed — can signal behaviour changes or fixed caveats.", ""]
            for o, n in d["doc"]:
                L.append("- **%s**" % n[0].path)
                L.append("  - old: %s" % short_doc(o[0].doc, 400))
                L.append("  - new: %s" % short_doc(n[0].doc, 400))
            L.append("")
        (out / fname(mod)).write_text("\n".join(L), encoding="utf-8")
        npat = sum(len(i) for _, i in d.get("patterns", []))
        index.append("| `%s`%s | %d | %d | %d%s | %d | %s |" % (
            mod, " **new**" if new_module else " **removed**" if gone_module else "",
            len(d["added"]), len(d["removed"]), len(d["changed"]), (" (+%d mass)" % npat) if npat else "",
            len(d["doc"]), fname(mod)))

    (out / "INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    (out / "symbols-new.json").write_text(json.dumps([s.to_json() for s in new.values()], indent=0), encoding="utf-8")
    print("\n".join(index[:7]))
    print("Wrote %s" % out)


KEYWORDS = set("""
if then else for loop block spawn sync race rush branch var set class struct interface enum module using return break
continue defer case of where with and or not true false void any int float string char char32 logic type option tuple
array map weak_map comparable subtype castable_subtype concrete_subtype generator message external self super Self
transacts decides computes reads writes allocates suspends converges varies no_rollback native public private protected
internal final abstract override unique persistable epic_internal open closed concrete castable final_super predicts
localizes scoped constructor native_callable rational await upon when batch live typed
""".split())


def cmd_refs(args):
    old_build, old = load(args.old)
    new_build, new = load(args.new)
    names_new = {s.name for s in new.values()}
    names_old = {s.name for s in old.values()}
    paths_new = {s.path for s in new.values() if s.kind == "module"}
    paths_old = {s.path for s in old.values() if s.kind == "module"}
    ext_new = {s.name.split(").", 1)[1] for s in new.values() if s.name.startswith("(")}
    ext_old = {s.name.split(").", 1)[1] for s in old.values() if s.name.startswith("(")}
    names_new |= ext_new
    names_old |= ext_old

    root = Path(args.root)
    md_files = sorted([root / "SKILL.md"] + list((root / "reference").rglob("*.md")))
    ident = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\b")
    modpath = re.compile(r"(/(?:Verse\.org|UnrealEngine\.com|Fortnite\.com)(?:/[A-Za-z_][A-Za-z0-9_]*)*)")
    report = ["# Stale-reference check", "", "- Old: `%s`" % old_build, "- New: `%s`" % new_build, "",
              "**Removed** = present in the old digests, absent from the new (must fix).",
              "**Unknown** = in neither digest set; usually skill-defined helpers, user code or language features,",
              "but can be a wrong name. Unknown names are checked inline only. Removed names are also checked in fenced examples.", ""]
    totals = defaultdict(int)
    for f in md_files:
        text = f.read_text(encoding="utf-8")
        text_nofence = re.sub(r"```.*?```", "", text, flags=re.S)
        spans = re.findall(r"`([^`\n]+)`", text_nofence)
        removed, unknown, removed_paths = set(), set(), set()
        for span in spans:
            for p in modpath.findall(span):
                p = p.rstrip("/")
                if p in paths_old and p not in paths_new:
                    removed_paths.add(p)
            for w in ident.findall(span):
                if len(w) < 3 or w in KEYWORDS or w.isdigit():
                    continue
                if w in names_new:
                    continue
                if w in names_old:
                    removed.add(w)
                elif "_" in w or w[0].isupper():
                    unknown.add(w)
        # Fenced code: only check for removed names (examples using deleted APIs).
        fenced = " ".join(re.findall(r"```.*?```", text, flags=re.S))
        removed_in_code = {w for w in ident.findall(fenced) if w in names_old and w not in names_new and w not in KEYWORDS}
        rel = f.relative_to(root).as_posix()
        if removed or removed_paths or removed_in_code or unknown:
            report.append("## %s" % rel)
            if removed_paths:
                report.append("- **Removed module paths:** " + ", ".join("`%s`" % x for x in sorted(removed_paths)))
            if removed:
                report.append("- **Removed (inline):** " + ", ".join("`%s`" % x for x in sorted(removed)))
            if removed_in_code:
                report.append("- **Removed (in code blocks):** " + ", ".join("`%s`" % x for x in sorted(removed_in_code)))
            if unknown:
                report.append("- Unknown: " + ", ".join("`%s`" % x for x in sorted(unknown)))
            report.append("")
        totals["removed"] += len(removed) + len(removed_paths) + len(removed_in_code)
        totals["unknown"] += len(unknown)
    report.insert(5, "Totals: removed %(removed)d, unknown %(unknown)d" % totals)
    report.insert(6, "")
    text = "\n".join(report) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print("Wrote %s (removed %d, unknown %d)" % (args.out, totals["removed"], totals["unknown"]))
    else:
        sys.stdout.write(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("diff")
    d.add_argument("old")
    d.add_argument("new")
    d.add_argument("--out", required=True)
    d.set_defaults(fn=cmd_diff)
    r = sub.add_parser("refs")
    r.add_argument("old")
    r.add_argument("new")
    r.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    r.add_argument("--out")
    r.set_defaults(fn=cmd_refs)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
