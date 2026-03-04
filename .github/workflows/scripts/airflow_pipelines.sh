#!/usr/bin/env bash

# ============================================================================
# Script Name: airflow_pipelines.sh
# Description: Detects modified Airflow pipelines for CI/CD automation
#
# Purpose:
#   Identifies YAML pipeline files in the 'pipelines/' directory that have
#   been modified compared to the 'origin/master' branch. Filters results to
#   include only pipelines tagged with "Airflow" and excludes any pipelines
#   marked as "Deprecated". Returns a list of changed Airflow pipelines or
#   exits with status code 1 if none are found.
#
# Arguments:
#   --verbose    Enable detailed logging output with timestamps and formatting.
#                When omitted, the script runs in silent mode and only outputs
#                the final list of changed pipelines (useful for automation).
#
# Exit Codes:
#   0 - Airflow pipelines were found (changes detected)
#   1 - No Airflow pipelines found (no changes or all excluded)
#
# Output:
#   - Silent mode: Only the list of changed pipeline file paths (one per line)
#   - Verbose mode: Detailed progress logs with timestamps, plus final output
#
# Logic Flow:
#   1. Parse command-line arguments for --verbose flag
#   2. Use git diff to identify changed YAML files in pipelines/ directory
#   3. For each changed file, parse YAML tags using yq
#   4. Filter pipelines that contain "Airflow" tag AND do not have "Deprecated"
#   5. Output filtered list and exit with appropriate status code
#
# Prerequisites:
#   - yq: YAML processor (https://github.com/mikefarah/yq)
#   - git: Version control system
#   - Bash 4.0 or higher
#
# Examples:
#   # Silent mode for CI/CD automation
#   ./airflow_pipelines.sh
#
#   # Verbose mode for debugging
#   ./airflow_pipelines.sh --verbose
#
#   # Use in automation with status code checking
#   if ./airflow_pipelines.sh; then
#     echo "Running CI for changed Airflow pipelines"
#   else
#     echo "No Airflow pipeline changes detected"
#   fi
# ============================================================================

# Parse command line arguments
VERBOSE=false
for arg in "$@"; do
  case $arg in
    --verbose)
      VERBOSE=true
      shift
      ;;
    *)
      ;;
  esac
done


# Outputs formatted log messages with timestamp and logger name when verbose mode is enabled
# Arguments: Message to log (all arguments are concatenated)
# Output: [YYYY-MM-DD HH:MM:SS] [airflow_pipelines] message
cli_logger() {
  if [ "$VERBOSE" = true ]; then
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    local blue='\033[0;94m'
    local reset='\033[0m'
    echo -e "${blue}[${timestamp}] [airflow_pipelines]${reset} $@"
  fi
}

# require yq to be available
changed_pipelines=$(git --no-pager diff --name-only origin/master -- 'pipelines/**/*.yaml' \
  | grep -v '/docs.yaml$')

cli_logger "Changed pipelines:\n$changed_pipelines"

# Filter for pipelines that contain "Airflow" in tags
airflow_pipelines=""
if [ -n "$changed_pipelines" ]; then
  while IFS= read -r file; do
    if [ -f "$file" ]; then
      # Check if the file contains "Airflow" in the tags array
      tags=$(yq eval '.tags[]' "$file" 2>/dev/null )
      has_airflow=$(echo "$tags" | grep -q "^Airflow$"; echo $?)
      is_deprecated=$(echo "$tags" | grep -q "Deprecated"; echo $?)
      if [ "$has_airflow" -eq 0 ] && [ "$is_deprecated" -ne 0 ]; then
        if [ -z "$airflow_pipelines" ]; then
          airflow_pipelines="$file"
        else
          airflow_pipelines="$airflow_pipelines"$'\n'"$file"
        fi
      fi
    fi
  done <<< "$changed_pipelines"
fi

cli_logger ""
cli_logger "Airflow pipelines:\n$airflow_pipelines"

total_changed=$(echo "$airflow_pipelines" | wc -w)

if [ "$total_changed" -eq 0 ]; then
  cli_logger "No Airflow pipelines changed."
  exit 1
else
  cli_logger "Found $total_changed changed Airflow pipelines."
  # Output the final result (for automation consumption)
  echo "$airflow_pipelines"
  exit 0
fi
