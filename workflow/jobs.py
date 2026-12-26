#!/usr/bin/env python3
"""Shares this workstation between all sessions. Every heavy command starts through here.

    python3 workflow/jobs.py run --kind render --name "tree crops" -- blender -b scene.blend --python x.py -- ...
    python3 workflow/jobs.py run --ram 20 --vram 8 --cpu 4 --gpu 30 --name "my job" -- command ...
    python3 workflow/jobs.py status          what runs, what waits and why, what is free
    python3 workflow/jobs.py kinds           the known kinds of jobs and their measured cost
    python3 workflow/jobs.py history         the last jobs: what they asked for and what they used

A job waits until its memory, graphics memory, threads and share of the GPU are free, then runs in the foreground with
its output unchanged, and returns its exit code. The free amounts are measured, so programs outside of this queue count
too. No job starts while the processor is overloaded, whoever causes it. A job that takes clearly more memory than it
asked for is stopped alone, before the machine runs out of memory.
Smaller jobs may pass a waiting big one for PATIENCE seconds; after that the big one is next. A job with --priority 1 or
higher is never passed by a lower one, and the overload does not stop it: for a new version, its page and its evaluation.

There is no server: the waiting processes agree through files in work/jobs/. Needs only Python and systemd.
"""
import argparse
import csv
import ctypes
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

FOLDER = Path(__file__).resolve().parents[1]/'work/jobs'
SPARE = dict(ram=12, vram=6, cpu=4, gpu=0)      # always left for the desktops, the services and the other user
PATIENCE = 600
GPU_BOOKED = 120    # percent: renders leave the GPU idle between frames; two fine ones kept it 48 % busy on 2026-12-24
BRAKE = 25          # percent of the time in which some work waits for a free thread: 3 to 11 in normal use, 19 with 31 threads busy, 27 far above
FIELDS = 'ended', 'name', 'kind', 'code', 'waited_s', 'ran_s', 'ram', 'ram_used', 'vram', 'vram_used', 'cpu', 'cpu_used', 'gpu', 'command'

# GB of memory, GB of graphics memory, threads, percent of the GPU
# Measured on scene v23 on 2026-12-24, with a margin; look at "history" when a scene has grown.
KINDS = {
    'render': dict(ram=12, vram=7, cpu=2, gpu=15, note='camera views at 32 samples; v29: 10 to 12.4 GB. Seven at once kept the GPU 92 % busy. With 4 samples or fewer give --gpu 5'),
    'render_fine': dict(ram=12, vram=7, cpu=2, gpu=45, note='many samples (256): two of them fill the GPU, a third gains nothing. v29: 12 GB'),
    'pass': dict(ram=16, vram=8, cpu=4, gpu=5, note='material_pass.py, render.py --assembly-pass. v24: normal and assembly 13.4 GB, material 9.6, sun 6 (give --ram 8)'),
    'triangles': dict(ram=24, vram=0, cpu=10, gpu=0, note='scene_triangles.py'),
    'distance': dict(ram=36, vram=0, cpu=6, gpu=0, note='completeness_distance.py'),
    'build': dict(ram=10, vram=6, cpu=4, gpu=10, note='a scene with its checks. 32 test builds of v24 used at most 5 GB and 3.9 threads'),
    'evaluation': dict(ram=70, vram=30, cpu=20, gpu=40, note='renders side by side. v24: 35 minutes, 66 GB, 25 GB graphics: not faster than evaluation_slow, prefer that one'),
    'evaluation_slow': dict(ram=48, vram=8, cpu=10, gpu=5, note='evaluate_stage1.py --one-by-one --jobs 10. v23: 34 minutes, 32 GB; v25: 36 minutes, 39 GB, 7.6 GB graphics'),
}


def lines(command):
    return subprocess.run(command, capture_output=True, text=True, timeout=20).stdout.splitlines()


def started(pid):
    """Start time of a process, which tells it from a later one with the same number. None when it is gone."""
    try:
        return Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[19]
    except OSError:
        return None


def group(job):
    return Path(f'/sys/fs/cgroup/user.slice/user-{os.getuid()}.slice/user@{os.getuid()}.service/app.slice/{job["id"]}.scope')


def members(job):
    try:
        return [int(p) for p in (group(job)/'cgroup.procs').read_text().split()]
    except OSError:
        return []


