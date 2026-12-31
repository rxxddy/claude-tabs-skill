"""Work with Claude Code chats in terminal tabs. TARGET = part of the chat name, or the start of its id.
  list                      open chats: status, name, id, folder ("me" = this chat)
  chats [WORDS]             all saved chats, newest first, open ones marked
  open TARGET               open a saved chat in a new tab of the current terminal window
  new [DIR]                 new chat in a new tab; prints its id
  send TARGET [--wait N] [--force]   type the text from stdin into the chat and press Enter
  read TARGET [N]           last N messages (default 4)
  wait TARGET [N]           wait up to N s (default 100) until it is idle, then print what it answered
  screen TARGET             what the tab shows right now
  key TARGET KEY...         press enter esc up down left right tab space, or a digit"""
import sys, os, re, json, glob, time, uuid, subprocess, ctypes as C, ctypes.wintypes as W
sys.stdout.reconfigure(encoding='utf-8', errors='replace'); sys.stderr.reconfigure(encoding='utf-8', errors='replace'); sys.stdin.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.environ.get('CLAUDE_CONFIG_DIR') or os.path.join(os.path.expanduser('~'), '.claude')
ME = os.environ.get('CLAUDE_CODE_SESSION_ID', '')
k = C.WinDLL('kernel32', use_last_error=True)
k.CreateFileW.restype = k.OpenProcess.restype = W.HANDLE
k.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p, W.DWORD, W.DWORD, W.HANDLE]
k.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]; k.CloseHandle.argtypes = [W.HANDLE]
k.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD)]
class KEY(C.Structure): _fields_ = [('down', W.BOOL), ('rep', W.WORD), ('vk', W.WORD), ('sc', W.WORD), ('ch', W.WCHAR), ('st', W.DWORD)]
class REC(C.Structure): _fields_ = [('type', W.WORD), ('key', KEY)]
class INFO(C.Structure): _fields_ = [('size', W._COORD), ('cur', W._COORD), ('attr', W.WORD), ('win', W.SMALL_RECT), ('max', W._COORD)]
k.WriteConsoleInputW.argtypes = [W.HANDLE, C.POINTER(REC), W.DWORD, C.POINTER(W.DWORD)]
k.GetConsoleScreenBufferInfo.argtypes = [W.HANDLE, C.POINTER(INFO)]
k.ReadConsoleOutputCharacterW.argtypes = [W.HANDLE, W.LPWSTR, W.DWORD, W._COORD, C.POINTER(W.DWORD)]
def die(m): sys.exit('ERROR: ' + m)
def is_claude(pid):
    h = k.OpenProcess(0x1000, False, pid)
    if not h: return False
    b = C.create_unicode_buffer(1024); n = W.DWORD(1024); ok = k.QueryFullProcessImageNameW(h, 0, b, C.byref(n)); k.CloseHandle(h)
    return bool(ok) and os.path.basename(b.value).lower().startswith('claude.exe')   # renamed to claude.exe.old.* by updates
def live():
    r = {}
    for f in glob.glob(os.path.join(HOME, 'sessions', '*.json')):
        try:
            with open(f, encoding='utf-8') as h: j = json.load(h)
        except (OSError, ValueError): continue
        if j.get('kind') == 'interactive' and j.get('entrypoint') == 'cli' and is_claude(j['pid']): r.setdefault(j['sessionId'], []).append(j)
    return r
def path(sid):
    f = glob.glob(os.path.join(HOME, 'projects', '*', sid + '.jsonl')); return f[0] if f else None
def part(f, start, n):
    with open(f, 'rb') as h:
        size = h.seek(0, 2); h.seek(max(0, size + start) if start < 0 else start); return h.read(n).decode('utf-8', 'replace')
def saved():
    out = []
    for f in glob.glob(os.path.join(HOME, 'projects', '*', '*.jsonl')):
        head = part(f, 0, 60000)
        if '"entrypoint":"sdk-cli"' in head: continue
        tail = part(f, -1500000, 1500000); t = ''
        for key in ('customTitle', 'aiTitle', 'lastPrompt'):
            m = re.findall(r'"%s":("(?:[^"\\]|\\.)*")' % key, tail)
            if m: t = json.loads(m[-1], strict=False); break
        c = re.search(r'"cwd":("(?:[^"\\]|\\.)*")', head) or re.search(r'"cwd":("(?:[^"\\]|\\.)*")', tail)
        out.append({'id': os.path.basename(f)[:-6], 'name': t[:90].replace('\n', ' '), 'cwd': json.loads(c[1]) if c else os.path.expanduser('~'), 'at': os.path.getmtime(f)})
    return sorted(out, key=lambda x: -x['at'])
