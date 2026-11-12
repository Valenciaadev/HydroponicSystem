"""Check AVR ELF sections, independently of CLI prose and compile optimizations."""
import argparse
import json
import subprocess
from pathlib import Path
import re

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--avr-size',required=True)
    parser.add_argument('elf')
    args=parser.parse_args()
    report=subprocess.check_output([args.avr_size,'-A',args.elf],text=True)
    sections={line.split()[0]:int(line.split()[1]) for line in report.splitlines()
              if line.startswith('.') and len(line.split())>=2}
    flash=sections.get('.text',0)+sections.get('.data',0)
    ram=sum(sections.get(name,0) for name in ('.data','.bss','.noinit'))
    tool=Path(args.avr_size)
    symbols=subprocess.check_output([str(tool.with_name('avr-nm'+tool.suffix)),'-C',args.elf],text=True)
    heap=bool(re.search(r'\b(?:malloc|calloc|realloc|free)\b|operator new',symbols))
    print(json.dumps({'flash_bytes':flash,'static_sram_bytes':ram,
                      'remaining_sram_bytes':2048-ram,'static_sram_limit':1536,'heap_symbols':heap}))
    if not 0<flash<=30720 or not 0<ram<=1536 or heap:
        raise SystemExit('Nano candidate exceeds flash/static SRAM budget; do not upload.')

if __name__=='__main__': main()
