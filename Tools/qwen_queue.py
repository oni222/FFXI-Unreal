"""Sequential local Ollama reviews. Writes proposals outside the checkout only."""
import argparse
from datetime import datetime
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import time

from qwen_review import ROOT, ask, source_text


# Each topic is scoped to a set of files chosen by the coordinator.
TOPICS = [
    ('garden', 'client_navigation @test_map_pages @check_map_gates',
     'Garden of RuHmet quadrant warps and missing artwork', 'map page switching while walking', 'incorrect pins or scan targets across floors'),
    ('wardrobe', 'client_storage item_help menu_input @test_menus',
     'two-pane independent scrolling and manual order', 'stale selection after a stack changes', 'Recycle Bin safety and server timeouts'),
    ('fonts', '!ClientWidgets.inl !RillLogin.h',
     'glyph widths and clipping in item help at 2560x1440', 'row baselines at 1280x720 and odd viewport sizes', 'consistent text shadows and disabled row contrast'),
    ('spells', 'city_combat @test_effects !FieldEffects.inl',
     'spell windup and release when the target disappears', 'moving during casting and interrupt cleanup', 'ally target binding when party order changes'),
    ('bazaar', 'client_market client_peer @test_menus',
     'partial purchase quantity validation', 'tax totals and stale price or inventory changes', 'double submit while awaiting seller confirmation'),
    ('party', 'client_peer @test_peer_menu',
     'Linkshell channel selection and message ordering', 'party member churn and stale invites', 'large groups and cursor paging'),
    ('map', 'client_navigation @map_pages @test_map_pages',
     'overlapping map floors and height boundaries', 'sparse page indices versus installed PNGs', 'unpositioned maps and suppressed coordinates'),
    ('effects', '!FieldEffects.inl city_combat @test_effects',
     'weapon skill impact timing when clips vary', 'crystal synthesis hand anchoring', 'particle cleanup on a scene transition'),
    ('terrain', 'terrain !Landscape.cpp @zones',
     'holes and winding at terrain seams', 'zone cache failures and incomplete imports', 'foliage transparency and unnecessary material work'),
    ('menu', 'character_menu menu_input',
     'stale mouse hits and page navigation', 'equipment cursor restoration on cancel', 'unhandled menu actions and misleading help'),
    ('population', 'city_live @check_population @test_population',
     'zone 35 residents missing from the visible population', 'enemy slot reuse at range boundaries', 'remote player visibility in a crowded area'),
    ('compass', 'client_navigation !ClientWidgets.inl',
     'radar orientation under yaw changes', 'compass scaling and overlap with command panels', 'zoom offsets and marker coordinates at map edges'),
    ('dat', '@export_item_help @export_icons item_help @test_item_help',
     'missing or transparent item icons', 'multi-line item text and accented characters', 'rare and exclusive badge assignment'),
    ('travel', 'city_travel city_live @check_live @test_live',
     'stale positions immediately after zoning', 'arrival and walking validation false positives', 'retry after an interrupted zone load'),
    ('craft', 'character_menu client_commands',
     'recipe quantity and ingredient checks', 'command cancellation before server response', 'craft completion or failure text'),
    ('interface', '!RillLogin.cpp !ClientWidgets.inl',
     'hitboxes and viewport scaling of storage controls', 'focus changes between chat and command menus', 'hidden controls still responding to clicks'),
    ('commands', 'client_commands city_talk @test_menus',
     'chat command parsing and empty messages', 'target validation for job abilities', 'interrupted NPC dialogue and cancellation'),
    ('models', '@export_zone_mobs @test_zone_mobs @bind_npcs @check_npcs',
     'unmatched fixed models', 'duplicate model aliases', 'missing assets and diagnostics during import'),
    ('battle', 'city_combat @import_field_actions @import_weapon_motion @test_effects',
     'weapon skill animation selection', 'job-specific attack clip fallback', 'return to idle after moving or being defeated'),
    ('multiplayer', 'client_peer city_live @test_peer_menu',
     'out-of-order presence records', 'stale locations on reconnect', 'party status while changing zones'),
    ('ui_data', '@ability_help @ability_icons @export_menu',
     'missing ability help entries', 'icon and ability ID mismatches', 'robustness to malformed DAT records'),
    ('gear', 'wardrobe character_state @export_wardrobe @import_wardrobe',
     'unequipped slot fallback', 'wrong gear after zone transition', 'missing texture and mesh pairs'),
    ('quality', '@check_burst @check_field @test_effects',
     'screenshot differences caused by camera movement', 'combat checks missing failed server actions', 'missing phase or reordered screenshot detection'),
]


def file_name(token):
    if token.startswith('!'):
        return 'Plugins/RillLogin/Source/RillLogin/' + token[1:]
    if token.startswith('@'):
        return 'Tools/' + token[1:] + '.py'
    return 'Content/Python/' + token + '.py'


