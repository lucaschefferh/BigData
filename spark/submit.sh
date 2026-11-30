#!/usr/bin/env bash
# Uso: spark/submit.sh <job.py> [args...]   (roda o job no cluster, a partir da raiz do repositório)
set -euo pipefail
job="$1"; shift
docker compose exec -T -w /opt/jobs spark-master /opt/spark/bin/spark-submit \
  --master spark://spark-master:7077 --driver-java-options "-Dderby.stream.error.file=/tmp/derby.log" --py-files /opt/jobs/comum.py "/opt/jobs/${job}" "$@"
