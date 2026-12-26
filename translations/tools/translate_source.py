#!/usr/bin/env python3
"""Translate source including Chinese literals and comments while preserving syntax.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOLS = os.path.join(REPO, "translations/tools")
DICT =  os.path.join(TOOLS, "zh_en.json")
TMP = "/tmp/"

LHan = [[0x2E80, 0x2E99],  # Han # So [26]    CJK RADICAL REPEAT, CJK RADICAL RAP
        [0x2E9B, 0x2EF3],  # Han # So [89]    CJK RADICAL CHOKE, CJK RADICAL C-SIMPLIFIED TURTLE
        [0x2F00, 0x2FD5],  # Han # So [214]   KANGXI RADICAL ONE, KANGXI RADICAL FLUTE
        [0x3000, 0x303F],  # Han # Lm [63]    CJK SYMBOLS AND PUNCTUATION
        [0x3400, 0x4DB5],  # Han # Lo [6582]  CJK UNIFIED IDEOGRAPH-3400, CJK UNIFIED IDEOGRAPH-4DB5
        [0x4E00, 0x9FC3],  # Han # Lo [20932] CJK UNIFIED IDEOGRAPH-4E00, CJK UNIFIED IDEOGRAPH-9FC3
        [0xF900, 0xFA2D],  # Han # Lo [302]   CJK COMPATIBILITY IDEOGRAPH-F900, CJK COMPATIBILITY IDEOGRAPH-FA2D
        [0xFA30, 0xFA6A],  # Han # Lo [59]    CJK COMPATIBILITY IDEOGRAPH-FA30, CJK COMPATIBILITY IDEOGRAPH-FA6A
        [0xFA70, 0xFAD9],  # Han # Lo [106]   CJK COMPATIBILITY IDEOGRAPH-FA70, CJK COMPATIBILITY IDEOGRAPH-FAD9
        [0x20000, 0x2A6D6],  # Han # Lo [42711] CJK UNIFIED IDEOGRAPH-20000, CJK UNIFIED IDEOGRAPH-2A6D6
        [0x2F800, 0x2FA1D]]  # Han # Lo [542]   CJK COMPATIBILITY IDEOGRAPH-2F800, CJK COMPATIBILITY IDEOGRAPH-2FA1D


def build_re():
    l = []
    for i in LHan:
        f, t = i
        f = chr(f)
        t = chr(t)
        l.append(f'{f}-{t}')
    regexp = '[%s]+' % ''.join(l)
    return re.compile(regexp, re.UNICODE)


HAN = build_re()


# prepare a unique list of tokens for translation
def translate_tokens(dict_lines: dict) -> dict:
    tokens_dict = read_dict(DICT)
    ll = [list(l.values()) for l in
          list(dict_lines.values())]  # a list (files) of lists (lines) of token lists [[[...]]]
    sl = sum(sum(list(ll), []), [])  # flatten into a simple list
    sorted_zh = sorted(set(sl), key=lambda x: len(x), reverse=True)
    no_of_tokens = len(sorted_zh)
    print(f"# of tokens: {no_of_tokens}")
    k = 0
    for token_zh in sorted_zh:
        k += 1
        print(f"Progress: {k} / {no_of_tokens}")
        if token_zh not in tokens_dict:
            echo = subprocess.Popen(['echo', token_zh], stdout=subprocess.PIPE)
            tr_zh_en = subprocess.check_output(['tl', 'translate'], stdin=echo.stdout, text=True)
            print(f"Time remaining: {datetime.timedelta(seconds = (no_of_tokens - k) * 15)}")
            tokens_dict[token_zh] = tr_zh_en.strip()
    return tokens_dict


def read_dict(fn: str) -> dict:
    with open(fn, 'r') as file:
        dct = json.load(file)
    return dct


def write_dict(fn: str, dct: dict):
    with open(fn, 'w') as file:
        json.dump(dct, file, ensure_ascii=False, indent=2)


# ----------------------------------------------------------------------------- main
def main(argv: list[str]) -> int:
    if len(argv) == 1:
        path = argv[0]
        source_folder = os.path.join(REPO, path)
        target_folder = os.path.join(TMP, os.path.basename(path))
        fn_zh_lines = os.path.join(TMP, "zh_lines.json")
        shutil.copytree(source_folder, target_folder, dirs_exist_ok=True, ignore_dangling_symlinks=True)
    else:
        print("Usage: python3 translate_source <relative path to REPO>")
        return 1

    dict_lines = {}
    for subdir, dirs, files in os.walk(target_folder):
        if files:
            for file in files:
                if not file.endswith('.py'):
                    continue
                full_path = os.path.join(subdir, file)
                dict_lines[full_path] = {}
                with open(full_path, 'r') as source_file:
                    l = 0
                    for line in source_file:
                        l += 1
                        tokens_zh = HAN.findall(line)
                        if tokens_zh:
                            dict_lines[full_path][l] = tokens_zh

    # backup dict_lines for restart
    write_dict(fn_zh_lines, dict_lines)

    # translate new tokens and append to the dictionary
    tokens_dict = translate_tokens(dict_lines)

    # save translations sorted by key length
    sorted_keys = sorted(tokens_dict.keys(), key=len, reverse=True)
    sorted_dict = dict(zip(sorted_keys, [tokens_dict[key] for key in sorted_keys]))
    write_dict(DICT, sorted_dict)

    for fn in dict_lines.keys():
        with open(fn, 'r') as source_file:
            lines = source_file.readlines()
        for k, v in dict_lines[fn].items():
            for w in v:
                e = tokens_dict[w]
                lines[k - 1] = lines[k - 1].replace(w, e, 1)
        with open(fn, 'w') as target_file:
            target_file.writelines(lines)

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
