#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Publish a private SQL archive only when both sides of the pipeline succeed.
set -euo pipefail
set -m

tmp=""
pipe_dir=""
dump_pid=""
gzip_pid=""
TERM_GRACE_SECONDS="${TERM_GRACE_SECONDS:-5}"

validate_term_grace() {
    case "$TERM_GRACE_SECONDS" in
        ''|*[!0-9]*)
            echo 'dump_sql_gzip: TERM_GRACE_SECONDS must be a positive integer' >&2
            return 2
            ;;
    esac
    if (( 10#$TERM_GRACE_SECONDS < 1 )); then
        echo 'dump_sql_gzip: TERM_GRACE_SECONDS must be a positive integer' >&2
        return 2
    fi
}

signal_stage() {
    local pid=$1 signal=$2
    [ -n "$pid" ] || return 0
    kill "-$signal" -- "-$pid" 2>/dev/null || true
}

kill_after_grace() {
    local pid=$1
    sleep "$TERM_GRACE_SECONDS"
    kill -KILL -- "-$pid" 2>/dev/null || true
}

stop_active_pipeline() {
    # Signal both stages before waiting so neither stays blocked on the FIFO
    # while the other shuts down. Send TERM (not INT, which POSIX ignores for
    # backgrounded commands), then escalate to KILL if a stage ignores TERM.
    local dump_watchdog=""
    local gzip_watchdog=""
    signal_stage "$dump_pid" TERM
    signal_stage "$gzip_pid" TERM
    if [ -n "$dump_pid" ]; then
        kill_after_grace "$dump_pid" &
        dump_watchdog=$!
    fi
    if [ -n "$gzip_pid" ]; then
        kill_after_grace "$gzip_pid" &
        gzip_watchdog=$!
    fi
    if [ -n "$dump_pid" ]; then
        wait "$dump_pid" 2>/dev/null || true
        dump_pid=""
    fi
    if [ -n "$gzip_pid" ]; then
        wait "$gzip_pid" 2>/dev/null || true
        gzip_pid=""
    fi
    if [ -n "$dump_watchdog" ]; then
        kill -KILL -- "-$dump_watchdog" 2>/dev/null || true
        wait "$dump_watchdog" 2>/dev/null || true
    fi
    if [ -n "$gzip_watchdog" ]; then
        kill -KILL -- "-$gzip_watchdog" 2>/dev/null || true
        wait "$gzip_watchdog" 2>/dev/null || true
    fi
}

handle_signal() {
    trap '' HUP INT TERM
    exit "$1"
}

cleanup() {
    local rc=$?
    trap - EXIT
    trap '' HUP INT TERM
    set +e
    stop_active_pipeline
    [ -n "$tmp" ] && rm -f -- "$tmp" && tmp=""
    [ -n "$pipe_dir" ] && rm -rf -- "$pipe_dir" && pipe_dir=""
    exit "$rc"
}

if (( $# < 2 )); then
    echo 'Usage: dump_sql_gzip.sh OUTPUT.sql.gz DUMP_COMMAND [ARG ...]' >&2
    exit 2
fi
output=$1
shift
case "$1" in
    mysqldump|mariadb-dump|pg_dump|pg_dumpall) ;;
    *) echo "Unsupported SQL dump command: $1" >&2; exit 2 ;;
esac
validate_term_grace || exit $?

publish_dump() {
    local archive=$1 destination=$2 bytes

    # A successful export can still produce a valid gzip of an empty stream.
    # Drain it so pipefail also catches a damaged trailer after valid data.
    if ! bytes=$(gzip -dc -- "$archive" | wc -c); then
        echo 'dump_sql_gzip: cannot verify compressed dump' >&2
        return 1
    fi
    if (( bytes == 0 )); then
        echo 'dump_sql_gzip: empty dump, refusing to publish' >&2
        return 1
    fi
    ln -T -- "$archive" "$destination"
}

umask 077
trap cleanup EXIT
trap 'handle_signal 129' HUP
trap 'handle_signal 130' INT
trap 'handle_signal 143' TERM

tmp=$(mktemp -- "${output}.XXXXXX")
pipe_dir=$(mktemp -d)
pipe_path="$pipe_dir/sql.pipe"
mkfifo -- "$pipe_path"

# Connect dump and gzip via a private FIFO and wait explicitly so HUP/INT/TERM
# traps fire immediately instead of deferring until a foreground pipeline exits.
gzip < "$pipe_path" > "$tmp" &
gzip_pid=$!
"$@" > "$pipe_path" &
dump_pid=$!

dump_rc=0
wait "$dump_pid" || dump_rc=$?
dump_pid=""
gzip_rc=0
wait "$gzip_pid" || gzip_rc=$?
gzip_pid=""

if (( gzip_rc != 0 )); then exit "$gzip_rc"; fi
if (( dump_rc != 0 )); then exit "$dump_rc"; fi

# Link within the same directory. A concurrent backup or a same-second
# retry must not overwrite an existing archive or write into a directory.
publish_dump "$tmp" "$output"
