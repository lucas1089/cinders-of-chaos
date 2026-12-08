#!/usr/bin/env python3
"""Client module sanity: every module folder has one .otmod, its `name:` matches the folder, and every
entry of `scripts: [...]` exists as a .lua file in the folder.
A module script may not read `window.<id>` when <id> sits deeper than a direct child in every .otui of the module:
the engine sets only direct children as fields, so the lookup gives nil (the Candlemarks list once stayed empty).
A module script that calls ChaosHudMove.attach must list game_hudmove in its dependencies, so the service is loaded before
the module's init, whatever the autoload priorities say (O720).
A module whose .otui or .lua names a ChaosKit style or token must list client_chaos_theme in its dependencies: the kit
styles are imported by that module, and a window loaded before it fails ("'ChaosKitLabel' is not a defined style").
A module of autoload-priority under 500 loads before client_styles, so it may not list client_chaos_theme (the theme would
import its kit before the base styles exist and every kit style would fail); such a module makes its kit widgets late.
A style a module script makes with createWidget('Name') that is defined in one of the module's .otui files must come from a
file the module loads (importStyle, loadUI or displayUI by name): an .otui no call names is never read and the widget
fails ("'MainQuestPanel' is not a defined style")."""
import os, re, sys

bad = 0
for base in ('client/overlay/modules', 'client/alternates'):
    if not os.path.isdir(base):
        continue
    for mod in sorted(os.listdir(base)):
        d = os.path.join(base, mod)
        if not os.path.isdir(d):
            continue
        otmods = [f for f in os.listdir(d) if f.endswith('.otmod')]
        if len(otmods) != 1:
            print(f'{d}: expected exactly one .otmod, found {len(otmods)}'); bad += 1; continue
        t = open(os.path.join(d, otmods[0]), encoding='utf-8', errors='ignore').read()
        name = re.search(r'^\s*name:\s*(\S+)', t, re.M)
        if not name or name.group(1) != mod:
            print(f'{d}: module name {name.group(1) if name else None!r} does not match the folder'); bad += 1
        m = re.search(r'scripts:\s*\[([^\]]*)\]', t)
        for s in (x.strip() for x in (m.group(1).split(',') if m else [])):
            if s and not os.path.exists(os.path.join(d, s + '.lua')) and not os.path.exists(os.path.join(d, s)):
                print(f'{d}: script {s!r} not found'); bad += 1
        deps = re.search(r'dependencies:\s*(\[[^\]]*\]|(?:\n\s+- .*)+)', t)
        has_hudmove = bool(deps and 'game_hudmove' in deps.group(1))
        prio = re.search(r'autoload-priority:\s*(\d+)', t)
        early = bool(prio and int(prio.group(1)) < 500)
        if early and deps and 'client_chaos_theme' in deps.group(1):
            print(f'{d}: autoload-priority {prio.group(1)} loads before client_styles; it may not list client_chaos_theme')
            bad += 1
        if mod != 'client_chaos_theme' and not early and not (deps and 'client_chaos_theme' in deps.group(1)):
            for f in sorted(os.listdir(d)):
                if (f.endswith('.otui') or f.endswith('.lua')) and not f.endswith('_test.lua') and \
                        re.search(r'\bChaosKit', open(os.path.join(d, f), encoding='utf-8', errors='ignore').read()):
                    print(f'{d}/{f}: uses the ChaosKit styles but {mod} does not list client_chaos_theme in dependencies')
                    bad += 1
                    break
        for f in sorted(os.listdir(d)):
            if f.endswith('.lua') and not f.endswith('_test.lua') and mod != 'game_hudmove':
                if re.search(r'ChaosHudMove\.attach\(', open(os.path.join(d, f), encoding='utf-8', errors='ignore').read()) \
                        and not has_hudmove:
                    print(f'{d}/{f}: calls ChaosHudMove.attach but {mod} does not list game_hudmove in dependencies'); bad += 1
        lua_src = ''.join(open(os.path.join(d, f), encoding='utf-8', errors='ignore').read()
                          for f in os.listdir(d) if f.endswith('.lua') and not f.endswith('_test.lua'))
        named = {os.path.basename(x)[:-5] if x.endswith('.otui') else os.path.basename(x) for x in
                 re.findall(r"(?:importStyle|loadUI|displayUI)\s*[(,]\s*['\"]([^'\"]+)['\"]", lua_src + t)}
        for f in sorted(os.listdir(d)):
            if f.endswith('.otui') and f[:-5] not in named:
                styles = re.findall(r'^(\w+) <', open(os.path.join(d, f), encoding='utf-8', errors='ignore').read(), re.M)
                for st in styles:
                    if re.search(r"createWidget\(\s*['\"]%s['\"]" % st, lua_src):
                        print(f'{d}/{f}: style {st} is made with createWidget but no importStyle / loadUI / displayUI names {f[:-5]!r}')
                        bad += 1
        direct, nested = set(), set()
        for f in os.listdir(d):
            if not f.endswith('.otui'):
                continue
            for line in open(os.path.join(d, f), encoding='utf-8', errors='ignore'):
                m = re.match(r'( *)id:\s*(\w+)', line)
                if m and len(m.group(1)) >= 4:
                    (direct if len(m.group(1)) == 4 else nested).add(m.group(2))
        for f in sorted(os.listdir(d)):
            if not f.endswith('.lua') or f.endswith('_test.lua'):
                continue
            src = open(os.path.join(d, f), encoding='utf-8', errors='ignore').read()
            for m in re.finditer(r'\bwindow\.(\w+)', src):
                if m.group(1) in nested - direct:
                    line = src.count('\n', 0, m.start()) + 1
                    print(f'{d}/{f}:{line}: window.{m.group(1)} is not a direct child; use its parent or recursiveGetChildById')
                    bad += 1
print('module check:', 'OK' if not bad else f'{bad} problem(s)')
sys.exit(1 if bad else 0)
