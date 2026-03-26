#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Exercise the real MT7996 set_key -> MCU TLV path with fault injection."""
import argparse
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

base = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', type=Path, default=base.parent)
args = parser.parse_args()


def function(file, name):
    text = (args.source / file).read_text()
    match = re.search(r'^(?:static (?:inline )?)?(?:int|bool|void)\s+\n?' +
                      name + r'\(', text, re.M)
    if not match:
        raise ValueError('function not found: ' + name)
    return text[match.start():text.index('\n}', match.end()) + 2]


header = (args.source / 'mt7996/mcu.h').read_text()
structs = '\n'.join(re.search(r'struct ' + name + r' \{.*?\} __packed;',
                             header, re.S).group()
                    for name in ('sec_key_uni', 'sta_rec_sec_uni'))
structs += '\n' + re.search(r'struct mt76_rx_group_pn \{.*?\n\};',
                             (args.source / 'mt76.h').read_text(), re.S).group()
main = (args.source / 'mt7996/main.c').read_text()
for name in ('mt7996_group_cipher_data', 'mt7996_key_iter_data'):
    structs += '\n' + re.search(r'struct ' + name + r' \{.*?\n\};', main, re.S).group()
functions = [function(file, name) for file, name in (
    ('mt76.h', 'mt76_key_has_rx_pn'),
    ('mt76.h', 'mt76_wcid_key_link_setup'),
    ('mt76.h', 'mt76_wcid_rx_group_pn_set'),
    ('mac80211.c', 'mt76_key_rx_pn_get'),
    ('mac80211.c', 'mt76_wcid_group_key_setup'),
    ('mac80211.c', 'mt76_wcid_key_setup'),
    ('mt7996/mcu.c', 'mt7996_mcu_sta_key_tlv'),
    ('mt7996/mcu.c', 'mt7996_mcu_add_key'),
    ('mt7996/main.c', 'mt7996_group_cipher_iter'),
    ('mt7996/main.c', 'mt7996_vif_link_cipher_update'),
    ('mt7996/main.c', 'mt7996_sta_pair_key_idx_set'),
    ('mt7996/main.c', 'mt7996_is_igtk'),
    ('mt7996/main.c', 'mt7996_vif_link_set_key'),
    ('mt7996/main.c', 'mt7996_set_hw_key'),
    ('mt7996/main.c', 'mt7996_key_iter'),
    ('mt7996/main.c', 'mt7996_replay_keys'),
    ('mt7996/main.c', 'mt7996_vif_link_keys_set'),
    ('mt7996/main.c', 'mt7996_set_key'),
)]
mock = (base / 'mt7996-key-install-mock.c').read_text()
with tempfile.TemporaryDirectory(prefix='mt76-key-install-') as tmp:
    source = Path(tmp) / 'test.c'
    source.write_text(mock.replace('/* STRUCTS */', structs)
                      .replace('/* PRODUCTION */', '\n\n'.join(functions)))
    exe = Path(tmp) / 'test'
    subprocess.run(shlex.split(os.environ.get('CC', 'cc')) + [
        '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
        '-Wno-unused-function', '-Wno-sign-compare', '-g', '-O1', '-fsanitize=address,undefined',
        '-fno-omit-frame-pointer', str(source), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