def used(job, graphics):
    """GB of memory and graphics memory, and CPU seconds, that a job has taken. Files in the cache do not count."""
    try:
        memory = dict(l.split() for l in (group(job)/'memory.stat').read_text().splitlines())
        cpu = dict(l.split() for l in (group(job)/'cpu.stat').read_text().splitlines())
    except OSError:
        return dict(ram=0, vram=0, seconds=0)
    return dict(ram=(int(memory['anon'])+int(memory['shmem']))/2**30, vram=sum(graphics.get(p, 0) for p in members(job)),
                seconds=int(cpu['usage_usec'])/1e6)


def machine():
    """What is free now, and the graphics memory of each process."""
    ram = next(int(l.split()[1]) for l in open('/proc/meminfo') if l.startswith('MemAvailable'))/2**20
    vram = float(lines(['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'])[0])/1024
    graphics = {}
    for line in lines(['nvidia-smi', '--query-compute-apps=pid,used_memory', '--format=csv,noheader,nounits']):
        pid, size = line.split(',')
        if size.strip().isdigit():
            graphics[int(pid)] = int(size)/1024
    return dict(ram=ram, vram=vram), graphics


def pressure():
    """Percent of the last 10 seconds in which some work had to wait for a free thread."""
    return float(Path('/proc/pressure/cpu').read_text().split('avg10=')[1].split()[0])


class Lock:
    def __enter__(self):
        FOLDER.mkdir(parents=True, exist_ok=True)
        self.file = open(FOLDER/'lock', 'w')
        fcntl.flock(self.file, fcntl.LOCK_EX)

    def __exit__(self, *_):
        self.file.close()


def write(job):
    path = FOLDER/f'{job["id"]}.json'
    part = path.with_suffix('.part')
    part.write_text(json.dumps(job, indent=1))
    part.replace(path)


def jobs():
    """All jobs, first in line first. Forgets those whose starter and processes are gone."""
    found = []
    for path in FOLDER.glob('mcity-job-*.json'):
        job = json.loads(path.read_text())
        job['orphan'] = started(job['pid']) != job['pid_started']
        if job['orphan'] and not members(job):
            path.unlink()
        else:
            found.append(job)
    return sorted(found, key=lambda j: (-j['priority'], j['submitted']))


def room(running):
    """What a new job may take: the free amounts, less what running jobs asked for and have not taken yet."""
    free, graphics = machine()
    free.update(cpu=os.cpu_count(), gpu=GPU_BOOKED)
    for job in running:
        now = used(job, graphics)
        for what in ('ram', 'vram'):
            free[what] -= max(0, job[what]-now[what])
        free['cpu'] -= job['cpu']
        free['gpu'] -= job['gpu']
    return {what: free[what]-SPARE[what] for what in free}


def lacking(job, free):
    return [f'{what} {job[what]:g} of {max(0, free[what]):.0f} free' for what in free if job[what] > free[what]]


def turn(job, everyone):
    """Why this job has to wait, or None when it can start."""
    running, waiting = [j for j in everyone if j['begun']], [j for j in everyone if not j['begun']]
    if running and job['priority'] < 1 and (now := pressure()) > BRAKE:
        return f'the processor is overloaded, {now:.0f} % (at most {BRAKE})'
    free = room(running)
    for other in waiting:
        if other['id'] == job['id']:
            break
        if not lacking(other, free):
            return f'"{other["name"]}" starts first'
        if time.time()-other['submitted'] > PATIENCE:
            return f'"{other["name"]}" has waited long and is next'
        if other['priority'] > max(0, job['priority']):
            return f'"{other["name"]}" goes before everything else'
    return ', '.join(lacking(job, free)) or None