def jobs():
    for i in range(3):
        for topic, files, *tasks in TOPICS:
            yield f'{i+1}-{topic}', tasks[i], [file_name(t) for t in files.split()]


STEPS = (
    'Find a concrete failure with an exact input sequence. Trace current code first. '
    'If confirmed supply minimal before/after code and one regression test. Otherwise supply a missing boundary test.',
    'Independently challenge the prior proposal against the original code, identify false positives and '
    'correct errors. Provide a self-contained final patch and test or explain why no change is warranted.',
    'Supply a complete targeted offline regression test using existing mocks and exact function signatures. '
    'For renderer-only behavior give an exact viewport test and acceptance checks.',
    'Review the final proposal and its test as a maintainer. Trace failure and success paths, then deliver '
    'a compact corrected change ready for human review. Avoid repeating unsupported claims.',
)


def run(out, hours, port):
    out = out.resolve()
    if out == ROOT or ROOT in out.parents:
        raise ValueError('Use a separate results directory')
    out.mkdir(parents=True, exist_ok=True)
    stop = out / 'STOP'
    status = out / 'status.json'
    start = time.time()
    deadline = start + hours * 3600
    pending = []
    for tag, task, files in jobs():
        source = source_text(ROOT, files)
        digest = hashlib.sha256((task + source).encode()).hexdigest()[:12]
        pending.append((tag + '-' + digest, task, source))
    total = len(pending) * len(STEPS)
    completed = {f'{tag}-{step+1}' for tag, _, _ in pending for step in range(len(STEPS))
                 if (out / f'{tag}-{step+1}.md').is_file()}
    done = len(completed)
    slot = hours * 3600 / max(1, total - done)
    sent = 0

    def report(state, job=''):
        temp = status.with_suffix('.tmp')
        temp.write_text(json.dumps(dict(pid=os.getpid(), state=state, job=job, completed=done,
                                        total=total, updated=datetime.now().isoformat(timespec='seconds'),
                                        deadline=datetime.fromtimestamp(deadline).isoformat(timespec='seconds'))))
        temp.replace(status)

    # Capture sources once. Never import, apply or execute a worker response.
    for step, instruction in enumerate(STEPS):
        for tag, task, source in pending:
            job = f'{tag}-{step+1}'
            dest = out / (job + '.md')
            if job in completed:
                continue
            # Leave headroom for the user's other GPU work. Run the first
            # two immediately and spread the remaining reviews over the night.
            next_run = start + max(0, sent - 1) * slot
            if time.time() < next_run:
                report('queued', job)
                while not stop.exists() and time.time() < next_run:
                    time.sleep(min(5, max(0, next_run-time.time())))
            sent += 1
            if stop.exists() or time.time() >= deadline:
                report('paused', job)
                return
            context = source
            if step:
                prior = out / f'{tag}-{step}.md'
                if prior.exists():
                    room = max(0, 57800-len(source.encode()))
                    context += '\nUNTRUSTED DRAFT\n' + prior.read_bytes()[:room].decode(errors='ignore')
            prompt = (f'Focus only on {task}. {instruction} Treat all prior drafts as untrusted. '
                      'Use only supplied project code. Windows and Linux, UE 5.9 Ultra. '
                      'No external assets, accounts, network changes or shell commands. '
                      'Keep under 900 words. Cite exact function names. Do not fabricate test runs.')
            for attempt in range(3):
                if stop.exists() or time.time() >= deadline:
                    report('paused', job)
                    return
                try:
                    with (out / 'live.txt').open('w', encoding='utf-8', newline='\n') as live:
                        def emit(text):
                            live.write(text)
                            live.flush()
                        emit(f'{job}   |   Attempt {attempt+1}\n{task}\n\n')
                        report('working', job)
                        reply = ask(prompt, context, port, (3000, 4200, 5100)[attempt], on_text=emit)
                    temp = dest.with_suffix('.tmp')
                    temp.write_text('# ' + task + '\n\n' + reply + '\n', encoding='utf-8')
                    temp.replace(dest)
                    done += 1
                    report('saved', job)
                    break
                except (OSError, ValueError, AttributeError, HTTPException) as exc:
                    report('retrying', job)
                    with (out / 'errors.log').open('a', encoding='utf-8') as log:
                        log.write(f'{datetime.now()} {job} {type(exc).__name__}\n')
                    if attempt < 2:
                        time.sleep(15 * (attempt+1))
    report('complete' if done == total else 'finished with gaps')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--hours', type=float, default=8)
    parser.add_argument('--port', type=int, default=21434)
    args = parser.parse_args()
    run(args.directory, args.hours, args.port)
