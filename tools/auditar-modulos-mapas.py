from pathlib import Path
import sys, re, json

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / 'work'))
from revision9 import Snapshot
from build_prototype import clean, objectblock

HEADER = re.compile(r'^\s*(?:Behavior|ClientBehavior|Body|Draw)\s*=\s*(\w+)\s+(\w+)', re.I)
OBJECT = re.compile(r'^(Object|ChildObject)[ \t]+(\w+)(?:[ \t]+(\w+))?[ \t\r]*$', re.I)
OP = re.compile(r'^(\s*)(ReplaceModule|RemoveModule)([ \t]+)(\w+)', re.I)


def definitions(game):
    snap = Snapshot(game)
    defs = dict(snap.defs)
    for path in (ROOT / game / 'source-v14/data/ini/object').rglob('*.ini'):
        text = clean(path.read_text(encoding='latin1'))
        for m in re.finditer(r'(?im)^(Object|ChildObject)[ \t]+(\w+)(?:[ \t]+(\w+))?[ \t\r]*$', text):
            defs[m[2]] = (str(path), m[3] if m[1].lower() == 'childobject' else None,
                          objectblock(text, m[2]))
    def effective(obj):
        _, parent, text = defs[obj]
        return (effective(parent) + '\n' if parent else '') + text
    return defs, effective


def audit(text, defs, effective):
    live, aliases, obj, pending = {}, {}, None, None
    repairs, errors = [], []
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        stripped = clean(line).rstrip('\r\n')
        opening = OBJECT.match(stripped)
        if opening:
            obj = opening[2]
            if obj not in live:
                if obj in defs:
                    live[obj] = {m[2]: m[1] for l in effective(obj).splitlines()
                                 if (m := HEADER.match(l))}
                elif opening[1].lower() == 'childobject' and opening[3] in defs:
                    live[obj] = {m[2]: m[1] for l in effective(opening[3]).splitlines()
                                 if (m := HEADER.match(l))}
                else:
                    live[obj] = {}
                aliases[obj] = {}
            pending = None
            continue
        if obj is None:
            continue
        operation = OP.match(stripped)
        if operation:
            kind, target = operation[2].lower(), operation[4]
            original = target
            seen = set()
            while target not in live[obj] and target in aliases[obj] and target not in seen:
                seen.add(target)
                target = aliases[obj][target]
            if target not in live[obj]:
                errors.append(dict(object=obj, operation=kind, target=original, line=index+1))
            elif target != original:
                start, end = operation.span(4)
                lines[index] = line[:start] + target + line[end:]
                repairs.append(dict(object=obj, operation=kind, old=original, new=target, line=index+1))
            if kind == 'removemodule':
                live[obj].pop(target, None)
            else:
                pending = (target, original)
            continue
        module = HEADER.match(stripped)
        if module:
            tag = module[2]
            if pending:
                target, original = pending
                live[obj].pop(target, None)
                aliases[obj][target] = tag
                aliases[obj][original] = tag
                pending = None
            live[obj][tag] = module[1]
    return ''.join(lines), repairs, errors


if __name__ == '__main__':
    result = {}
    for game in ('BFME2', 'RotWK'):
        defs, effective = definitions(game)
        report = {}
        for path in (ROOT / game / 'source-v14/maps').rglob('map.ini'):
            _, repairs, errors = audit(path.read_text(encoding='latin1'), defs, effective)
            if repairs or errors:
                report[path.relative_to(ROOT / game / 'source-v14').as_posix()] = dict(repairs=repairs, errors=errors)
        result[game] = report
        print(game, 'maps with conflicts:', len(report), 'repairs:', sum(len(r['repairs']) for r in report.values()),
              'unresolved:', sum(len(r['errors']) for r in report.values()), flush=True)
        print(json.dumps(report, indent=2)[:13000], flush=True)
    (ROOT / 'diagnostico-20261005/auditoria-modulos-v14.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
