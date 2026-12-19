#!/usr/bin/env bash
# Har kuni tunda baza nusxasini oladi, 30 kundan eskisini o'chiradi.
set -euo pipefail
DB=/opt/navbatchi/navbatchi.db
DIR=/var/backups/navbatchi
sqlite3 "$DB" ".backup '$DIR/navbatchi-$(date +%F).db'"
find "$DIR" -name 'navbatchi-*.db' -mtime +30 -delete
