"""Exact decision-source assertions and compiling semantic mutations, not MetaEditor."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import build_kernel as build

MUTATIONS = [
 ('future closed bar', 'bar.end_msc > asof_msc', 'false'),
 ('partial frame promoted', 'b.forming_minutes[k] == width / 60000', 'b.forming_minutes[k] > 0'),
 ('M5 qualification', '|| !UstsDecisionFrameReady(b, key + 2, now_msc)', '|| false'),
 ('true range preceding close', 'if(j > 0)', 'if(j > n - 6)'),
 ('stale frame', 'now_msc - end < UstsDecisionWidth(key % 4)', 'now_msc - end < UstsDecisionWidth(key % 4) * 2'),
 ('tick disagreement', 'v.tick_delta * v.direction <= 0', 'false'),
 ('known H1 conflict', 'v.h1_bias * v.direction < 0', 'false'),
 ('M3 setup', 'setup * v.direction <= 0', 'setup * v.direction > 0'),
 ('M1 refinement', 'refine * v.direction <= 0', 'refine * v.direction > 0'),
 ('gap qualification', 'prior > 0 && bar.end_msc != prior + 60000', 'false'),
 ('micro completion', 'if(!v.micro_ready)', 'if(false)'),
 ('micro direction', 'v.micro5_momentum * v.direction < 0 || v.micro10_momentum * v.direction < 0', 'false'),
 ('independent management', 'bool accepted = UstsPaperPush(s, instrument, msc, bid, ask);', 'bool accepted = s.requested_mode == 1 && UstsPaperPush(s, instrument, msc, bid, ask);'),
]


def main():
    base = build.source()
    host = (build.HERE/'paper_host.cpp').read_text().split('int main()', 1)[0]
    tests = (build.HERE/'decision_checks.cpp').read_text()
    with TemporaryDirectory(prefix='tickframe-decisions-') as directory:
        directory = Path(directory)
        output = build.native.run_cpp(base+host+tests, 'g++', directory, 'native decisions')
        print(output)
        if output != 'NATIVE_DECISIONS 163 checked; 0 failed':
            raise AssertionError(output)
        for label, old, new in MUTATIONS:
            if base.count(old) != 1:
                raise AssertionError(label+' mutation anchor')
            try:
                build.native.run_cpp(base.replace(old,new,1)+host+tests,'g++',directory,label)
            except subprocess.CalledProcessError as error:
                if error.returncode != 1 or error.stderr or 'FAILED ' not in error.stdout:
                    raise
            else:
                raise AssertionError(label+' survived')
    print(f'NATIVE_DECISIONS mutations {len(MUTATIONS)}/{len(MUTATIONS)} detected; supplied-data portable evidence only')


if __name__ == '__main__':
    main()