def run(opts):
    if '/mcity-job-' in Path('/proc/self/cgroup').read_text():     # a step of a job: its room is already reserved
        os.execvp(opts.command[0], opts.command)
    need = {k: v for k, v in KINDS.get(opts.kind, {}).items() if k in SPARE}
    need.update({k: getattr(opts, k) for k in SPARE if getattr(opts, k) is not None})
    if missing := [k for k in SPARE if k not in need]:
        sys.exit(f'Give --kind, or also: {", ".join("--"+k for k in missing)}. See: python3 workflow/jobs.py kinds')
    total = dict(ram=os.sysconf('SC_PAGE_SIZE')*os.sysconf('SC_PHYS_PAGES')/2**30, cpu=os.cpu_count(), gpu=100,
                 vram=float(lines(['nvidia-smi', '--query-gpu=memory.total', '--format=csv,noheader,nounits'])[0])/1024)
    if never := [f'{k} {need[k]:g}, at most {total[k]-SPARE[k]:.0f}' for k in need if need[k] > total[k]-SPARE[k]]:
        sys.exit('This job can never start: '+'; '.join(never))
    job = dict(id=f'mcity-job-{os.getpid()}-{int(time.time())}', name=opts.name or Path(opts.command[0]).name, kind=opts.kind or '', **need,
               priority=opts.priority, submitted=time.time(), begun=None, pid=os.getpid(), pid_started=started(os.getpid()),
               folder=os.getcwd(), command=opts.command)

    def leave(number, _):
        sys.exit(128+number)
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, leave)
    process, peak = None, dict(ram=0, vram=0, seconds=0)
    try:
        with Lock():
            write(job)
        said = None
        while True:
            with Lock():
                everyone = jobs()
                why = turn(job, everyone)
                if why is None:
                    job['begun'] = time.time()
                    write(job)
                    break
            if why != said and (said is None or time.time()-told > 30):
                print(f'[jobs] waiting: {why}', file=sys.stderr, flush=True)
                said, told = why, time.time()
            time.sleep(max(1.5, len(everyone)/10))     # each look takes about 0.05 s and only one job looks at a time
        limit = job['ram']+max(2, job['ram']/4)
        # Maths libraries start one thread per core unless told otherwise. A script that sets its own number keeps it.
        few = {f'{k}_NUM_THREADS': str(max(1, int(job['cpu']))) for k in ('OPENBLAS', 'OMP', 'MKL', 'NUMEXPR')}
        # NumPy asks for memory in pieces of 2 MB. When files fill the cache, the kernel must rearrange memory for each piece: a job then waited 70 %
        # of its time (2026-12-26), and systemd-oomd kills whatever makes the user's programs wait more than 50 % for 20 s. Small pieces: 0 %.
        few['NUMPY_MADVISE_HUGEPAGE'] = '0'
        bus = {**few, **os.environ, 'XDG_RUNTIME_DIR': os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}')}

        def ready():
            ctypes.CDLL(None).prctl(1, signal.SIGTERM)      # do not outlive this process
            Path('/proc/self/oom_score_adj').write_text('600')  # should the machine still run out, this goes before a desktop
        process = subprocess.Popen(['systemd-run', '--user', '--scope', '--quiet', '--collect', '--slice=app.slice', f'--unit={job["id"]}',
                                    '-p', f'MemoryMax={int(limit*1024)}M', '-p', 'MemorySwapMax=0', '-p', 'OOMPolicy=kill', '-p', 'CPUWeight=50',
                                    '--', *opts.command], env=bus, preexec_fn=ready)
        print(f'[jobs] started "{job["name"]}" after {job["begun"]-job["submitted"]:.0f} s: {need}, stopped above {limit:.0f} GB', file=sys.stderr, flush=True)
        while True:
            try:
                code = process.wait(2)
                break
            except subprocess.TimeoutExpired:
                now = used(job, machine()[1])
                peak = {k: max(peak[k], now[k]) for k in peak}
        if code in (-9, 137):
            told = subprocess.run(['journalctl', '--user', f'--unit={job["id"]}.scope', '--output=cat', '--lines=20'], env=bus, capture_output=True, text=True).stdout
            why = ('by systemd-oomd, because it waited for memory most of the time. More --ram does not help: use smaller arrays, or tell the resource manager'
                   if 'systemd-oomd killed' in told else f'most likely at its limit of {limit:.0f} GB. If so, ask for more with --ram')
            print(f'[jobs] "{job["name"]}" was killed (last seen at {peak["ram"]:.1f} GB), {why}.', file=sys.stderr, flush=True)
        sys.exit(code if code >= 0 else 128-code)
    finally:
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(number, signal.SIG_IGN)
        for number in (signal.SIGTERM, signal.SIGKILL):     # also what the command started and left behind
            for pid in members(job):
                try:
                    os.kill(pid, number)
                except ProcessLookupError:
                    pass
            end = time.time()+8
            while members(job) and time.time() < end:
                time.sleep(.2)
        with Lock():
            (FOLDER/f'{job["id"]}.json').unlink(missing_ok=True)
            if process:
                ran, new = time.time()-job['begun'], not (FOLDER/'history.csv').exists()
                with (FOLDER/'history.csv').open('a', newline='') as out:
                    table = csv.writer(out)
                    if new:
                        table.writerow(FIELDS)
                    table.writerow([time.strftime('%Y-%m-%d %H:%M:%S'), job['name'], job['kind'], process.poll(), round(job['begun']-job['submitted']), round(ran),
                                    job['ram'], round(peak['ram'], 1), job['vram'], round(peak['vram'], 1), job['cpu'], round(peak['seconds']/max(ran, 1), 1),
                                    job['gpu'], ' '.join(' '.join(job['command']).split())[:300]])