def pick(items, q):
    q = q.lower(); m = [i for i in items if i['id'].startswith(q) or i['name'].lower() == q] or [i for i in items if all(w in i['name'].lower() for w in q.split())]
    if len(m) == 1: return m[0]
    die(('no chat matches ' if not m else 'several chats match ') + repr(q) + ''.join(f"\n  {i['id'][:8]} {i['name']}" for i in (m or items)[:20]))
def target(q):
    a = live(); t = pick([{'id': i, 'name': v[0].get('name') or ''} for i, v in a.items()], q)
    if t['id'] == ME: die('that is this very chat')
    if len(a[t['id']]) > 1: die('this chat is open in two tabs; ask the user to close one')
    return a[t['id']][0]
class Console:
    """Attach to the console of another tab."""
    def __init__(s, pid): s.pid = pid
    def __enter__(s):
        k.FreeConsole()
        if not k.AttachConsole(s.pid): die(f'cannot attach to the tab (code {C.get_last_error()})')
        s.i = k.CreateFileW('CONIN$', 0xC0000000, 3, None, 3, 0, None); s.o = k.CreateFileW('CONOUT$', 0xC0000000, 3, None, 3, 0, None); return s
    def __exit__(s, *a): k.CloseHandle(s.i); k.CloseHandle(s.o); k.FreeConsole()
    def keys(s, seq):
        r = []
        for vk, ch in seq:
            for d in (1, 0): r.append(REC(1, KEY(d, 1, vk, 0, ch, 0)))
        for n in range(0, len(r), 256):
            b = r[n:n+256]; w = W.DWORD()
            if not k.WriteConsoleInputW(s.i, (REC*len(b))(*b), len(b), C.byref(w)) or w.value != len(b): die('typing failed')
            time.sleep(.02)
    def text(s, t):
        u = t.encode('utf-16-le'); s.keys([(0, chr(u[n] | u[n+1] << 8)) for n in range(0, len(u), 2)])
    def draft(s):
        """None: no input box (menu or question). '': empty, grey hints ignored. Otherwise the draft."""
        i = INFO(); k.GetConsoleScreenBufferInfo(s.o, C.byref(i)); w = i.size.X
        for y in range(i.win.Bottom, i.win.Top - 1, -1):
            b = C.create_unicode_buffer(w + 1); n = W.DWORD(); k.ReadConsoleOutputCharacterW(s.o, b, w, W._COORD(0, y), C.byref(n))
            if b.value.startswith('\u276f\xa0'): return '' if (i.cur.X, i.cur.Y) == (2, y) else b.value[2:].strip() or '(multi-line)'
    def screen(s):
        i = INFO(); k.GetConsoleScreenBufferInfo(s.o, C.byref(i)); out = []; w = i.size.X
        for y in range(i.win.Top, i.win.Bottom + 1):
            b = C.create_unicode_buffer(w + 1); n = W.DWORD(); k.ReadConsoleOutputCharacterW(s.o, b, w, W._COORD(0, y), C.byref(n)); out.append(b[:n.value].replace('\0', '').rstrip())
        return re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip()
def screen(pid):
    with Console(pid) as c: return c.screen()
def messages(f, start=0):
    out = []
    with open(f, 'rb') as h:
        h.seek(start)
        for raw in h:
            try: j = json.loads(raw)
            except ValueError: continue
            if j.get('type') not in ('user', 'assistant') or j.get('isMeta') or j.get('isSidechain'): continue
            c = j['message'].get('content'); t = c if isinstance(c, str) else '\n'.join(x['text'] for x in c or [] if x.get('type') == 'text')
            if t.strip(): out.append((j['type'], t.strip()))
    return out
def show(ms):
    for who, t in ms: print(f"[{'USER' if who == 'user' else 'CLAUDE'}] {t if len(t) < 12000 else t[:12000] + ' ...(cut)'}\n")
def status(sid):
    v = live().get(sid); return v[0].get('status') if v else 'closed'
def wait(sid, sec, start=None):
    end = time.time() + sec; calm = 0
    while time.time() < end:
        s = status(sid)
        if s in ('waiting', 'closed'): break
        calm = calm + 1 if s == 'idle' else 0
        if calm >= 4: break
        time.sleep(.7)
    s = status(sid); print('STATUS:', s + (' (still working: run wait again)' if s == 'busy' else ' (it is asking something: see screen)' if s == 'waiting' else ''))
    f = path(sid); ms = messages(f, start) if f and start is not None else messages(f, max(0, os.path.getsize(f) - 3000000))[-2:] if f else []
    show([m for m in ms if m[0] == 'assistant'] if start is not None else ms)
    if s != 'closed' and (s == 'waiting' or not any(m[0] == 'assistant' for m in ms)): print('SCREEN:\n' + screen(live()[sid][0]['pid']))
