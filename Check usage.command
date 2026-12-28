#!/bin/zsh
cd -- "${0:A:h}" || exit 2
/usr/bin/python3 -B status.py "$@"