def status(_):
    with Lock():
        everyone = jobs()
    free, graphics = machine()
    load = lines(['nvidia-smi', '--query-gpu=utilization.gpu', '--format=csv,noheader,nounits'])[0]
    print(f'Free now: {free["ram"]:.0f} GB memory, {free["vram"]:.0f} GB graphics memory. GPU {load} % busy, load {os.getloadavg()[0]:.1f} of {os.cpu_count()} threads, '
          f'overload {pressure():.0f} % (no new job above {BRAKE}).')
    can = room([j for j in everyone if j['begun']])
    print('A new job may take: '+', '.join(f'{k} {max(0, v):.0f}' for k, v in can.items()))
    for job in everyone:
        need = ' '.join(f'{k} {job[k]:g}' for k in SPARE)
        if job['begun']:
            now = used(job, graphics)
            state = f'runs {time.time()-job["begun"]:.0f} s, uses {now["ram"]:.1f} GB and {now["vram"]:.1f} GB graphics'+(', ITS STARTER IS GONE' if job['orphan'] else '')
        else:
            state = f'waits {time.time()-job["submitted"]:.0f} s: {turn(job, everyone) or "starts now"}'
        print(f'  {job["name"]} ({need}, pid {job["pid"]}) {state}')
    inside = {p for j in everyone for p in members(j)}
    for line in lines(['ps', '-eo', 'pid,user:12,etimes,rss,comm', '--no-headers']):
        pid, user, seconds, size, name = line.split(None, 4)
        if int(pid) not in inside and (name == 'blender' or int(size) > 4*2**20 or int(pid) in graphics):
            print(f'  outside the queue: {name} (pid {pid}, {user}) {seconds} s, {int(size)/2**20:.1f} GB, {graphics.get(int(pid), 0):.1f} GB graphics')


def kinds(_):
    print(f'{"kind":12s} {"ram":>5s} {"vram":>5s} {"cpu":>4s} {"gpu":>4s}')
    for name, need in KINDS.items():
        print(f'{name:12s} {need["ram"]:5g} {need["vram"]:5g} {need["cpu"]:4g} {need["gpu"]:4g}  {need.get("note", "")}')


def history(_):
    path = FOLDER/'history.csv'
    print(''.join(path.read_text().splitlines(True)[-25:]) if path.exists() else 'No jobs yet.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    does = parser.add_subparsers(required=True)
    one = does.add_parser('run', help='wait for room, then run a command')
    one.add_argument('--kind', choices=KINDS, help='take the cost from the table; the options below replace single values')
    one.add_argument('--ram', type=float, help='GB of memory at its peak')
    one.add_argument('--vram', type=float, help='GB of graphics memory at its peak')
    one.add_argument('--cpu', type=float, help='threads kept busy')
    one.add_argument('--gpu', type=float, help='percent of the GPU kept busy')
    one.add_argument('--name', help='what it is and whose, for the others')
    one.add_argument('--priority', type=int, default=0, help='higher goes first; 1 or more holds back all lower jobs until this one has started: only for a new version and its evaluation')
    one.add_argument('command', nargs='+', help='after --')
    one.set_defaults(do=run)
    for name, do in (('status', status), ('kinds', kinds), ('history', history)):
        does.add_parser(name).set_defaults(do=do)
    argv = sys.argv[1:]
    opts = parser.parse_args(argv)
    if opts.do is run and '--' in argv:     # keep every later -- of the command, Blender needs its own
        opts.command = argv[argv.index('--')+1:]
    opts.do(opts)


if __name__ == '__main__':
    main()