def launch(sid, cwd, mode):
    if not os.path.isdir(cwd): die('no such folder: ' + cwd)
    env = {a: b for a, b in os.environ.items() if not (a.startswith('CLAUDE') and a != 'CLAUDE_CONFIG_DIR') and a != 'AI_AGENT'}
    subprocess.Popen(['wt.exe', '-w', '0', 'new-tab', '-d', cwd, 'powershell.exe', '-NoLogo', '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(HERE, 'open.ps1'), sid, mode], env=env)
    for _ in range(80):
        time.sleep(.5)
        if sid in live(): time.sleep(2); print('opened', sid, '| status', status(sid)); print('SCREEN:\n' + screen(live()[sid][0]['pid'])[-1500:]); return
    die('the tab opened but the chat did not start in 40 s; ask the user what the tab shows')
def main(a):
    c = a[0] if a else ''; q = a[1] if len(a) > 1 else ''
    if c == 'list':
        for i, v in live().items():
            for j in v: print(f"{'me  ' if i == ME else '    '}{j.get('status', '?'):8}{i[:8]}  {j.get('name') or '(no name)'}  |  {j['cwd']}")
    elif c == 'chats':
        o = live()
        for i in saved():
            if all(w in i['name'].lower() for w in ' '.join(a[1:]).lower().split()): print(f"{'OPEN ' if i['id'] in o else '     '}{time.strftime('%Y-%m-%d %H:%M', time.localtime(i['at']))}  {i['id'][:8]}  {i['name']}  |  {i['cwd']}")
    elif c == 'open':
        t = pick(saved(), q)
        if t['id'] in live(): return print('already open:', t['name'], t['id'][:8])
        launch(t['id'], t['cwd'], 'resume')
    elif c == 'new': launch(str(uuid.uuid4()), os.path.abspath(q or os.getcwd()), 'new')
    elif c == 'send':
        text = sys.stdin.read().strip().replace('\r\n', '\n')
        if not text: die('put the text on stdin')
        if re.search(r'[\x00-\x08\x0b-\x1f\x7f]', text): die('control characters in the text')
        j = target(q); sid = j['sessionId']; s = j.get('status'); f = path(sid); start = os.path.getsize(f) if f else 0
        with Console(j['pid']) as con:
            scr = con.screen(); d = con.draft()
            if '--force' not in a and (s == 'waiting' or d is None): die('the chat is showing a question or a menu, nothing typed. SCREEN:\n' + scr)
            if '--force' not in a and d: die(f'the input box is not empty: {d!r} (a draft of the user), nothing typed. SCREEN:\n' + scr)
            if '\n' in text: con.text('\x1b[200~' + text + '\x1b[201~')
            else: con.text(text)
            time.sleep(.6 + len(text) / 4000)
            if '\n' not in text and len(text) < 60 and '--force' not in a and con.draft() != text: die('typed, but the input box shows something else, Enter not pressed. SCREEN:\n' + con.screen())
            con.keys([(13, '\r')])
        print('sent to', j.get('name') or sid[:8], '(it was busy: the message is queued)' if s == 'busy' else ''); time.sleep(2)
        if '--wait' in a: wait(sid, int(a[a.index('--wait') + 1]), start)
        elif sid not in live(): print('the chat has closed')
        else: print('SCREEN:\n' + screen(j['pid']))
    elif c == 'read':
        sid = pick([{'id': i, 'name': v[0].get('name') or ''} for i, v in live().items()] + [x for x in saved() if x['id'] not in live()], q)['id']; f = path(sid)
        if not f: die('no messages yet')
        show(messages(f, max(0, os.path.getsize(f) - 8000000))[-int(a[2] if len(a) > 2 else 4):])
    elif c == 'wait': wait(target(q)['sessionId'], int(a[2]) if len(a) > 2 else 100)
    elif c == 'screen': print(screen(target(q)['pid']))
    elif c == 'key':
        K = {'enter': (13, '\r'), 'esc': (27, '\x1b'), 'tab': (9, '\t'), 'space': (32, ' '), 'up': (38, '\0'), 'down': (40, '\0'), 'left': (37, '\0'), 'right': (39, '\0')}
        ks = [K.get(x.lower()) or ((ord(x), x) if x.isdigit() and len(x) == 1 else die('unknown key ' + x)) for x in a[2:]]; pid = target(q)['pid']
        with Console(pid) as con:
            for x in ks: con.keys([x]); time.sleep(.25)
            time.sleep(1); print(con.screen())
    else: print(__doc__)
main(sys.argv[1:])
