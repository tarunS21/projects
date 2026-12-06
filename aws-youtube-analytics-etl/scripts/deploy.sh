#!/usr/bin/env bash
# End-to-end deployment for the YouTube analytics ETL data lake.
#
# Prerequisites: AWS CLI v2 configured (aws configure), python3, zip.
#
#   ./scripts/deploy.sh                    # full deploy + run + query
#   ./scripts/deploy.sh --skip-deploy      # reuse existing stack, just re-run data flow
#   ./scripts/deploy.sh --teardown         # empty the lake bucket and delete the stack
set -euo pipefail

PROJECT="${PROJECT:-youtube-etl}"
STACK="$PROJECT"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD="$ROOT/build"
REGION="${AWS_DEFAULT_REGION:-us-east-1}"

log() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

deploy_bucket="$REGION-$(aws sts get-caller-identity --query Account --output text)-zips"

# ------------------------------------------------------------------ teardown
if [[ "${1:-}" == "--teardown" ]]; then
  log "Tearing down stack $STACK"
  lake="$(aws cloudformation describe-stacks --stack-name "$STACK" \
      --query 'Stacks[0].Outputs[?OutputKey==`DataLakeBucket`].OutputValue' \
      --output text 2>/dev/null || true)"
  if [[ -n "$lake" && "$lake" != "None" ]]; then
    aws s3 rm "s3://$lake" --recursive
  fi
  aws cloudformation delete-stack --stack-name "$STACK"
  aws cloudformation wait stack-delete-complete --stack-name "$STACK" || true
  exit 0
fi

# ------------------------------------------------------------ package code
log "Packaging Lambda functions"
mkdir -p "$BUILD"
( cd "$ROOT/lambdas/video_stats_converter" && zip -q -r "$BUILD/video_stats_converter.zip" . )
( cd "$ROOT/lambdas/categories_normalizer" && zip -q -r "$BUILD/categories_normalizer.zip" . )

aws s3 mb "s3://$deploy_bucket" 2>/dev/null || true
aws s3 cp "$BUILD/video_stats_converter.zip"  "s3://$deploy_bucket/lambda-packages/"
aws s3 cp "$BUILD/categories_normalizer.zip" "s3://$deploy_bucket/lambda-packages/"

# -------------------------------------------------------------- infra deploy
if [[ "${1:-}" != "--skip-deploy" ]]; then
  log "Deploying CloudFormation stack $STACK"
  aws cloudformation deploy \
    --stack-name "$STACK" \
    --template-file "$ROOT/infrastructure/template.yaml" \
    --capabilities CAPABILITY_NAMED_IAM \
    --parameter-overrides "ProjectName=$PROJECT" "LambdaCodeBucket=$deploy_bucket"
fi

outputs() {
  aws cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
LAKE="$(outputs DataLakeBucket)"
GLUE_JOB="$(outputs GlueJobName)"
CLEANSED_CRAWLER="$(outputs CleansedCrawlerName)"
CURATED_CRAWLER="$(outputs CuratedCrawlerName)"

# ----------------------------------------------------------- raw data upload
log "Generating sample data and landing it in the raw zone"
python3 "$ROOT/scripts/generate_sample_data.py" --out "$BUILD/sample_data"
aws s3 cp "$ROOT/glue_jobs/youtube_analytics_etl.py" "s3://$LAKE/glue-scripts/"
python3 "$ROOT/scripts/upload_to_s3.py" --bucket "$LAKE" --data-dir "$BUILD/sample_data"

log "Waiting for the Lambda triggers to process the raw files"
sleep 30

# ------------------------------------------------------------- catalog+transform
log "Crawling the cleansed zone"
aws glue start-crawler --name "$CLEANSED_CRAWLER"

log "Starting Glue ETL job $GLUE_JOB"
RUN_ID="$(aws glue start-job-run --job-name "$GLUE_JOB" --query 'JobRunId' --output text)"
aws glue get-job-run --job-name "$GLUE_JOB" --job-run-id "$RUN_ID" \
  --query 'JobRun.JobRunState' --output text
while true; do
  sleep 20
  STATE="$(aws glue get-job-run --job-name "$GLUE_JOB" --job-run-id "$RUN_ID" \
             --query 'JobRun.JobRunState' --output text)"
  echo "  glue job state: $STATE"
  [[ "$STATE" != "RUNNING" && "$STATE" != "STARTING" && "$STATE" != "STOPPING" ]] && break
done
[[ "$STATE" == "SUCCEEDED" ]] || { echo "Glue job $STATE"; exit 1; }

log "Crawling the curated zone"
aws glue start-crawler --name "$CURATED_CRAWLER"
sleep 10
while true; do
  STATE="$(aws glue get-crawler-metrics --crawler-name-list "$CURATED_CRAWLER" \
             --query 'CrawlersMetricsList[0].LastCrawl.Status' --output text)"
  echo "  curated crawler: ${STATE:-pending}"
  [[ -n "$STATE" && "$STATE" != "RUNNING" && "$STATE" != "PENDING" ]] && break
  sleep 15
done

# ----------------------------------------------------------------- analytics
log "Running Athena analytics queries"
python3 "$ROOT/scripts/run_athena_queries.py" --stack "$STACK"

log "Done. Athena workgroup: $(outputs AthenaWorkGroupName); database: $(outputs DatabaseName)"
echo "Results saved under build/athena_results/."
