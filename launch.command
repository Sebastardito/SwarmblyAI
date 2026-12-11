#!/bin/bash
# Swarmbly AI — double-click to start it on macOS (opens Terminal; closing it closes Swarmbly).
cd "$(dirname "$0")"
./launch.sh "$@"
status=$?
echo
read -r -p "Pulsa Enter para cerrar / Press Enter to close… " _
exit $status
