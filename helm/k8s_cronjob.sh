#!/usr/bin/env bash
export PYTHONPATH=/app

python3 -m baku -p $1 --environment=$2 --region=$3 2>&1
